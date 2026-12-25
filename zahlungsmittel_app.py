"""Zahlungsmittel je ID — Admin → Finanzen → Zahlungsmittel (FI2, Stufe 1 aus dem Konstrukt FI1, 30.11.2026).

Finn 30.11.2026: „Ich füge einfach ein Finanzmittel hinzu und benenne es, z. B. ‚Revolut-Account‘ — jeder Kunde kann unendlich viele
haben. Jedes ist genau gleich aufgebaut, eines ist das Default-Zahlungsmittel.“

  zahlungsmittel   je ID beliebig viele: Name (frei), Währung, Kennung/Notiz, genau eines Standard; optional verknüpft mit einem
                   Bankkonto (bank_konten) oder einer Wallet-Adresse (id_wallets) — nur Verweis, IBAN/Adresse wird nicht kopiert.
  Entfernen        nur ohne Buchungen (transactions.zahlungsmittel_id, dazu die Buchungen eines verknüpften Bankkontos); sonst archivieren.
  Standard         genau einer je ID unter den aktiven. Das erste Zahlungsmittel einer ID wird Standard; wird der Standard archiviert oder
                   entfernt, rückt das älteste aktive nach (standard_nachfolger).

FI3 (30.11.2026, Finn: „Meta Wallet ist auch ein Zahlungsmittel … Es soll EINMAL Zahlungsmittel geben, darin einmal die Meta-Wallet-Struktur,
wie sie schon besteht, und einmal die neue Struktur — sowas wie ein Bankkonto oder ein OKX-Account“): Spalte art 'wallet' | 'konto'.
  wallet   On-Chain-Wallet aus id_wallets — die Zeilen legt das Frontend wie bisher an (walInsert, Meta-Wallet-Logik unverändert), hier nur
           der Verweis über die Adresse (muss zur selben ID gehören).
  konto    alles mit Saldo aus Buchungen; gespeichert als bank_konten-Zeile (Buchungen, Kontoauszüge wie Bankkonto). Ein neues Konto ohne
           vorhandenes Bankkonto legt die bank_konten-Zeile hier mit an (angelegt_von 'zahlungsmittel', Zweck Sonstiges, EUR/USD) und
           entfernt sie beim Entfernen wieder, solange sie keine Buchung und keinen Kontoauszug hat (sonst bleibt sie unter „Alle Konten“).
Ohne die Spalte art (sql/2026-11-30_fi3_zahlungsmittel_art.sql nicht eingespielt) wird art aus der Verknüpfung abgeleitet.

Hängt wie bank_auszug.py an bank_app.registrieren (app.py bleibt unberührt). Tabelle mit RLS ohne Policy für Logins → nur Service-Key.
Gate und Gruppen-Wahl wie /admin/bank (kapital_app._gate: Finn + Pascal alle Gruppen, Verwalter nur seine, sonst 403).
Fehlerantworten wie bank_app: nur der Fehlertyp, nie Zeilenwerte (Kennung/Adresse).
"""
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from flask import request, jsonify, g

import kapital_app as K
import bank_auszug

A = {}            # Namensraum von app.py — gefüllt in registrieren()
B = None          # bank_app (Gruppen-, Mitglieder-, Namens-Helfer)

WAEHRUNGEN = ("EUR", "USD", "EUR+USD", "USDT", "USDC", "AED", "GBP")   # FI12: 'EUR+USD' = beides (SQL fi12_waehrung_beides)   # wie der check in sql/2026-11-30_fi2_zahlungsmittel.sql
FELDER = "id,user_id,name,waehrung,kennung,notiz,standard,aktiv,bank_konto_id,wallet_adresse,created_at,anbieter,firma_konto"   # firma_konto: sql/2026-12-06_firma_binance.sql (eingespielt)   # anbieter: SQL 2026-12-05_zahlungsmittel_erfassung (eingespielt)
ANBIETER = ("revolut", "karte", "metamask", "etherfi", "rise", "binance", "payoneer", "bank", "sonstiges")   # wie der check im SQL
ARTEN = ("wallet", "konto")
KONTO_WAEHRUNGEN = ("EUR", "USD", "EUR+USD")   # FI12: „beides“ — das Bankkonto dahinter führt EUR (bank_konten kennt nur EUR/USD)
BEIDES = "EUR+USD"


def bank_waehrung(w):
    """FI12: Währung des Bankkontos zu einer Zahlungsmittel-Währung — „beides“ bucht in EUR (der USD-Teil steht nur als Stand)."""
    return "EUR" if w == BEIDES else w
# FI11-Zusatz (Finn: „Finn“ stand zweimal in „Geld nach Person“): archivierte bzw. Test-IDs nicht als Person zeigen — dieselbe Liste wie der
# Kapital-Reiter (alte ID „Finn“ seit 21.10.2026 archiviert, Test-Login); das Frontend blendet sie nur aus, solange sie nichts haben
IDS_AUS = frozenset(K.KAPITAL_OHNE_CHIP)
KONTO_MARKE = "zahlungsmittel"     # bank_konten.angelegt_von eines hier angelegten Kontos
_GRUPPE_DA = {"ja": None}          # FI10: Spalte konto_gruppe vorhanden?
_ART_DA = {"ja": None}             # Spalte art vorhanden? (einmal geprüft, nur positiv gemerkt)
_PE_DA = {"ja": None}              # ZM1: Spalte payout_eingang vorhanden? (sql/2026-12-02_zm1_payout_eingang.sql; nur positiv gemerkt)


def _txt(v, n):
    s = str(v or "").strip()
    return s[:n] or None


def felder(body, neu):
    """REIN RECHNEND (Selbsttest): Felder für Anlegen/Ändern prüfen → (dict, fehler). neu=True: Name Pflicht, Währung Standard EUR.
    standard/aktiv/Verknüpfung gehen NICHT hier durch (eigene Wege mit Regeln)."""
    f = {}
    if "name" in body or neu:
        n = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()
        if not n:
            return None, "Name fehlt — z. B. „Revolut-Account“"
        if len(n) > 80:
            return None, "Name höchstens 80 Zeichen"
        f["name"] = n
    if "waehrung" in body or neu:
        w = str(body.get("waehrung") or ("USD" if neu else "EUR")).strip().upper()   # 05.12.2026: Basiswährung Dollar
        if w not in WAEHRUNGEN:
            return None, "Währung: " + ", ".join(WAEHRUNGEN)
        f["waehrung"] = w
    if "kennung" in body:
        f["kennung"] = _txt(body.get("kennung"), 120)
    if "notiz" in body:
        f["notiz"] = _txt(body.get("notiz"), 300)
    if "anbieter" in body:   # ZM-Erfassung 05.12.2026: Art (Revolut, Karte …) für die Übersicht je Kunde; leer = keine Angabe
        a = str(body.get("anbieter") or "").strip().lower() or None
        if a is not None and a not in ANBIETER:
            return None, "Art: " + ", ".join(ANBIETER)
        f["anbieter"] = a
    if "konto_gruppe" in body:   # FI10: gleicher Name bei derselben ID = ein Konto (EUR + USD …); leer = eigenes
        g = re.sub(r"\s+", " ", str(body.get("konto_gruppe") or "")).strip()
        if len(g) > 40:
            return None, "Konto-Gruppe höchstens 40 Zeichen"
        f["konto_gruppe"] = g or None
    return f, None


def gruppe_norm(g):
    """FI10: Vergleichsform der Konto-Gruppe (ohne Groß/Klein, Rand- und Mehrfach-Leerzeichen)."""
    return re.sub(r"\s+", " ", str(g or "")).strip().lower()


def standard_nachfolger(liste, ohne_id):
    """REIN RECHNEND (Selbsttest): wer wird Standard, wenn ohne_id wegfällt? Ältestes aktives der übrigen (created_at, dann id) | None."""
    rest = [z for z in liste if str(z.get("id")) != str(ohne_id) and z.get("aktiv") is not False]
    rest.sort(key=lambda z: (str(z.get("created_at") or ""), str(z.get("id"))))
    return str(rest[0]["id"]) if rest else None


def belegt(z, bank_anzahl, tx_anzahl):
    """REIN RECHNEND (Selbsttest): hat das Zahlungsmittel Buchungen? Eigene (transactions) oder die des verknüpften Bankkontos."""
    return (tx_anzahl.get(str(z.get("id"))) or 0) > 0 or (bool(z.get("bank_konto_id")) and (bank_anzahl.get(str(z["bank_konto_id"])) or 0) > 0)


def kennung_kurz(adresse):
    """Wallet-Adresse nur gekürzt anzeigen (0x12…abcd) — die volle steht in der Meta-Wallet-Ansicht."""
    a = str(adresse or "")
    return a if len(a) <= 12 else f"{a[:4]}…{a[-4:]}"


def art_von(z):
    """REIN RECHNEND (Selbsttest): Art eines Zahlungsmittels — Spalte art, sonst aus der Verknüpfung (Adresse → wallet, sonst konto)."""
    a = str((z or {}).get("art") or "").strip().lower()
    return a if a in ARTEN else ("wallet" if (z or {}).get("wallet_adresse") else "konto")


def art_pruefen(body):
    """REIN RECHNEND (Selbsttest): Art und Verknüpfung beim Anlegen → (art, fehler). Wallet nur mit Adresse; Konto nie mit Adresse.
    Ohne art (alter Tab) gilt die Verknüpfung."""
    a = str(body.get("art") or "").strip().lower() or ("wallet" if body.get("wallet_adresse") else "konto")
    if a not in ARTEN:
        return None, "Art: Wallet oder Konto"
    if a == "wallet" and not body.get("wallet_adresse"):
        return None, "Wallet braucht eine Adresse — erst die Wallet eintragen"
    if a == "konto" and body.get("wallet_adresse"):
        return None, "Ein Konto hat keine Wallet-Adresse"
    return a, None


def _art_da():
    """Gibt es die Spalte zahlungsmittel.art schon? Nur ein Ja wird gemerkt (nach dem Einspielen ohne Neustart erkannt)."""
    if _ART_DA["ja"]:
        return True
    try:
        K._sb("GET", "zahlungsmittel", {"select": "art", "limit": "1"})
        _ART_DA["ja"] = True
    except Exception:
        return False
    return True


def _gruppe_da():
    """FI10: gibt es zahlungsmittel.konto_gruppe? Nur ein Ja wird gemerkt."""
    if _GRUPPE_DA["ja"]:
        return True
    try:
        K._sb("GET", "zahlungsmittel", {"select": "konto_gruppe", "limit": "1"})
        _GRUPPE_DA["ja"] = True
    except Exception:
        return False
    return True


def _pe_da():
    """ZM1 (Finn 02.12.2026): gibt es zahlungsmittel.payout_eingang? Nur ein Ja wird gemerkt (nach dem Einspielen ohne Neustart erkannt)."""
    if _PE_DA["ja"]:
        return True
    try:
        K._sb("GET", "zahlungsmittel", {"select": "payout_eingang", "limit": "1"})
        _PE_DA["ja"] = True
    except Exception:
        return False
    return True


def _felder_sel():
    return FELDER + (",art" if _art_da() else "") + (",konto_gruppe" if _gruppe_da() else "") + (",payout_eingang" if _pe_da() else "")


def _payout_eingang_setzen(uid, zid):
    """ZM1: Payout-Eingang der ID auf zid — Reihenfolge wie _standard_setzen: erst alle anderen derselben ID false, dann dieses true (nur aktiv). Der Teil-Index
    zahlungsmittel_ein_payout_eingang hält „höchstens einer je ID“ auch bei zwei gleichzeitigen Aufrufen (der zweite scheitert, nie zwei)."""
    jetzt = datetime.now(timezone.utc).isoformat()
    K._sb("PATCH", "zahlungsmittel", {"user_id": f"eq.{uid}", "payout_eingang": "eq.true", "id": f"neq.{zid}"},
          body={"payout_eingang": False, "updated_at": jetzt}, prefer="return=minimal")
    return K._sb("PATCH", "zahlungsmittel", {"id": f"eq.{zid}", "aktiv": "eq.true"}, body={"payout_eingang": True, "updated_at": jetzt},
                 prefer="return=representation") or []


def kaeufe_rechnen(zeilen, stichtag=None):
    """REIN RECHNEND (Selbsttest), FI4: Konto-Käufe EINES Zahlungsmittels → {n, summe, waehrung, vorgemerkt, letzte[]}. summe/vorgemerkt positiv
    (Abfluss). vorgemerkt = Käufe NACH dem Stichtag (letzter Kontoauszug bzw. letzte Bank-Buchung des Kontos) — die stehen noch nicht in den
    Bank-Buchungen; ohne Stichtag (Konto ohne jede Bank-Buchung) zählen alle. Fremdwährungen zählen in n, aber nicht in summe (nur EUR)."""
    rows = sorted(zeilen or [], key=lambda t: (str(t.get("occurred_at") or ""), str(t.get("id") or "")), reverse=True)
    eur = [t for t in rows if str(t.get("currency") or "EUR").upper() == "EUR"]
    summe = round(sum(abs(K._num(t.get("amount"))) for t in eur), 2)
    vor = round(sum(abs(K._num(t.get("amount"))) for t in eur if not stichtag or str(t.get("occurred_at") or "")[:10] > str(stichtag)[:10]), 2)
    return {"n": len(rows), "summe": summe, "waehrung": "EUR", "vorgemerkt": vor, "stichtag": stichtag,
            "letzte": [{"datum": str(t.get("occurred_at") or "")[:10], "betrag": K._num(t.get("amount")), "waehrung": t.get("currency") or "EUR",
                        "konto": t.get("account_name") or "", "firma": t.get("account_firm") or ""} for t in rows[:8]]}


def _kauf_zeilen(ids):
    """Konto-Käufe (kind account_purchase) je Zahlungsmittel → {zm_id: [zeilen]}. Fehler → {} (Anzeige ohne Käufe, nie ein Abbruch)."""
    if not ids:
        return {}
    try:
        rows = A["_sb_all"]("transactions", {"select": "id,zahlungsmittel_id,amount,currency,occurred_at,created_at,account_name,account_firm",
                                             "kind": "eq.account_purchase", "zahlungsmittel_id": K._in(ids), "order": "id.asc"}) or []
    except Exception as e:
        print(f"[zm] ⚠️ Käufe: {type(e).__name__}", flush=True)
        return {}
    out = {}
    for r in rows:
        out.setdefault(str(r.get("zahlungsmittel_id")), []).append(r)
    return out


def _stichtage(konto_ids, bank=None):
    """Stichtag je Bankkonto = Datum der jüngsten Bank-Buchung aus Kontoauszug oder Sheet (quelle auszug/sheet). Review FI4: nicht das Ende eines
    nur gelesenen Auszugs (dessen Zeilen sind erst nach dem Übernehmen gebucht) und nicht Hand-Buchungen (Zahlung von/an HT decken keine Käufe ab).
    Ohne solche Buchung → kein Stichtag (alle Käufe vorgemerkt). bank bleibt als Parameter für alte Aufrufer."""
    out = {}
    if not konto_ids:
        return out
    try:
        for b in A["_sb_all"]("bank_buchungen", {"select": "id,konto_id,datum,quelle", "konto_id": K._in(konto_ids),
                                                 "quelle": "in.(auszug,sheet)", "order": "id.asc"}) or []:
            k, d = str(b.get("konto_id")), str(b.get("datum") or "")[:10]
            if d and (not out.get(k) or d > out[k]):
                out[k] = d
    except Exception as e:
        print(f"[zm] ⚠️ Stichtag: {type(e).__name__}", flush=True)
    return out


# ── FI9 (30.11.2026): Stichtag-Kontostand je Zahlungsmittel ──────────────────────────────────────────────────────────────────────
# Finn: „jeden einzelnen Kunden einmal fragen … wie viel Geld ganz genau gerade auf seinem Konto drauf ist. Dann ab diesem Datum jede einzelne
# Transaktion damit tracken.“ Es gilt der Stand mit dem jüngsten Stichtag (gleicher Tag: zuletzt gesetzt); ältere = Verlauf.
STAND_VERLAUF = 5
KAEUFE_AB_ALLE = "2026-12-18"   # Konto-Zahlungsmittel außer Revolut: Käufe NACH diesem Tag gehen vom Stand ab (Finn 18.12.2026)


def stand_aktiv(rows):
    """REIN RECHNEND: Stände EINES Zahlungsmittels → der geltende (jüngster Stichtag, dann jüngstes created_at) oder None."""
    rows = [r for r in rows or [] if r.get("stichtag")]
    return max(rows, key=lambda r: (str(r["stichtag"])[:10], str(r.get("created_at") or "")), default=None)


def stand_saldo(stand, buchungen, bank_stichtag, kaeufe_rows, eingaenge_rows, waehrung="EUR", kaeufe_ab=False):
    """REIN RECHNEND (Selbsttest), FI9: Saldo eines Zahlungsmittels ab seinem Stand = Stand + Bank-Buchungen NACH dem Stichtag (Sheet, Hand,
    übernommene Auszug-Zeilen) − vorgemerkte Käufe + vorgemerkte Payout-Eingänge. Vorgemerkt wie FI4/FI6, aber frühestens ab dem Stand:
    eff = max(Stand-Stichtag, jüngste Auszug-/Sheet-Buchung) — so zählt nichts doppelt. Vorgemerkt nur auf EUR-Zahlungsmitteln (wie bisher).
    Alles vor dem Stichtag zählt nicht (bleibt in den Listen sichtbar). → dict"""
    tag = str(stand["stichtag"])[:10]
    eff = max(tag, str(bank_stichtag or "")[:10])
    nach = [b for b in buchungen or [] if str(b.get("datum") or "")[:10] > tag]
    bank_ab = round(sum(K._num(b.get("betrag")) for b in nach), 2)
    k = kaeufe_rechnen(kaeufe_rows, eff)
    e = kaeufe_rechnen(eingaenge_rows, eff)
    w = str(waehrung or "EUR").upper()
    eur = w == "EUR"
    vk, ve = (k["vorgemerkt"], e["vorgemerkt"]) if eur else (0.0, 0.0)
    if not eur:
        # PAYOUT-EINGANG IN KONTOWÄHRUNG (Finn 11.12.2026: Mike Apex 2.000 $ auf Revolut abgehakt, Konto blieb bei 0 $): seit „alles in USD“
        # (06.12.) sind die Konten Dollar-Konten — angekommene Payouts in DERSELBEN Währung zählen ab dem Stichtag dazu.
        def _ab(rows):
            return round(sum(abs(K._num(t.get("amount"))) for t in rows or []
                             if str(t.get("currency") or "EUR").upper() == w and str(t.get("occurred_at") or "")[:10] > eff), 2)
        # Käufe NICHT (Finn 11.12.2026, nach einem Versuch am selben Tag: „die ganzen Accountsachen brauche ich nicht“ — 7 Konten standen im Minus).
        # Eingänge gibt es nur noch auf Revolut-Konten (Trigger pending_payouts_ziel_gutschrift) bzw. von Hand über payout-bank.
        ve = _ab(eingaenge_rows)
        # KÄUFE AUF REVOLUT ZÄHLEN WIEDER (Finn 18.12.2026, über Pascal: „bei mehreren IDs Accounts gekauft, Zahlungsmittel Revolut ausgewählt, und dann
        # wird die Revolut-Balance vom Accountkauf nicht abgezogen“ — Carsten 17./18.12. Tradeify, Mike 17.12. von Hand nachgetragen). Seit dem 11.12.
        # zog kein Dollar-Konto mehr Käufe ab (s. oben). Jetzt nur dort, wo auch die Payout-Gutschrift landet (kaeufe_ab = Revolut-Konto, wie der
        # Trigger pending_payouts_ziel_gutschrift): Käufe in Kontowährung NACH dem Stichtag gehen vom Stand ab. Alle anderen Konten (ether.fi, KAST,
        # Rise …) bleiben wie am 11.12. entschieden ohne Kauf-Abzug — dort wird nachgeladen, ohne dass Prophos es sieht.
        # JEDES KONTO-ZAHLUNGSMITTEL (Finn 18.12.2026, zweite Ansage: „dass in Zukunft immer die Werte stimmen, also wenn man Accounts kauft mit der
        # Zahlungsmethode, dass die dann auch der Zahlungsmethode abgebucht werden“): kaeufe_ab = True → alle Käufe nach dem Stichtag (Revolut,
        # rückwirkend); kaeufe_ab = 'JJJJ-MM-TT' → nur Käufe NACH diesem Tag (ether.fi, KAST, Rise … ab 19.12. — rückwirkend stünden sie wieder im
        # Minus, weil dort bis heute ohne Buchung nachgeladen wurde).
        # KAUF AM STICHTAG NACH DEM STAND (Marc 10.12.2026: Stand 0 $ um 20:18 gesetzt, 3 Topstep-Käufe um 20:19 → zählten nie): ein Kauf am Tag
        # des Stands zählt, wenn er NACH dem Setzen des Stands angelegt wurde. Davor angelegte stecken im Stand (Mike 17.12.: 5 Käufe, dann 584 $).
        if kaeufe_ab:
            grenze = eff if kaeufe_ab is True else max(eff, str(kaeufe_ab)[:10])
            st_um = str(stand.get("created_at") or "")
            def _zaehlt(t):
                d = str(t.get("occurred_at") or "")[:10]
                if d > grenze:
                    return True
                return bool(d == tag == grenze and st_um and str(t.get("created_at") or "") > st_um)
            vk = round(sum(abs(K._num(t.get("amount"))) for t in kaeufe_rows or []
                           if str(t.get("currency") or "EUR").upper() == w and _zaehlt(t)), 2)
    return {"saldo": round(K._num(stand.get("betrag")) + bank_ab - vk + ve, 2), "stand": round(K._num(stand.get("betrag")), 2), "stichtag": tag,
            "bank_ab": bank_ab, "n_ab": len(nach), "vorgemerkt_kaeufe": vk, "vorgemerkt_eingaenge": ve, "ab": eff, "kaeufe": k, "eingaenge": e}


def start_stand(konto, zm_waehrung=None):
    """REIN RECHNEND (Selbsttest), FI12-Nachtrag 4 (Finn: „das mit ‚Stand fehlt‘ kannst du weglassen“ — Konten mit Startsaldo beim Anlegen zählen):
    Bankkonto-Kopf {start_saldo, waehrung, created_at} → ein gedachter Stand {betrag, waehrung, stichtag, aus_start: True}. Stichtag = Tag VOR dem
    Anlegen (Dubai), damit Buchungen ab dem Anlege-Tag mitzählen; nichts wird geschrieben. Ohne created_at → None."""
    roh = str(konto.get("created_at") or "")
    try:
        t = datetime.fromisoformat(roh.replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    tag = (t.astimezone(timezone(timedelta(hours=4))).date() - timedelta(days=1)).isoformat()
    w = str(konto.get("waehrung") or "").upper() or bank_waehrung(str(zm_waehrung or "EUR").upper())
    return {"id": None, "betrag": round(K._num(konto.get("start_saldo")), 2), "waehrung": w, "stichtag": tag, "notiz": "Startsaldo beim Anlegen",
            "created_at": roh, "aus_start": True}


def kurs_heute():
    """FI12: Tageskurs {fx: € je $, quelle, stand} — EZB-Referenzkurs (kapital_app.tageskurs, stündlich gemerkt, Rückfall Prophos-Einstellung)."""
    try:
        return K.tageskurs()
    except Exception as e:
        print(f"[zm] ⚠️ Kurs: {type(e).__name__}", flush=True)
        return {"fx": 0.85, "quelle": "Standard 0,85", "stand": None}


def buchungs_liste(bank, kaeufe, payouts, w_konto="EUR"):
    """REIN RECHNEND (Selbsttest), FI12: alle Bewegungen eines Zahlungsmittels für das Konto-Detail, neueste oben → [{id, quelle_id, datum, typ
    kauf|payout|hand|umbuchung|auszug|sheet, text, sub, betrag ±, waehrung, loeschbar}]. bank = bank_buchungen des Bankkontos, kaeufe = transactions
    (account_purchase/manual) mit diesem zahlungsmittel_id, payouts = angekommene pending_payouts mit bank_zahlungsmittel_id."""
    out = []
    for b in bank or []:
        art, q = str(b.get("art") or ""), str(b.get("quelle") or "hand")
        typ = "umbuchung" if art == "Umbuchung" else ("auszug" if q == "auszug" else "sheet" if q == "sheet" else "hand")
        out.append({"id": "b:" + str(b["id"]), "buchung_id": str(b["id"]), "datum": str(b.get("datum") or "")[:10], "typ": typ,
                    "text": b.get("text") or art, "sub": art if typ != "umbuchung" else "Umbuchung", "betrag": round(K._num(b.get("betrag")), 2),
                    "waehrung": w_konto, "loeschbar": q == "hand", "umbuchung_id": b.get("umbuchung_id")})
    for t in kaeufe or []:
        kauf = t.get("kind") == "account_purchase"
        b = round(K._num(t.get("amount")), 2)
        out.append({"id": "t:" + str(t["id"]), "datum": str(t.get("occurred_at") or "")[:10], "typ": "kauf" if kauf else "hand",
                    "text": t.get("account_firm") or t.get("notes") or ("Kauf" if kauf else "Transaktion"), "sub": t.get("account_name") or "",
                    "betrag": -abs(b) if kauf else b, "waehrung": t.get("currency") or "EUR", "loeschbar": False})
    for p in payouts or []:
        out.append({"id": "p:" + str(p["id"]), "datum": str(p.get("bank_angekommen_at") or "")[:10], "typ": "payout",
                    "text": p.get("account_firm") or "Payout", "sub": p.get("account_name") or "", "betrag": abs(round(K._num(p.get("amount")), 2)),
                    "waehrung": p.get("currency") or "EUR", "loeschbar": False})
    return sorted([x for x in out if x["datum"]], key=lambda x: (x["datum"], x["id"]), reverse=True)


def im_saldo_markieren(liste, stand, bank_stichtag, waehrung, kaeufe_ab, kauf_um, ext_zaehlt=True):
    """REIN RECHNEND (Selbsttest), Kasse-Verlauf (Finn 25.12.2026: „alle Transaktionen mit dem Kontostand vor der Transaktion, nach der Transaktion“):
    markiert an jeder Zeile der Buchungs-Liste EINES Kontos, ob sie im Stand-Saldo steckt (im_saldo True/False) — exakt dieselben Regeln wie
    stand_saldo, damit Stand + Summe der markierten Zeilen = die Zahl auf der Kachel. kauf_um = {transactions.id: created_at} (Kauf am Stichtag
    NACH dem Setzen des Stands zählt). Zeilen-Arten über das id-Präfix: b: Bank, t: Kauf/Hand-Transaktion, p: Payout, x: extern. → (liste, summe)"""
    tag = str(stand["stichtag"])[:10]
    eff = max(tag, str(bank_stichtag or "")[:10])
    w = str(waehrung or "EUR").upper()
    eur = w == "EUR"
    st_um = str(stand.get("created_at") or "")
    grenze = None if (eur or not kaeufe_ab) else (eff if kaeufe_ab is True else max(eff, str(kaeufe_ab)[:10]))
    summe = 0.0
    for e in liste or []:
        eid, d, ew = str(e.get("id") or ""), str(e.get("datum") or "")[:10], str(e.get("waehrung") or "EUR").upper()
        drin = False
        if eid.startswith("b:"):
            drin = d > tag
        elif eid.startswith("x:"):
            drin = bool(ext_zaehlt) and d > tag
        elif eid.startswith("p:"):
            drin = ew == w and d > eff
        elif eid.startswith("t:") and e.get("typ") == "kauf":
            if eur:
                drin = ew == "EUR" and d > eff
            elif grenze is not None and ew == w:
                drin = d > grenze or bool(d == tag == grenze and st_um and str((kauf_um or {}).get(eid[2:]) or "") > st_um)
        e["im_saldo"] = drin
        if drin:
            summe += K._num(e.get("betrag"))
    return liste, round(summe, 2)


def _staende(zm_ids):
    """{zm_id: [stände, neuester zuerst]} und ob die Tabelle da ist (SQL FI9) — Fehler → ({}, False)."""
    if not zm_ids:
        return {}, True
    try:
        rows = A["_sb_all"]("zahlungsmittel_stand", {"select": "id,zahlungsmittel_id,betrag,waehrung,stichtag,notiz,created_at",
                                                     "zahlungsmittel_id": K._in(zm_ids), "order": "id.asc"}) or []
    except Exception:
        return {}, False
    out = {}
    for r in rows:
        out.setdefault(str(r["zahlungsmittel_id"]), []).append(r)
    for k in out:
        out[k].sort(key=lambda r: (str(r["stichtag"])[:10], str(r.get("created_at") or "")), reverse=True)
    return out, True


def _buch_je_konto(konto_ids):
    """Bank-Buchungen (datum, betrag) je Konto für die Stand-Rechnung. Gegenblick FI9: Lesefehler gehen nach oben (GET → 502) — nie still einen
    Stand-Saldo ohne Bank-Buchungen als gültige Zahl zeigen."""
    if not konto_ids:
        return {}
    rows = A["_sb_all"]("bank_buchungen", {"select": "id,konto_id,datum,betrag", "konto_id": K._in(konto_ids), "order": "id.asc"}) or []
    out = {}
    for b in rows:
        out.setdefault(str(b["konto_id"]), []).append(b)
    return out


def extern_ab(rows, stichtag):
    """REIN RECHNEND (Selbsttest), Externe Buchung (Finn 07.12.2026): externe Buchungen EINES Zahlungsmittels NACH dem Stichtag → (summe ±, anzahl).
    Wie die Bank-Buchungen im Stand-Saldo: alles bis einschließlich Stichtag steckt schon im Stand."""
    tag = str(stichtag or "")[:10]
    nach = [r for r in rows or [] if str(r.get("datum") or "")[:10] > tag]
    return round(sum(K._num(r.get("betrag")) for r in nach), 2), len(nach)


def _extern_je(zm_ids):
    """Externe Buchungen (sql/2026-12-07_zm_extern_buchung.sql) je Zahlungsmittel → {zm_id: [zeilen]}. Tabelle fehlt / Fehler → {} (Saldo wie
    bisher, nie ein Abbruch der Übersicht)."""
    if not zm_ids:
        return {}
    try:
        rows = A["_sb_all"]("zm_extern_buchung", {"select": "id,zahlungsmittel_id,datum,betrag,waehrung,gegenpartei,notiz,created_at",
                                                  "zahlungsmittel_id": K._in(zm_ids), "order": "datum.desc,created_at.desc"}) or []
    except Exception as e:
        print(f"[zm] ⚠️ externe Buchungen: {type(e).__name__}", flush=True)
        return {}
    out = {}
    for r in rows:
        out.setdefault(str(r["zahlungsmittel_id"]), []).append(r)
    return out


def transfer_ab(rows, zid, stichtag):
    """REIN RECHNEND: Transfers EINES Zahlungsmittels nach dem Stichtag → (summe ±, anzahl). Raus = −betrag, rein = +betrag_an (07.12.2026)."""
    tag, summe, n = str(stichtag or "")[:10], 0.0, 0
    for r in rows or []:
        if str(r.get("datum") or "")[:10] <= tag:
            continue
        if str(r.get("von_zm")) == zid:
            summe -= K._num(r.get("betrag")); n += 1
        if str(r.get("nach_zm")) == zid:
            summe += K._num(r.get("betrag_an")); n += 1
    return round(summe, 2), n


def _transfers_je(zm_ids):
    """Transfers (zm_transfer) je beteiligtem Zahlungsmittel → {zm_id: [zeilen]}. Tabelle fehlt / Fehler → {} (nie ein Abbruch der Übersicht)."""
    if not zm_ids or not _transfer_da():
        return {}
    try:
        ids = K._in(zm_ids)[3:]   # "in.(…)" → "(…)"
        rows = A["_sb_all"]("zm_transfer", {"select": "id,von_zm,nach_zm,datum,betrag,betrag_an",
                                             "or": f"(von_zm.in.{ids},nach_zm.in.{ids})", "order": "id.asc"}) or []
    except Exception as e:
        print(f"[zm] ⚠️ Transfers: {type(e).__name__}", flush=True)
        return {}
    out = {}
    for r in rows:
        for k in {str(r.get("von_zm")), str(r.get("nach_zm"))}:
            out.setdefault(k, []).append(r)
    return out


def extern_zaehlt(z):
    """Zählt eine externe Buchung im Saldo? Konto und Wallet mit Stand von Hand (Firmen-Binance) ja; Wallet mit Live-Stand von der Chain nein —
    die Chain zeigt die Zahlung schon (nur zur Info, nie doppelt)."""
    return art_von(z) != "wallet" or bool(z.get("firma_konto"))


PAYOUT_UNTERWEGS_TAGE = 21   # FI6 (Standard): erhaltene Bank-Payouts der letzten 21 Tage ohne Eingang gelten als „unterwegs“ — ältere als längst da
PAYOUT_DA_ZEIGEN_TAGE = 30   # angekommene Payouts so lange in der Liste zeigen


def payout_liste(rows, wege, heute):
    """REIN RECHNEND (Selbsttest), FI6: Payouts für das ID-Detail → [{id, user_id, firma, konto, betrag, waehrung, erhalten_am, angekommen_am,
    zahlungsmittel_id, status: unterwegs|da}]. Nur Firmen mit Auszahlungsweg 'bank' (wege = {firma: weg}), nur erhaltene (status received);
    unterwegs = ohne Eingang und höchstens PAYOUT_UNTERWEGS_TAGE alt, da = Eingang in den letzten PAYOUT_DA_ZEIGEN_TAGE."""
    from datetime import date
    h = date.fromisoformat(str(heute)[:10])
    out = []
    for p in rows or []:
        if (wege or {}).get(str(p.get("account_firm") or "").strip()) != "bank" or p.get("status") != "received":
            continue
        erh, da = str(p.get("received_at") or "")[:10], str(p.get("bank_angekommen_at") or "")[:10]
        try:
            alt_erh = (h - date.fromisoformat(erh)).days if erh else 999
            alt_da = (h - date.fromisoformat(da)).days if da else None
        except ValueError:
            continue
        if da and alt_da is not None and alt_da <= PAYOUT_DA_ZEIGEN_TAGE:
            st = "da"
        elif not da and alt_erh <= PAYOUT_UNTERWEGS_TAGE:
            st = "unterwegs"
        else:
            continue
        out.append({"id": str(p.get("id")), "user_id": str(p.get("user_id")), "firma": p.get("account_firm") or "", "konto": p.get("account_name") or "",
                    "betrag": abs(K._num(p.get("amount"))), "waehrung": p.get("currency") or "EUR", "erhalten_am": erh or None,
                    "angekommen_am": da or None, "zahlungsmittel_id": str(p.get("bank_zahlungsmittel_id") or "") or None, "status": st})
    out.sort(key=lambda x: x["angekommen_am"] or x["erhalten_am"] or "", reverse=True)   # neueste zuerst …
    out.sort(key=lambda x: x["status"] != "unterwegs")                                   # … und unterwegs oben (stabil)
    return out


def _payout_wege():
    """{firma: weg} aus payout_wege; Tabelle fehlt (SQL FI6 nicht eingespielt) → {} (dann gibt es den Schritt nicht)."""
    try:
        return {str(r.get("firma") or "").strip(): r.get("weg") for r in (K._sb("GET", "payout_wege", {"select": "firma,weg"}) or [])}
    except Exception:
        return {}


def _payouts_der_ids(uids, wege):
    """Erhaltene Payouts dieser IDs (pending_payouts): alle der Bank-Firmen (Schritt „auf der Bank angekommen“) UND jeder, der schon einem Konto
    gutgeschrieben ist (bank_zahlungsmittel_id), egal welche Firma. Vorfall 17.12.2026 (Chris Lucid 2.650 $ → Revolut): der Trigger hatte gebucht, der Saldo
    blieb bei 15 $, weil hier nur Apex/Topstep (payout_wege) gelesen wurden. payout_liste filtert weiter selbst auf 'bank'. Fehler/Spalten fehlen → []."""
    if not uids:
        return []
    bank_firmen = [f for f, w in (wege or {}).items() if w == "bank"]
    wahl = (["account_firm.in.(" + ",".join('"' + f.replace('"', '') + '"' for f in bank_firmen) + ")"] if bank_firmen else []) + ["bank_zahlungsmittel_id.not.is.null"]
    try:
        return A["_sb_all"]("pending_payouts", {"select": "id,user_id,account_firm,account_name,amount,currency,status,received_at,received_tx_id,"
                                                          "bank_angekommen_at,bank_zahlungsmittel_id",
                                                "user_id": K._in(uids), "status": "eq.received",
                                                "or": "(" + ",".join(wahl) + ")",
                                                "order": "id.asc"}) or []
    except Exception as e:
        print(f"[zm] ⚠️ Payouts: {type(e).__name__}", flush=True)
        return []


def firma_norm(f):
    """REIN RECHNEND (Selbsttest), FI7: Firmenname zum Vergleichen — wie der Trigger lower(btrim(firma))."""
    return str(f or "").strip().lower()


def _firmen_std(uids, tabelle="zahlungsmittel_firma"):
    """zahlungsmittel_firma der IDs — Tabelle fehlt (SQL FI7 nicht eingespielt) → [] (dann gibt es den Bereich nicht).
    tabelle="zahlungsmittel_firma_payout" (ZM live 06.12.2026): „Payout an“ je ID × Firma, gleicher Aufbau (sql/2026-12-06_zahlungsmittel_firma_payout.sql)."""
    if not uids:
        return []
    try:
        return A["_sb_all"](tabelle, {"select": "user_id,firma,zahlungsmittel_id", "user_id": K._in(uids), "order": "user_id.asc,firma.asc"}) or []
    except Exception:
        return []


def _tx_anzahl(ids):
    """Buchungen je Zahlungsmittel aus transactions. Fehlt die Spalte noch (SQL nicht eingespielt) → {} und ok=False."""
    if not ids:
        return {}, True
    try:
        rows = A["_sb_all"]("transactions", {"select": "id,zahlungsmittel_id", "zahlungsmittel_id": K._in(ids), "order": "id.asc"}) or []
    except Exception as e:
        print(f"[zm] ⚠️ transactions: {type(e).__name__}", flush=True)
        return {}, False
    out = {}
    for r in rows:
        k = str(r.get("zahlungsmittel_id"))
        out[k] = out.get(k, 0) + 1
    return out, True


def _bank_daten(konto_ids):
    """Bankkonto-Verknüpfungen: {konto_id: {saldo, anzahl, letzte, bank, zweck, waehrung}} — Saldo wie /admin/bank (bank_app.saldo_rechnen)."""
    if not konto_ids:
        return {}
    konten = A["_sb_all"]("bank_konten", {"select": "id,start_saldo,bank,zweck,waehrung,angelegt_von", "id": K._in(konto_ids), "order": "id.asc"}) or []
    buch = A["_sb_all"]("bank_buchungen", {"select": "id,konto_id,datum,betrag", "konto_id": K._in(konto_ids), "order": "id.asc"}) or []
    s = B.saldo_rechnen(konten, buch)
    az = bank_auszug.letzte_je_konto(konto_ids)   # FI8: „zuletzt abgeglichen bis“ je Konto (Finanzen-Übersicht)
    return {str(k["id"]): dict(s.get(str(k["id"])) or {}, bank=k.get("bank"), zweck=k.get("zweck"), waehrung=k.get("waehrung"),
                                 von_zm=k.get("angelegt_von") == KONTO_MARKE, auszug=az.get(str(k["id"]))) for k in konten}


def _wallet_saldo(paare):
    """Wallet-Verknüpfungen: {(uid, adresse): {usdt, stand}} aus dem jüngsten Tages-Schnappschuss je Chain der letzten 14 Tage (wie die
    Meta-Wallet-Ansicht). Nur Wallets DES Besitzers (Review FI2: dieselbe Adresse auf einer anderen Chain bei einer anderen ID zählte sonst mit)."""
    if not paare:
        return {}
    ws = A["_sb_all"]("id_wallets", {"select": "id,address,person_uid", "person_uid": K._in({u for u, _ in paare}), "order": "id.asc"}) or []
    zu = {}
    for w in ws:
        p = (str(w.get("person_uid")), str(w.get("address") or "").strip().lower())
        if p in paare:
            zu[str(w["id"])] = p
    if not zu:
        return {}
    ab = (datetime.now(timezone.utc) - timedelta(days=14)).date().isoformat()
    snaps = A["_sb_all"]("wallet_snapshots", {"select": "wallet_id,day,usdt", "wallet_id": K._in(zu), "day": f"gte.{ab}",
                                              "order": "day.asc,wallet_id.asc"}) or []
    letzte = {}
    for s in snaps:
        letzte[str(s["wallet_id"])] = (str(s.get("day") or ""), K._num(s.get("usdt")))
    out = {}
    for wid, (tag, usdt) in letzte.items():
        a = zu[wid]
        o = out.setdefault(a, {"usdt": 0.0, "stand": ""})
        o["usdt"] = round(o["usdt"] + usdt, 2)
        o["stand"] = max(o["stand"], tag)
    return out


def _zm_erlaubt(zid, erlaubt):
    """→ Zahlungsmittel-Zeile, wenn es einer ID in einer erlaubten Gruppe gehört; sonst None."""
    rows = K._sb("GET", "zahlungsmittel", {"select": _felder_sel(), "id": f"eq.{zid}"}) or []
    if not rows:
        return None
    return rows[0] if K._darf(erlaubt, B._uid_gruppe(rows[0]["user_id"])) else None


def _liste_der_id(uid):
    return K._sb("GET", "zahlungsmittel", {"select": _felder_sel(), "user_id": f"eq.{uid}", "order": "created_at.asc,id.asc"}) or []


def _standard_setzen(uid, zid):
    """Standard der ID auf zid. FI4 (Prüfer-Hinweis FI2): atomar über die RPC zahlungsmittel_standard_setzen (eine Transaktion,
    sql/2026-11-30_fi4_kauf_zahlungsmittel.sql). Fehlt die Funktion noch (SQL nicht eingespielt), der alte Weg in zwei Schritten:
    erst alle anderen der ID ab, dann dieses an — umgekehrt scheiterte es am Index „ein Standard je ID“."""
    if zid:
        try:
            K._sb("POST", "rpc/zahlungsmittel_standard_setzen", body={"p_id": str(zid)})
            return
        except Exception as e:
            print(f"[zm] Standard per RPC nicht möglich ({type(e).__name__}) — zwei Schritte", flush=True)
    jetzt = datetime.now(timezone.utc).isoformat()
    K._sb("PATCH", "zahlungsmittel", {"user_id": f"eq.{uid}", "standard": "eq.true", "id": f"neq.{zid}"},
          body={"standard": False, "updated_at": jetzt}, prefer="return=minimal")
    if zid:
        K._sb("PATCH", "zahlungsmittel", {"id": f"eq.{zid}", "aktiv": "eq.true"}, body={"standard": True, "updated_at": jetzt},
              prefer="return=minimal")


def _verknuepfung(body, uid):
    """bank_konto_id / wallet_adresse aus dem Body prüfen: muss zur selben ID gehören. → (dict, fehler)."""
    f = {}
    if body.get("bank_konto_id"):
        kid = K._uuid(body.get("bank_konto_id"))
        rows = (K._sb("GET", "bank_konten", {"select": "id,user_id", "id": f"eq.{kid}"}) or []) if kid else []
        if not rows or str(rows[0]["user_id"]) != str(uid):
            return None, "Bankkonto gehört nicht zu dieser ID"
        f["bank_konto_id"] = kid
    if body.get("wallet_adresse"):
        a = str(body.get("wallet_adresse") or "").strip().lower()
        rows = K._sb("GET", "id_wallets", {"select": "id,address", "person_uid": f"eq.{uid}"}) or []
        if not any(str(w.get("address") or "").strip().lower() == a for w in rows):
            return None, "Wallet gehört nicht zu dieser ID"
        f["wallet_adresse"] = a
    if len(f) > 1:
        return None, "entweder Bankkonto oder Wallet verknüpfen, nicht beides"
    return f, None


def _firmen_daten(uids):
    """FI7: Firmen-Standards je ID ({uid: [{firma, zahlungsmittel_id}]}) + die Firmen, die die ID hat ({uid: [firma]}, aus accounts) — für den
    Bereich „Standard je Firma“. Ohne Tabelle: firmen_std_da false (Bereich bleibt weg)."""
    try:
        K._sb("GET", "zahlungsmittel_firma", {"select": "firma", "limit": "1"})
        da = True
    except Exception:
        return {"firmen_std_da": False, "firmen_std": {}, "firmen": {}}
    std = {}
    for r in _firmen_std(uids):
        std.setdefault(str(r["user_id"]), []).append({"firma": r.get("firma"), "zahlungsmittel_id": str(r.get("zahlungsmittel_id"))})
    firmen = {}
    try:
        for a in A["_sb_all"]("accounts", {"select": "id,user_id,firm", "user_id": K._in(uids), "order": "id.asc"}) or [] if uids else []:
            f = str(a.get("firm") or "").strip()
            if f:
                firmen.setdefault(str(a["user_id"]), {})[firma_norm(f)] = f
    except Exception as e:
        print(f"[zm] ⚠️ Firmen: {type(e).__name__}", flush=True)
    # ZM live (Finn 06.12.2026): „Payout an“ je Firma (eigene Tabelle) und die für die ID freigeschalteten Prop-Firmen aus der Sperr-Matrix
    # ID × Firma (Vorrat/Nachkauf) — Firmen = vorrat_ziele, Zelle fehlt = Standard-Status der Einstellung (wie /admin/vorrat), gesperrt = nicht drin
    payout = {}
    for r in _firmen_std(uids, "zahlungsmittel_firma_payout"):
        payout.setdefault(str(r["user_id"]), []).append({"firma": r.get("firma"), "zahlungsmittel_id": str(r.get("zahlungsmittel_id"))})
    frei = {}
    try:
        alle = sorted({str(r.get("firma") or "").strip() for r in (A["_sb_all"]("vorrat_ziele", {"select": "firma", "order": "firma.asc"}) or [])} - {""}, key=str.lower)
        ein = (K._sb("GET", "vorrat_einstellung", {"select": "standard_status", "id": "eq.1"}) or [{}])[0]
        standard = ein.get("standard_status") if ein.get("standard_status") in ("frei", "gesperrt") else "frei"
        mx = {(str(r["user_id"]), str(r.get("firma") or "").strip()): r.get("status")
              for r in (A["_sb_all"]("vorrat_matrix", {"select": "user_id,firma,status", "user_id": K._in(uids), "order": "user_id.asc,firma.asc"}) or [] if uids else [])}
        for u in uids:
            frei[u] = [{"firma": f, "status": mx.get((u, f)) or standard} for f in alle if (mx.get((u, f)) or standard) != "gesperrt"]
    except Exception as e:
        print(f"[zm] ⚠️ Sperr-Matrix: {type(e).__name__}", flush=True)
        frei = None
    return {"firmen_std_da": da, "firmen_std": std, "firmen": {u: sorted(v.values(), key=str.lower) for u, v in firmen.items()},
            "firmen_payout": payout, "firmen_frei": frei}


# ── FI14 TRANSFER (Finn 30.11.2026: „Wenn ich Geld von Revolut auf sein OKX schicke … so und so viel Euro wurden geschickt, und so und so viel
# Dollar kam raus“) — sql/2026-11-30_fi14_transfer.sql. Konto-Seiten buchen eine Umbuchungs-Zeile, Wallet-Seiten buchen NICHTS: deren Stand kommt live
# von der Chain, der Transfer ist dort schon drin, sobald er on-chain ankommt (sonst zählte er doppelt). Die Wallet-Seite wird nur einer wallet_tx-Zeile
# zugeordnet (Anzeige „Transfer von …“ an der on-chain-Bewegung).
DOLLAR = ("USD", "USDT", "USDC", "USDT0", "USDC.E")
_TRANSFER_DA = {"ja": None}


def in_eur(betrag, waehrung, fx):
    """REIN RECHNEND (Selbsttest): Betrag in € — EUR 1:1, Dollar und Dollar-Stables (USDT/USDC) × fx (€ je $), sonst None."""
    w = str(waehrung or "").upper()
    if w == "EUR":
        return round(float(betrag), 2)
    if w in DOLLAR:
        return round(float(betrag) * float(fx), 2)
    return None


def ankunft_vorschlag(betrag, w_von, w_an, fx):
    """REIN RECHNEND (Selbsttest): was beim Ziel ankommt, wenn nichts eingetragen ist — gleiche Klasse 1:1 (EUR→EUR, USD↔USDT↔USDC), sonst zum
    EZB-Kurs (fx = € je $). Unbekannte Währung → None (muss eingetragen werden)."""
    a, b = str(w_von or "").upper(), str(w_an or "").upper()
    if a == b or (a in DOLLAR and b in DOLLAR):
        return round(float(betrag), 2)
    if a == "EUR" and b in DOLLAR and fx:
        return round(float(betrag) / float(fx), 2)
    if a in DOLLAR and b == "EUR":
        return round(float(betrag) * float(fx), 2)
    return None


def transfer_gebuehr(betrag, w_von, betrag_an, w_an, fx):
    """REIN RECHNEND (Selbsttest): Gebühr/Kursdifferenz in € = gesendet in € − angekommen in € (None, wenn eine Seite nicht in € rechenbar ist)."""
    a, b = in_eur(betrag, w_von, fx), in_eur(betrag_an, w_an, fx)
    return None if a is None or b is None else round(a - b, 2)


def transfer_zuordnen(txs, richtung, betrag, datum, belegt=()):
    """REIN RECHNEND (Selbsttest): passende on-chain-Bewegung (wallet_tx) für eine Wallet-Seite → tx_key | None. richtung 'rein'|'raus', Betrag
    in Dollar-Stables höchstens 2 % bzw. 1 $ daneben, Tag höchstens 3 Tage vom Transfer-Tag, schon zugeordnete (belegt) nie doppelt; nächster gewinnt."""
    try:
        t0 = datetime.fromisoformat(str(datum)[:10])
    except ValueError:
        return None
    best, best_wert = None, None
    for t in txs or []:
        if t.get("dir") != richtung or str(t.get("sym") or "").upper() not in DOLLAR or t.get("tx_key") in belegt:
            continue
        try:
            tag = datetime.fromisoformat(str(t.get("ts") or "")[:10])
        except ValueError:
            continue
        abst_tage = abs((tag - t0).days)
        diff = abs(K._num(t.get("amount")) - float(betrag))
        if abst_tage > 3 or diff > max(1.0, float(betrag) * 0.02):
            continue
        wert = (abst_tage, diff)
        if best_wert is None or wert < best_wert:
            best, best_wert = t.get("tx_key"), wert
    return best


def _de(x):
    """2 Nachkommastellen im deutschen Format (1.234,50)."""
    return f"{float(x):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def transfer_text(t, zid, namen):
    """REIN RECHNEND (Selbsttest): (Haupttext, Unterzeile) eines Transfers aus Sicht von zid — „an Chris_OKX“ / „von Revolut“ und
    „gesendet 1.000,00 EUR → angekommen 1.150,00 USDT · Differenz 12,00 €“."""
    raus = str(t.get("von_zm")) == str(zid)
    gegen = namen.get(str(t.get("nach_zm") if raus else t.get("von_zm"))) or "Zahlungsmittel"
    sub = f"gesendet {_de(t.get('betrag'))} {t.get('waehrung')} → angekommen {_de(t.get('betrag_an'))} {t.get('waehrung_an')}"
    if t.get("gebuehr_eur") is not None:
        sub += f" · Differenz {_de(t.get('gebuehr_eur'))} €"
    if t.get("notiz"):
        sub += f" · {t.get('notiz')}"
    return (("an " if raus else "von ") + gegen), sub


def konto_transfers_markieren(liste, transfers, zid, namen):
    """REIN RECHNEND (Selbsttest): Umbuchungs-Zeilen eines Kontos, die zu einem Transfer gehören (umbuchung_id = Transfer-id), werden typ 'transfer'
    mit Gegenseite und gesendet/angekommen; Löschen über den Transfer (transfer_id)."""
    tmap = {str(t["id"]): t for t in transfers or []}
    for e in liste:
        t = tmap.get(str(e.get("umbuchung_id") or ""))
        if t:
            e["typ"], e["transfer_id"], e["loeschbar"] = "transfer", str(t["id"]), True
            e["text"], e["sub"] = transfer_text(t, zid, namen)
    return liste


def wallet_liste(txs, transfers, zid, namen):
    """REIN RECHNEND (Selbsttest): Bewegungen einer Wallet = on-chain-Zeilen (wallet_tx, zählen im Live-Stand) + Transfers. Ein Transfer, der einer
    on-chain-Zeile zugeordnet ist (gespeichert oder gefunden), steht AN dieser Zeile (typ 'transfer', keine eigene Zeile — sonst doppelt). Ohne
    on-chain-Treffer eine eigene Zeile mit zaehlt False („noch nicht on-chain gesehen“), die nie in einen Saldo rechnet."""
    out = []
    zu = {}
    da = {x.get("tx_key") for x in txs or []}
    gespeichert = lambda t: t.get("wallet_tx_von") if str(t.get("von_zm")) == str(zid) else t.get("wallet_tx_nach")
    # Gegenblick FI14: gespeicherte Zuordnungen zuerst belegen — eine Suche darf einem späteren Transfer seine on-chain-Zeile nicht wegnehmen
    belegt = {gespeichert(t) for t in transfers or [] if gespeichert(t)}
    for t in transfers or []:
        raus = str(t.get("von_zm")) == str(zid)
        key = gespeichert(t)
        betrag = K._num(t.get("betrag") if raus else t.get("betrag_an"))
        if key and key not in da:
            key = None   # on-chain-Zeile nicht geladen (älter als die Liste) → eigene Zeile, damit der Transfer sichtbar + löschbar bleibt
        elif not key:
            key = transfer_zuordnen(txs, "raus" if raus else "rein", betrag, t.get("datum"), belegt)
        if key and key not in zu:
            belegt.add(key)
            zu[key] = t
        else:
            text, sub = transfer_text(t, zid, namen)
            out.append({"id": "z:" + str(t["id"]), "datum": str(t.get("datum") or "")[:10], "typ": "transfer", "text": text,
                        "sub": sub + " · noch nicht on-chain gesehen", "betrag": round(-betrag if raus else betrag, 2),
                        "waehrung": t.get("waehrung") if raus else t.get("waehrung_an"), "loeschbar": True, "transfer_id": str(t["id"]), "zaehlt": False})
    for x in txs or []:
        b = round(K._num(x.get("amount")), 2)
        e = {"id": "w:" + str(x.get("tx_key")), "datum": str(x.get("ts") or "")[:10], "zeit": x.get("ts"), "typ": "chain",
             "text": x.get("kommentar") or x.get("kategorie") or ("Eingang" if x.get("dir") == "rein" else "Ausgang"),
             "sub": " · ".join(v for v in (str(x.get("chain") or "").upper(), x.get("kategorie") if x.get("kommentar") else None) if v),
             "betrag": b if x.get("dir") == "rein" else -b, "waehrung": x.get("sym") or "USDT", "loeschbar": False, "hash": x.get("hash"),
             "chain": x.get("chain")}
        t = zu.get(x.get("tx_key"))
        if t:
            e["typ"], e["transfer_id"], e["loeschbar"] = "transfer", str(t["id"]), True
            e["text"], e["sub"] = transfer_text(t, zid, namen)
        out.append(e)
    return sorted([x for x in out if x["datum"]], key=lambda x: (x["datum"], str(x.get("zeit") or ""), x["id"]), reverse=True)


def _transfer_da():
    """Gibt es die Tabelle zm_transfer (SQL FI14)? Nur ein Ja wird gemerkt."""
    if _TRANSFER_DA["ja"]:
        return True
    try:
        K._sb("GET", "zm_transfer", {"select": "id", "limit": "1"})
        _TRANSFER_DA["ja"] = True
    except Exception:
        return False
    return True


def _wallet_txs(z, limit=400):
    """on-chain-Bewegungen (wallet_tx) der Wallet-Adresse dieses Zahlungsmittels — nur Wallets DES Besitzers (id_wallets.person_uid)."""
    adr = str(z.get("wallet_adresse") or "").strip().lower()
    if not adr:
        return []
    ws = A["_sb_all"]("id_wallets", {"select": "id,address", "person_uid": f"eq.{z['user_id']}", "order": "id.asc"}) or []
    ids = {str(w["id"]) for w in ws if str(w.get("address") or "").strip().lower() == adr}
    if not ids:
        return []
    return K._sb("GET", "wallet_tx", {"select": "tx_key,chain,hash,ts,dir,amount,sym,other,kategorie,kommentar", "wallet_id": K._in(ids),
                                      "order": "ts.desc", "limit": str(limit)}) or []


ZM2_SEIT = "2026-12-01"   # ZM2-B: ab hier soll jeder Kauf ein Zahlungsmittel tragen (Finn 02.12.2026)
ZM2_DECKEL = 500


def kauf_ohne_zeile(r, namen):
    """REIN (Selbsttest, ZM2-B): transactions-Zeile → Eintrag der Liste „Käufe ohne Zahlungsmittel“. art reset, wenn Notiz oder Kontoname „reset“ nennt."""
    t = (str(r.get("notes") or "") + " " + str(r.get("account_name") or "")).lower()
    return {"tx_id": str(r.get("id")), "user_id": str(r.get("user_id")), "name": (namen or {}).get(str(r.get("user_id"))) or str(r.get("user_id") or "")[:8],
            "firma": r.get("account_firm") or "", "konto": r.get("account_name") or "", "betrag": K._num(r.get("amount")),
            "waehrung": str(r.get("currency") or "EUR").upper(), "am": str(r.get("occurred_at") or "")[:10], "art": "reset" if "reset" in t else "kauf"}


def kauf_ids_pruefen(roh):
    """REIN (Selbsttest, ZM2-B): tx_ids → (Liste eindeutiger uuids, None) | (None, Fehler). 1–ZM2_DECKEL Stück, alle gültig."""
    if not isinstance(roh, list) or not roh:
        return None, "tx_ids fehlt"
    ids = []
    for x in roh:
        u = K._uuid(x)
        if not u:
            return None, "tx_ids: ungültige ID"
        if u not in ids:
            ids.append(u)
    if len(ids) > ZM2_DECKEL:
        return None, f"höchstens {ZM2_DECKEL} Buchungen je Aufruf"
    return ids, None


def kauf_zuordnen_pruefen(rows, ids, uid, zid, ueberschreiben):
    """REIN (Selbsttest, ZM2-B): alles-oder-nichts-Prüfung vor dem Zuordnen → (None, None) | (HTTP-Code, Grund)."""
    je = {str(r.get("id")): r for r in rows or ()}
    if any(i not in je for i in ids):
        return 404, "Buchung nicht gefunden"
    if any(je[i].get("kind") != "account_purchase" for i in ids):
        return 400, "nur Kauf-Buchungen (Konto-Kauf/Reset) — nichts geändert"
    if any(str(je[i].get("user_id")) != str(uid) for i in ids):
        return 403, "Buchung einer anderen ID — nichts geändert"
    schon = [i for i in ids if je[i].get("zahlungsmittel_id") and str(je[i]["zahlungsmittel_id"]) != str(zid)]
    if schon and not ueberschreiben:
        return 409, f"{len(schon)} Buchung(en) haben schon ein Zahlungsmittel — mit „überschreiben“ ersetzen; nichts geändert"
    return None, None


def _fehler(wo, e):
    print(f"[zm] ⚠️ {wo}: {type(e).__name__}", flush=True)   # nur der Typ — PostgREST-Fehler können Zeilenwerte tragen
    return jsonify({"ok": False, "error": f"Speichern/Lesen fehlgeschlagen ({type(e).__name__})"}), 502


def registrieren(app, ns, bank_app):
    global B
    A.update(ns)
    B = bank_app

    @app.route("/admin/zahlungsmittel", methods=["GET", "OPTIONS"])
    def admin_zahlungsmittel():
        """Zahlungsmittel der IDs EINER Gruppe (?gruppe=, sonst HT bzw. die des Verwalters) mit Saldo der Verknüpfung, Buchungen,
        dazu je ID die noch nicht verknüpften Bankkonten und Wallet-Adressen (Auswahl beim Hinzufügen)."""
        if request.method == "OPTIONS":
            return "", 200
        # FI11 (Finn 30.11.2026: „wenn ich auf der jeweiligen ID bin, direkt auf Finanzen gehen … und da die Transaktionen … sehe“):
        # ?user_id= → nur diese ID. Mit Admin-Gate (ihre Gruppe erlaubt) wie bisher bearbeitbar; ohne Gate NUR die eigene Login-ID, lesend
        # (nur_lesen: true — alle Schreib-Routen behalten ihr Gate). Ohne user_id unverändert.
        uid_f = K._uuid(request.args.get("user_id"))
        nur_lesen = False
        erlaubt, err = K._gate()
        if err:
            if not uid_f or err[1] != 403 or str(getattr(g, "kapital_uid", "") or "") != uid_f:
                return err
            nur_lesen = True
        try:
            if uid_f:
                gid = B._uid_gruppe(uid_f)
                gruppen = [] if nur_lesen else B._gruppen(erlaubt)
                if not nur_lesen and (not gid or not any(x["id"] == gid for x in gruppen)):
                    if str(getattr(g, "kapital_uid", "") or "") != uid_f:
                        return jsonify({"ok": False, "error": "ID nicht freigegeben"}), 403
                    nur_lesen, gruppen = True, []   # Gegenblick: eigene ID außerhalb der verwalteten Gruppe → wie jeder Login nur lesend
                uids = {uid_f}
            else:
                gruppen = B._gruppen(erlaubt)
                gid = B._gruppe_waehlen(gruppen, K._uuid(request.args.get("gruppe")))
                if not gid:
                    return jsonify({"ok": False, "error": "Keine Gruppe freigegeben"}), 403
                uids = B._mitglieder(gid)
            zm = A["_sb_all"]("zahlungsmittel", {"select": _felder_sel(), "user_id": K._in(uids), "order": "created_at.asc,id.asc"}) if uids else []
            # Tempo (Finn 07.12.2026: „mach dass es nicht immer so ewig lädt“): die ~12 Lesungen hängen nicht voneinander ab und liefen
            # nacheinander (je Supabase-Rundweg ~0,3 s → mehrere Sekunden „Lade …“). Jetzt gleichzeitig; Fehler kommen über .result() unverändert hoch.
            zm_ids = [str(z["id"]) for z in zm]
            kto_ids = [str(z["bank_konto_id"]) for z in zm if z.get("bank_konto_id")]
            with ThreadPoolExecutor(max_workers=10) as pool:
                f_konten = pool.submit(lambda: A["_sb_all"]("bank_konten", {"select": "id,user_id,bank,zweck,waehrung,aktiv", "user_id": K._in(uids),
                                                                            "order": "created_at.asc,id.asc"}) if uids else [])
                f_wallets = pool.submit(lambda: A["_sb_all"]("id_wallets", {"select": "person_uid,address,label,chain", "person_uid": K._in(uids),
                                                                            "order": "created_at.asc,id.asc"}) if uids else [])
                f_bank = pool.submit(_bank_daten, kto_ids)
                f_wal = pool.submit(_wallet_saldo, {(str(z["user_id"]), str(z["wallet_adresse"])) for z in zm if z.get("wallet_adresse")})
                f_tx = pool.submit(_tx_anzahl, zm_ids)
                f_kaeufe = pool.submit(_kauf_zeilen, zm_ids)                            # FI4: Konto-Käufe je Zahlungsmittel
                f_p_roh = pool.submit(lambda: _payouts_der_ids(uids, _payout_wege()))
                f_wege = pool.submit(_payout_wege)
                f_stich = pool.submit(_stichtage, kto_ids)                              # bank-Parameter wird dort nicht mehr benutzt
                f_staende = pool.submit(_staende, zm_ids)                               # FI9
                f_ext = pool.submit(_extern_je, zm_ids)
                f_namen = pool.submit(B._namen)
                f_trf = pool.submit(_transfers_je, zm_ids)
                konten, wallets, bank, wal = f_konten.result(), f_wallets.result(), f_bank.result(), f_wal.result()
                tx, tx_ok = f_tx.result()
                kaeufe, wege, p_roh, stich = f_kaeufe.result(), f_wege.result(), f_p_roh.result(), f_stich.result()
                staende, stand_da = f_staende.result()
            heute = datetime.now(timezone.utc).date().isoformat()
            payouts = payout_liste(p_roh, wege, heute)   # FI6: Bank-Payouts (Apex/Topstep …) — Liste mit Anzeige-Fenster
            # Review FI6: der Saldo rechnet mit ALLEN angekommenen Payouts (nicht nur den 30 Tagen der Liste), sonst fiele ein Eingang ohne neuen
            # Kontoauszug still aus dem Vorgemerkten heraus — wie die Käufe, die auch ohne Zeitgrenze zählen
            da_alle = [p for p in p_roh if p.get("bank_angekommen_at") and p.get("bank_zahlungsmittel_id")]
            # FI12-Nachtrag 4: Konten ohne Stichtag-Stand rechnen ab ihrem Startsaldo (Anlege-Tag) — dafür auch deren Buchungen + Bankkonto-Kopf
            start_je = {}
            if stand_da:
                ohne = [str(z["bank_konto_id"]) for z in zm if z.get("bank_konto_id") and art_von(z) == "konto" and not staende.get(str(z["id"]))]
                if ohne:
                    start_je = {str(k["id"]): k for k in (A["_sb_all"]("bank_konten", {"select": "id,start_saldo,waehrung,created_at", "id": K._in(ohne),
                                                                                       "order": "id.asc"}) or [])}
            buch_je = _buch_je_konto([str(z["bank_konto_id"]) for z in zm if z.get("bank_konto_id")
                                      and (staende.get(str(z["id"])) or str(z["bank_konto_id"]) in start_je)])
            ext_je = f_ext.result()   # Externe Buchung (07.12.2026)
            trf_je = f_trf.result()   # Transfers je Zahlungsmittel — zählen beim Firmenkonto (Stand von Hand) mit
            # schon verknüpfte Quellen je ID — VOR der Schleife unten, die wallet_adresse aus der Antwort nimmt (Review FI2: danach war
            # drin_w immer leer und jede verknüpfte Wallet stand wieder in der Auswahl „+ Hinzufügen“ → 502 am Index)
            drin = {}
            for z in zm:
                d = drin.setdefault(str(z["user_id"]), (set(), set()))
                if z.get("bank_konto_id"):
                    d[0].add(str(z["bank_konto_id"]))
                if z.get("wallet_adresse"):
                    d[1].add(str(z["wallet_adresse"]))
            for z in zm:
                b = bank.get(str(z.get("bank_konto_id") or ""))
                w = wal.get((str(z["user_id"]), str(z.get("wallet_adresse") or "")))
                z["quelle"] = ({"art": "bank", "text": f"Bankkonto {b.get('bank') or ''} · {b.get('zweck') or ''}".replace("  ", " "),
                                "saldo": b.get("saldo") if (b.get("anzahl") or 0) else None, "waehrung": b.get("waehrung"),
                                "anzahl": b.get("anzahl") or 0, "auszug": b.get("auszug")} if b else
                               {"art": "wallet", "text": "Wallet " + kennung_kurz(z.get("wallet_adresse")),
                                "saldo": (w or {}).get("usdt"), "waehrung": "USDT", "stand": (w or {}).get("stand")} if z.get("wallet_adresse") else None)
                z["buchungen"] = (tx.get(str(z["id"])) or 0) + ((b or {}).get("anzahl") or 0)
                z["belegt"] = belegt(z, {str(z.get("bank_konto_id")): (b or {}).get("anzahl") or 0}, tx)
                z["art"] = art_von(z)
                z["kaeufe"] = kaeufe_rechnen(kaeufe.get(str(z["id"])) or [],
                                             stich.get(str(z.get("bank_konto_id") or "")) if z["art"] == "konto" else None)
                # FI6: angekommene Bank-Payouts auf diesem Zahlungsmittel — dieselbe Rechnung (Eingang nach dem Stichtag = vorgemerkt)
                # nur Payouts DERSELBEN ID (Review FI6: pending_payouts ist für den Besitzer schreibbar — ein fremdes Zahlungsmittel dort zählt nie)
                z["eingaenge"] = kaeufe_rechnen([{"id": p["id"], "amount": p.get("amount"), "currency": p.get("currency") or "EUR",
                                                  "occurred_at": str(p.get("bank_angekommen_at"))[:10], "account_name": p.get("account_name"),
                                                  "account_firm": p.get("account_firm")}
                                                 for p in da_alle if str(p.get("bank_zahlungsmittel_id")) == str(z["id"]) and str(p.get("user_id")) == str(z["user_id"])],
                                                stich.get(str(z.get("bank_konto_id") or "")) if z["art"] == "konto" else None)
                # FI9: gesetzter Stichtag-Stand → Saldo ab dort (Stand + Bewegungen danach); vorgemerkt rechnet dann ab max(Stand, Bank-Stichtag)
                verlauf = staende.get(str(z["id"])) or []
                st = stand_aktiv(verlauf)
                st_usd = None
                if z.get("waehrung") == BEIDES:   # FI12: EUR-Teil rechnet wie ein Konto (Bankkonto EUR), USD-Teil = sein Stand (in € zum Tageskurs)
                    st = stand_aktiv([r for r in verlauf if str(r.get("waehrung") or "EUR").upper() == "EUR"])
                    st_usd = stand_aktiv([r for r in verlauf if str(r.get("waehrung") or "").upper() == "USD"])
                    if not st and st_usd:
                        st = dict(st_usd, betrag=0, waehrung="EUR")
                if not st and not st_usd and str(z.get("bank_konto_id") or "") in start_je:
                    st = start_stand(start_je[str(z["bank_konto_id"])], z.get("waehrung"))   # Startsaldo beim Anlegen = Stand
                z["stand"], z["staende"], z["stand_saldo"] = st, verlauf[:STAND_VERLAUF], None
                if st:
                    k_roh = kaeufe.get(str(z["id"])) or []
                    e_roh = [{"id": p["id"], "amount": p.get("amount"), "currency": p.get("currency") or "EUR",
                              "occurred_at": str(p.get("bank_angekommen_at"))[:10], "account_name": p.get("account_name"), "account_firm": p.get("account_firm")}
                             for p in da_alle if str(p.get("bank_zahlungsmittel_id")) == str(z["id"]) and str(p.get("user_id")) == str(z["user_id"])]
                    # Externe Buchung (07.12.2026): Zahlungen an/von Externen nach dem Stichtag zählen wie Bank-Buchungen (Live-Wallets nur Info)
                    x_ab, x_n = extern_ab(ext_je.get(str(z["id"])), st["stichtag"]) if extern_zaehlt(z) else (0.0, 0)
                    if z["art"] == "wallet" and extern_zaehlt(z):   # Firmenkonto: Transfers nach dem Stichtag wie externe Buchungen (Konten haben sie als Bank-Zeilen)
                        t_ab, t_n = transfer_ab(trf_je.get(str(z["id"])), str(z["id"]), st["stichtag"])
                        x_ab, x_n = round(x_ab + t_ab, 2), x_n + t_n
                    if z["art"] == "wallet":
                        z["stand_saldo"] = {"saldo": round(K._num(st.get("betrag")) + x_ab, 2), "stand": round(K._num(st.get("betrag")), 2),
                                            "stichtag": str(st["stichtag"])[:10], "bank_ab": x_ab, "n_ab": x_n, "vorgemerkt_kaeufe": 0.0,
                                            "vorgemerkt_eingaenge": 0.0, "ab": str(st["stichtag"])[:10], "extern_ab": x_ab}
                    else:
                        ss = stand_saldo(st, buch_je.get(str(z.get("bank_konto_id") or "")) or [], stich.get(str(z.get("bank_konto_id") or "")),
                                         k_roh, e_roh, st.get("waehrung") or z.get("waehrung") or "EUR",
                                         kaeufe_ab=(True if str(z.get("anbieter") or "").lower() == "revolut" else KAEUFE_AB_ALLE))
                        z["kaeufe"], z["eingaenge"] = ss.pop("kaeufe"), ss.pop("eingaenge")
                        if z.get("waehrung") == BEIDES:
                            fx = K._num(kurs_heute().get("fx")) or 0.85          # € je $
                            usd = round(K._num((st_usd or {}).get("betrag")), 2)
                            ss["teile"] = {"EUR": ss["saldo"], "USD": usd}
                            ss["usd_stichtag"] = str((st_usd or {}).get("stichtag") or "")[:10] or None
                            ss["saldo"] = round(ss["saldo"] + usd * fx, 2)       # gerechnet wird in €
                        if x_n:
                            ss["saldo"], ss["bank_ab"], ss["n_ab"] = round(ss["saldo"] + x_ab, 2), round(ss["bank_ab"] + x_ab, 2), ss["n_ab"] + x_n
                        ss["extern_ab"] = x_ab
                        z["stand_saldo"] = ss
                # FI3: die Adresse bleibt in der Antwort — das ID-Detail ordnet darüber die Wallet-Zeilen (id_wallets, live Bestände) zu;
                # dieselben Admins sehen sie in der Meta-Wallet-Ansicht ohnehin voll
                z["wallet"] = z["art"] == "wallet"
            namen = f_namen.result()
            frei = {}
            for u in uids:
                drin_b, drin_w = drin.get(u, (set(), set()))
                fb = [{"bank_konto_id": str(k["id"]), "text": f"Bankkonto {k.get('bank') or ''} · {k.get('zweck') or ''}".replace("  ", " "),
                       "waehrung": k.get("waehrung") or "EUR"} for k in konten if str(k["user_id"]) == u and str(k["id"]) not in drin_b]
                fw, gesehen = [], set()
                for w in wallets:
                    a = str(w.get("address") or "").strip().lower()
                    if str(w.get("person_uid")) != u or not a or a in drin_w or a in gesehen:
                        continue
                    gesehen.add(a)
                    fw.append({"wallet_adresse": a, "text": f"Wallet {kennung_kurz(a)}" + (f" · {w['label']}" if w.get("label") else ""),
                               "waehrung": "USDT"})
                if (fb or fw) and not nur_lesen:
                    frei[u] = fb + fw
            personen = sorted(({"user_id": u, "name": namen.get(u) or u[:8]} for u in uids if u not in IDS_AUS or u == uid_f),
                              key=lambda p: p["name"].lower())
        except Exception as e:
            return _fehler("GET", e)
        if nur_lesen:   # FI11 (Master): interne Admin-Notizen nie an Kunden — serverseitig weg (Stand-Notiz, gesetzt_von, Notiz am Zahlungsmittel)
            for z in zm:
                z.pop("notiz", None)
                for s in [z.get("stand")] + list(z.get("staende") or []):
                    if isinstance(s, dict):
                        s.pop("notiz", None)
                        s.pop("gesetzt_von", None)
        # ZM live (06.12.2026): Payouts der IDs mit „Payout an“ — angefragt (pending) zählt nirgends als Geld, erhalten (received) der letzten 30 Tage
        # als „angekommen“. Abhaken bleibt in Admin → Payouts; hier nur die Übersicht wie in der Demo.
        try:
            seit = (datetime.now(timezone.utc) - timedelta(days=30)).date().isoformat()
            zp = A["_sb_all"]("pending_payouts", {"select": "id,user_id,account_firm,account_name,amount,currency,status,requested_at,received_at,"
                                                            "ziel_zahlungsmittel_id,bank_zahlungsmittel_id",
                                                  "user_id": K._in(uids), "or": f"(status.eq.pending,received_at.gte.{seit})",
                                                  "order": "requested_at.desc"}) or [] if uids else []
        except Exception as e:
            print(f"[zm] ⚠️ Ziel-Payouts: {type(e).__name__}", flush=True)
            zp = []
        ziel_payouts = [{"id": str(p["id"]), "user_id": str(p.get("user_id")), "firma": p.get("account_firm") or "", "konto": p.get("account_name") or "",
                         "betrag": abs(K._num(p.get("amount"))), "waehrung": p.get("currency") or "USD", "status": p.get("status"),
                         "angefragt": str(p.get("requested_at") or "")[:10] or None, "erhalten": str(p.get("received_at") or "")[:10] or None,
                         "an": str(p.get("bank_zahlungsmittel_id") or p.get("ziel_zahlungsmittel_id") or "") or None} for p in zp]
        gruppe = next((x for x in gruppen if x["id"] == gid), {"id": gid, "name": "", "ht": None})
        return jsonify({"ok": True, "gruppe": gruppe, "gruppen": gruppen, "personen": personen, "nur_lesen": nur_lesen,
                        "ids_aus": sorted(IDS_AUS),
                        "zahlungsmittel": zm, "frei": frei, "buchungen_lesbar": tx_ok, "payouts": payouts, "stand_da": stand_da, "ziel_payouts": ziel_payouts,
                        **_firmen_daten(uids)})

    @app.route("/admin/zahlungsmittel/payout-bank", methods=["PATCH", "OPTIONS"])
    def admin_zahlungsmittel_payout_bank():
        """FI6: erhaltenen Payout einer Bank-Firma (payout_wege) als „auf der Bank angekommen“ markieren bzw. zurücknehmen.
        PATCH {pending_id, zahlungsmittel_id, am?: JJJJ-MM-TT (Standard heute)} | {pending_id, zurueck: true}. Setzt pending_payouts.bank_angekommen_at/
        bank_zahlungsmittel_id und das Zahlungsmittel an der Payout-Buchung (received_tx_id). Gate wie /admin/zahlungsmittel (Gruppe des Besitzers)."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        pid = K._uuid(body.get("pending_id"))
        if not pid:
            return jsonify({"ok": False, "error": "pending_id fehlt"}), 400
        try:
            rows = K._sb("GET", "pending_payouts", {"select": "id,user_id,account_firm,status,received_tx_id,bank_angekommen_at", "id": f"eq.{pid}"}) or []
            if not rows:
                return jsonify({"ok": False, "error": "Payout nicht gefunden"}), 404
            p = rows[0]
            uid = str(p.get("user_id") or "")
            if not B._uid_gruppe(uid) or not K._darf(erlaubt, B._uid_gruppe(uid)):
                return jsonify({"ok": False, "error": "ID nicht freigegeben"}), 403
            if p.get("status") != "received":
                return jsonify({"ok": False, "error": "Payout ist noch nicht erhalten — erst abhaken"}), 409
            if _payout_wege().get(str(p.get("account_firm") or "").strip()) != "bank":
                return jsonify({"ok": False, "error": f"{p.get('account_firm') or 'Diese Firma'} zahlt nicht aufs Bankkonto aus (Auszahlungsweg)"}), 400
            jetzt = datetime.now(timezone.utc).isoformat()
            if body.get("zurueck") is True:
                A["sb_update"]("pending_payouts", {"id": f"eq.{pid}"}, {"bank_angekommen_at": None, "bank_zahlungsmittel_id": None, "updated_at": jetzt})
                hinweis = ""
                if p.get("received_tx_id"):
                    try:
                        # FI7-Nachbesserung: hat die Payout-Suche (Stufe 3) den Eingang automatisch gesetzt, kommt der Vorwert zurück (sonst leer)
                        A["sb_update"]("transactions", {"id": f"eq.{p['received_tx_id']}", "kind": "eq.payout"},
                                       {"zahlungsmittel_id": bank_auszug.payout_tx_vorher(pid)})
                    except Exception as e:
                        hinweis = f"Payout-Buchung behält ihr Zahlungsmittel ({type(e).__name__})"   # wie beim Setzen: der Eingang ist trotzdem weg
                return jsonify({"ok": True, "zurueck": True, "hinweis": hinweis})
            zid = K._uuid(body.get("zahlungsmittel_id"))
            z = (K._sb("GET", "zahlungsmittel", {"select": _felder_sel(), "id": f"eq.{zid}"}) or []) if zid else []
            if not z or str(z[0].get("user_id")) != uid or z[0].get("aktiv") is False:
                return jsonify({"ok": False, "error": "Zahlungsmittel gehört nicht zu dieser ID"}), 400
            if art_von(z[0]) != "konto":
                return jsonify({"ok": False, "error": "Bank-Payouts kommen auf ein Konto, nicht auf eine Wallet"}), 400
            am = K._datum(body.get("am"))
            if not am:
                return jsonify({"ok": False, "error": "Datum JJJJ-MM-TT"}), 400
            A["sb_update"]("pending_payouts", {"id": f"eq.{pid}"}, {"bank_angekommen_at": am, "bank_zahlungsmittel_id": zid, "updated_at": jetzt})
            hinweis = ""
            if p.get("received_tx_id"):
                try:
                    A["sb_update"]("transactions", {"id": f"eq.{p['received_tx_id']}", "kind": "eq.payout"}, {"zahlungsmittel_id": zid})
                except Exception as e:
                    hinweis = f"Payout-Buchung ohne Zahlungsmittel ({type(e).__name__})"   # Eingang steht trotzdem am Payout
            return jsonify({"ok": True, "angekommen_am": am, "hinweis": hinweis})
        except Exception as e:
            return _fehler("payout-bank", e)

    @app.route("/admin/zahlungsmittel/monatsabgleich", methods=["GET", "OPTIONS"])
    def admin_zahlungsmittel_monatsabgleich():
        """FI10 (Finn: „jeden Monat einmal einen Kontoauszug hochladen, der alle Transaktionen vergleicht … Euro- und Dollar-Konto … beides in eins“):
        ?zm=<id>[&fx=] → das Konto (alle Konto-Zahlungsmittel derselben ID mit gleicher konto_gruppe, sonst nur dieses) mit je Unterkonto dem
        jüngsten Auszug + Abgleich wie FI8 (Bank-Buchungen, Saldo ab Stand FI9), dazu alle Auszug-Zeilen zusammen grob gegen die Prophos-Käufe/
        Hand-Transaktionen/Payouts dieser Zahlungsmittel (und Käufe der ID ohne Zahlungsmittel) im Zeitraum. Saldo je Währung + gesamt in €."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        try:
            zid = K._uuid(request.args.get("zm"))
            z = _zm_erlaubt(zid, erlaubt) if zid else None
            if not z:
                return jsonify({"ok": False, "error": "Zahlungsmittel nicht gefunden"}), 404
            try:
                fx = float(request.args.get("fx") or 0.85)
            except ValueError:
                fx = 0.85
            fx = fx if 0.3 < fx < 3 else 0.85
            uid = str(z["user_id"])
            alle = K._sb("GET", "zahlungsmittel", {"select": _felder_sel(), "user_id": f"eq.{uid}", "order": "created_at.asc,id.asc"}) or []
            g = gruppe_norm(z.get("konto_gruppe"))
            mitglieder = [x for x in alle if x.get("bank_konto_id") and x.get("aktiv") is not False
                          and (str(x["id"]) == str(z["id"]) or (g and gruppe_norm(x.get("konto_gruppe")) == g))]
            if not z.get("bank_konto_id"):
                return jsonify({"ok": False, "error": "Dieses Zahlungsmittel hat kein Bankkonto — Auszüge gehen nur bei Konten"}), 400
            if not any(str(x["id"]) == str(z["id"]) for x in mitglieder):
                mitglieder.insert(0, z)
            konten = {str(k["id"]): k for k in (A["_sb_all"]("bank_konten", {"select": "id,waehrung,bank,zweck", "id": K._in([str(x["bank_konto_id"]) for x in mitglieder]),
                                                                              "order": "id.asc"}) or [])}
            aus, zeilen_alle, von_min, bis_max = [], [], None, None
            # FI10b: Auszüge ALLER Unterkonten — eine Datei kann mehrere Währungsteile tragen (Revolut: EUR- + USD-Kontoauszug in einem PDF);
            # jedes Unterkonto nimmt den jüngsten gelesenen Auszug, der seine Währung trägt (eigener oder der Teil einer Datei beim anderen)
            sel = "id,konto_id,status,fehler,von,bis,endsaldo,waehrung,datei_name,created_at"
            alle_a = []
            for x in mitglieder:
                q = {"konto_id": f"eq.{x['bank_konto_id']}", "order": "created_at.desc", "limit": "6"}
                try:
                    alle_a += K._sb("GET", "bank_auszuege", dict(q, select=sel + ",teile")) or []
                except Exception:
                    alle_a += K._sb("GET", "bank_auszuege", dict(q, select=sel)) or []   # Spalte teile (SQL FI10b) fehlt
            alle_a.sort(key=lambda a: str(a.get("created_at") or ""), reverse=True)
            namen_je = {str(x["bank_konto_id"]): x.get("name") or "" for x in mitglieder}
            w_je = {str(x["bank_konto_id"]): str((konten.get(str(x["bank_konto_id"])) or {}).get("waehrung") or x.get("waehrung") or "EUR").upper() for x in mitglieder}
            n_je_w = {}
            for w_ in w_je.values():
                n_je_w[w_] = n_je_w.get(w_, 0) + 1
            for x in mitglieder:
                kid = str(x["bank_konto_id"])
                w = str((konten.get(kid) or {}).get("waehrung") or x.get("waehrung") or "EUR").upper()
                eigene = [a for a in alle_a if str(a.get("konto_id")) == kid]
                offen = [a for a in eigene if a.get("status") in ("hochgeladen", "liest") and not bank_auszug._haengt(a)]   # hängende nicht ewig „liest“
                m = {"zm_id": str(x["id"]), "name": x.get("name") or "", "waehrung": w, "bank_konto_id": kid, "liest": len(offen),
                     "fehler": next((a.get("fehler") for a in eigene[:1] if a.get("status") == "fehler"), None), "auszug": None, "abgleich": None}

                def traegt(a):
                    ws = bank_auszug.auszug_waehrungen(a)
                    # fremde Datei nur, wenn ihr Konto eine ANDERE Währung hat und genau ein Unterkonto diese Währung trägt (Gegenblick: zweites
                    # EUR-Konto in der Gruppe nähme sonst die EUR-Zeilen einer Revolut-Mischdatei doppelt)
                    eigen = str(a.get("konto_id")) == kid
                    return (eigen and (not ws or w in ws)) or (not eigen and len(ws) > 1 and w in ws
                                                               and w_je.get(str(a.get("konto_id"))) != w and n_je_w.get(w) == 1)
                gelesen = next((a for a in alle_a if a.get("status") == "gelesen" and traegt(a)), None)
                # Gegenblick FI10 (Stopp): eigene Datei in einer anderen Währung (falsch zugeordnet) → melden, nicht mitrechnen
                eig = next((a for a in eigene if a.get("status") == "gelesen"), None)
                if eig and not traegt(eig) and (not gelesen or str(eig.get("created_at")) > str(gelesen.get("created_at"))):
                    m["falsche_waehrung"] = "/".join(bank_auszug.auszug_waehrungen(eig))
                if gelesen:
                    a = (K._sb("GET", "bank_auszuege", {"select": "*", "id": f"eq.{gelesen['id']}"}) or [None])[0]
                    erg, _ = bank_auszug._abgleich_fuer(a, kid) if a else (None, None)
                    if a and erg:
                        m["auszug"] = {k: a.get(k) for k in ("id", "von", "bis", "waehrung", "datei_name", "created_at")}
                        m["auszug"].update(endsaldo=erg.get("endsaldo"), von=erg.get("von") or a.get("von"), bis=erg.get("bis") or a.get("bis"))
                        if str(a.get("konto_id")) != kid:
                            m["auszug"]["aus_datei_von"] = namen_je.get(str(a.get("konto_id"))) or "anderes Unterkonto"
                        m["abgleich"] = erg
                        gemischt = any(zl.get("waehrung") for zl in (a.get("zeilen") or []))
                        for i, zl in enumerate(a.get("zeilen") or []):
                            if gemischt and str(zl.get("waehrung") or "").upper() != w:
                                continue
                            zeilen_alle.append({"key": f"{a['id']}:{i}", "auszug_id": a["id"], "i": i, "zm_id": str(x["id"]), "waehrung": w,
                                                "bank_konto_id": kid, "datum": zl["datum"], "betrag": zl["betrag"], "original": zl.get("original"),
                                                "text": " · ".join(v for v in (zl.get("text"), zl.get("gegenseite")) if v)[:300]})
                        v0, b0 = m["auszug"].get("von"), m["auszug"].get("bis")
                        von_min = min(filter(None, [von_min, v0])) if v0 else von_min
                        bis_max = max(filter(None, [bis_max, b0])) if b0 else bis_max
                aus.append(m)
            # Prophos-Posten im Zeitraum (±5 Tage): Käufe + Hand-Transaktionen dieser Zahlungsmittel und Käufe der ID ohne Zahlungsmittel, Payouts
            posten = []
            if von_min and bis_max:
                ab = (datetime.fromisoformat(von_min) - timedelta(days=5)).date().isoformat()
                bis5 = (datetime.fromisoformat(bis_max) + timedelta(days=5)).date().isoformat()
                ids = {str(x["id"]) for x in mitglieder}
                tx = A["_sb_all"]("transactions", {"select": "id,kind,amount,currency,occurred_at,account_firm,account_name,notes,zahlungsmittel_id",
                                                   "user_id": f"eq.{uid}", "kind": "in.(account_purchase,manual)", "occurred_at": f"gte.{ab}",
                                                   "order": "id.asc"}) or []
                for t in tx:
                    d, zmt = str(t.get("occurred_at") or "")[:10], str(t.get("zahlungsmittel_id") or "")
                    kauf = t.get("kind") == "account_purchase"
                    if d > bis5 or not (zmt in ids or (kauf and not zmt)):
                        continue
                    b = round(K._num(t.get("amount")), 2)
                    if not b:
                        continue
                    posten.append({"id": "tx:" + str(t["id"]), "typ": "kauf" if kauf else "hand", "datum": d, "betrag": -abs(b) if kauf else b,
                                   "waehrung": t.get("currency") or "EUR", "firma": t.get("account_firm") or "",
                                   "text": t.get("account_name") or t.get("notes") or "", "ohne_zm": not zmt})
                try:
                    po = A["_sb_all"]("pending_payouts", {"select": "id,user_id,status,amount,currency,account_firm,account_name,received_at,bank_angekommen_at,bank_zahlungsmittel_id",
                                                          "user_id": f"eq.{uid}", "status": "eq.received", "order": "id.asc"}) or []
                except Exception:
                    po = []
                for p in po:
                    d = str(p.get("bank_angekommen_at") or p.get("received_at") or "")[:10]
                    zp = str(p.get("bank_zahlungsmittel_id") or "")
                    if not d or not (ab <= d <= bis5) or (zp and zp not in ids):
                        continue
                    posten.append({"id": "po:" + str(p["id"]), "typ": "payout", "datum": d, "betrag": abs(round(K._num(p.get("amount")), 2)),
                                   "waehrung": p.get("currency") or "EUR", "firma": p.get("account_firm") or "", "text": p.get("account_name") or "",   # wie FI8 (prophos_posten)
                                   "tol_tage": 5, "ohne_zm": not zp})
            treffer, nur = bank_auszug.grob_zuordnen(zeilen_alle, posten, fx)
            # Bank-Status je Zeile aus dem FI8-Abgleich des Unterkontos
            status = {}
            for m in aus:
                e = m.get("abgleich") or {}
                a_id = (m.get("auszug") or {}).get("id")
                for x in e.get("passt") or []:
                    status[f"{a_id}:{x['i']}"] = {"bank": "passt"}
                for x in e.get("fehlt") or []:
                    status[f"{a_id}:{x['i']}"] = {"bank": "fehlt", "art": x.get("art")}
                for x in e.get("abweichend") or []:
                    status[f"{a_id}:{x['i']}"] = {"bank": "abweichend", "buchung_id": x.get("buchung_id"), "differenz": x.get("differenz")}
            for zl in zeilen_alle:
                zl.update(status.get(zl["key"]) or {"bank": "?"})
                zl["prophos"] = treffer.get(zl["key"])
                if zl["prophos"] and zl.get("bank") == "fehlt":   # Art-Vorschlag aus dem Treffer
                    zl["art"] = {"kauf": "Account-Kauf", "payout": "Payout"}.get(zl["prophos"]["typ"]) or zl.get("art")
                    if (float(zl["betrag"]) > 0) != (zl["art"] in ("Payout", "Zahlung von HT")):
                        zl["art"] = status.get(zl["key"], {}).get("art")
            # Saldo je Währung + gesamt in € (Kurs wie Finanzen)
            # Gegenblick FI10 (Stopp): je Unterkonto zählen nur beide Werte zusammen — fehlt einer (kein Endsaldo, Stand nach „bis“, kein Auszug),
            # ist die Differenz dieser Währung offen statt halb gerechnet
            je = {}
            for m in aus:
                e = m.get("abgleich") or {}
                a = m.get("auszug") or {}
                o = je.setdefault(m["waehrung"], {"auszug": 0.0, "prophos": 0.0, "auszug_da": False, "prophos_da": False, "vollstaendig": True})
                if a.get("endsaldo") is not None:
                    o["auszug"] = round(o["auszug"] + K._num(a["endsaldo"]), 2)
                    o["auszug_da"] = True
                if e.get("saldo_prophos") is not None:
                    o["prophos"] = round(o["prophos"] + K._num(e["saldo_prophos"]), 2)
                    o["prophos_da"] = True
                if a.get("endsaldo") is None or e.get("saldo_prophos") is None:
                    o["vollstaendig"] = False
            for o in je.values():
                o["differenz"] = round(o["auszug"] - o["prophos"], 2) if o["vollstaendig"] else None
            ges = {"auszug": 0.0, "prophos": 0.0}
            for w, o in je.items():
                ea, ep = bank_auszug.in_eur(o["auszug"], w, fx), bank_auszug.in_eur(o["prophos"], w, fx)
                ges["auszug"] += ea or 0
                ges["prophos"] += ep or 0
            ges = {k: round(v, 2) for k, v in ges.items()}
            ges["differenz"] = round(ges["auszug"] - ges["prophos"], 2) if je and all(o["differenz"] is not None for o in je.values()) else None
            zeilen_alle.sort(key=lambda x: (x["datum"], x["key"]), reverse=True)
            # Hinweis: Unterkonten mit Auszügen verschiedener Zeiträume (Enden > 7 Tage auseinander) — Gesamt-€ addiert dann verschiedene Tage
            enden = sorted(str((m.get("auszug") or {}).get("bis") or "") for m in aus if (m.get("auszug") or {}).get("bis") and not m.get("falsche_waehrung"))
            zeitraum_ungleich = len(enden) > 1 and (datetime.fromisoformat(enden[-1]) - datetime.fromisoformat(enden[0])).days > 7
            return jsonify({"ok": True, "gruppe": z.get("konto_gruppe") or None, "fx": fx, "unterkonten": aus, "zeilen": zeilen_alle,
                            "nur_prophos": sorted(nur, key=lambda p: p["datum"], reverse=True), "je_waehrung": je, "gesamt_eur": ges,
                            "von": von_min, "bis": bis_max, "gruppe_da": _gruppe_da(), "zeitraum_ungleich": zeitraum_ungleich})
        except Exception as e:
            return _fehler("monatsabgleich", e)

    @app.route("/zahlungsmittel/kurs", methods=["GET", "OPTIONS"])
    def zahlungsmittel_kurs():
        """FI12 (Finn: „in Prophos immer der Live-Wechselkurs“): {ok, fx (€ je $), kurs (1 € = x $), quelle, stand} — EZB-Referenzkurs, stündlich
        über Railway gemerkt, Rückfall fx_usd_eur aus den Einstellungen. Nur der öffentliche Kurs, keine Daten — Login wie die übrigen Finanzen."""
        if request.method == "OPTIONS":
            return "", 200
        uid, err = A["_wd_login"]()
        if err:
            return err
        k = kurs_heute()
        fx = K._num(k.get("fx")) or 0.85
        return jsonify({"ok": True, "fx": fx, "kurs": round(1 / fx, 4), "quelle": k.get("quelle"), "stand": k.get("stand")})

    @app.route("/admin/zahlungsmittel/buchungen", methods=["GET", "OPTIONS"])
    def admin_zahlungsmittel_buchungen():
        """FI12 Konto-Detail (Finn: „Wenn ich auf das Konto draufdrücke, will ich alle Transaktionen da sehen“): ?zm= → alle Bewegungen dieses
        Zahlungsmittels neueste oben (Bank-Buchungen Hand/Sheet/Auszug/Umbuchung, Prophos-Käufe, angekommene Payouts) + Stand. Gate wie /admin/zahlungsmittel."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        try:
            zid = K._uuid(request.args.get("zm"))
            z = _zm_erlaubt(zid, erlaubt) if zid else None
            if not z:
                return jsonify({"ok": False, "error": "Zahlungsmittel nicht gefunden"}), 404
            bank, w_konto = [], bank_waehrung(str(z.get("waehrung") or "EUR").upper())
            if z.get("bank_konto_id"):
                bank = A["_sb_all"]("bank_buchungen", {"select": "id,datum,betrag,text,art,quelle,created_at,umbuchung_id", "konto_id": f"eq.{z['bank_konto_id']}",
                                                       "order": "datum.desc,created_at.desc,id.asc"}) or []
                k = K._sb("GET", "bank_konten", {"select": "waehrung", "id": f"eq.{z['bank_konto_id']}"}) or []
                w_konto = str((k[0] if k else {}).get("waehrung") or w_konto).upper()
            kaeufe = A["_sb_all"]("transactions", {"select": "id,kind,amount,currency,occurred_at,created_at,account_firm,account_name,notes",
                                                   "zahlungsmittel_id": f"eq.{zid}", "kind": "in.(account_purchase,manual)", "order": "id.asc"}) or []
            try:
                payouts = [p for p in (A["_sb_all"]("pending_payouts", {"select": "id,user_id,amount,currency,account_firm,account_name,bank_angekommen_at",
                                                                        "bank_zahlungsmittel_id": f"eq.{zid}", "order": "id.asc"}) or [])
                           if p.get("bank_angekommen_at") and str(p.get("user_id")) == str(z["user_id"])]
            except Exception:
                payouts = []
            staende, _ = _staende([zid])
            liste = buchungs_liste(bank, kaeufe, payouts, w_konto)
            # FI14: Transfers dieses Zahlungsmittels (beide Richtungen) — Konto: an den Umbuchungs-Zeilen; Wallet: an der on-chain-Bewegung
            transfers, t_da = [], _transfer_da()
            if t_da:
                transfers = K._sb("GET", "zm_transfer", {"select": "id,von_zm,nach_zm,datum,betrag,waehrung,betrag_an,waehrung_an,gebuehr_eur,notiz,"
                                                                   "wallet_tx_von,wallet_tx_nach", "or": f"(von_zm.eq.{zid},nach_zm.eq.{zid})",
                                                         "order": "datum.desc"}) or []
            namen = {str(x["id"]): x.get("name") for x in _liste_der_id(str(z["user_id"]))}
            art = art_von(z)
            if art == "wallet":
                # Käufe/Payouts mit dieser Wallet laufen on-chain schon durch den Live-Stand → nur zur Info (zaehlt False), nie in einen Saldo
                info = [dict(e, zaehlt=False) for e in liste]
                liste = sorted(wallet_liste(_wallet_txs(z), transfers, zid, namen) + info,
                               key=lambda x: (x["datum"], str(x.get("zeit") or ""), x["id"]), reverse=True)
            else:
                liste = konto_transfers_markieren(liste, transfers, zid, namen)
            # Externe Buchung (07.12.2026): Zahlungen an/von Externen — zählen bei Konto + Wallet mit Stand von Hand, sonst nur Info
            zaehlt = extern_zaehlt(z)
            ext = [{"id": "x:" + str(r["id"]), "extern_id": str(r["id"]), "datum": str(r.get("datum") or "")[:10], "typ": "extern",
                    "text": (("an " if K._num(r.get("betrag")) < 0 else "von ") + str(r.get("gegenpartei") or "extern")),
                    "sub": r.get("notiz") or "", "betrag": round(K._num(r.get("betrag")), 2), "waehrung": r.get("waehrung"),
                    "loeschbar": True, **({} if zaehlt else {"zaehlt": False})}
                   for r in _extern_je([zid]).get(zid) or []]
            if ext:
                liste = sorted(liste + ext, key=lambda x: (x["datum"], str(x.get("zeit") or ""), x["id"]), reverse=True)
            # Kasse-Verlauf (Finn 25.12.2026): je Zeile „steckt im Stand-Saldo“ (im_saldo) — dieselbe Rechnung wie die Kachel (stand_saldo), damit
            # „Stand vorher/nachher“ je Buchung aufgeht. Nur Konten mit einer Währung; „EUR + USD“ und Wallets rechnet die Oberfläche wie bisher.
            saldo_ab, stand_verlauf = None, []
            try:
                if art != "wallet" and z.get("waehrung") != BEIDES:
                    # STAND-VERLAUF (Finn 25.12.2026: „ich sehe dann unter Transaktionen: bei dem und dem Datum wurde es genauso angepasst zu dem
                    # folgenden Kontostand“ — rückwirkend, bei jeder ID): ALLE gesetzten Stände, älteste zuerst. Jede Buchung gehört zum jüngsten
                    # Stand, unter dem sie zählt (stand_seg); „vorher“ eines Stands = voriger Stand + dessen Buchungen, diff = die Anpassung.
                    alle_st = sorted([r for r in staende.get(zid) or [] if r.get("stichtag")],
                                     key=lambda r: (str(r["stichtag"])[:10], str(r.get("created_at") or "")))
                    if not alle_st and z.get("bank_konto_id"):
                        kopf = K._sb("GET", "bank_konten", {"select": "id,start_saldo,waehrung,created_at", "id": f"eq.{z['bank_konto_id']}"}) or []
                        st0 = start_stand(kopf[0], z.get("waehrung")) if kopf else None
                        alle_st = [st0] if st0 else []
                    if alle_st:
                        st = alle_st[-1]
                        bst = _stichtage([str(z["bank_konto_id"])]).get(str(z["bank_konto_id"])) if z.get("bank_konto_id") else None
                        k_ab = True if str(z.get("anbieter") or "").lower() == "revolut" else KAEUFE_AB_ALLE
                        k_um = {str(t["id"]): t.get("created_at") for t in kaeufe}
                        seg = {}
                        for i, s_i in enumerate(alle_st):
                            kopie, _ = im_saldo_markieren([dict(e) for e in liste], s_i, bst, str(s_i.get("waehrung") or z.get("waehrung") or "EUR").upper(),
                                                          k_ab, k_um, extern_zaehlt(z))
                            for e in kopie:
                                if e.get("im_saldo"):
                                    seg[e["id"]] = i
                        letzter, summen = len(alle_st) - 1, {}
                        for e in liste:
                            i = seg.get(e["id"])
                            e["stand_seg"], e["im_saldo"] = i, i == letzter
                            if i is not None:
                                summen[i] = summen.get(i, 0.0) + K._num(e.get("betrag"))
                        for i, s_i in enumerate(alle_st):
                            vor = None if i == 0 else round(K._num(alle_st[i - 1].get("betrag")) + summen.get(i - 1, 0.0), 2)
                            stand_verlauf.append({"id": str(s_i.get("id") or ""), "stichtag": str(s_i["stichtag"])[:10], "created_at": s_i.get("created_at"),
                                                  "betrag": round(K._num(s_i.get("betrag")), 2), "waehrung": s_i.get("waehrung"), "notiz": s_i.get("notiz"),
                                                  "vorher": vor, "diff": None if vor is None else round(K._num(s_i.get("betrag")) - vor, 2),
                                                  "aus_start": bool(s_i.get("aus_start"))})
                        w_st = str(st.get("waehrung") or z.get("waehrung") or "EUR").upper()
                        summe = round(summen.get(letzter, 0.0), 2)
                        saldo_ab = {"stand": round(K._num(st.get("betrag")), 2), "stichtag": str(st["stichtag"])[:10], "waehrung": w_st,
                                    "summe": summe, "saldo": round(K._num(st.get("betrag")) + summe, 2), "aus_start": bool(st.get("aus_start"))}
            except Exception as e:
                print(f"[zm] ⚠️ im_saldo: {type(e).__name__}", flush=True)
                for x in liste:
                    x.pop("im_saldo", None)
                    x.pop("stand_seg", None)
                saldo_ab, stand_verlauf = None, []
            return jsonify({"ok": True, "zahlungsmittel": {"id": zid, "name": z.get("name"), "waehrung": z.get("waehrung"), "art": art,
                                                           "bank_konto_id": z.get("bank_konto_id")},
                            "buchungen": liste, "saldo_ab": saldo_ab, "stand_verlauf": stand_verlauf, "staende": (staende.get(zid) or [])[:STAND_VERLAUF],
                            "konto_waehrung": w_konto if art != "wallet" else str(z.get("waehrung") or "USDT").upper(), "transfer_da": t_da})
        except Exception as e:
            return _fehler("buchungen", e)

    @app.route("/admin/zahlungsmittel/umbuchung", methods=["POST", "OPTIONS"])
    def admin_zahlungsmittel_umbuchung():
        """FI12 Umbuchung zu einem anderen Zahlungsmittel derselben ID — bucht BEIDE Seiten in EINER Einfügung (Ausgang hier, Eingang dort), über
        umbuchung_id verbunden. {von, an, datum, betrag > 0, betrag_an? (andere Währung), notiz?}. Nur Konten mit Bankkonto."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        try:
            zv, za = _zm_erlaubt(K._uuid(body.get("von")), erlaubt), _zm_erlaubt(K._uuid(body.get("an")), erlaubt)
            if not zv or not za or str(zv["id"]) == str(za["id"]):
                return jsonify({"ok": False, "error": "Zwei verschiedene Zahlungsmittel wählen"}), 400
            if str(zv["user_id"]) != str(za["user_id"]):
                return jsonify({"ok": False, "error": "Umbuchung nur zwischen Zahlungsmitteln derselben ID"}), 400
            if not zv.get("bank_konto_id") or not za.get("bank_konto_id"):
                return jsonify({"ok": False, "error": "Umbuchung nur zwischen Konten (Wallets haben keine Buchungen)"}), 400
            try:
                b = round(float(str(body.get("betrag")).replace(",", ".")), 2)
                b_an = round(float(str(body.get("betrag_an") if body.get("betrag_an") not in (None, "") else b).replace(",", ".")), 2)
            except ValueError:
                return jsonify({"ok": False, "error": "Betrag ist keine Zahl"}), 400
            if not (0 < b < 1e9) or not (0 < b_an < 1e9):
                return jsonify({"ok": False, "error": "Betrag größer 0"}), 400
            tag = K._datum(body.get("datum"))
            if not tag:
                return jsonify({"ok": False, "error": "Datum JJJJ-MM-TT"}), 400
            notiz = _txt(body.get("notiz"), 200)
            uid_u = K._uuid(str(__import__("uuid").uuid4()))
            von = K._admin_uid() or None
            zeilen = [{"konto_id": zv["bank_konto_id"], "datum": tag, "betrag": -b, "art": B.UMBUCHUNG, "quelle": "hand", "umbuchung_id": uid_u,
                       "text": (f"an {za.get('name') or 'Zahlungsmittel'}" + (f" · {notiz}" if notiz else ""))[:300], "angelegt_von": von},
                      {"konto_id": za["bank_konto_id"], "datum": tag, "betrag": b_an, "art": B.UMBUCHUNG, "quelle": "hand", "umbuchung_id": uid_u,
                       "text": (f"von {zv.get('name') or 'Zahlungsmittel'}" + (f" · {notiz}" if notiz else ""))[:300], "angelegt_von": von}]
            try:
                A["sb_insert"]("bank_buchungen", zeilen)    # eine Einfügung = beide Seiten oder keine
            except Exception as e:
                txt = str(getattr(getattr(e, "response", None), "text", "") or "")
                if "umbuchung_id" in txt or "check" in txt.lower():
                    return jsonify({"ok": False, "error": "Umbuchung ist noch nicht eingerichtet (SQL FI12 fehlt)"}), 503
                raise
            return jsonify({"ok": True, "umbuchung_id": uid_u})
        except Exception as e:
            return _fehler("umbuchung", e)

    @app.route("/admin/zahlungsmittel/transfer", methods=["POST", "DELETE", "OPTIONS"])
    def admin_zahlungsmittel_transfer():
        """FI14 Transfer zwischen zwei Zahlungsmitteln (seit 07.12.2026 auch verschiedener IDs) (Konto ↔ Konto, Konto ↔ Wallet, Wallet ↔ Wallet). POST {von, nach, datum,
        betrag > 0 (gesendet, Währung der Quelle), betrag_an? (angekommen, Währung des Ziels; leer = Vorschlag 1:1 bzw. EZB-Kurs), notiz?} →
        RPC zm_transfer_buchen (eine Transaktion). DELETE {id} → Transfer weg, seine Bank-Zeilen gehen per Trigger mit.
        Ohne SQL FI14: Konto ↔ Konto wie die FI12-Umbuchung, mit Wallet 503 mit Grund."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        try:
            if request.method == "DELETE":
                tid = K._uuid(body.get("id"))
                rows = (K._sb("GET", "zm_transfer", {"select": "id,von_zm", "id": f"eq.{tid}"}) or []) if tid and _transfer_da() else []
                if not rows or not _zm_erlaubt(str(rows[0]["von_zm"]), erlaubt):
                    return jsonify({"ok": False, "error": "Transfer nicht gefunden"}), 404
                K._sb("DELETE", "zm_transfer", {"id": f"eq.{tid}"}, prefer="return=minimal")
                return jsonify({"ok": True})
            zv, za = _zm_erlaubt(K._uuid(body.get("von")), erlaubt), _zm_erlaubt(K._uuid(body.get("nach")), erlaubt)
            if not zv or not za or str(zv["id"]) == str(za["id"]):
                return jsonify({"ok": False, "error": "Zwei verschiedene Zahlungsmittel wählen"}), 400
            # Jede ID ↔ jede ID (Finn 07.12.2026: „die Zahl auswählen … dann das Geld zum anderen transferieren“ + „mit admin id soll man alles
            # transferieren können“) — das Admin-Gate oben und _zm_erlaubt für BEIDE Seiten bleiben. Der Transfer gehört der Absender-ID,
            # beim Firmenkonto als Absender der Empfänger-ID (sonst stünde er nur bei der Firma).
            p_user = str((za if zv.get("firma_konto") else zv)["user_id"])
            try:
                b = round(float(str(body.get("betrag")).replace(",", ".")), 2)
                b_an_roh = body.get("betrag_an")
                b_an = None if b_an_roh in (None, "") else round(float(str(b_an_roh).replace(",", ".")), 2)
            except ValueError:
                return jsonify({"ok": False, "error": "Betrag ist keine Zahl"}), 400
            if not (0 < b < 1e9) or (b_an is not None and not (0 < b_an < 1e9)):
                return jsonify({"ok": False, "error": "Betrag größer 0"}), 400
            tag = K._datum(body.get("datum"))
            if not tag:
                return jsonify({"ok": False, "error": "Datum JJJJ-MM-TT"}), 400

            def waehrung(z):
                if art_von(z) == "wallet":
                    return str(z.get("waehrung") or "USDT").upper()
                k = K._sb("GET", "bank_konten", {"select": "waehrung", "id": f"eq.{z['bank_konto_id']}"}) or [] if z.get("bank_konto_id") else []
                return str((k[0] if k else {}).get("waehrung") or bank_waehrung(str(z.get("waehrung") or "EUR").upper())).upper()
            for z in (zv, za):
                if art_von(z) == "konto" and not z.get("bank_konto_id"):
                    return jsonify({"ok": False, "error": f"„{z.get('name')}“ hat kein Bankkonto — erst „Stand setzen“ bzw. Konto neu anlegen"}), 400
            w_von, w_an = waehrung(zv), waehrung(za)
            fx = K._num((K.tageskurs() or {}).get("fx")) or 0.85
            if b_an is None:
                b_an = ankunft_vorschlag(b, w_von, w_an, fx)
                if b_an is None:
                    return jsonify({"ok": False, "error": f"Angekommen ({w_an}) eintragen — {w_von} → {w_an} ist nicht umrechenbar"}), 400
            gebuehr = transfer_gebuehr(b, w_von, b_an, w_an, fx)
            notiz = _txt(body.get("notiz"), 200)
            von = K._admin_uid() or None
            text_von = (f"an {za.get('name') or 'Zahlungsmittel'}" + (f" · {notiz}" if notiz else ""))[:300]
            text_an = (f"von {zv.get('name') or 'Zahlungsmittel'}" + (f" · {notiz}" if notiz else ""))[:300]
            if not _transfer_da():
                if zv.get("bank_konto_id") and za.get("bank_konto_id") and art_von(zv) == art_von(za) == "konto":
                    # ohne SQL FI14 wie die FI12-Umbuchung (zwei Zeilen in EINER Einfügung) — Gebühr steht dann nur in der Antwort
                    uid_u = K._uuid(str(__import__("uuid").uuid4()))
                    A["sb_insert"]("bank_buchungen", [
                        {"konto_id": zv["bank_konto_id"], "datum": tag, "betrag": -b, "art": B.UMBUCHUNG, "quelle": "hand", "umbuchung_id": uid_u, "text": text_von, "angelegt_von": von},
                        {"konto_id": za["bank_konto_id"], "datum": tag, "betrag": b_an, "art": B.UMBUCHUNG, "quelle": "hand", "umbuchung_id": uid_u, "text": text_an, "angelegt_von": von}])
                    return jsonify({"ok": True, "umbuchung_id": uid_u, "betrag_an": b_an, "gebuehr_eur": gebuehr, "als": "umbuchung"})
                return jsonify({"ok": False, "error": "Transfer mit Wallet ist noch nicht eingerichtet (SQL FI14 fehlt: sql/2026-11-30_fi14_transfer.sql)"}), 503
            # Wallet-Seite: passende on-chain-Bewegung gleich zuordnen (sonst später beim Anzeigen gesucht)
            def belegte(z):   # Gegenblick FI14: on-chain-Zeilen, die schon einem Transfer gehören, nie zweimal vergeben
                rows = K._sb("GET", "zm_transfer", {"select": "wallet_tx_von,wallet_tx_nach", "or": f"(von_zm.eq.{z['id']},nach_zm.eq.{z['id']})"}) or []
                return {k for r in rows for k in (r.get("wallet_tx_von"), r.get("wallet_tx_nach")) if k}
            tx_von = transfer_zuordnen(_wallet_txs(zv), "raus", b, tag, belegte(zv)) if art_von(zv) == "wallet" else None
            tx_an = transfer_zuordnen(_wallet_txs(za), "rein", b_an, tag, belegte(za)) if art_von(za) == "wallet" else None
            tid = K._sb("POST", "rpc/zm_transfer_buchen", body={
                "p_user": p_user, "p_von": str(zv["id"]), "p_nach": str(za["id"]), "p_datum": tag,
                "p_betrag": b, "p_waehrung": w_von, "p_betrag_an": b_an, "p_waehrung_an": w_an, "p_fx": fx, "p_gebuehr": gebuehr, "p_notiz": notiz,
                "p_von_konto": str(zv["bank_konto_id"]) if art_von(zv) == "konto" else None,
                "p_nach_konto": str(za["bank_konto_id"]) if art_von(za) == "konto" else None,
                "p_text_von": text_von, "p_text_nach": text_an, "p_wallet_tx_von": tx_von, "p_wallet_tx_nach": tx_an, "p_angelegt": von})
            return jsonify({"ok": True, "transfer_id": tid, "betrag_an": b_an, "waehrung": w_von, "waehrung_an": w_an, "gebuehr_eur": gebuehr,
                            "onchain": bool(tx_von or tx_an)})
        except Exception as e:
            return _fehler("transfer " + request.method, e)

    @app.route("/admin/zahlungsmittel/extern", methods=["POST", "DELETE", "OPTIONS"])
    def admin_zahlungsmittel_extern():
        """Externe Buchung (Finn 07.12.2026: „Transaktion hinzufügen … an externe Leute … wie zum Beispiel eine Quotenzahlung, 500“).
        POST {zahlungsmittel_id, richtung 'raus'|'rein', betrag > 0, gegenpartei, datum, notiz?} → eine Zeile in zm_extern_buchung (Vorzeichen aus
        der Richtung, Währung des Zahlungsmittels). DELETE {id} → weg. Gate + Gruppe wie /admin/zahlungsmittel."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        try:
            if request.method == "DELETE":
                xid = K._uuid(body.get("id"))
                rows = (K._sb("GET", "zm_extern_buchung", {"select": "id,zahlungsmittel_id", "id": f"eq.{xid}"}) or []) if xid else []
                if not rows or not _zm_erlaubt(str(rows[0]["zahlungsmittel_id"]), erlaubt):
                    return jsonify({"ok": False, "error": "Buchung nicht gefunden"}), 404
                K._sb("DELETE", "zm_extern_buchung", {"id": f"eq.{xid}"}, prefer="return=minimal")
                return jsonify({"ok": True})
            zid = K._uuid(body.get("zahlungsmittel_id"))
            z = _zm_erlaubt(zid, erlaubt) if zid else None
            if not z:
                return jsonify({"ok": False, "error": "Zahlungsmittel nicht gefunden"}), 404
            richtung = str(body.get("richtung") or "raus").lower()
            if richtung not in ("raus", "rein"):
                return jsonify({"ok": False, "error": "Richtung raus oder rein"}), 400
            try:
                b = round(float(str(body.get("betrag")).replace(",", ".")), 2)
            except ValueError:
                return jsonify({"ok": False, "error": "Betrag ist keine Zahl"}), 400
            if not (0 < b < 1e9):
                return jsonify({"ok": False, "error": "Betrag größer 0"}), 400
            tag = K._datum(body.get("datum"))
            heute = datetime.now(timezone.utc).date()
            if not tag or not ("2020-01-01" <= tag <= (heute + timedelta(days=1)).isoformat()):
                return jsonify({"ok": False, "error": "Datum JJJJ-MM-TT, nicht in der Zukunft"}), 400
            gegen = _txt(body.get("gegenpartei"), 120)
            if not gegen:
                return jsonify({"ok": False, "error": "An wen / von wem fehlt"}), 400
            if art_von(z) == "wallet":
                w = str(z.get("waehrung") or "USDT").upper()
            else:
                k = (K._sb("GET", "bank_konten", {"select": "waehrung", "id": f"eq.{z['bank_konto_id']}"}) or []) if z.get("bank_konto_id") else []
                w = str((k[0] if k else {}).get("waehrung") or bank_waehrung(str(z.get("waehrung") or "EUR").upper())).upper()
            try:
                neu = A["sb_insert"]("zm_extern_buchung", {"zahlungsmittel_id": zid, "user_id": str(z["user_id"]), "datum": tag,
                                                           "betrag": -b if richtung == "raus" else b, "waehrung": w, "gegenpartei": gegen,
                                                           "notiz": _txt(body.get("notiz"), 200), "angelegt_von": K._admin_uid() or None})
            except Exception as e:
                if "zm_extern_buchung" in str(getattr(getattr(e, "response", None), "text", "") or ""):
                    return jsonify({"ok": False, "error": "Externe Buchung ist noch nicht eingerichtet (sql/2026-12-07_zm_extern_buchung.sql fehlt)"}), 503
                raise
            return jsonify({"ok": True, "buchung": neu, "waehrung": w, "zaehlt": extern_zaehlt(z)})
        except Exception as e:
            return _fehler("extern " + request.method, e)

    @app.route("/admin/zahlungsmittel/stand", methods=["POST", "DELETE", "OPTIONS"])
    def admin_zahlungsmittel_stand():
        """FI9: POST {zahlungsmittel_id, betrag, stichtag JJJJ-MM-TT, notiz?} → neuer Stichtag-Stand (ersetzt den alten für die Rechnung, der
        Verlauf bleibt) · DELETE {id} → einen falsch eingetragenen Stand entfernen. Gate + Gruppe wie /admin/zahlungsmittel."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        try:
            if request.method == "DELETE":
                sid = K._uuid(body.get("id"))
                rows = (K._sb("GET", "zahlungsmittel_stand", {"select": "id,zahlungsmittel_id", "id": f"eq.{sid}"}) or []) if sid else []
                if not rows or not _zm_erlaubt(str(rows[0]["zahlungsmittel_id"]), erlaubt):
                    return jsonify({"ok": False, "error": "Stand nicht gefunden"}), 404
                K._sb("DELETE", "zahlungsmittel_stand", {"id": f"eq.{sid}"}, prefer="return=minimal")
                return jsonify({"ok": True})
            zid = K._uuid(body.get("zahlungsmittel_id"))
            z = _zm_erlaubt(zid, erlaubt) if zid else None
            if not z:
                return jsonify({"ok": False, "error": "Zahlungsmittel nicht gefunden"}), 404
            roh = body.get("betrag")
            if roh is None or str(roh).strip() == "":
                return jsonify({"ok": False, "error": "Betrag fehlt (0 ist erlaubt)"}), 400
            try:
                betrag = round(float(str(roh).replace(",", ".")), 2)
            except ValueError:
                betrag = None
            if betrag is None or betrag != betrag or abs(betrag) > 1e11:   # nan/inf (Gegenblick)
                return jsonify({"ok": False, "error": "Betrag ist keine Zahl"}), 400
            tag = K._datum(body.get("stichtag"))
            heute = datetime.now(timezone.utc).date()
            if not tag or not ("2020-01-01" <= tag <= (heute + timedelta(days=1)).isoformat()):
                return jsonify({"ok": False, "error": "Stichtag JJJJ-MM-TT, nicht in der Zukunft"}), 400
            w_st = str(z.get("waehrung") or "EUR").upper()[:10]
            if w_st == BEIDES:   # FI12: „beides“ — je Währung ein Stand
                w_st = str(body.get("waehrung") or "").upper()
                if w_st not in ("EUR", "USD"):
                    return jsonify({"ok": False, "error": "Bei „beides“ die Währung des Stands angeben (EUR oder USD)"}), 400
            neu = A["sb_insert"]("zahlungsmittel_stand", {"zahlungsmittel_id": zid, "user_id": str(z["user_id"]), "betrag": betrag,
                                                          "waehrung": w_st, "stichtag": tag,
                                                          "notiz": _txt(body.get("notiz"), 300), "gesetzt_von": K._admin_uid() or None})
            return jsonify({"ok": True, "stand": neu})
        except Exception as e:
            if "zahlungsmittel_stand" in str(getattr(getattr(e, "response", None), "text", "") or ""):
                return jsonify({"ok": False, "error": "Stand setzen ist noch nicht eingerichtet (SQL FI9 fehlt)"}), 503
            return _fehler("stand", e)

    @app.route("/admin/zahlungsmittel/firma", methods=["PATCH", "OPTIONS"])
    def admin_zahlungsmittel_firma():
        """FI7: Firmen-Standard setzen/entfernen. PATCH {user_id, firma, zahlungsmittel_id} (gleiche ID, aktiv; ersetzt einen vorhandenen
        Standard dieser Firma auch in anderer Schreibweise) | {user_id, firma, zahlungsmittel_id: null} = entfernen. Gate wie /admin/zahlungsmittel."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        uid = K._uuid(body.get("user_id"))
        firma = re.sub(r"\s+", " ", str(body.get("firma") or "")).strip()[:80]
        # ZM live (06.12.2026): rolle "payout" = Spalte „Payout an“ (zahlungsmittel_firma_payout), sonst wie bisher „Kauf mit“ (FI7)
        tab = "zahlungsmittel_firma_payout" if body.get("rolle") == "payout" else "zahlungsmittel_firma"
        if not uid or not firma:
            return jsonify({"ok": False, "error": "user_id und firma nötig"}), 400
        if not B._uid_gruppe(uid) or not K._darf(erlaubt, B._uid_gruppe(uid)):
            return jsonify({"ok": False, "error": "ID nicht freigegeben"}), 403
        try:
            zid = K._uuid(body.get("zahlungsmittel_id")) if body.get("zahlungsmittel_id") else ""
            # Gegenblick FI7: erst prüfen, dann löschen — ein ungültiges Zahlungsmittel darf den bisherigen Firmen-Standard nicht wegnehmen
            if zid:
                z = K._sb("GET", "zahlungsmittel", {"select": "id,user_id,aktiv", "id": f"eq.{zid}"}) or []
                if not z or str(z[0].get("user_id")) != uid or z[0].get("aktiv") is False:
                    return jsonify({"ok": False, "error": "Zahlungsmittel gehört nicht zu dieser ID"}), 400
            # alte Zeile(n) dieser Firma — auch andere Schreibweise — weg (Index auf lower(btrim(firma)) ließe sonst kein Upsert zu)
            alte = [r for r in _firmen_std({uid}, tab) if firma_norm(r.get("firma")) == firma_norm(firma)]
            for r in alte:
                K._sb("DELETE", tab, {"user_id": f"eq.{uid}", "firma": f"eq.{r['firma']}"}, prefer="return=minimal")
            if not zid:
                return jsonify({"ok": True, "entfernt": True})
            try:
                A["sb_insert"](tab, {"user_id": uid, "firma": firma, "zahlungsmittel_id": zid,
                                                         "updated_at": datetime.now(timezone.utc).isoformat()})
            except Exception:
                for r in alte:                                   # Einfügen gescheitert → bisherigen Standard zurücklegen
                    try:
                        A["sb_insert"](tab, {"user_id": uid, "firma": r["firma"], "zahlungsmittel_id": r["zahlungsmittel_id"],
                                                                 "updated_at": datetime.now(timezone.utc).isoformat()})
                    except Exception:
                        pass
                raise
            return jsonify({"ok": True, "firma": firma, "zahlungsmittel_id": zid})
        except Exception as e:
            return _fehler("firma", e)

    @app.route("/zahlungsmittel/auswahl", methods=["GET", "OPTIONS"])
    def zahlungsmittel_auswahl():
        """FI4: aktive Zahlungsmittel EINER ID für das Feld „bezahlt mit“ beim Konto-Kauf → {ok, zahlungsmittel:[{id,name,art,waehrung,standard}]}.
        Die eigene ID darf immer (Login = user_id oder ohne user_id), eine fremde nur mit dem Admin-Gate für ihre Gruppe (wie /admin/zahlungsmittel).
        Nur Name/Art/Währung — keine Adresse, keine Salden."""
        if request.method == "OPTIONS":
            return "", 200
        uid_login, err = A["_wd_login"]()           # derselbe Login-Check wie kapital_app._gate
        if err:
            return err
        ziel = K._uuid(request.args.get("user_id")) or str(uid_login or "")
        if not ziel:
            return jsonify({"ok": False, "error": "user_id fehlt"}), 400
        if ziel != str(uid_login):
            erlaubt, err = K._gate()
            if err:
                return err
            if not B._uid_gruppe(ziel) or not K._darf(erlaubt, B._uid_gruppe(ziel)):
                return jsonify({"ok": False, "error": "ID nicht freigegeben"}), 403
        try:
            rows = K._sb("GET", "zahlungsmittel", {"select": _felder_sel(), "user_id": f"eq.{ziel}", "aktiv": "eq.true",
                                                   "order": "standard.desc,created_at.asc,id.asc"}) or []
        except Exception as e:
            return _fehler("auswahl", e)
        # FI7: Firmen-Standards dieser ID ({firma klein: zm_id}) — das Feld „Bezahlt mit“ zeigt sie vorausgewählt, sobald die Firma feststeht
        ids = {str(z["id"]) for z in rows}
        fstd = {firma_norm(r.get("firma")): str(r.get("zahlungsmittel_id")) for r in _firmen_std({ziel}) if str(r.get("zahlungsmittel_id")) in ids}
        return jsonify({"ok": True, "zahlungsmittel": [{"id": str(z["id"]), "name": z.get("name") or "", "art": art_von(z),
                                                        # 21.12.2026: anbieter mit raus — „Payout an“ zeigt nur noch die Arten, die Finanzen → Kunden zeigt
                                                        "anbieter": z.get("anbieter") or "",
                                                        "waehrung": z.get("waehrung"), "standard": bool(z.get("standard")),
                                                        "payout_eingang": bool(z.get("payout_eingang")),   # ZM1: Vorbelegung beim „erhalten“
                                                        # Firmenkonto (HT-Binance) — Finn 07.12.2026: „damit kann man keine acc kaufen“ → die Kauf-Felder blenden es aus
                                                        "firma_konto": bool(z.get("firma_konto"))} for z in rows],
                        "firmen_std": fstd,
                        # ZM live (06.12.2026): „Payout an“ je Firma → Vorwahl im Fenster „Payout anfragen“
                        "firmen_payout": {firma_norm(r.get("firma")): str(r.get("zahlungsmittel_id"))
                                          for r in _firmen_std({ziel}, "zahlungsmittel_firma_payout") if str(r.get("zahlungsmittel_id")) in ids}})

    @app.route("/admin/zahlungsmittel/kaeufe-ohne", methods=["GET", "OPTIONS"])
    def admin_zahlungsmittel_kaeufe_ohne():
        """ZM2-B (Finn 02.12.2026: jeder Kauf trägt ein Zahlungsmittel, fehlende lassen sich in einem Klick zuordnen): Käufe ohne Zahlungsmittel der IDs EINER
        Gruppe (?gruppe=, sonst HT bzw. die des Verwalters — Gate/Gruppenwahl genau wie GET /admin/zahlungsmittel ohne user_id) ab ?seit= (Standard ZM2_SEIT).
        Kauf = kind account_purchase — dieselbe Art, die der Trigger transactions_zahlungsmittel_setzen als Kauf vorbelegt (Resets sind ebenfalls
        account_purchase). → {ok, kaeufe: [{tx_id, user_id, name, firma, konto, betrag, waehrung, am, art}], mehr}; neueste zuerst, höchstens ZM2_DECKEL."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        seit = str(request.args.get("seit") or ZM2_SEIT).strip()[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", seit):
            return jsonify({"ok": False, "error": "seit: JJJJ-MM-TT"}), 400
        try:
            gruppen = B._gruppen(erlaubt)
            gid = B._gruppe_waehlen(gruppen, K._uuid(request.args.get("gruppe")))
            if not gid:
                return jsonify({"ok": False, "error": "Keine Gruppe freigegeben"}), 403
            uids = B._mitglieder(gid)
            rows = A["_sb_all"]("transactions", {"select": "id,user_id,amount,currency,occurred_at,account_name,account_firm,notes",
                                                 "kind": "eq.account_purchase", "zahlungsmittel_id": "is.null", "user_id": K._in(uids),
                                                 "occurred_at": f"gte.{seit}", "order": "occurred_at.desc,id.desc"}) if uids else []
            namen = B._namen()
        except Exception as e:
            return _fehler("kaeufe-ohne", e)
        rows = rows or []
        return jsonify({"ok": True, "gruppe": gid, "seit": seit, "mehr": len(rows) > ZM2_DECKEL,
                        "kaeufe": [kauf_ohne_zeile(r, namen) for r in rows[:ZM2_DECKEL]]})

    @app.route("/admin/zahlungsmittel/kauf", methods=["PATCH", "OPTIONS"])
    def admin_zahlungsmittel_kauf():
        """ZM2-B: PATCH {tx_ids: [...], zahlungsmittel_id, ueberschreiben?} → transactions.zahlungsmittel_id dieser Kauf-Buchungen. Alles-oder-nichts: jede
        Buchung muss existieren, ein Kauf sein (account_purchase) und derselben ID gehören wie das Zahlungsmittel; das Zahlungsmittel aktiv und in einer
        erlaubten Gruppe (_zm_erlaubt, wie die übrigen Schreibwege); schon zugeordnete (anderes Zahlungsmittel) nur mit ueberschreiben: true — sonst wird die
        ganze Anfrage abgelehnt, nichts teilweise. Geändert wird NUR zahlungsmittel_id (Trigger: transactions_zahlungsmittel_setzen prüft nur aktiv + gleiche
        ID, set_updated_at setzt updated_at, set_kapitel reagiert nur auf account_id — Betrag/Datum/Stand/Kapital/Kapitel bleiben). → {ok, gesetzt}."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        ids, fehler = kauf_ids_pruefen(body.get("tx_ids"))
        if fehler:
            return jsonify({"ok": False, "error": fehler}), 400
        zid = K._uuid(body.get("zahlungsmittel_id"))
        ueber = body.get("ueberschreiben") is True
        try:
            z = _zm_erlaubt(zid, erlaubt) if zid else None
            if not z:
                return jsonify({"ok": False, "error": "Zahlungsmittel nicht gefunden"}), 404
            if z.get("aktiv") is False:
                return jsonify({"ok": False, "error": "Zahlungsmittel ist archiviert — erst wieder aktivieren"}), 409
            uid = str(z["user_id"])
            rows = []
            for i in range(0, len(ids), 80):
                rows += K._sb("GET", "transactions", {"select": "id,user_id,kind,zahlungsmittel_id", "id": K._in(ids[i:i + 80])}) or []
            code, grund = kauf_zuordnen_pruefen(rows, ids, uid, zid, ueber)
            if code:
                return jsonify({"ok": False, "error": grund}), code
            for i in range(0, len(ids), 80):
                filt = {"id": K._in(ids[i:i + 80]), "kind": "eq.account_purchase", "user_id": f"eq.{uid}"}
                if not ueber:   # zwischen Prüfen und Schreiben zugeordnet → nicht überschreiben
                    filt["or"] = f"(zahlungsmittel_id.is.null,zahlungsmittel_id.eq.{zid})"
                A["sb_update"]("transactions", filt, {"zahlungsmittel_id": zid})
            nach = []
            for i in range(0, len(ids), 80):
                nach += K._sb("GET", "transactions", {"select": "id", "id": K._in(ids[i:i + 80]), "zahlungsmittel_id": f"eq.{zid}"}) or []
        except Exception as e:
            return _fehler("kauf", e)
        n = len(nach)
        if n != len(ids):
            return jsonify({"ok": False, "gesetzt": n, "error": f"nur {n} von {len(ids)} zugeordnet — inzwischen geändert, bitte neu laden"}), 409
        return jsonify({"ok": True, "gesetzt": n})

    @app.route("/admin/zahlungsmittel/eintrag", methods=["POST", "PATCH", "DELETE", "OPTIONS"])
    def admin_zahlungsmittel_eintrag():
        """POST {user_id, art: wallet|konto, name, waehrung, kennung?, notiz?, bank_konto_id? | wallet_adresse?, start_saldo?} — Konto ohne
        bank_konto_id legt das Bankkonto mit an (FI3) · PATCH {id, name?, waehrung?, kennung?,
        notiz?, standard: true, aktiv?} · DELETE {id} — ohne Buchungen weg, sonst archiviert (Antwort archiviert: true)."""
        if request.method == "OPTIONS":
            return "", 200
        erlaubt, err = K._gate()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        try:
            if request.method == "POST":
                uid = K._uuid(body.get("user_id"))
                if not uid or not B._uid_gruppe(uid) or not K._darf(erlaubt, B._uid_gruppe(uid)):
                    return jsonify({"ok": False, "error": "ID nicht freigegeben"}), 403
                f, fehler = felder(body, True)
                if f is not None and "konto_gruppe" in f and not _gruppe_da():
                    f.pop("konto_gruppe")
                if fehler:
                    return jsonify({"ok": False, "error": fehler}), 400
                art, fehler = art_pruefen(body)
                if fehler:
                    return jsonify({"ok": False, "error": fehler}), 400
                v, fehler = _verknuepfung(body, uid)
                if fehler:
                    return jsonify({"ok": False, "error": fehler}), 400
                if art == "wallet":
                    f["waehrung"] = f.get("waehrung") if f.get("waehrung") in ("USDT", "USDC", "USD") else "USDT"   # Bestände kommen in USDT
                elif f["waehrung"] not in KONTO_WAEHRUNGEN:
                    return jsonify({"ok": False, "error": "Konto: Währung EUR oder USD"}), 400
                neues_konto = None
                if art == "konto" and not v.get("bank_konto_id"):
                    # FI3: Konto = bank_konten-Zeile (Saldo aus Buchungen, Auszüge wie Bankkonto) — Name als „Bank“, Zweck Sonstiges
                    neues_konto = A["sb_insert"]("bank_konten", {"user_id": uid, "zweck": "Sonstiges", "bank": f["name"][:80],
                                                                 "waehrung": bank_waehrung(f["waehrung"]), "start_saldo": round(K._num(body.get("start_saldo")), 2),
                                                                 "angelegt_von": KONTO_MARKE})
                    if not neues_konto or not neues_konto.get("id"):
                        return jsonify({"ok": False, "error": "Konto nicht anlegbar"}), 502
                    v["bank_konto_id"] = str(neues_konto["id"])
                vorher = _liste_der_id(uid)
                erstes = not any(z.get("standard") for z in vorher)                   # erstes (oder keins Standard) → wird Standard
                zeile = dict(f, **v, user_id=uid, standard=False, angelegt_von=K._admin_uid() or None, art=art)
                try:
                    try:
                        neu = A["sb_insert"]("zahlungsmittel", zeile)
                    except Exception:
                        # Review FI3: art nur weglassen, wenn die Spalte wirklich fehlt (SQL noch nicht eingespielt) — ein kurzer Netzfehler bei der
                        # Prüfung ließ sonst eine Wallet ohne art speichern, nach dem SQL stünde sie als 'konto' da
                        if _art_da():
                            raise
                        zeile.pop("art", None)
                        neu = A["sb_insert"]("zahlungsmittel", zeile)
                except Exception:
                    if neues_konto:                                                     # kein leeres Bankkonto zurücklassen
                        K._sb("DELETE", "bank_konten", {"id": f"eq.{neues_konto['id']}", "angelegt_von": f"eq.{KONTO_MARKE}"}, prefer="return=minimal")
                    raise
                if erstes and neu and neu.get("id"):
                    _standard_setzen(uid, str(neu["id"]))
                return jsonify({"ok": True, "zahlungsmittel": neu, "standard": erstes})
            zid = K._uuid(body.get("id"))
            z = _zm_erlaubt(zid, erlaubt) if zid else None
            if not z:
                return jsonify({"ok": False, "error": "Zahlungsmittel nicht gefunden"}), 404
            uid = str(z["user_id"])
            if request.method == "DELETE":
                b = _bank_daten([str(z["bank_konto_id"])]) if z.get("bank_konto_id") else {}
                tx, tx_ok = _tx_anzahl([zid])
                if not tx_ok:
                    return jsonify({"ok": False, "error": "Buchungen nicht lesbar — lieber archivieren (✎ → Archivieren)"}), 409
                ist_belegt = belegt(z, {str(z.get("bank_konto_id")): (b.get(str(z.get("bank_konto_id"))) or {}).get("anzahl") or 0}, tx)
                nachf = standard_nachfolger(_liste_der_id(uid), zid) if z.get("standard") else None
                # FI13 (Finn 30.11.2026: „ich kann nix löschen“): Anzahl Buchungen mit zurück, damit die Meldung „hat N Buchungen → archiviert“ sagt
                n_buch = (tx.get(zid) or 0) + ((b.get(str(z.get("bank_konto_id") or "")) or {}).get("anzahl") or 0)
                grund = (f"{n_buch} Buchung" + ("" if n_buch == 1 else "en")) if ist_belegt else None
                if not ist_belegt:
                    # Prüfer FI6: andere Verweise (z. B. pending_payouts.bank_zahlungsmittel_id) zählt _tx_anzahl nicht — scheitert das Löschen
                    # am Fremdschlüssel, wird archiviert statt mit 502 abzubrechen
                    try:
                        K._sb("DELETE", "zahlungsmittel", {"id": f"eq.{zid}"}, prefer="return=minimal")
                    except Exception:
                        ist_belegt = True
                        grund = "Payout verknüpft"   # FI13: Grund für die Meldung „→ wird archiviert“
                        try:   # Gegenblick FI14: ein Transfer (on delete restrict) hält es genauso fest
                            if _transfer_da() and K._sb("GET", "zm_transfer", {"select": "id", "or": f"(von_zm.eq.{zid},nach_zm.eq.{zid})", "limit": "1"}):
                                grund = "Transfer verknüpft"
                        except Exception:
                            pass
                if ist_belegt:
                    A["sb_update"]("zahlungsmittel", {"id": f"eq.{zid}"},
                                   dict({"aktiv": False, "standard": False, "updated_at": datetime.now(timezone.utc).isoformat()},
                                        **({"payout_eingang": False} if _pe_da() else {})))   # ZM1: archiviert ist nie Payout-Eingang
                else:
                    # FI3: ein hier angelegtes, leeres Bankkonto geht mit (keine Buchung — sonst wäre es belegt —, Auszüge zuerst wie bank_app)
                    bk = b.get(str(z.get("bank_konto_id") or "")) or {}
                    auszuege = (K._sb("GET", "bank_auszuege", {"select": "id", "konto_id": f"eq.{z['bank_konto_id']}", "limit": "1"}) or []) if bk.get("von_zm") else [1]
                    if bk.get("von_zm") and not bk.get("anzahl") and not auszuege:   # Review FI3: hochgeladene Auszüge nie still mitlöschen
                        K._sb("DELETE", "bank_konten", {"id": f"eq.{z['bank_konto_id']}", "angelegt_von": f"eq.{KONTO_MARKE}"}, prefer="return=minimal")
                if z.get("standard") and nachf:
                    _standard_setzen(uid, nachf)
                return jsonify({"ok": True, "archiviert": ist_belegt, "buchungen": n_buch, "grund": grund if ist_belegt else None,
                                "neuer_standard": nachf if z.get("standard") else None})
            # PATCH
            f, fehler = felder(body, False)
            if fehler:
                return jsonify({"ok": False, "error": fehler}), 400
            if "konto_gruppe" in f and not _gruppe_da():
                f.pop("konto_gruppe")   # FI10-SQL noch nicht eingespielt
            if "aktiv" in body:
                f["aktiv"] = bool(body.get("aktiv"))
                if not f["aktiv"]:
                    f["standard"] = False
                    if _pe_da():
                        f["payout_eingang"] = False   # ZM1: archiviert ist nie Payout-Eingang
            # ZM1 (Finn 02.12.2026): {id, payout_eingang: true|false} — true setzt es hier und nimmt es allen anderen derselben ID, false nimmt es weg
            pe = body.get("payout_eingang") if "payout_eingang" in body else None
            if "payout_eingang" in body:
                if not isinstance(pe, bool):
                    return jsonify({"ok": False, "error": "payout_eingang: true oder false"}), 400
                if not _pe_da():
                    return jsonify({"ok": False, "error": "Payout-Eingang noch nicht verfügbar (SQL 2026-12-02_zm1_payout_eingang.sql fehlt)"}), 409
                if pe and f.get("aktiv") is False:
                    return jsonify({"ok": False, "error": "Payout-Eingang und Archivieren gehen nicht zusammen"}), 400
                if pe and z.get("aktiv") is False and not f.get("aktiv"):
                    return jsonify({"ok": False, "error": "Archiviertes Zahlungsmittel erst wieder aktivieren"}), 400
                if pe is False and f.get("aktiv") is not False:
                    f["payout_eingang"] = False
            if body.get("standard") is True:
                if f.get("aktiv") is False:            # Review FI2: Standard + Archivieren in einem Aufruf ließe die ID ohne Standard
                    return jsonify({"ok": False, "error": "Standard und Archivieren gehen nicht zusammen"}), 400
                if z.get("aktiv") is False and not f.get("aktiv"):
                    return jsonify({"ok": False, "error": "Archiviertes Zahlungsmittel erst wieder aktivieren"}), 400
            elif not f and pe is not True:
                return jsonify({"ok": False, "error": "nichts zu ändern"}), 400
            if "waehrung" in f and art_von(z) == "konto":
                # FI3: Konto-Währung = Währung des Bankkontos (Saldo rechnet dort) — nur EUR/USD, und beide gleich halten
                if f["waehrung"] not in KONTO_WAEHRUNGEN:
                    return jsonify({"ok": False, "error": "Konto: Währung EUR oder USD"}), 400
                if z.get("bank_konto_id"):
                    # Review FI3: das ✎-Formular schickt die Währung immer mit — nur bei echter Abweichung ins Bankkonto schreiben (sonst setzte ein
                    # Umbenennen eine auf der Bankkonto-Seite geänderte Währung still zurück)
                    alt = K._sb("GET", "bank_konten", {"select": "waehrung", "id": f"eq.{z['bank_konto_id']}"}) or []
                    if alt and alt[0].get("waehrung") != bank_waehrung(f["waehrung"]):
                        A["sb_update"]("bank_konten", {"id": f"eq.{z['bank_konto_id']}"}, {"waehrung": bank_waehrung(f["waehrung"])})
            if f:
                A["sb_update"]("zahlungsmittel", {"id": f"eq.{zid}"}, dict(f, updated_at=datetime.now(timezone.utc).isoformat()))
            nachf = None
            if body.get("standard") is True:
                _standard_setzen(uid, zid)
            elif f.get("aktiv") is False and z.get("standard"):
                nachf = standard_nachfolger(_liste_der_id(uid), zid)
                if nachf:
                    _standard_setzen(uid, nachf)
            elif f.get("aktiv") is True and not any(x.get("standard") for x in _liste_der_id(uid)):
                _standard_setzen(uid, zid)                                             # einziges aktives wieder da → Standard
            if pe is True:
                if not _payout_eingang_setzen(uid, zid):
                    return jsonify({"ok": False, "error": "Payout-Eingang nicht gesetzt (Zahlungsmittel archiviert?)"}), 409
            neu = (K._sb("GET", "zahlungsmittel", {"select": _felder_sel(), "id": f"eq.{zid}"}) or [None])[0]   # ZM1: frischer Stand für die Antwort
            return jsonify({"ok": True, "neuer_standard": nachf, "zahlungsmittel": neu})
        except Exception as e:
            return _fehler("eintrag " + request.method, e)
