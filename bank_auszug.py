"""Kontoauszüge je Bankkonto + KI-Abgleich — Admin → Finanzen → Bankkonto → Detail (BK6, 25.11.2026).

Finn: „Ja zum Kontoauszug-Upload". Konstrukt side-session-notes/…/2026-11-25_BK6_kontoauszug_konstrukt.md, Standardwerte (Master):
Auszüge 12 Monate aufbewahren, Erinnerung nur in der Liste, Datum ±3 Tage.

  1 Hochladen   POST /admin/bank/auszug {konto_id, name, typ pdf|csv, daten base64} → privater Bucket „kontoauszuege" + Zeile
  2 Auslesen    Hintergrund-Thread: CSV direkt (Spalten erkennen), PDF über die Claude-API (ANTHROPIC_API_KEY wie ai_advisor.py)
  3 Abgleich    rein rechnend (abgleich): ✓ passt (Betrag auf Cent, Datum ±3 Tage) · fehlt in Prophos · nur in Prophos · Saldo-Differenz
  4 Übernehmen  nie automatisch — POST /admin/bank/auszug/uebernehmen legt nur die angeklickten Zeilen an (quelle 'auszug')

Gate und Konto-Rechte wie bank_app (Kapital-Gate, Verwalter nur seine Gruppe). Inhalte (IBAN, Zeilen, Texte) nie in Logs, URLs oder
Fehlerantworten — Fehler nur als fester Text bzw. Fehlertyp.
"""
import base64
import csv
import io
import json
import os
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone

from flask import request, jsonify

import kapital_app as K

A = {}
B = None                        # bank_app (für _konto_erlaubt, VORZEICHEN, ARTEN) — gesetzt in registrieren()

BUCKET = "kontoauszuege"
MAX_BYTES = 10 * 1024 * 1024
TOLERANZ_TAGE = 3               # Master 25.11.2026
AUFBEWAHREN_TAGE = 365          # Master 25.11.2026: 12 Monate
FAELLIG_TAGE = 21               # Erinnerung „Auszug fällig" (nur in der Liste)
MODELL = os.environ.get("BANK_AUSZUG_MODEL", "claude-sonnet-5-5")
_aufgeraeumt = {"at": 0.0}

PROP_RE = re.compile(r"topstep|apex|tradeify|lucid|ftmo|funded ?next|funding ?pips|5ers|the5|blue ?guardian|alpha ?capital|"
                     r"fusion|rise|deel|payout|auszahlung", re.I)


# ── rein rechnend (Selbsttest) ────────────────────────────────────────────────────────────────────────────────────────────────────
def zahl(v):
    """„1.234,56" / „1,234.56" / „-12,50" / 12.5 → float; nichts Lesbares → None."""
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^\d,.\-+]", "", str(v or "").replace("−", "-"))
    if not re.search(r"\d", s):
        return None
    minus = s.startswith("-") or s.endswith("-")          # „123,45-" (Minus hinten, manche Banken)
    s = s.strip("+-")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif s.count(".") > 1 or s.count(",") > 1:              # „1.234.567" / „1,234,567" = nur Tausender
        s = s.replace(".", "").replace(",", "")
    else:
        t = "," if "," in s else "." if "." in s else ""
        if t:
            ganz, nach = s.split(t)
            # genau 3 Nachstellen und vorne keine 0 → Tausender („1.000", „1,500"); sonst Dezimal („12,50", „0,125")
            s = ganz + nach if len(nach) == 3 and ganz.lstrip("0") else ganz + "." + nach
    try:
        return -float(s) if minus else float(s)
    except ValueError:
        return None


def datum(v):
    """„2026-11-24 10:12:00" / „24.11.2026" / „24/11/2026" / „24.11.26" → „2026-11-24"; sonst None."""
    s = str(v or "").strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.match(r"(\d{1,2})([./])(\d{1,2})[./](\d{2,4})", s)
        if not m:
            return None
        d, trenner, mo, y = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4))
        if trenner == "/" and mo > 12 >= d:                 # „11/24/2026" geht nur als MM/DD
            d, mo = mo, d
        y += 2000 if y < 100 else 0
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return None


_SP = {
    "datum": ("completed date", "started date", "buchungsdatum", "buchungstag", "datum", "date", "valuta", "wertstellung"),
    "betrag": ("amount", "betrag (eur)", "betrag", "umsatz", "summe"),
    "gebuehr": ("fee", "gebühr", "gebuehr"),
    "text": ("description", "beschreibung", "verwendungszweck", "buchungstext", "empfänger", "empfaenger", "name", "reference"),
    "saldo": ("balance", "saldo", "kontostand"),
    "status": ("state", "status"),
    "waehrung": ("currency", "währung", "waehrung"),
}


# ── FI10b (30.11.2026): Originalbetrag einer Fremdwährungs-Kartenzahlung + EUR/USD in EINER Datei ─────────────────────────────────
# Revolut schreibt unter eine Kartenzahlung den Kurs und den Betrag in der Kartenwährung („Revolut Kurs: 1,00€ = 1,14$ … 221,40$“). Ist er da,
# trifft die Zeile einen USD-Kauf genau statt nur „ca.“ über den Finanzen-Kurs.
_SYM = {"$": "USD", "€": "EUR", "usd": "USD", "eur": "EUR"}
_KURS_RE = re.compile(r"\d+(?:[.,]\d+)?\s*[€$]\s*=\s*\d+(?:[.,]\d+)?\s*[€$]"                # „1,00€ = 1,14$“ (erst ganz weg …)
                      r"|[€$]\s*\d+(?:[.,]\d+)?\s*=\s*[€$]\s*\d+(?:[.,]\d+)?", re.I)             # „€1.00 = $1.1405“ (englisches PDF)
_KURS2_RE = re.compile(r"(?:kurs|rate)\s*:?\s*\d+(?:[.,]\d+)?(?![\d.,]*\s*[€$])", re.I)                          # … dann „Kurs: 1,14“ ohne Symbol
# Gegenblick FI10b: nur Beträge MIT Nachkommastellen (Kartennummern, Bestellnummern, IBAN-Ziffern fallen weg), Tausender nur „.“/„,“
_ZAHL = r"(?:\d{1,3}(?:\.\d{3})+,\d{2}|\d{1,3}(?:,\d{3})+\.\d{2}|\d+[.,]\d{2})"
_BETRAG_RE = re.compile(r"(?<![\d.,])(" + _ZAHL + r")(?![\d])\s*(\$|€|usd\b|eur\b)|(\$|€|\busd|\beur)\s*(" + _ZAHL + r")(?![\d.,]*\d)", re.I)


def original_aus_text(text, zeilen_waehrung):
    """Fremdwährungs-Originalbetrag aus dem Buchungstext → (betrag ≥ 0, währung) oder None. Der Kurs („1,00€ = 1,14$“) zählt nie als Betrag;
    nur ein Betrag in einer ANDEREN Währung als die Zeile; mehrere → der letzte."""
    t = _KURS2_RE.sub(" ", _KURS_RE.sub(" ", str(text or "")))
    treffer = []
    for m in _BETRAG_RE.finditer(t):
        zahl_txt, sym = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        w = _SYM.get(sym.lower())
        b = zahl(zahl_txt)
        if w and b and abs(b) < 10_000_000 and w != str(zeilen_waehrung or "").upper():
            treffer.append((abs(round(b, 2)), w))
    return treffer[-1] if treffer else None


def teile_rechnen(zeilen, endsalden=None, von=None, bis=None, anfangssalden=None):
    """Zeilen mit eigener Währung → je Währung {waehrung, von, bis, endsaldo, n}. endsalden = {währung: saldo} aus der Datei (CSV-Saldo-Spalte
    bzw. KI). Eine Währung allein → [] (dann gilt wie bisher waehrung/endsaldo des Auszugs)."""
    je = {}
    for z in zeilen:
        w = str(z.get("waehrung") or "").upper()
        if not w:
            continue
        o = je.setdefault(w, {"waehrung": w, "von": z["datum"], "bis": z["datum"], "endsaldo": (endsalden or {}).get(w), "n": 0})
        o["von"], o["bis"], o["n"] = min(o["von"], z["datum"]), max(o["bis"], z["datum"]), o["n"] + 1
    for o in je.values():   # Gegenblick: Zeitraum des Auszugs (Endsaldo gilt am Ende des Zeitraums, nicht am Tag der letzten Zeile)
        o["von"], o["bis"] = von or o["von"], bis or o["bis"]
    for w, e in (endsalden or {}).items():
        je.setdefault(str(w).upper(), {"waehrung": str(w).upper(), "von": von, "bis": bis, "endsaldo": e, "n": 0})
    for w, o in je.items():   # FI7-Nachbesserung: Anfangssaldo je Teil (Probe Anfang + Σ Zeilen = Endsaldo)
        if (anfangssalden or {}).get(w) is not None:
            o["anfangssaldo"] = anfangssalden[w]
    return sorted(je.values(), key=lambda x: x["waehrung"]) if len(je) > 1 else []


def csv_lesen(text):
    """CSV-Auszug (Revolut u. a.) → {zeilen, von, bis, endsaldo, waehrung}. Ohne KI. Nicht abgeschlossene Revolut-Zeilen fallen weg."""
    text = text.lstrip("﻿")
    try:
        dialekt = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialekt = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialekt))
    if len(rows) < 2:
        raise ValueError("CSV ohne Zeilen")
    kopf = [str(h).strip().lower() for h in rows[0]]
    sp = {}
    for feld, namen in _SP.items():
        for n in namen:                      # Reihenfolge = Vorrang (Completed Date vor Started Date)
            if n in kopf:
                sp[feld] = kopf.index(n)
                break
    if "datum" not in sp or "betrag" not in sp:
        raise ValueError("CSV: Datum- oder Betrag-Spalte nicht gefunden")
    zeilen, saldo_je, uebersprungen = [], [], 0
    for r in rows[1:]:
        get = lambda f: r[sp[f]] if f in sp and sp[f] < len(r) else ""
        if "status" in sp and get("status").strip().upper() not in ("", "COMPLETED", "ABGESCHLOSSEN", "GEBUCHT"):
            continue
        d, b = datum(get("datum")), zahl(get("betrag"))
        if not d or b is None:
            uebersprungen += 1 if any(str(x).strip() for x in r) else 0
            continue
        b -= abs(zahl(get("gebuehr")) or 0.0)            # Revolut: Amount ohne Fee
        if round(b, 2) == 0:
            continue
        zl = {"datum": d, "betrag": round(b, 2), "text": get("text").strip()[:200], "gegenseite": ""}
        zw = get("waehrung").strip().upper()[:3] if "waehrung" in sp else ""
        if zw:
            zl["waehrung"] = zw   # FI10b: Revolut-Export mit EUR + USD in einer Datei
        o = original_aus_text(zl["text"], zw)
        if o:
            zl["original"] = {"betrag": o[0], "waehrung": o[1]}
        zeilen.append(zl)
        s = zahl(get("saldo"))
        if s is not None:
            saldo_je.append((d, len(zeilen), s, zw))
    if not zeilen:
        raise ValueError("CSV: keine gebuchten Zeilen")
    tage = sorted(z["datum"] for z in zeilen)
    absteigend = zeilen[0]["datum"] > zeilen[-1]["datum"]

    def _end(liste):
        # Review BK6: viele Banken exportieren die neueste Zeile OBEN → am jüngsten Tag dann die erste Zeile, sonst die letzte
        if not liste:
            return None
        juengst = [x for x in liste if x[0] == max(y[0] for y in liste)]
        return (min(juengst, key=lambda x: x[1]) if absteigend else max(juengst, key=lambda x: x[1]))[2]
    wae = ""
    if "waehrung" in sp:
        werte = {r[sp["waehrung"]].strip().upper() for r in rows[1:] if sp["waehrung"] < len(r) and r[sp["waehrung"]].strip()}
        wae = werte.pop() if len(werte) == 1 else ""
    wset = {x[3] for x in saldo_je if x[3]}
    endsalden = {w: _end([x for x in saldo_je if x[3] == w]) for w in wset}

    def _anfang(liste):
        # FI7-Nachbesserung (Probe c): Saldo VOR der ältesten Zeile = deren Saldo − deren Betrag (älteste = früheste, bei gleichem Tag je nach
        # Sortierung der Datei die unterste bzw. oberste)
        if not liste:
            return None
        aelteste = [x for x in liste if x[0] == min(y[0] for y in liste)]
        x = max(aelteste, key=lambda x: x[1]) if absteigend else min(aelteste, key=lambda x: x[1])
        return round(x[2] - zeilen[x[1] - 1]["betrag"], 2)
    anfang = {w: _anfang([x for x in saldo_je if x[3] == w]) for w in wset}
    teile = teile_rechnen(zeilen, endsalden, tage[0], tage[-1], anfang) if len(wset) > 1 or len({z.get("waehrung") for z in zeilen if z.get("waehrung")}) > 1 else []
    endsaldo = _end(saldo_je) if not teile else None
    anfangssalden = {w: v for w, v in anfang.items() if v is not None} if teile else (
        {(wae or ""): _anfang(saldo_je)} if saldo_je and _anfang(saldo_je) is not None else {})
    return {"zeilen": zeilen, "von": tage[0], "bis": tage[-1], "endsaldo": endsaldo, "waehrung": wae or None, "uebersprungen": uebersprungen,
            "teile": teile, "anfangssalden": anfangssalden, "endsaldo_quelle": "saldo_spalte" if saldo_je else None}


def ki_antwort_lesen(txt):
    """Antwort der Claude-API → geprüftes Ergebnis wie csv_lesen (+ vorschlag). Ungültige Zeilen fallen weg."""
    a, e = txt.find("{"), txt.rfind("}")
    if a < 0 or e <= a:
        raise ValueError("KI-Antwort ohne JSON")
    d = json.loads(txt[a:e + 1])
    zeilen = []
    for z in (d.get("zeilen") or [])[:3000]:
        dt, b = datum(z.get("datum")), zahl(z.get("betrag"))
        if dt and b is not None and round(b, 2) != 0:
            zl = {"datum": dt, "betrag": round(b, 2), "text": str(z.get("text") or "").strip()[:200],
                  "gegenseite": str(z.get("gegenseite") or "").strip()[:120]}
            zw = re.sub(r"[^A-Z]", "", str(z.get("waehrung") or "").upper())[:3]
            if zw:
                zl["waehrung"] = zw
            og = z.get("original") if isinstance(z.get("original"), dict) else None
            ob, ow = (zahl(og.get("betrag")), re.sub(r"[^A-Z]", "", str(og.get("waehrung") or "").upper())[:3]) if og else (None, "")
            w_top = str(d.get("waehrung") or "").upper()[:3]
            if ob and ow and (ow != zw or (w_top and ow != w_top)):   # Gegenblick: KI taggt die Kartenzahlung selbst mit USD
                zl["original"] = {"betrag": abs(round(ob, 2)), "waehrung": ow}
            else:
                o = original_aus_text(zl["text"] + " " + zl["gegenseite"], zw or d.get("waehrung"))
                if o:
                    zl["original"] = {"betrag": o[0], "waehrung": o[1]}
            zeilen.append(zl)
    if not zeilen:
        raise ValueError("KI: keine Buchungszeilen erkannt")
    tage = sorted(z["datum"] for z in zeilen)
    v = d.get("vorschlag") if isinstance(d.get("vorschlag"), dict) else {}
    vorschlag = {k: str(v.get(k) or "").strip()[:120] or None for k in ("bank", "inhaber", "iban")}
    if vorschlag.get("iban") is not None:
        vorschlag["iban"] = (B.iban_normal(vorschlag["iban"]) or None) if B else vorschlag["iban"]   # ungültige Prüfziffer → kein Vorschlag
    es = zahl(d.get("endsaldo"))
    # FI10b: Datei mit mehreren Konto-Teilen (Revolut: EUR-Auszug + USD-Auszug in einem PDF) → Endsaldo/Zeitraum je Währung
    endsalden, k_w, anfang = {}, [], {}
    for k in (d.get("konten") or [])[:6]:
        if isinstance(k, dict):
            kw, ks = re.sub(r"[^A-Z]", "", str(k.get("waehrung") or "").upper())[:3], zahl(k.get("endsaldo"))
            if kw and kw not in k_w:
                k_w.append(kw)
            if kw and ks is not None:
                endsalden[kw] = round(ks, 2)
            ka = zahl(k.get("anfangssaldo"))
            if kw and ka is not None:
                anfang[kw] = round(ka, 2)
    a0 = zahl(d.get("anfangssaldo"))
    w0 = (str(d.get("waehrung") or "").upper()[:3] or None)
    # Gegenblick FI10b (Stopp): nur wenn die KI ≥ 2 Konto-Teile nennt, ist die Datei gemischt — eine einzelne USD-Kartenzahlung in einem
    # EUR-Auszug (Zeile mit waehrung USD + Original) macht KEINEN zweiten Teil; Zeilen ohne Währung gehören dann zum Hauptteil
    if len(k_w) >= 2:
        if w0 and w0 not in endsalden and es is not None:
            endsalden[w0] = round(es, 2)
        for z in zeilen:
            if not z.get("waehrung") or z["waehrung"] not in k_w:
                z["waehrung"] = w0 if w0 in k_w else k_w[0]
        if w0 and w0 not in anfang and a0 is not None:
            anfang[w0] = round(a0, 2)
        teile = teile_rechnen(zeilen, endsalden, datum(d.get("von")), datum(d.get("bis")), anfang)
    else:
        for z in zeilen:
            z.pop("waehrung", None)
        teile = []
    return {"zeilen": zeilen, "von": datum(d.get("von")) or tage[0], "bis": datum(d.get("bis")) or tage[-1],
            "endsaldo": (round(es, 2) if es is not None else None) if not teile else None,
            "waehrung": (str(d.get("waehrung") or "").upper()[:3] or None) if not teile else None,
            "vorschlag": vorschlag if any(vorschlag.values()) else None, "teile": teile,
            "anfangssalden": anfang if teile else ({(w0 or ""): round(a0, 2)} if a0 is not None else {}), "endsaldo_quelle": "ki"}


def art_vorschlag(betrag, text):
    """Art für eine Zeile, die nur im Auszug steht (BK4-Arten): + Prop-Firma/Payout → Payout, + sonst → Zahlung von HT,
    − Prop-Firma/Gebühr → Account-Kauf, − sonst → Zahlung an HT. Nur Vorschlag — Finn ändert ihn im Dropdown."""
    t = str(text or "")
    if betrag > 0:
        return "Payout" if PROP_RE.search(t) else "Zahlung von HT"
    return "Account-Kauf" if PROP_RE.search(t) or re.search(r"geb(ü|ue)hr|fee", t, re.I) else "Zahlung an HT"


def _tag(s):
    return date.fromisoformat(str(s)[:10])


def abgleich(zeilen, buchungen, start_saldo=0.0, von=None, bis=None, endsaldo=None, tol=TOLERANZ_TAGE, auszug_id=None, prophos=None, stand=None,
             nur_waehrung=None):
    """Auszug ↔ Buchungen eines Kontos. passt = gleicher Betrag (auf Cent) und Datum ±tol Tage, je Buchung höchstens einmal (nächstes
    Datum gewinnt). fehlt = Auszug-Zeilen ohne Partner (mit Art-Vorschlag), nur = Buchungen im Zeitraum von..bis ohne Partner,
    differenz = Endsaldo − Saldo Prophos am Tag „bis". → dict"""
    tage = sorted(z["datum"] for z in zeilen) if zeilen else []
    von = von or (tage[0] if tage else None)
    bis = bis or (tage[-1] if tage else None)
    frei = [b for b in buchungen if b.get("datum")]
    # FI10b: Datei mit EUR- + USD-Teil — Zeilen der anderen Währung gehören zum anderen Unterkonto (weder passt noch fehlt hier)
    skip = {i for i, z in enumerate(zeilen) if nur_waehrung and z.get("waehrung") and str(z["waehrung"]).upper() != str(nur_waehrung).upper()}
    # 1) aus GENAU diesem Auszug übernommene Buchungen gehören fest zu ihrer Zeile (Review BK6: sonst nach Vorzeichen-/Datumsänderung
    #    wieder „fehlt" → Doppelbuchung)
    fest = {}
    for b in frei:
        if auszug_id and str(b.get("auszug_id") or "") == str(auszug_id) and b.get("auszug_zeile") is not None:
            fest.setdefault(int(b["auszug_zeile"]), b["id"])
    # 2) übrige: größtmögliche Zuordnung (Kuhn) — je Zeile die Kandidaten nach Abstand sortiert, damit bei gleicher Anzahl der nähere gewinnt
    benutzt = set(fest.values())
    kand = {}
    for i, z in enumerate(zeilen):
        if i in fest or i in skip:
            continue
        zt, zb = _tag(z["datum"]), round(float(z["betrag"]), 2)
        c = [((abs((_tag(b["datum"]) - zt).days), str(b["datum"])), b["id"]) for b in frei
             if b["id"] not in benutzt and abs(round(float(b["betrag"]), 2) - zb) < 0.005 and abs((_tag(b["datum"]) - zt).days) <= tol]
        kand[i] = [bid for _, bid in sorted(c)]
    partner = {}                                       # buchung_id → zeile

    def _versuch(i, gesehen):
        for bid in kand.get(i, []):
            if bid in gesehen:
                continue
            gesehen.add(bid)
            if bid not in partner or _versuch(partner[bid], gesehen):
                partner[bid] = i
                return True
        return False
    for i in sorted(kand, key=lambda i: (zeilen[i]["datum"], i)):
        _versuch(i, set())
    zu = {i: bid for bid, i in partner.items()}
    zu.update(fest)
    benutzt |= set(partner)
    passt, fehlt = [], []
    for i, z in enumerate(zeilen):
        if i in skip:
            continue
        if i in zu:
            passt.append({"i": i, "buchung_id": zu[i]})
        else:
            zb = round(float(z["betrag"]), 2)
            fehlt.append({"i": i, "art": art_vorschlag(zb, (z.get("text") or "") + " " + (z.get("gegenseite") or ""))})
    nur_set = [b for b in frei if b["id"] not in benutzt and von and bis and von <= str(b["datum"])[:10] <= bis]
    # 3) FI8 „Betrag weicht ab“: übrige Zeile ↔ übrige Buchung im Zeitraum, gleiches Vorzeichen, Datum ±tol, Betrag höchstens ABWEICHUNG_MAX
    #    auseinander (nächster Betrag gewinnt) — die Zeile ist dann nicht „fehlt“ und die Buchung nicht „nur in Prophos“ (Betrag anpassen statt
    #    doppelt buchen)
    # 4) FI8 Monats-Abgleich: was Prophos sonst für dieses Konto kennt und noch nicht in den Bank-Buchungen steht (vorgemerkte Konto-Käufe,
    #    angekommene Payouts, Hand-Transaktionen mit diesem Zahlungsmittel — nach dem Stichtag). Eine fehlende Zeile mit passendem Posten bleibt
    #    „fehlt“ (übernehmen bucht sie ins Konto, dann fällt der Posten aus „vorgemerkt“), zeigt aber den Posten; übrige Posten = nur in Prophos.
    posten = [p for p in (prophos or []) if p.get("datum")]
    p_zu = {}
    frei_p = {p["id"]: p for p in posten}
    for f in sorted(fehlt, key=lambda f: zeilen[f["i"]]["datum"]):
        z = zeilen[f["i"]]
        zt, zb = _tag(z["datum"]), round(float(z["betrag"]), 2)
        c = sorted(((abs((_tag(p["datum"]) - zt).days), str(p["id"])), p["id"]) for p in frei_p.values()
                   if abs(round(float(p["betrag"]), 2) - zb) < 0.005 and abs((_tag(p["datum"]) - zt).days) <= p.get("tol", tol))
        if c:
            p_zu[f["i"]] = (c[0][1], 0.0)
            frei_p.pop(c[0][1])
    # erst nach den genauen Posten (Review): eine Zeile, die genau zu einem vorgemerkten Kauf passt, nie unscharf an eine andere Buchung
    # Kandidaten wie beim genauen Treffer: alle noch freien Buchungen (auch knapp außerhalb von..bis, Datum ±tol), nicht nur „nur in Prophos“
    #  Gegenblick FI8: Buchungen aus (anderen) Kontoauszügen sind belegt und nie Kandidat — ein „Betrag aus Auszug“ würde jenen Abgleich verfälschen
    abweichend = _unscharf(zeilen, [f for f in fehlt if f["i"] not in p_zu],
                           [b for b in frei if b["id"] not in benutzt and b.get("quelle") != "auszug"], tol, lambda b: b["id"])
    weg_b = {x["buchung_id"] for x in abweichend}
    weg_i = {x["i"] for x in abweichend}
    fehlt = [f for f in fehlt if f["i"] not in weg_i]
    nur = [b["id"] for b in nur_set if b["id"] not in weg_b]
    rest_p = [p for p in frei_p.values()]
    for x in _unscharf(zeilen, [f for f in fehlt if f["i"] not in p_zu], rest_p, tol, lambda p: p["id"], tol_von=lambda p: p.get("tol", tol)):
        p_zu[x["i"]] = (x["buchung_id"], x["differenz"])
        frei_p.pop(x["buchung_id"], None)
    for f in fehlt:
        if f["i"] in p_zu:
            pid, diff = p_zu[f["i"]]
            p = next(q for q in posten if q["id"] == pid)
            f["prophos"] = {"id": pid, "typ": p.get("typ"), "text": p.get("text") or "", "datum": p["datum"], "betrag": p["betrag"], "differenz": diff}
            if p.get("art_vorschlag") and (float(zeilen[f["i"]]["betrag"]) > 0) == (p["art_vorschlag"] in ("Zahlung von HT", "Payout")):
                f["art"] = p["art_vorschlag"]
    # Gegenblick FI8: alle Posten, die im Saldo bis „bis“ zählen (auch vor „von“, nach dem Stichtag) — sonst Differenz ohne sichtbare Zeile
    nur_prophos = [p for p in frei_p.values() if not bis or str(p["datum"])[:10] <= bis]
    vorgemerkt = round(sum(float(p["betrag"]) for p in posten if not bis or str(p["datum"])[:10] <= bis), 2)
    st_tag = str((stand or {}).get("stichtag") or "")[:10]
    if st_tag:
        # FI9 (Finn: „ab diesem Datum jede einzelne Transaktion damit tracken“): Saldo = gesetzter Stand + Bank-Buchungen NACH dem Stichtag bis
        # „bis“ (+ vorgemerkt, die Posten rechnen schon ab dem Stichtag). Endet der Auszug vor dem Stichtag, gibt es keinen Prophos-Saldo dazu.
        if bis and bis < st_tag:
            saldo_bank = None
        else:
            saldo_bank = round(float(stand.get("betrag") or 0) + sum(float(b["betrag"]) for b in frei
                                                                       if st_tag < str(b["datum"])[:10] and (not bis or str(b["datum"])[:10] <= bis)), 2)
    else:
        saldo_bank = round(float(start_saldo or 0) + sum(float(b["betrag"]) for b in frei if not bis or str(b["datum"])[:10] <= bis), 2)
    saldo_prophos = round(saldo_bank + vorgemerkt, 2) if saldo_bank is not None else None
    differenz = round(float(endsaldo) - saldo_prophos, 2) if endsaldo is not None and saldo_prophos is not None else None
    return {"passt": passt, "fehlt": fehlt, "nur": nur, "abweichend": abweichend, "nur_prophos": nur_prophos, "von": von, "bis": bis,
            "saldo_bank": saldo_bank, "vorgemerkt": vorgemerkt, "saldo_prophos": saldo_prophos, "differenz": differenz,
            "stand": {"betrag": stand.get("betrag"), "stichtag": st_tag} if st_tag else None}


ABWEICHUNG_MAX = 0.10           # FI8: „Betrag weicht ab“ höchstens 10 % des größeren Betrags auseinander, sonst zwei verschiedene Umsätze


def _unscharf(zeilen, fehlt, kandidaten, tol, kid, tol_von=None):
    """FI8: übrige Auszug-Zeilen (fehlt) ↔ übrige Kandidaten (Buchungen/Posten) mit gleichem Vorzeichen, Datum ±tol, Betrag nah — je Seite
    höchstens einmal, kleinste Abweichung zuerst. → [{i, buchung_id, betrag_prophos, differenz}] (differenz = Auszug − Prophos)."""
    paare = []
    for f in fehlt:
        z = zeilen[f["i"]]
        zt, zb = _tag(z["datum"]), round(float(z["betrag"]), 2)
        for b in kandidaten:
            bb = round(float(b["betrag"]), 2)
            if (bb > 0) != (zb > 0) or abs(bb - zb) < 0.005:
                continue
            tage = abs((_tag(b["datum"]) - zt).days)
            if tage > (tol_von(b) if tol_von else tol):
                continue
            if abs(bb - zb) > ABWEICHUNG_MAX * max(abs(bb), abs(zb)):
                continue
            paare.append((abs(bb - zb), tage, f["i"], str(kid(b)), b))
    out, gi, gb = [], set(), set()
    for d, _, i, bid, b in sorted(paare, key=lambda x: x[:4]):
        if i in gi or bid in gb:
            continue
        gi.add(i)
        gb.add(bid)
        out.append({"i": i, "buchung_id": kid(b), "betrag_prophos": round(float(b["betrag"]), 2),
                    "differenz": round(round(float(zeilen[i]["betrag"]), 2) - round(float(b["betrag"]), 2), 2)})
    return sorted(out, key=lambda x: x["i"])


# ── FI10 (30.11.2026): grobe Zuordnung Auszug-Zeilen (EUR + USD) ↔ Prophos-Käufe/Payouts ─────────────────────────────────────────
# Finn: „Man erkennt so die Transaktionen: ob das grob mit den Account-Käufen übereinstimmt, mit den Daten in Prophos.“ Betrag nach Umrechnung
# ±5 % (Karten-/Wechselkursaufschlag), Datum ±3 Tage (Payouts ±5), Händlertext mit Firmenname/Zahlungsdienstleister zählt vor. Eindeutig
# (gleiche Währung, Betrag auf den Cent) vor unscharf, nie eine Zeile oder ein Posten zweimal. Nur Anzeige — gebucht wird nichts.
GROB_TOL = 0.05
GROB_TAGE = 3
PROZESSOREN = ("stripe", "paddle", "paypal", "checkout.com", "checkout", "adyen", "fastspring", "xsolla", "2checkout", "skrill", "rise", "deel",
               "whop", "nuvei", "rapyd", "shift4", "worldpay", "revolut pay")
_FIRMEN_FUELL = {"trader", "trading", "futures", "funded", "funding", "capital", "prop", "the", "firm", "fx", "cfd", "llc", "ltd", "inc", "markets",
                 "blue", "green", "alpha", "global", "pro", "one", "top"}   # Gegenblick: allgemeine Wörter („Blue Guardian“ → nur „guardian“)


def firmen_woerter(firma):
    """„Apex Trader“ → {'apex'}, „FundedNext Futures“ → {'fundednext'}, „The5%ers“ → {'the5ers', '5ers'} — Wörter ≥ 3 Zeichen ohne Füllwörter,
    dazu der ganze Name ohne Leerzeichen."""
    f = re.sub(r"[^a-z0-9 ]", "", str(firma or "").lower())
    w = {x for x in f.split() if len(x) >= 3 and x not in _FIRMEN_FUELL}
    ganz = f.replace(" ", "")
    if len(ganz) >= 4:
        w.add(ganz)
    if ganz.startswith("the") and len(ganz) > 5:
        w.add(ganz[3:])
    return w


def text_passt(text, firma):
    """Händlertext enthält ein Wort der Firma oder einen Zahlungsdienstleister → True."""
    t = str(text or "").lower()
    t2 = re.sub(r"[^a-z0-9]", "", t)
    # Firmenwort auch zusammengeschrieben („APEXTRADERFUNDING“), Zahlungsdienst nur als ganzes Wort (Gegenblick: „Sunrise“ ≠ „rise“)
    return any(w in t2 for w in firmen_woerter(firma)) or any(re.search(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", t) for p in PROZESSOREN)


def in_eur(betrag, waehrung, fx_usd_eur):
    w = str(waehrung or "EUR").upper()
    if w == "EUR":
        return float(betrag)
    if w in ("USD", "USDT", "USDC"):
        return float(betrag) * float(fx_usd_eur)
    return None


def grob_zuordnen(zeilen, posten, fx_usd_eur=0.85, tol=GROB_TOL, tage=GROB_TAGE):
    """REIN RECHNEND (Selbsttest), FI10. zeilen = [{key, datum, betrag ±, waehrung, text}] (alle Auszüge zusammen), posten = [{id, typ kauf|payout|hand,
    datum, betrag ±, waehrung, firma, text, tol_tage?}]. → (treffer {key: {...}}, nur_posten [...]). treffer: genau (gleiche Währung, Cent),
    sonst ca. mit Abweichung Auszug − Prophos in € und %; text = Händlertext passt."""
    paare = []
    for z in zeilen:
        ze = in_eur(z["betrag"], z.get("waehrung"), fx_usd_eur)
        if ze is None or round(float(z["betrag"]), 2) == 0:
            continue
        zt = _tag(z["datum"])
        for p in posten:
            pe = in_eur(p["betrag"], p.get("waehrung"), fx_usd_eur)
            if pe is None or not p.get("datum") or (pe > 0) != (ze > 0):
                continue
            d = abs((_tag(p["datum"]) - zt).days)
            if d > p.get("tol_tage", tage):
                continue
            genau = str(z.get("waehrung") or "EUR").upper() == str(p.get("waehrung") or "EUR").upper() and abs(float(z["betrag"]) - float(p["betrag"])) < 0.005
            og = z.get("original") if isinstance(z.get("original"), dict) else None
            if not genau and og and str(og.get("waehrung") or "").upper() == str(p.get("waehrung") or "EUR").upper() \
                    and abs(abs(float(og.get("betrag") or 0)) - abs(float(p["betrag"]))) < 0.005:
                genau = True   # FI10b: Kartenzahlung in Fremdwährung — der Originalbetrag aus dem Auszug trifft den Kauf auf den Cent
            rel = abs(ze - pe) / abs(pe) if pe else 1
            if not genau and rel > tol:
                continue
            tp = text_passt(z.get("text"), p.get("firma"))
            paare.append(((0 if genau else 1, 0 if tp else 1, round(rel, 6), d, str(z["key"]), str(p["id"])), z, p, genau, tp, ze, pe))
    treffer, benutzt = {}, set()
    for _, z, p, genau, tp, ze, pe in sorted(paare, key=lambda x: x[0]):
        k = z["key"]
        if k in treffer or p["id"] in benutzt:
            continue
        benutzt.add(p["id"])
        treffer[k] = {"id": p["id"], "typ": p.get("typ"), "firma": p.get("firma") or "", "text": p.get("text") or "", "datum": p["datum"],
                      "betrag": round(float(p["betrag"]), 2), "waehrung": p.get("waehrung") or "EUR", "genau": genau, "text_passt": tp,
                      "diff_eur": round(ze - pe, 2), "diff_pct": round(100 * (ze - pe) / abs(pe), 1) if pe else None,
                      "ohne_zm": bool(p.get("ohne_zm"))}
    nur = [p for p in posten if p["id"] not in benutzt]
    return treffer, nur


# ── FI7 Stufe 2 (02.12.2026): Anfangsstand aus dem Auszug ─────────────────────────────────────────────────────────────────────────
# Finn 02.12.2026: „Wenn man einmal den Anfangsstand hätte von jedem einzelnen Konto“ — niemand tippt ab: jeder gelesene Auszug schreibt seinen
# Endsaldo je Währung als Stichtag-Stand (zahlungsmittel_stand, FI9) des Konto-Zahlungsmittels, Stichtag = „bis“. Der erste Auszug setzt damit
# den Anfangsstand, jeder spätere schreibt ihn fort (es gilt der jüngste Stichtag, stand_aktiv). Nie überschrieben: ein Stand mit gleichem oder
# jüngerem Stichtag bleibt (bei einem Hand-Stand am selben Tag mit anderem Betrag steht die Differenz im Hinweis); folgt ein Auszug-Stand auf einen
# Hand-Stand, trägt seine Notiz den Hand-Stand („vorher …“) — der Verlauf zeigt beide. Automatische Stände: gesetzt_von leer, Notiz „Kontoauszug …“.
STAND_NOTIZ = "Kontoauszug"


def stand_ist_auto(s):
    """REIN: Stand aus einem Kontoauszug (FI7) statt von Hand gesetzt?"""
    return not (s or {}).get("gesetzt_von") and str((s or {}).get("notiz") or "").startswith(STAND_NOTIZ)


def _de(tag):
    t = str(tag or "")[:10]
    return f"{t[8:10]}.{t[5:7]}.{t[:4]}" if len(t) == 10 else t


STAND_PROBE_TOL = 1.0   # Prüfer 02.12.2026: Endsaldo-Probe wie im Abgleich, ≤ 1 Währungseinheit


def endsaldo_probe(teil, zeilen, vorher=None, tol=STAND_PROBE_TOL):
    """REIN RECHNEND (Selbsttest), FI7-Nachbesserung (Prüfer-Stopp 02.12.2026): darf der Endsaldo eines Auszug-Teils Stand werden?
    teil = {waehrung, endsaldo, von, bis, anfangssaldo?, quelle?}, zeilen = gelesene Zeilen DIESER Währung, vorher = jüngster Stand dieser Währung
    VOR „bis“ ({betrag, stichtag}). Proben: (a) vorheriger Stand, der direkt an den Auszug anschließt (Stichtag ≥ von − 1 Tag) + Zeilen nach dem
    Stichtag ≈ Endsaldo; (b) Anfangssaldo aus dem Auszug + Σ Zeilen ≈ Endsaldo; (c) wie (b) mit dem Anfangssaldo aus der laufenden Saldo-Spalte
    (CSV). → {ok, probe: vorheriger_stand|anfangssaldo|saldo_spalte|None, endsaldo, gerechnet [{probe, betrag}]}."""
    es = round(float(teil["endsaldo"]), 2)
    gerechnet = []
    if teil.get("anfangssaldo") is not None:
        g = round(float(teil["anfangssaldo"]) + sum(float(z["betrag"]) for z in zeilen or []), 2)
        gerechnet.append({"probe": "saldo_spalte" if teil.get("quelle") == "saldo_spalte" else "anfangssaldo", "betrag": g})
    von = str(teil.get("von") or "")[:10]
    if vorher and vorher.get("stichtag") and von and _tag(str(vorher["stichtag"])[:10]) >= _tag(von) - timedelta(days=1):
        st = str(vorher["stichtag"])[:10]
        g = round(float(vorher.get("betrag") or 0) + sum(float(z["betrag"]) for z in zeilen or [] if str(z.get("datum"))[:10] > st), 2)
        gerechnet.append({"probe": "vorheriger_stand", "betrag": g})
    for x in gerechnet:
        if abs(x["betrag"] - es) <= tol:
            return {"ok": True, "probe": x["probe"], "endsaldo": es, "gerechnet": gerechnet}
    return {"ok": False, "probe": None, "endsaldo": es, "gerechnet": gerechnet}


def stand_aus_auszug(teile, staende, auszug_id="", zeilen_je=None):
    """REIN RECHNEND (Selbsttest), FI7 Stufe 2. teile = [{waehrung, endsaldo, von, bis}] je Währung (nur die Währungen, die das Zahlungsmittel führt),
    staende = vorhandene zahlungsmittel_stand-Zeilen dieses Zahlungsmittels. → (neu [{betrag, waehrung, stichtag, notiz}], hinweise [{waehrung, art, …}])
    art: kein_endsaldo · juenger_vorhanden (Stand mit jüngerem Stichtag bleibt) · schon_gesetzt (gleicher Tag, gleicher Betrag) ·
    hand_gleicher_tag (Hand-Stand am selben Tag, Betrag anders → nichts geschrieben, differenz = Auszug − Hand) · nach_hand (neuer Stand folgt auf
    einen Hand-Stand; vorher + differenz = Auszug − Hand, über die Zeit — nur zur Anzeige) · endsaldo_pruefen (keine Probe geht auf → NICHTS
    geschrieben; endsaldo + gerechnet). zeilen_je = {währung: [zeilen]} für die Endsaldo-Probe (endsaldo_probe)."""
    neu, hinweise = [], []
    for t in teile or []:
        w = str(t.get("waehrung") or "EUR").upper()
        es, bis = t.get("endsaldo"), str(t.get("bis") or "")[:10]
        if es is None or not bis:
            hinweise.append({"waehrung": w, "art": "kein_endsaldo"})
            continue
        es = round(float(es), 2)
        eigene = [s for s in staende or [] if str(s.get("waehrung") or w).upper() == w and s.get("stichtag")]
        letzter = max(eigene, key=lambda s: (str(s["stichtag"])[:10], str(s.get("created_at") or "")), default=None)
        lt = str(letzter["stichtag"])[:10] if letzter else ""
        if letzter and lt > bis:
            hinweise.append({"waehrung": w, "art": "juenger_vorhanden", "stichtag": lt})
            continue
        if letzter and lt == bis:
            lb = round(float(letzter.get("betrag") or 0), 2)
            if abs(lb - es) < 0.005:
                hinweise.append({"waehrung": w, "art": "schon_gesetzt", "stichtag": bis})
            elif not stand_ist_auto(letzter):
                hinweise.append({"waehrung": w, "art": "hand_gleicher_tag", "stichtag": bis, "hand": lb, "auszug": es, "differenz": round(es - lb, 2)})
            else:
                hinweise.append({"waehrung": w, "art": "juenger_vorhanden", "stichtag": lt})   # Auto-Stand desselben Tages (anderer Auszug) bleibt
            continue
        vorher = max((s for s in eigene if str(s["stichtag"])[:10] < bis), key=lambda s: (str(s["stichtag"])[:10], str(s.get("created_at") or "")),
                     default=None)
        pr = endsaldo_probe(dict(t, endsaldo=es), (zeilen_je or {}).get(w) or [], vorher)
        if not pr["ok"]:
            hinweise.append({"waehrung": w, "art": "endsaldo_pruefen", "endsaldo": es, "gerechnet": pr["gerechnet"], "stichtag": bis,
                             "text": "Endsaldo bitte prüfen — " + (
                                 "gerechnet " + " bzw. ".join(f"{x['betrag']:.2f}" for x in pr["gerechnet"]) + f", Auszug {es:.2f}"
                                 if pr["gerechnet"] else f"Auszug {es:.2f}, kein Anfangssaldo und kein anschließender Stand zum Nachrechnen")})
            continue
        notiz = f"{STAND_NOTIZ} {_de(t.get('von'))} – {_de(bis)}" + (f" · Auszug {str(auszug_id)[:8]}" if auszug_id else "")
        if letzter and not stand_ist_auto(letzter):
            lb = round(float(letzter.get("betrag") or 0), 2)
            notiz += f" · vorher Hand-Stand {f'{lb:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')} am {_de(lt)}"
            hinweise.append({"waehrung": w, "art": "nach_hand", "vorher": {"betrag": lb, "stichtag": lt}, "auszug": es, "differenz": round(es - lb, 2)})
        notiz += {"vorheriger_stand": " · geprüft gegen den vorherigen Stand", "anfangssaldo": " · geprüft: Anfangssaldo + Buchungen",
                  "saldo_spalte": " · geprüft: Saldo-Spalte"}[pr["probe"]]
        neu.append({"betrag": es, "waehrung": w, "stichtag": bis, "notiz": notiz[:300]})
    return neu, hinweise


def auszug_teile_je_waehrung(a, konto_waehrung):
    """REIN: Auszug-Zeile → [{waehrung, endsaldo, von, bis, anfangssaldo, quelle}] — Teile (FI10b), sonst der eine Teil in der Auszug- bzw.
    Kontowährung. anfangssaldo/quelle aus vorschlag.anfangssalden/endsaldo_quelle (FI7-Nachbesserung), sonst None."""
    v = a.get("vorschlag") if isinstance(a.get("vorschlag"), dict) else {}
    anf = {str(k).upper(): x for k, x in (v.get("anfangssalden") or {}).items()} if isinstance(v.get("anfangssalden"), dict) else {}
    quelle = v.get("endsaldo_quelle")
    teile = [x for x in (a.get("teile") or []) if isinstance(x, dict) and x.get("waehrung")]
    if teile:
        return [{"waehrung": str(x["waehrung"]).upper(), "endsaldo": x.get("endsaldo"), "von": x.get("von") or a.get("von"),
                 "bis": x.get("bis") or a.get("bis"),
                 "anfangssaldo": x.get("anfangssaldo") if x.get("anfangssaldo") is not None else anf.get(str(x["waehrung"]).upper()),
                 "quelle": quelle} for x in teile]
    w = str(a.get("waehrung") or konto_waehrung or "EUR").upper()
    return [{"waehrung": w, "endsaldo": a.get("endsaldo"), "von": a.get("von"), "bis": a.get("bis"),
             "anfangssaldo": anf.get(w) if anf.get(w) is not None else anf.get(""), "quelle": quelle}]


def zeilen_je_waehrung(a, teile):
    """REIN: gelesene Zeilen eines Auszugs je Währung — Zeilen ohne eigene Währung gehören zum Hauptteil (Auszugswährung bzw. der eine Teil)."""
    haupt = str(a.get("waehrung") or "").upper() or (teile[0]["waehrung"] if len(teile) == 1 else "")
    out = {}
    for z in a.get("zeilen") or []:
        if isinstance(z, dict) and z.get("betrag") is not None:
            out.setdefault(str(z.get("waehrung") or haupt).upper(), []).append(z)
    return out


def _zm_je_waehrung(konto_id):
    """{währung: zahlungsmittel-Zeile} für einen Auszug dieses Bankkontos: das Konto-Zahlungsmittel des Kontos (EUR+USD = „beides“ deckt beide),
    dazu für die andere Währung das einzige Konto-Zahlungsmittel derselben ID in dieser Währung (FI10b-Mischdatei). → (out, uid, hinweise).
    Prüfer 02.12.2026: nie still raten — zwei Zahlungsmittel am selben Konto bzw. mehrere Kandidaten für die andere Währung → diese Währung
    bleibt ohne Zuordnung, Hinweis „bitte zuordnen“ (zm_mehrdeutig · waehrung_mehrdeutig) in der Antwort."""
    kopf = (K._sb("GET", "bank_konten", {"select": "id,user_id,waehrung", "id": f"eq.{konto_id}"}) or [None])[0]
    if not kopf:
        return {}, None, []
    uid = str(kopf["user_id"])
    zms = A["_sb_all"]("zahlungsmittel", {"select": "id,user_id,name,waehrung,bank_konto_id,aktiv,art", "user_id": f"eq.{uid}",
                                           "bank_konto_id": "not.is.null", "order": "id.asc"}) or []
    zms = [z for z in zms if z.get("aktiv") is not False]
    konten = {str(k["id"]): str(k.get("waehrung") or "EUR").upper()
              for k in (K._sb("GET", "bank_konten", {"select": "id,waehrung", "user_id": f"eq.{uid}"}) or [])}
    out, hinweise, je = {}, [], {}
    for z in [z for z in zms if str(z.get("bank_konto_id")) == str(konto_id)]:
        zw = str(z.get("waehrung") or "").upper()
        for w in (("EUR", "USD") if zw == "EUR+USD" else (konten.get(str(konto_id)) or zw or "EUR",)):
            je.setdefault(w, []).append(z)
    for w, liste in je.items():
        if len(liste) == 1:
            out[w] = liste[0]
        else:
            hinweise.append({"waehrung": w, "art": "zm_mehrdeutig", "kandidaten": [{"id": str(z["id"]), "name": z.get("name") or ""} for z in liste],
                             "text": f"{w}: {len(liste)} Zahlungsmittel am selben Konto — bitte zuordnen"})
    for w in ("EUR", "USD"):
        if w in je:
            continue
        andere = [z for z in zms if konten.get(str(z.get("bank_konto_id"))) == w and str(z.get("bank_konto_id")) != str(konto_id)]
        if len(andere) == 1:
            out[w] = andere[0]
        elif len(andere) > 1:
            hinweise.append({"waehrung": w, "art": "waehrung_mehrdeutig", "kandidaten": [{"id": str(z["id"]), "name": z.get("name") or ""} for z in andere],
                             "text": f"{w}-Teil: {len(andere)} {w}-Konten dieser ID — bitte zuordnen"})
    return out, uid, hinweise


def _stand_fortschreiben(auszug_id=None, a=None, schreiben=True):
    """Nach dem Lesen (FI7 Stufe 2): Endsaldo je Währung als Stand der passenden Konto-Zahlungsmittel — nur wenn die Endsaldo-Probe aufgeht.
    schreiben=False = nur prüfen (GET /admin/bank/auszug → abgleich.stand_hinweise). → {"neu": n, "hinweise": [...]} oder None (nicht gelesen/
    Fehler; Fehler nur im Log, das Lesen bleibt gültig)."""
    try:
        if a is None:
            a = (K._sb("GET", "bank_auszuege", {"select": "*", "id": f"eq.{auszug_id}"}) or [None])[0]
        if not a or a.get("status") != "gelesen":
            return None
        auszug_id = a.get("id") or auszug_id
        zm_je, uid, hinweise = _zm_je_waehrung(a["konto_id"])
        konto_w = next((w for w, z in zm_je.items() if str(z.get("bank_konto_id")) == str(a["konto_id"])), None)
        teile = auszug_teile_je_waehrung(a, konto_w)
        zj = zeilen_je_waehrung(a, teile)
        for t in teile:
            if t["waehrung"] not in zm_je and not any(h["waehrung"] == t["waehrung"] for h in hinweise):
                hinweise.append({"waehrung": t["waehrung"], "art": "kein_zahlungsmittel",
                                 "text": f"{t['waehrung']}-Teil: kein Konto-Zahlungsmittel dieser ID in {t['waehrung']}"})
        n = 0
        for zid in sorted({str(z["id"]) for z in zm_je.values()}):
            ws = {w for w, z in zm_je.items() if str(z["id"]) == zid}
            t_zm = [t for t in teile if t["waehrung"] in ws]
            if not t_zm:
                continue
            staende = A["_sb_all"]("zahlungsmittel_stand", {"select": "id,betrag,waehrung,stichtag,notiz,gesetzt_von,created_at",
                                                            "zahlungsmittel_id": f"eq.{zid}", "order": "id.asc"}) or []
            neu, h = stand_aus_auszug(t_zm, staende, auszug_id, zj)
            for x in h:
                x["zahlungsmittel_id"] = zid
            hinweise += h
            if schreiben:
                for x in neu:
                    A["sb_insert"]("zahlungsmittel_stand", dict(x, zahlungsmittel_id=zid, user_id=uid, gesetzt_von=None))
                n += len(neu)
        if schreiben:
            for h in hinweise:
                if h["art"] in ("hand_gleicher_tag", "nach_hand", "endsaldo_pruefen", "zm_mehrdeutig", "waehrung_mehrdeutig"):
                    print(f"[bank-auszug] Stand {str(auszug_id)[:8]} {h['waehrung']}: {h['art']}", flush=True)
        return {"neu": n, "hinweise": hinweise}
    except Exception as e:
        print(f"[bank-auszug] ⚠️ Stand fortschreiben: {type(e).__name__}", flush=True)
        return None


# ── FI7 Stufe 3 (02.12.2026): Payout-Suche beim Import ────────────────────────────────────────────────────────────────────────────
# Jeder Eingang > 0 eines gelesenen Auszugs wird gegen die offenen/genehmigten/erhaltenen Payouts derselben ID ohne Bank-Eingang gehalten:
# Betrag ±7 % (USD über den Tageskurs, Kartenzahlung über den Originalbetrag), Datum Anfrage … +21 Tage, Text (Firmenname/Rise/Deel …).
# Automatisch NUR, wenn das Paar in beide Richtungen eindeutig ist, der Text passt, der Payout erhalten ist und die Firma auf die Bank auszahlt —
# genau die Fälle, die „✓ auf Bank“ (PATCH /admin/zahlungsmittel/payout-bank) auch von Hand setzen und mit {zurueck:true} zurücknehmen kann.
# Alles andere ist ein Vorschlag (ein Klick = derselbe PATCH). Nie zwei Payouts auf eine Buchung: Zeilen, auf die schon ein Payout zeigt
# (gleiches Zahlungsmittel, gleicher Tag, Betrag ±7 %), sind belegt. Beträge werden nie umgebucht — nur Zuordnung/Ankunftstag.
PAYOUT_SUCH_TOL = 0.07          # Vorschlag
PAYOUT_AUTO_TOL = 0.03          # Prüfer-Stopp 02.12.2026: automatisch bei gleicher Währung/Originalbetrag nur ≤ 3 % (Mike 2.271 → 2.250 = 0,9 %)
PAYOUT_AUTO_TOL_KURS = 0.07     # … über den Tageskurs umgerechnet ≤ 7 %
PAYOUT_DIENSTE = ("rise", "deel")   # echte Auszahlungsdienste — Kauf-Prozessoren (stripe/paypal/checkout …) machen nur Vorschläge
PAYOUT_NUR_VORSCHLAG = ("wise",)    # Prüfer 02.12.2026: Wise ist für viele ein normales Konto („Wise“ steht in jeder Wise-Überweisung) → nur Vorschlag
PAYOUT_SUCH_TAGE = 21
PAYOUT_SUCH_STATUS = ("pending", "approved", "received")


def _anfrage_tag(p):
    return str(p.get("requested_at") or p.get("created_at") or "")[:10] or None


def text_art(text, firma):
    """REIN: woran der Buchungstext den Payout erkennt → 'firma' (Firmenwort) · 'dienst' (Rise/Deel/Wise) · 'prozessor' (Kauf-Zahlungsdienst wie
    PayPal/Stripe — passt zu jeder Firma, daher nie automatisch) · None."""
    t = str(text or "").lower()
    if any(w in re.sub(r"[^a-z0-9]", "", t) for w in firmen_woerter(firma)):
        return "firma"
    wort = lambda p: re.search(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", t)
    if any(wort(p) for p in PAYOUT_DIENSTE):
        return "dienst"
    return "prozessor" if any(wort(p) for p in PROZESSOREN + PAYOUT_NUR_VORSCHLAG) else None


def _betrag_passt(z, p, fx, tol=PAYOUT_SUCH_TOL):
    """→ (relative Abweichung 0 … tol, ueber_kurs) oder None. Gleiche Währung direkt, Originalbetrag (Kartenzahlung) direkt, sonst über €
    umgerechnet (ueber_kurs=True)."""
    pb, pw = abs(float(K._num(p.get("amount")))), str(p.get("currency") or "EUR").upper()
    if not pb:
        return None
    kand = []
    zw = str(z.get("waehrung") or "EUR").upper()
    if zw == pw:
        kand.append(abs(float(z["betrag"])))
    og = z.get("original") if isinstance(z.get("original"), dict) else None
    if og and str(og.get("waehrung") or "").upper() == pw and og.get("betrag") is not None:
        kand.append(abs(float(og["betrag"])))
    if not kand:
        ze, pe = in_eur(abs(float(z["betrag"])), zw, fx), in_eur(pb, pw, fx)
        if ze is None or pe is None or not pe:
            return None
        rel = abs(ze - pe) / pe
        return (round(rel, 6), True) if rel <= tol else None
    rel = min(abs(b - pb) / pb for b in kand)
    return (round(rel, 6), False) if rel <= tol else None


def payout_suche(zeilen, payouts, fx_usd_eur=0.86, wege=None, belegt=(), tol=PAYOUT_SUCH_TOL, tage=PAYOUT_SUCH_TAGE):
    """REIN RECHNEND (Selbsttest), FI7 Stufe 3. zeilen = [{i, datum, betrag ±, waehrung, text, gegenseite?, original?}] eines Auszugs,
    payouts = pending_payouts derselben ID (id, account_firm, account_name, amount, currency, status, requested_at, bank_angekommen_at),
    wege = {firma: weg}, belegt = Zeilen-i, auf die schon ein Payout zeigt.
    → {"auto": [treffer], "vorschlaege": [treffer]}; treffer = {pending_id, i, datum, betrag, waehrung, text, firma, konto, payout_betrag,
    payout_waehrung, status, abweichung_pct, text_passt, bestaetigbar, grund}. auto nur eindeutig (Zeile ↔ Payout) + Text + erhalten + Bank-Firma."""
    wege = wege or {}
    offen = [p for p in payouts or [] if p.get("status") in PAYOUT_SUCH_STATUS and not p.get("bank_angekommen_at") and _anfrage_tag(p)]
    paare = []
    for z in zeilen or []:
        try:
            if float(z.get("betrag") or 0) <= 0 or z.get("i") in belegt or not z.get("datum"):
                continue
        except (TypeError, ValueError):
            continue
        zt = _tag(z["datum"])
        text = " · ".join(x for x in (z.get("text"), z.get("gegenseite")) if x)
        for p in offen:
            at = _tag(_anfrage_tag(p))
            if not (at <= zt <= at + timedelta(days=tage)):
                continue
            bp = _betrag_passt(z, p, fx_usd_eur, tol)
            if bp is None:
                continue
            ta = text_art(text, p.get("account_firm"))
            # stark = darf automatisch: Firmenwort/Auszahlungsdienst UND enge Toleranz (≤ 3 % direkt, ≤ 7 % nur über den Kurs)
            stark = ta in ("firma", "dienst") and bp[0] <= (PAYOUT_AUTO_TOL_KURS if bp[1] else PAYOUT_AUTO_TOL)
            paare.append((z, p, bp[0], ta is not None, text, ta, stark))
    # eindeutig zählt unter den Paaren mit passendem Text (der Text unterscheidet „apex payout“ 1.783 von Topstep 1.830); ein Paar, das nur über
    # den Betrag oder einen Kauf-Prozessor passt, bleibt Vorschlag — und entfällt, wenn seine Zeile oder sein Payout schon automatisch vergeben ist.
    # Prüfer-Stopp 02.12.2026: ein Prozessor-/Betrags-Paar auf derselben Zeile bzw. demselben Payout macht das starke Paar mehrdeutig
    je_zeile, je_payout = {}, {}
    for z, p, rel, tp, *_ in paare:
        if tp:
            je_zeile[z["i"]] = je_zeile.get(z["i"], 0) + 1
            je_payout[str(p["id"])] = je_payout.get(str(p["id"]), 0) + 1
    def _auto_ok(z, p, stark):
        return (stark and je_zeile.get(z["i"]) == 1 and je_payout.get(str(p["id"])) == 1 and p.get("status") == "received"
                and wege.get(str(p.get("account_firm") or "").strip()) == "bank")
    auto_i = {z["i"] for z, p, *_r, stark in paare if _auto_ok(z, p, stark)}
    auto_p = {str(p["id"]) for z, p, *_r, stark in paare if _auto_ok(z, p, stark)}
    auto, vor = [], []
    for z, p, rel, tp, text, ta, stark in sorted(paare, key=lambda x: (x[0]["i"], 0 if x[6] else 1 if x[3] else 2, x[2], str(x[1]["id"]))):
        bank = wege.get(str(p.get("account_firm") or "").strip()) == "bank"
        erhalten = p.get("status") == "received"
        eindeutig = _auto_ok(z, p, stark)
        if not eindeutig and (z["i"] in auto_i or str(p["id"]) in auto_p):
            continue
        grund = ("" if bank and erhalten else
                 "Firma zahlt nicht aufs Bankkonto aus" if not bank else "Payout noch nicht erhalten — erst abhaken")
        t = {"pending_id": str(p["id"]), "i": z["i"], "datum": str(z["datum"])[:10], "betrag": round(float(z["betrag"]), 2),
             "waehrung": str(z.get("waehrung") or "EUR").upper(), "text": text[:160], "firma": p.get("account_firm") or "",
             "konto": p.get("account_name") or "", "payout_betrag": abs(float(K._num(p.get("amount")))),
             "payout_waehrung": str(p.get("currency") or "EUR").upper(), "status": p.get("status"),
             "abweichung_pct": round(100 * rel, 1), "text_passt": tp, "text_art": ta, "bestaetigbar": bank and erhalten, "grund": grund}
        (auto if eindeutig else vor).append(t)
    return {"auto": auto, "vorschlaege": vor}


def payout_tx_vorher(pending_id):
    """Rücknahme eines automatischen Treffers (PATCH /admin/zahlungsmittel/payout-bank {zurueck:true}): Zahlungsmittel, das die Payout-Buchung
    VOR dem automatischen Setzen hatte (Merker am Auszug, vorschlag.payout_auto). Der Merker wird dabei verbraucht. Kein Merker/Fehler → None
    (= bisheriges Verhalten: Zahlungsmittel leer)."""
    try:
        pid = str(pending_id)
        rows = K._sb("GET", "bank_auszuege", {"select": "id,vorschlag",
                                              "vorschlag": 'cs.{"payout_auto":[{"pending_id":"' + pid.replace('"', '') + '"}]}'}) or []
        for r in rows:
            v = dict(r.get("vorschlag") or {})
            liste = list(v.get("payout_auto") or [])
            treffer = [m for m in liste if str(m.get("pending_id")) == pid]
            if not treffer:
                continue
            m = treffer[-1]
            v["payout_auto"] = [x for x in liste if x is not m]
            A["sb_update"]("bank_auszuege", {"id": f"eq.{r['id']}"}, {"vorschlag": v})
            return m.get("tx_zm_vorher")
    except Exception as e:
        print(f"[bank-auszug] ⚠️ Payout-Vorwert: {type(e).__name__}", flush=True)
    return None


def _payout_wege_lesen():
    try:
        return {str(r.get("firma") or "").strip(): r.get("weg") for r in (K._sb("GET", "payout_wege", {"select": "firma,weg"}) or [])}
    except Exception:
        return {}


def _fx():
    try:
        return float(K.tageskurs()["fx"])
    except Exception:
        return 0.86


def _auszug_zeilen_je_zm(a, zm_je):
    """Zeilen eines Auszugs mit Index i und Währung (Zeile, sonst Auszug/Konto), nur Währungen mit Konto-Zahlungsmittel."""
    w_def = str(a.get("waehrung") or "").upper() or (next(iter(zm_je)) if len(zm_je) == 1 else "EUR")
    out = []
    for i, z in enumerate(a.get("zeilen") or []):
        if not isinstance(z, dict):
            continue
        w = str(z.get("waehrung") or w_def).upper()
        if w in zm_je:
            out.append(dict(z, i=i, waehrung=w))
    return out


def payout_lage(a):
    """IO: (zeilen, payouts, wege, belegt, zm_je, uid) für einen gelesenen Auszug. belegt = Zeilen, auf die schon ein angekommener Payout
    (gleiches Zahlungsmittel, gleicher Tag, Betrag ±7 %) zeigt."""
    zm_je, uid, _ = _zm_je_waehrung(a["konto_id"])   # mehrdeutige Währung → keine Zuordnung, also auch kein Payout-Treffer
    if not zm_je or not uid:
        return [], [], {}, set(), zm_je, uid
    zeilen = _auszug_zeilen_je_zm(a, zm_je)
    try:
        payouts = A["_sb_all"]("pending_payouts", {"select": "id,user_id,account_firm,account_name,amount,currency,status,requested_at,created_at,"
                                                             "received_at,received_tx_id,bank_angekommen_at,bank_zahlungsmittel_id",
                                                   "user_id": f"eq.{uid}", "order": "id.asc"}) or []
    except Exception as e:
        print(f"[bank-auszug] ⚠️ Payout-Suche lesen: {type(e).__name__}", flush=True)
        return zeilen, [], {}, set(), zm_je, uid
    fx = _fx()
    belegt = set()
    for p in payouts:
        if not p.get("bank_angekommen_at") or not p.get("bank_zahlungsmittel_id"):
            continue
        for z in zeilen:
            if z["i"] in belegt or str(zm_je[z["waehrung"]]["id"]) != str(p["bank_zahlungsmittel_id"]) \
                    or str(z.get("datum"))[:10] != str(p["bank_angekommen_at"])[:10] or float(z.get("betrag") or 0) <= 0:
                continue
            if _betrag_passt(z, p, fx) is not None:   # (rel, ueber_kurs) — weite Toleranz: lieber belegt als doppelt
                belegt.add(z["i"])
                break
    return zeilen, payouts, _payout_wege_lesen(), belegt, zm_je, uid


def payout_treffer(a, anwenden=False):
    """FI7 Stufe 3: Payout-Suche für einen gelesenen Auszug. anwenden=True (nur beim Import) setzt die eindeutigen Treffer wie „✓ auf Bank“:
    bank_angekommen_at = Buchungstag, bank_zahlungsmittel_id = Konto-Zahlungsmittel der Zeile, Zahlungsmittel an der Payout-Buchung.
    → {"auto": [...], "vorschlaege": [...]} (jeder Treffer mit zahlungsmittel_id); Fehler → None."""
    try:
        if not a or a.get("status") != "gelesen":
            return None
        zeilen, payouts, wege, belegt, zm_je, uid = payout_lage(a)
        if not zeilen or not payouts:
            return {"auto": [], "vorschlaege": []}
        erg = payout_suche(zeilen, payouts, _fx(), wege, belegt)
        for t in erg["auto"] + erg["vorschlaege"]:
            t["zahlungsmittel_id"] = str(zm_je[t["waehrung"]]["id"])
            t["auszug_id"] = str(a.get("id") or "")
        if anwenden:
            p_je = {str(p["id"]): p for p in payouts}
            jetzt = datetime.now(timezone.utc).isoformat()
            merker = []
            for t in erg["auto"]:
                # bedingt: nur solange noch kein Eingang steht (zwei Importe gleichzeitig → der zweite schreibt nichts)
                if not A["sb_update"]("pending_payouts", {"id": f"eq.{t['pending_id']}", "bank_angekommen_at": "is.null", "status": "eq.received"},
                                      {"bank_angekommen_at": t["datum"], "bank_zahlungsmittel_id": t["zahlungsmittel_id"], "updated_at": jetzt}):
                    t["gesetzt"] = False
                    continue
                t["gesetzt"] = True
                tx = p_je[t["pending_id"]].get("received_tx_id")
                m = {"pending_id": t["pending_id"], "datum": t["datum"], "zahlungsmittel_id": t["zahlungsmittel_id"], "at": jetzt, "tx_id": None,
                     "tx_zm_vorher": None}
                if tx:
                    try:
                        alt = (K._sb("GET", "transactions", {"select": "id,zahlungsmittel_id", "id": f"eq.{tx}", "kind": "eq.payout"}) or [None])[0]
                        if alt is not None:
                            # Prüfer-Stopp: Vorwert merken — die Rücknahme (payout-bank zurueck) stellt ihn wieder her (payout_tx_vorher)
                            m["tx_id"], m["tx_zm_vorher"] = str(tx), (str(alt["zahlungsmittel_id"]) if alt.get("zahlungsmittel_id") else None)
                            A["sb_update"]("transactions", {"id": f"eq.{tx}", "kind": "eq.payout"}, {"zahlungsmittel_id": t["zahlungsmittel_id"]})
                    except Exception as e:
                        print(f"[bank-auszug] ⚠️ Payout-Buchung Zahlungsmittel: {type(e).__name__}", flush=True)
                merker.append(m)
                print(f"[bank-auszug] Payout {t['pending_id'][:8]} automatisch angekommen am {t['datum']} ({t['firma']} {t['payout_betrag']})", flush=True)
            if merker and a.get("id"):
                try:   # Merker am Auszug (jsonb vorschlag.payout_auto, ohne neue Spalte)
                    v = dict(a.get("vorschlag") or {})
                    v["payout_auto"] = list(v.get("payout_auto") or []) + merker
                    A["sb_update"]("bank_auszuege", {"id": f"eq.{a['id']}"}, {"vorschlag": v})
                    a["vorschlag"] = v
                except Exception as e:
                    print(f"[bank-auszug] ⚠️ Payout-Merker: {type(e).__name__}", flush=True)
        return erg
    except Exception as e:
        print(f"[bank-auszug] ⚠️ Payout-Suche: {type(e).__name__}", flush=True)
        return None


# ── FI7 Stufe 4 (02.12.2026): Liste „Payout fehlt“ ───────────────────────────────────────────────────────────────────────────────
# Payouts der Bank-Firmen (payout_wege 'bank'), angefragt vor ≥ N Tagen, ohne Bank-Eingang. Rot („fehlt“) NUR, wenn gelesene Auszüge der
# Konto-Zahlungsmittel der ID den Zeitraum Anfrage … +N Tage lückenlos abdecken und kein Kandidat gefunden wurde — sonst nie falscher Alarm:
# Kandidat da → „vorschlag“, Zeitraum nicht abgedeckt → „auszug_fehlt“ (grau), kein Konto-Zahlungsmittel → „kein_konto“.
PAYOUT_FEHLT_TAGE = 10


def _abgedeckt(spannen, von, bis):
    """spannen = [(von, bis)] als JJJJ-MM-TT; True, wenn [von, bis] lückenlos drin liegt (aneinanderstoßende Auszüge zählen zusammen)."""
    v, b = _tag(von), _tag(bis)
    for s_von, s_bis in sorted((_tag(x), _tag(y)) for x, y in spannen if x and y):
        if s_von > v:
            return False
        if s_bis >= v:
            v = s_bis + timedelta(days=1)
        if v > b:
            return True
    return v > b


def payout_fehlt_liste(payouts, wege, spannen_je_zm, kandidaten_je_pid, eingang_je_uid, heute, tage=PAYOUT_FEHLT_TAGE):
    """REIN RECHNEND (Selbsttest), FI7 Stufe 4. payouts = pending_payouts (user_id, account_firm, amount, currency, status, requested_at,
    received_at, bank_angekommen_at), spannen_je_zm = {zahlungsmittel_id: [(von, bis)]} gelesener Auszüge, kandidaten_je_pid = {pid: [treffer]}
    aus payout_suche, eingang_je_uid = {uid: [{zahlungsmittel_id, name}]} — die in Frage kommenden Konto-Zahlungsmittel (markierter
    Payout-Eingang, sonst alle aktiven). Prüfer 02.12.2026: abgedeckt erst, wenn JEDES davon den Zeitraum Anfrage … +N lückenlos hat.
    → [{id, user_id, firma, konto, betrag, waehrung, status, angefragt_am, erhalten_am, tage, ampel: fehlt|vorschlag|auszug_fehlt|kein_konto,
    aktuell_bis, konten [{zahlungsmittel_id, name, aktuell_bis, abgedeckt}], auszug_fehlt_fuer [{zahlungsmittel_id, name}], vorschlaege}]."""
    h = _tag(str(heute)[:10])
    rang = {"fehlt": 0, "vorschlag": 1, "auszug_fehlt": 2, "kein_konto": 3}
    out = []
    for p in payouts or []:
        if (wege or {}).get(str(p.get("account_firm") or "").strip()) != "bank" or p.get("status") not in PAYOUT_SUCH_STATUS \
                or p.get("bank_angekommen_at"):
            continue
        an = _anfrage_tag(p)
        if not an:
            continue
        alt = (h - _tag(an)).days
        if alt < tage:
            continue
        uid = str(p.get("user_id") or "")
        bis_n = (_tag(an) + timedelta(days=tage)).isoformat()
        konten = []
        for e in (eingang_je_uid or {}).get(uid) or []:
            sp = (spannen_je_zm or {}).get(str(e["zahlungsmittel_id"])) or []
            konten.append({"zahlungsmittel_id": str(e["zahlungsmittel_id"]), "name": e.get("name") or "",
                           "aktuell_bis": max((str(y)[:10] for _, y in sp if y), default=None), "abgedeckt": _abgedeckt(sp, an, bis_n)})
        kand = (kandidaten_je_pid or {}).get(str(p["id"])) or []
        fehlt_fuer = [{"zahlungsmittel_id": k["zahlungsmittel_id"], "name": k["name"]} for k in konten if not k["abgedeckt"]]
        if not konten:
            ampel = "kein_konto"
        elif kand:
            ampel = "vorschlag"
        elif not fehlt_fuer:
            ampel = "fehlt"
        else:
            ampel = "auszug_fehlt"
        bis_alle = [k["aktuell_bis"] for k in konten]
        out.append({"id": str(p["id"]), "user_id": uid, "firma": p.get("account_firm") or "", "konto": p.get("account_name") or "",
                    "betrag": abs(float(K._num(p.get("amount")))), "waehrung": str(p.get("currency") or "EUR").upper(),
                    "status": p.get("status"), "angefragt_am": an, "erhalten_am": str(p.get("received_at") or "")[:10] or None,
                    "tage": alt, "ampel": ampel,
                    # aktuell_bis = das am wenigsten aktuelle der in Frage kommenden Konten (None, wenn eines ganz ohne Auszug ist)
                    "aktuell_bis": (None if any(b is None for b in bis_alle) else min(bis_alle)) if bis_alle else None,
                    "konten": konten, "auszug_fehlt_fuer": fehlt_fuer if ampel == "auszug_fehlt" else [], "vorschlaege": kand})
    out.sort(key=lambda x: (rang[x["ampel"]], x["angefragt_am"], x["id"]))
    return out


def _zm_fuer_teil(konto_id, w, zms, konto_w):
    """Konto-Zahlungsmittel, zu dem der Währungsteil w eines Auszugs von konto_id gehört: das des Kontos (Währung passt bzw. EUR+USD), sonst das
    einzige der ID mit einem Konto in Währung w (FI10b-Mischdatei). Mehrdeutig/keins → None."""
    eigen = [z for z in zms if str(z.get("bank_konto_id")) == str(konto_id)
             and (str(z.get("waehrung") or "").upper() == "EUR+USD" or (konto_w.get(str(konto_id)) or str(z.get("waehrung") or "").upper()) == w)]
    if eigen:
        return eigen[0] if len(eigen) == 1 else None
    andere = [z for z in zms if konto_w.get(str(z.get("bank_konto_id"))) == w and str(z.get("bank_konto_id")) != str(konto_id)]
    return andere[0] if len(andere) == 1 else None


def payout_fehlt_lesen(uids, heute=None, tage=PAYOUT_FEHLT_TAGE):
    """IO zu payout_fehlt_liste für eine Menge IDs. → (liste, eingang {uid: [{zahlungsmittel_id, name, payout_eingang}]})."""
    heute = heute or datetime.now(timezone.utc).date().isoformat()
    uids = sorted({str(u) for u in uids or []})
    if not uids:
        return [], {}
    wege = _payout_wege_lesen()
    bank_firmen = [f for f, w in wege.items() if w == "bank"]
    if not bank_firmen:
        return [], {}
    payouts = A["_sb_all"]("pending_payouts", {"select": "id,user_id,account_firm,account_name,amount,currency,status,requested_at,created_at,"
                                                         "received_at,bank_angekommen_at,bank_zahlungsmittel_id",
                                               "user_id": K._in(uids), "status": "in.(" + ",".join(PAYOUT_SUCH_STATUS) + ")",
                                               "bank_angekommen_at": "is.null",
                                               "account_firm": "in.(" + ",".join('"' + f.replace('"', '') + '"' for f in bank_firmen) + ")",
                                               "order": "id.asc"}) or []
    par = {"user_id": K._in(uids), "bank_konto_id": "not.is.null", "order": "id.asc"}
    try:     # payout_eingang (ZM1-B, SQL 2026-12-02_zm1_payout_eingang) — fehlt die Spalte, gelten alle Konto-Zahlungsmittel
        zms = A["_sb_all"]("zahlungsmittel", dict(par, select="id,user_id,name,waehrung,bank_konto_id,aktiv,payout_eingang")) or []
    except Exception:
        zms = A["_sb_all"]("zahlungsmittel", dict(par, select="id,user_id,name,waehrung,bank_konto_id,aktiv")) or []
    zms = [z for z in zms if z.get("aktiv") is not False]
    konto_w = {str(k["id"]): str(k.get("waehrung") or "EUR").upper()
               for k in (A["_sb_all"]("bank_konten", {"select": "id,user_id,waehrung", "user_id": K._in(uids), "order": "id.asc"}) or [])}
    eingang = {}
    for u in uids:
        eig = [z for z in zms if str(z["user_id"]) == u]
        markiert = [z for z in eig if z.get("payout_eingang") is True]
        for z in (markiert or eig):
            eingang.setdefault(u, []).append({"zahlungsmittel_id": str(z["id"]), "name": z.get("name") or "", "payout_eingang": bool(markiert)})
    spannen, kand = {}, {}
    offen = [p for p in payouts if _anfrage_tag(p)]
    konto_ids = sorted({str(z["bank_konto_id"]) for z in zms})
    if konto_ids and offen:
        ab = min(_anfrage_tag(p) for p in offen)
        auszuege = A["_sb_all"]("bank_auszuege", {"select": "id,konto_id,status,von,bis,waehrung,zeilen,teile,vorschlag",
                                                  "konto_id": K._in(konto_ids), "status": "eq.gelesen", "order": "id.asc"}) or []
        for a in auszuege:
            kid = str(a.get("konto_id"))
            uid = next((str(z["user_id"]) for z in zms if str(z.get("bank_konto_id")) == kid), None)
            if not uid:
                continue
            eig = [z for z in zms if str(z["user_id"]) == uid]
            for t in auszug_teile_je_waehrung(a, konto_w.get(kid)):
                z = _zm_fuer_teil(kid, t["waehrung"], eig, konto_w)
                if z:
                    spannen.setdefault(str(z["id"]), []).append((t.get("von") or a.get("von"), t.get("bis") or a.get("bis")))
            if str(a.get("bis") or "")[:10] < ab:
                continue                         # endet vor der ältesten offenen Anfrage → kann keinen Eingang enthalten
            erg = payout_treffer(a) or {}
            for t in (erg.get("auto") or []) + (erg.get("vorschlaege") or []):
                kand.setdefault(t["pending_id"], []).append(t)
    return payout_fehlt_liste(payouts, wege, spannen, kand, eingang, heute, tage), eingang


def faellig(letzter, heute=None):
    """Tage seit dem letzten Auszug (Ende des Zeitraums, sonst Upload-Tag); fällig ab FAELLIG_TAGE. Kein Auszug → None (keine Erinnerung)."""
    if not letzter:
        return None
    heute = heute or datetime.now(timezone.utc).date()
    tage = (heute - _tag(letzter)).days
    return tage if tage >= FAELLIG_TAGE else None


# ── Speicher + KI ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _storage(methode, pfad, **kw):
    h = {"apikey": A["SUPABASE_SERVICE_KEY"], "Authorization": f"Bearer {A['SUPABASE_SERVICE_KEY']}"}
    h.update(kw.pop("headers", {}))
    return A["_SB_SESSION"].request(methode, f"{A['SUPABASE_URL']}/storage/v1/{pfad}", headers=h, timeout=kw.pop("timeout", 30), **kw)


def _pdf_lesen(roh):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY fehlt auf Railway — PDF nicht lesbar (CSV geht ohne)")
    from anthropic import Anthropic
    anweisung = (
        "Das ist ein Kontoauszug. Gib NUR JSON zurück, ohne Text davor oder danach:\n"
        '{"von":"JJJJ-MM-TT","bis":"JJJJ-MM-TT","anfangssaldo":Zahl,"endsaldo":Zahl,"waehrung":"EUR",'
        '"vorschlag":{"bank":"…","inhaber":"…","iban":"…"},'
        '"konten":[{"waehrung":"EUR","anfangssaldo":Zahl,"endsaldo":Zahl}],'
        '"zeilen":[{"datum":"JJJJ-MM-TT","betrag":Zahl,"waehrung":"EUR","text":"…","gegenseite":"…","original":{"betrag":Zahl,"waehrung":"USD"}}]}\n'
        "Regeln: jede gebuchte Umsatzzeile genau einmal; betrag mit Vorzeichen (Eingang +, Ausgang −) inklusive Gebühren dieser Zeile; "
        "waehrung = Währung des Kontos, in dem die Zeile steht (enthält die Datei mehrere Konto-Teile, z. B. einen EUR- und einen USD-"
        "Kontoauszug, je Teil einen Eintrag in konten mit seinem Endsaldo); original nur, wenn unter der Zeile ein Betrag in einer anderen "
        "Währung steht (Kartenzahlung, z. B. „Revolut Kurs: 1,00€ = 1,14$“ und darunter „221,40$“ → original 221.40 USD; der Kurs selbst ist nie "
        "der Betrag), sonst weglassen; "
        "ausstehende/stornierte Zeilen weglassen; endsaldo = Kontostand am Ende des Zeitraums, anfangssaldo = Kontostand zu Beginn des Zeitraums "
        "(„Anfangssaldo“, „Opening balance“, „Saldo vorher“) — beide so, wie sie im Auszug stehen, nie eine Zwischen- oder Seitensumme; steht einer "
        "nicht im Auszug, weglassen; vorschlag = Bank, Inhaber und IBAN DIESES "
        "Kontos aus dem Kopf (falls lesbar). Nie Kartennummern, nie IBANs der Gegenseite (gegenseite nur der Name).")
    # Streaming (Review BK6): lange Auszüge brauchen viele Ausgabe-Tokens; ohne Stream bricht das SDK bei großem max_tokens ab
    with Anthropic(api_key=key, timeout=600).messages.stream(
            model=MODELL, max_tokens=48000,
            messages=[{"role": "user", "content": [
                {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": base64.b64encode(roh).decode()}},
                {"type": "text", "text": anweisung}]}]) as st:
        msg = st.get_final_message()
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Auszug zu lang für das Auslesen — bitte als CSV exportieren oder kürzeren Zeitraum hochladen")
    if msg.stop_reason == "refusal":
        raise RuntimeError("Die KI hat das Auslesen abgelehnt — bitte als CSV hochladen")
    txt = "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")
    return ki_antwort_lesen(txt)


def _vorschlag_mit_proben(erg):
    """FI7-Nachbesserung: Anfangssalden + Quelle des Endsaldos für die Endsaldo-Probe — ohne neue Spalte im jsonb vorschlag (die Oberfläche liest
    dort nur bank/inhaber/iban)."""
    v = dict(erg.get("vorschlag") or {})
    if erg.get("anfangssalden"):
        v["anfangssalden"] = erg["anfangssalden"]
    if erg.get("endsaldo_quelle"):
        v["endsaldo_quelle"] = erg["endsaldo_quelle"]
    return v or None


def _lesen(auszug_id, roh, typ):
    """Hintergrund: Datei auslesen und Ergebnis in die Zeile schreiben. Fehler nur als Text ohne Inhalt."""
    try:
        A["sb_update"]("bank_auszuege", {"id": f"eq.{auszug_id}"}, {"status": "liest"})
        if typ == "csv":
            try:
                text = roh.decode("utf-8")
            except UnicodeDecodeError:
                text = roh.decode("latin-1")
            erg = csv_lesen(text)
        else:
            erg = _pdf_lesen(roh)
        zeile = {"status": "gelesen", "fehler": None, "zeilen": erg["zeilen"], "von": erg["von"], "bis": erg["bis"],
                 "endsaldo": erg["endsaldo"], "waehrung": erg.get("waehrung"), "vorschlag": _vorschlag_mit_proben(erg),
                 "uebersprungen": int(erg.get("uebersprungen") or 0), "gelesen_at": datetime.now(timezone.utc).isoformat()}
        try:
            A["sb_update"]("bank_auszuege", {"id": f"eq.{auszug_id}"}, dict(zeile, teile=erg.get("teile") or None))   # FI10b
        except Exception as e:
            if "teile" not in str(getattr(getattr(e, "response", None), "text", "") or e):
                raise                # Gegenblick: nur die fehlende Spalte auffangen, Netzfehler nicht als „ohne Teile“ speichern
            if erg.get("teile"):   # Spalte teile fehlt (SQL FI10b) — Endsaldo des ersten Teils, damit Einzel-Konten weiter gehen
                zeile["endsaldo"], zeile["waehrung"] = erg["teile"][0].get("endsaldo"), erg["teile"][0]["waehrung"]
            A["sb_update"]("bank_auszuege", {"id": f"eq.{auszug_id}"}, zeile)
        _stand_fortschreiben(auszug_id)   # FI7 Stufe 2: Endsaldo → Stand (eigener try, das Lesen bleibt gültig)
        try:   # FI7 Stufe 3: eindeutige Payout-Eingänge setzen — Fehler nur Log, das Lesen bleibt gültig
            payout_treffer((K._sb("GET", "bank_auszuege", {"select": "*", "id": f"eq.{auszug_id}"}) or [None])[0], anwenden=True)
        except Exception as e:
            print(f"[bank-auszug] ⚠️ Payout-Suche: {type(e).__name__}", flush=True)
    except Exception as e:
        # nur eigene, feste Texte; JSON-Fehler tragen Auszugsinhalt in der Meldung → nur der Typ
        eigen = isinstance(e, (ValueError, RuntimeError)) and not isinstance(e, json.JSONDecodeError)
        grund = str(e) if eigen else f"Auslesen fehlgeschlagen ({type(e).__name__})"
        print(f"[bank-auszug] ⚠️ lesen: {type(e).__name__}", flush=True)
        try:
            A["sb_update"]("bank_auszuege", {"id": f"eq.{auszug_id}"}, {"status": "fehler", "fehler": grund[:200]})
        except Exception:
            pass


def aufraeumen(jetzt=None):
    """12 Monate aufbewahren (Master 25.11.2026): ältere Auszüge → Datei aus dem Bucket und Zeile löschen. Höchstens alle 6 h."""
    jetzt = jetzt or time.time()
    if jetzt - _aufgeraeumt["at"] < 6 * 3600:
        return 0
    _aufgeraeumt["at"] = jetzt
    grenze = (datetime.now(timezone.utc) - timedelta(days=AUFBEWAHREN_TAGE)).isoformat()
    alt = K._sb("GET", "bank_auszuege", {"select": "id,datei_pfad", "created_at": f"lt.{grenze}"}) or []
    for a in alt:
        if a.get("datei_pfad") and not datei_loeschen([a["datei_pfad"]]):
            continue                         # Datei bleibt → Zeile auch (nächster Lauf)
        K._sb("DELETE", "bank_auszuege", {"id": f"eq.{a['id']}"})
    return len(alt)


def datei_loeschen(pfade):
    """Dateien aus dem Bucket löschen → True nur bei Erfolg (Review BK6: requests wirft bei 4xx/5xx nicht)."""
    pfade = [p for p in pfade if p]
    if not pfade:
        return True
    try:
        return _storage("DELETE", f"object/{BUCKET}", json={"prefixes": pfade}).status_code < 300
    except Exception:
        return False


def konto_dateien_loeschen(konto_id):
    """Vor dem Löschen eines Bankkontos (bank_app): seine Auszug-Dateien aus dem Bucket (die Zeilen gehen per cascade). → True/False."""
    try:
        rows = K._sb("GET", "bank_auszuege", {"select": "datei_pfad", "konto_id": f"eq.{konto_id}"}) or []
    except Exception:
        return True                          # Tabelle fehlt (SQL nicht eingespielt) → nichts zu löschen
    return datei_loeschen([r.get("datei_pfad") for r in rows])


def letzte_je_konto(konto_ids):
    """Für die ID-Liste (bank_app GET): je Konto letzter Auszug {bis, status, faellig_tage}. Tabelle fehlt (SQL nicht eingespielt) → {}."""
    if not konto_ids:
        return {}
    try:
        try:
            aufraeumen()
        except Exception:
            pass
        rows = A["_sb_all"]("bank_auszuege", {"select": "id,konto_id,status,bis,created_at", "konto_id": K._in(konto_ids),
                                              "status": "eq.gelesen", "order": "created_at.desc,id.asc"}) or []   # nur gelesene zählen
    except Exception:
        return {}
    out = {}
    for r in rows:
        k = str(r["konto_id"])
        if k in out:
            continue
        stand = r.get("bis") or str(r.get("created_at") or "")[:10]
        o = out[k] = {"id": r["id"], "status": r["status"], "bis": r.get("bis"), "faellig_tage": faellig(stand)}
        o["monat_offen"] = monat_offen(r.get("bis"))
    # FI8: „zuletzt abgeglichen bis“ = jüngstes ENDE (nicht der jüngste Upload — ein nachgereichter alter Monat verschiebt den Stand nicht zurück)
    for r in rows:
        o = out[str(r["konto_id"])]
        if r.get("bis") and (not o.get("abgeglichen_bis") or str(r["bis"]) > o["abgeglichen_bis"]):
            o["abgeglichen_bis"] = str(r["bis"])[:10]
    for o in out.values():
        o["monat_offen"] = monat_offen(o.get("abgeglichen_bis"))
    return out


MONAT_SPIEL_TAGE = 7


def monat_offen(bis, heute=None):
    """FI8 (Master 30.11.2026): Monats-Abgleich fällig, wenn der letzte volle Monat noch nicht abgeglichen ist — d. h. der jüngste gelesene
    Auszug endet vor dem letzten Tag des Vormonats. Ohne Auszug → True."""
    heute = heute or datetime.now(timezone.utc).date()
    letzter_vormonat = heute.replace(day=1) - timedelta(days=1)
    if not bis:
        return True
    # CSV-Auszüge enden am Tag der letzten Zeile, nicht am Monatsende → 7 Tage Spiel (ein Konto ohne Umsatz in der letzten Woche gilt als erledigt)
    return _tag(bis) < letzter_vormonat - timedelta(days=MONAT_SPIEL_TAGE)


def _fehler(wo, e):
    print(f"[bank-auszug] ⚠️ {wo}: {type(e).__name__}", flush=True)
    return jsonify({"ok": False, "error": f"Kontoauszug: fehlgeschlagen ({type(e).__name__})"}), 502


def _auszug_erlaubt(auszug_id, erlaubt):
    rows = K._sb("GET", "bank_auszuege", {"select": "*", "id": f"eq.{auszug_id}"}) or []
    if not rows or not B._konto_erlaubt(rows[0]["konto_id"], erlaubt):
        return None
    return rows[0]


HAENGT_MIN = 15                 # Review BK6: „hochgeladen/liest" länger als 15 min (Neustart, Fehler vor dem Thread) → als fehler melden


def _haengt(a):
    if a.get("status") not in ("hochgeladen", "liest"):
        return False
    try:
        return datetime.now(timezone.utc) - datetime.fromisoformat(str(a.get("created_at")).replace("Z", "+00:00")) > timedelta(minutes=HAENGT_MIN)
    except ValueError:
        return False


PAYOUT_TOL_TAGE = 5             # FI8: Payout ↔ Eingang auf dem Konto — Überweisungen brauchen länger als Kartenzahlungen


def prophos_posten(kaeufe, payouts, stichtag, waehrung):
    """REIN RECHNEND (Selbsttest), FI8: Prophos-Posten eines Konto-Zahlungsmittels, die noch nicht in den Bank-Buchungen stehen (nach dem
    Stichtag = jüngste Bank-Buchung aus Auszug/Sheet, wie „vorgemerkt“ in zahlungsmittel_app). kaeufe = transactions (account_purchase +
    manual) mit diesem zahlungsmittel_id, payouts = pending_payouts mit bank_zahlungsmittel_id und bank_angekommen_at. Nur Posten in der
    Währung des Kontos (andere zählen in „andere_waehrung“). → (posten [{id, typ, datum, betrag ±, text, art_vorschlag, tol}], andere_waehrung)"""
    w = str(waehrung or "EUR").upper()
    out, andere = [], 0
    for t in kaeufe or []:
        d = str(t.get("occurred_at") or "")[:10]
        b = round(K._num(t.get("amount")), 2)
        if not d or not b or (stichtag and d <= str(stichtag)[:10]):
            continue
        if str(t.get("currency") or "EUR").upper() != w:
            andere += 1
            continue
        kauf = t.get("kind") == "account_purchase"
        betrag = -abs(b) if kauf else b
        out.append({"id": "tx:" + str(t["id"]), "typ": "kauf" if kauf else "hand", "datum": d, "betrag": betrag,
                    "text": " · ".join(x for x in (t.get("account_firm"), t.get("account_name") or t.get("notes")) if x)[:120],
                    "art_vorschlag": "Account-Kauf" if kauf else ("Zahlung von HT" if betrag > 0 else "Zahlung an HT"), "tol": TOLERANZ_TAGE})
    for p in payouts or []:
        d = str(p.get("bank_angekommen_at") or "")[:10]
        b = abs(round(K._num(p.get("amount")), 2))
        if not d or not b or (stichtag and d <= str(stichtag)[:10]):
            continue
        if str(p.get("currency") or "EUR").upper() != w:
            andere += 1
            continue
        out.append({"id": "po:" + str(p["id"]), "typ": "payout", "datum": d, "betrag": b,
                    "text": " · ".join(x for x in (p.get("account_firm"), p.get("account_name")) if x)[:120], "art_vorschlag": "Payout",
                    "tol": PAYOUT_TOL_TAGE})
    return sorted(out, key=lambda x: (x["datum"], x["id"])), andere


def _posten_fuer(konto_id, buch, waehrung, user_id=None):
    """FI8: Prophos-Posten des Zahlungsmittels, das dieses Bankkonto trägt. Fehler/kein Zahlungsmittel → ([], 0, stichtag) — der Abgleich
    läuft dann wie BK6 nur gegen die Bank-Buchungen."""
    stichtag = max((str(b.get("datum"))[:10] for b in buch if b.get("quelle") in ("auszug", "sheet") and b.get("datum")), default=None)
    stand = None
    try:
        zm = K._sb("GET", "zahlungsmittel", {"select": "id", "bank_konto_id": f"eq.{konto_id}"}) or []
        if not zm:
            return [], 0, stichtag, None
        ids = K._in([str(z["id"]) for z in zm])
        # FI9: gesetzter Stichtag-Stand des Zahlungsmittels — vorgemerkt zählt erst ab max(Stand-Stichtag, letzte Auszug-/Sheet-Buchung)
        try:
            st = K._sb("GET", "zahlungsmittel_stand", {"select": "betrag,stichtag,created_at", "zahlungsmittel_id": ids,
                                                       "order": "stichtag.desc,created_at.desc", "limit": "1"}) or []
            stand = st[0] if st else None
        except Exception:
            stand = None                     # Tabelle aus FI9 fehlt noch
        if stand and (not stichtag or str(stand["stichtag"])[:10] > stichtag):
            stichtag = str(stand["stichtag"])[:10]
        kaeufe = A["_sb_all"]("transactions", {"select": "id,kind,amount,currency,occurred_at,account_firm,account_name,notes",
                                               "zahlungsmittel_id": ids, "kind": "in.(account_purchase,manual)", "order": "id.asc"}) or []
        try:
            payouts = A["_sb_all"]("pending_payouts", {"select": "id,user_id,status,amount,currency,account_firm,account_name,bank_angekommen_at",
                                                       "bank_zahlungsmittel_id": ids, "bank_angekommen_at": "not.is.null", "order": "id.asc"}) or []
            # Gegenblick FI8: wie Finanzen (FI6) nur erhaltene Payouts derselben ID
            payouts = [p for p in payouts if p.get("status") == "received" and (not user_id or str(p.get("user_id")) == str(user_id))]
        except Exception:
            payouts = []                     # Spalten aus FI6 fehlen noch
    except Exception as e:
        print(f"[bank-auszug] ⚠️ Posten: {type(e).__name__}", flush=True)
        return [], 0, stichtag, stand
    posten, andere = prophos_posten(kaeufe, payouts, stichtag, waehrung)
    return posten, andere, stichtag, stand


def auszug_waehrungen(a):
    """FI10b: Währungen eines Auszugs — Teile (EUR + USD in einer Datei), sonst die eine Währung (leer = unbekannt)."""
    t = [str(x.get("waehrung") or "").upper() for x in (a.get("teile") or []) if isinstance(x, dict) and x.get("waehrung")]
    return t or ([str(a.get("waehrung")).upper()] if a.get("waehrung") else [])


def _abgleich_fuer(a, konto_id=None):
    """Abgleich eines Auszugs gegen EIN Konto — konto_id (FI10b) für den zweiten Währungsteil derselben Datei, sonst das Konto des Auszugs."""
    kid = konto_id or a["konto_id"]
    konto = (K._sb("GET", "bank_konten", {"select": "id,user_id,start_saldo,waehrung", "id": f"eq.{kid}"}) or [{}])[0]
    buch = A["_sb_all"]("bank_buchungen", {"select": "id,datum,betrag,text,art,quelle,auszug_id,auszug_zeile", "konto_id": f"eq.{kid}",
                                           "order": "datum.asc,created_at.asc,id.asc"}) or []
    if a.get("status") != "gelesen":
        return None, buch
    w_konto = str(konto.get("waehrung") or "EUR").upper()
    teil = next((x for x in (a.get("teile") or []) if isinstance(x, dict) and str(x.get("waehrung") or "").upper() == w_konto), None)
    von, bis = (teil or a).get("von") or a.get("von"), (teil or a).get("bis") or a.get("bis")
    end = teil.get("endsaldo") if teil else a.get("endsaldo")
    posten, andere, stichtag, stand = _posten_fuer(kid, buch, w_konto, konto.get("user_id"))
    gemischt = any(z.get("waehrung") for z in (a.get("zeilen") or []))
    erg = abgleich(a.get("zeilen") or [], buch, K._num(konto.get("start_saldo")), von, bis,
                   K._num(end) if end is not None else None, auszug_id=a.get("id"), prophos=posten, stand=stand,
                   nur_waehrung=w_konto if gemischt else None)
    erg["stichtag"], erg["posten_andere_waehrung"] = stichtag, andere
    ws = auszug_waehrungen(a)
    erg["waehrung_passt"] = not ws or w_konto in ws
    erg["waehrung_auszug"] = "/".join(ws) or None
    erg["endsaldo"] = K._num(end) if end is not None else None
    return erg, buch


def registrieren(app, ns, bank_app):
    global B
    A.update(ns)
    B = bank_app

    @app.route("/admin/bank/auszug", methods=["GET", "POST", "DELETE", "OPTIONS"])
    def admin_bank_auszug():
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        try:
            if request.method == "GET":
                kid = K._uuid(request.args.get("konto"))
                if not kid or not B._konto_erlaubt(kid, erlaubt):
                    return jsonify({"ok": False, "error": "Konto nicht gefunden"}), 404
                liste = K._sb("GET", "bank_auszuege", {"select": "id,status,fehler,von,bis,endsaldo,waehrung,datei_name,datei_typ,created_at",
                                                       "konto_id": f"eq.{kid}", "order": "created_at.desc", "limit": "24"}) or []
                wahl = K._uuid(request.args.get("id")) or (liste[0]["id"] if liste else "")
                if not wahl:
                    return jsonify({"ok": True, "auszuege": [], "aktuell": None, "abgleich": None})
                a = _auszug_erlaubt(wahl, erlaubt)
                if not a or str(a["konto_id"]) != kid:
                    return jsonify({"ok": False, "error": "Auszug nicht gefunden"}), 404
                if _haengt(a):
                    a["status"], a["fehler"] = "fehler", "Auslesen nicht fertig geworden — bitte nochmal hochladen"
                    A["sb_update"]("bank_auszuege", {"id": f"eq.{a['id']}"}, {"status": "fehler", "fehler": a["fehler"]})
                erg, _ = _abgleich_fuer(a)
                if erg is not None:
                    pt = payout_treffer(a)   # FI7 Stufe 3: Vorschläge (Klick = PATCH /admin/zahlungsmittel/payout-bank {pending_id, zahlungsmittel_id, am})
                    erg["payout_vorschlaege"] = (pt or {}).get("vorschlaege") or []
                    sp = _stand_fortschreiben(a=a, schreiben=False)   # FI7-Nachbesserung: Endsaldo-Probe/Zuordnung sichtbar, nicht nur im Log
                    erg["stand_hinweise"] = [h for h in (sp or {}).get("hinweise") or [] if h["art"] != "schon_gesetzt"]
                aktuell = {k: a.get(k) for k in ("id", "status", "fehler", "von", "bis", "endsaldo", "waehrung", "datei_name",
                                                 "datei_typ", "created_at", "zeilen", "vorschlag", "uebersprungen")}
                return jsonify({"ok": True, "auszuege": liste, "aktuell": aktuell, "abgleich": erg})

            body = request.get_json(silent=True) or {}
            if request.method == "DELETE":
                a = _auszug_erlaubt(K._uuid(body.get("id")), erlaubt)
                if not a:
                    return jsonify({"ok": False, "error": "Auszug nicht gefunden"}), 404
                if not datei_loeschen([a.get("datei_pfad")]):
                    return jsonify({"ok": False, "error": "Datei nicht löschbar — nochmal versuchen"}), 502
                K._sb("DELETE", "bank_auszuege", {"id": f"eq.{a['id']}"})
                return jsonify({"ok": True})

            # POST: hochladen
            kid = K._uuid(body.get("konto_id"))
            if not kid or not B._konto_erlaubt(kid, erlaubt):
                return jsonify({"ok": False, "error": "Konto nicht gefunden"}), 404
            typ = str(body.get("typ") or "").lower()
            if typ not in ("pdf", "csv"):
                return jsonify({"ok": False, "error": "Nur PDF oder CSV"}), 400
            try:
                roh = base64.b64decode(str(body.get("daten") or ""), validate=True)
            except Exception:
                return jsonify({"ok": False, "error": "Datei nicht lesbar"}), 400
            if not roh or len(roh) > MAX_BYTES:
                return jsonify({"ok": False, "error": "Datei leer oder größer als 10 MB"}), 400
            if typ == "pdf" and not roh.startswith(b"%PDF"):
                return jsonify({"ok": False, "error": "Das ist kein PDF"}), 400
            neu = A["sb_insert"]("bank_auszuege", {"konto_id": kid, "datei_typ": typ, "status": "hochgeladen",
                                                    "datei_name": B._txt(body.get("name"), 120),
                                                    "hochgeladen_von": K._admin_uid() or None})
            pfad = f"{kid}/{neu['id']}.{typ}"
            try:
                r = _storage("POST", f"object/{BUCKET}/{pfad}", data=roh,
                             headers={"Content-Type": "application/pdf" if typ == "pdf" else "text/csv", "x-upsert": "false"})
                if r.status_code >= 300:
                    raise RuntimeError(f"HTTP {r.status_code}")
                A["sb_update"]("bank_auszuege", {"id": f"eq.{neu['id']}"}, {"datei_pfad": pfad})
            except Exception as e:
                datei_loeschen([pfad])
                K._sb("DELETE", "bank_auszuege", {"id": f"eq.{neu['id']}"})   # Review BK6: keine Zeile ohne Datei, die ewig „hochgeladen" steht
                return jsonify({"ok": False, "error": f"Speichern fehlgeschlagen ({e if isinstance(e, RuntimeError) else type(e).__name__})"}), 502
            threading.Thread(target=_lesen, args=(neu["id"], roh, typ), name="bank-auszug", daemon=True).start()
            return jsonify({"ok": True, "id": neu["id"]})
        except Exception as e:
            return _fehler("auszug " + request.method, e)

    @app.route("/admin/bank/auszug/datei", methods=["POST", "OPTIONS"])
    def admin_bank_auszug_datei():
        """5-Minuten-Link zum Ansehen (Bucket privat). id im Body, nie in der URL."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        try:
            a = _auszug_erlaubt(K._uuid((request.get_json(silent=True) or {}).get("id")), erlaubt)
            if not a or not a.get("datei_pfad"):
                return jsonify({"ok": False, "error": "Datei nicht (mehr) da"}), 404
            r = _storage("POST", f"object/sign/{BUCKET}/{a['datei_pfad']}", json={"expiresIn": 300}, timeout=10)
            d = r.json() if r.status_code == 200 else {}
            teil = d.get("signedURL") or d.get("signedUrl")
            if not teil:
                return jsonify({"ok": False, "error": "Link nicht erstellbar"}), 502
            return jsonify({"ok": True, "url": f"{A['SUPABASE_URL']}/storage/v1{teil}"})
        except Exception as e:
            return _fehler("datei", e)

    @app.route("/admin/bank/auszug/uebernehmen", methods=["POST", "OPTIONS"])
    def admin_bank_auszug_uebernehmen():
        """{auszug_id, zeilen:[{i, art}]} → Buchungen nur für Zeilen, die laut Abgleich fehlen (nie doppelt), Vorzeichen folgt der Art."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        try:
            a = _auszug_erlaubt(K._uuid(body.get("auszug_id")), erlaubt)
            if not a:
                return jsonify({"ok": False, "error": "Auszug nicht gefunden"}), 404
            # FI10b: Zeilen des USD-Teils einer EUR+USD-Datei gehören aufs USD-Konto derselben ID (konto_id) — sonst das Konto des Auszugs
            ziel = K._uuid(body.get("konto_id")) or str(a["konto_id"])
            if ziel != str(a["konto_id"]):
                k_ziel, k_quelle = B._konto_erlaubt(ziel, erlaubt), B._konto_erlaubt(a["konto_id"], erlaubt)
                if not k_ziel or not k_quelle or str(k_ziel["user_id"]) != str(k_quelle["user_id"]):
                    return jsonify({"ok": False, "error": "Konto nicht gefunden"}), 404
                # Gegenblick: nur ein Konto in der Währung eines ANDEREN Teils dieser Datei (nie EUR-Zeilen auf ein beliebiges anderes EUR-Konto)
                kw = {str(x["id"]): str(x.get("waehrung") or "EUR").upper() for x in (K._sb("GET", "bank_konten", {"select": "id,waehrung",
                      "id": f"in.({ziel},{a['konto_id']})"}) or [])}
                if kw.get(ziel) == kw.get(str(a["konto_id"])) or kw.get(ziel) not in auszug_waehrungen(a):
                    return jsonify({"ok": False, "error": "Dieses Konto passt zu keinem anderen Währungsteil der Datei"}), 409
            erg, _ = _abgleich_fuer(a, ziel)
            if not erg:
                return jsonify({"ok": False, "error": "Auszug noch nicht gelesen"}), 409
            if not erg.get("waehrung_passt", True):
                return jsonify({"ok": False, "error": f"Auszug ist in {erg.get('waehrung_auszug')}, das Konto nicht — bitte das richtige Konto wählen"}), 409
            fehlt = {f["i"] for f in erg["fehlt"]}
            posten_je = {f["i"]: f["prophos"] for f in erg["fehlt"] if f.get("prophos")}   # FI8
            neue, payout_tag = [], {}
            for w in (body.get("zeilen") or [])[:500]:
                try:
                    i = int(w.get("i"))
                except (TypeError, ValueError):
                    continue
                art = str(w.get("art") or "")
                if i not in fehlt or art not in B.ARTEN:
                    continue
                z = a["zeilen"][i]
                if (float(z["betrag"]) > 0) != (B.VORZEICHEN[art] > 0):   # Review BK6: Art mit falschem Vorzeichen würde ewig „fehlt" bleiben
                    return jsonify({"ok": False, "error": f"„{art}“ passt nicht zum Vorzeichen der Zeile vom {z['datum']}"}), 400
                text = " · ".join(x for x in (z.get("text"), z.get("gegenseite")) if x)[:300] or None
                # Gegenblick FI8 (Stopp): der Stichtag (jüngste Auszug-/Sheet-Buchung) muss den zugeordneten Posten überdecken, sonst zählt er
                # nach dem Übernehmen weiter als vorgemerkt → doppelt. Payout: Eingangstag laut Auszug wird der Ankunftstag (war Klick-Tag);
                # Kauf/Transaktion (höchstens 3 Tage später erfasst): Buchung auf den Tag des Postens
                datum_b = z["datum"]
                p = posten_je.get(i)
                if p and str(p.get("datum") or "") > z["datum"]:
                    if p.get("typ") == "payout":
                        payout_tag[str(p["id"]).split(":", 1)[-1]] = z["datum"]
                    else:
                        datum_b = str(p["datum"])[:10]
                neue.append({"konto_id": ziel, "datum": datum_b, "betrag": abs(round(float(z["betrag"]), 2)) * B.VORZEICHEN[art],
                             "text": text, "art": art, "quelle": "auszug", "auszug_id": a["id"], "auszug_zeile": i,
                             "angelegt_von": K._admin_uid() or None})
                fehlt.discard(i)
            if not neue:
                return jsonify({"ok": False, "error": "Nichts zu übernehmen (schon gebucht?)"}), 400
            try:
                A["sb_insert"]("bank_buchungen", neue)
            except Exception as e:
                txt = str(getattr(getattr(e, "response", None), "text", "") or "")
                if "23505" in txt or "duplicate key" in txt:   # unique (auszug_id, auszug_zeile): schon übernommen (zwei Klicks/Tabs)
                    return jsonify({"ok": False, "error": "Schon übernommen — Seite neu laden"}), 409
                raise
            for pid, tag in payout_tag.items():
                try:
                    A["sb_update"]("pending_payouts", {"id": f"eq.{K._uuid(pid)}"}, {"bank_angekommen_at": tag})
                except Exception as e:
                    print(f"[bank-auszug] ⚠️ Payout-Tag: {type(e).__name__}", flush=True)
            return jsonify({"ok": True, "anzahl": len(neue), "payout_tag": len(payout_tag)})
        except Exception as e:
            return _fehler("uebernehmen", e)

    @app.route("/admin/zahlungsmittel/payout-fehlt", methods=["GET", "OPTIONS"])
    def admin_zahlungsmittel_payout_fehlt():
        """FI7 Stufe 4: ?gruppe=<id>|user_id=<id>[&tage=10] → {ok, gruppe, tage, stand, payouts:[…payout_fehlt_liste…], eingang:{uid:[…]},
        namen:{uid: name}, anzahl:{fehlt, vorschlag, auszug_fehlt, kein_konto}}. Gate wie /admin/zahlungsmittel (Gruppe des Besitzers)."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        try:
            try:
                tage = max(1, min(90, int(request.args.get("tage") or PAYOUT_FEHLT_TAGE)))
            except ValueError:
                tage = PAYOUT_FEHLT_TAGE
            uid_f = K._uuid(request.args.get("user_id"))
            if uid_f:
                gid = B._uid_gruppe(uid_f)
                if not gid or not K._darf(erlaubt, gid):
                    return jsonify({"ok": False, "error": "ID nicht freigegeben"}), 403
                uids = {uid_f}
            else:
                gid = B._gruppe_waehlen(B._gruppen(erlaubt), K._uuid(request.args.get("gruppe")))
                if not gid:
                    return jsonify({"ok": False, "error": "Keine Gruppe freigegeben"}), 403
                uids = B._mitglieder(gid)
            liste, eingang = payout_fehlt_lesen(uids, tage=tage)
            namen = K._id_namen({p["user_id"] for p in liste}) if liste else {}
            for p in liste:
                p["person"] = namen.get(p["user_id"]) or p["user_id"][:8]
            anzahl = {k: sum(1 for p in liste if p["ampel"] == k) for k in ("fehlt", "vorschlag", "auszug_fehlt", "kein_konto")}
            return jsonify({"ok": True, "gruppe": gid, "tage": tage, "stand": datetime.now(timezone.utc).date().isoformat(),
                            "payouts": liste, "eingang": eingang, "namen": namen, "anzahl": anzahl})
        except Exception as e:
            return _fehler("payout-fehlt", e)
