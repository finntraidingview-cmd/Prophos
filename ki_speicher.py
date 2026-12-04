"""KA1 (02.12.2026) — PC-Agent Version 0, Speicher-Schicht zwischen PROPHOS (app.py), KOPF (ki_kopf.py) und HELFER (pc-helfer/, über die Türen in app.py).

Finn 02.12.2026: „Ich lasse es gleich bauen … echte Mausklicks und Prophos–Kopf–Helfer … Learning by Doing … im ersten PC bei Finn als Test installieren.“
Aufbau: PROPHOS gibt Auftrag + Freigabe (Tabellen ki_auftraege / ki_schritte / ki_wissen, Schalter ki_einstellung), der KOPF entscheidet jeden Schritt und
legt ihn hier an (ki_schritt_anlegen), der HELFER holt ihn über POST /ki/helfer/abholen, führt ihn mit echter Maus/Tastatur aus und meldet über
POST /ki/helfer/melden (Foto ins private Storage ki-fotos). Die SPERRE ki_pc_frei (app.py, Rechnung hier: pc_frei_rechnen) gilt bei jedem Abholen und
Melden: läuft auf dem PC ein Plan, ist ein Hedge offen, steht ein Start an oder ein Puls-/Balance-Auftrag — nie ein Schritt.

Dieses Modul importiert app.py NICHT (ki_kopf.py darf es ohne die 60.000 Zeilen laden). app.py ruft beim Start einrichten(...) und reicht die
Datenbank-Funktionen (sb_select/insert/update, Storage) und die Sperre (ki_pc_frei) herein. Ohne einrichten() wirft jede DB-Funktion RuntimeError.
Version 0: nur Test-Aufträge von Hand (Admin-Tür), keine Geld-Freigabe, keine Passwörter, keine automatischen Aufträge.
"""
import base64
import re
import time
from datetime import datetime, timedelta, timezone

KI_STATUS = ("offen", "laeuft", "wartet", "braucht_finn", "fertig", "fehler", "abgebrochen")
KI_STATUS_ENDE = ("fertig", "fehler", "abgebrochen")
KOPF_NEU_GRUND = "Kopf neu gestartet"   # ki_aufraeumen → Schritt verworfen; ki_schritt_anlegen meldet dem alten Kopf dann „kopf_neu“
KI_SCHRITT_STATUS = ("wartet_helfer", "beim_helfer", "erledigt", "verworfen")
AKTION_TYPEN = ("foto", "maus_bewegen", "klick", "doppelklick", "rechtsklick", "ziehen", "tippen", "taste", "scrollen", "url_oeffnen", "warten",
                "programm_starten", "datei",   # KB3 Zone 1 (Helfer 0.7.0): der Helfer prüft Zone, Programm-Liste und Ordner selbst
                "befehl_ausfuehren", "pc_neustart", "pc_herunterfahren",   # KB3 Zone 2 (Helfer 0.8.0): Befehls-Liste/Ruhe prüft der Helfer
                "installer_starten",   # KB3 Zone 3 (Helfer 0.9.0) …
                "zwischenablage")   # Helfer 0.9.38: Zwischenablage nur lesen (Finn 03.12.2026) — KB3 Zone 3 (Helfer 0.9.0): Installer-Liste, Fingerabdruck, Ruhe prüft der Helfer
AKTION_MIT_XY = ("maus_bewegen", "klick", "doppelklick", "rechtsklick", "ziehen")   # ziehen (Helfer 0.9.17): x/y = Start, x2/y2 = Ende
# KB1 (02.12.2026, Finn: „keine 20 oder 30 Minuten Puffer … 1 Minute davor, 1 Minute danach“): kurze Fenster um jeden Vorgang statt 45 min Vorlauf.
# vorlauf_sek / nachlauf_sek um Starts, Puls-Aufträge, Auto-Close, Neustart; nach_ende_sek nach einem Trade-Ende (End-Lesung). Untergrenze 10 s (KP1, vorher 30), Obergrenze 1 h.
# KP1 (03.12.2026, Finn: „einfach die ganze Zeit machen, und wenn Prio 1 kommt, einfach kurz pausieren“): Sekunden statt Minuten. Begründung aus dem Code:
# der Helfer bekommt ≥ KI_ABHOL_REST_S (15 s, app.py) vor Fensterbeginn keinen Schritt mehr, der Kopf legt ≥ KI_SCHRITT_FENSTER_S (20 s) davor keinen mehr an,
# der frei-Stand am PC ist ≤ 4 s alt (helfer_kern.FREI_MAX_ALTER_S) — mit vorlauf 20 s ist Atlas' letzte Eingabe ≥ 35 s vor dem Start-Klick fertig. Was
# danach doch kollidiert, fängt der Helfer lokal vor JEDEM Eingabe-Ereignis (Vorrang-Signal KB2: Puls wartet höchstens 1,5 s, Mausbahn bricht sofort ab).
KI_EINSTELLUNG_STANDARD = {"an": False, "pcs": [], "vorlauf_sek": 20, "nachlauf_sek": 30, "nach_ende_sek": 120, "tagesdeckel_usd": 10.0,
                           "neustart_vorlauf_min": 30,   # KB1c: Neustart nur ohne Start in den nächsten 30 min (5–240)
                           # KC1 Impulse (Finn 02.12.2026: „Prophos gibt den Impuls“): Quellen Standard AUS, Tages-Deckel je Quelle und gesamt, Wiedervorlage
                           "quellen": [], "impuls_deckel": {"review": 10, "mail": 20, "fehlstart": 5, "payout": 10, "aktivieren": 5}, "impuls_deckel_gesamt": 20,
                           "wiedervorlage_h": 24, "impuls_review_vorstufe": True, "impuls_fehlstart_vorstufe": True}   # KC2: Review erst als nur_lesen-Vorstufe
KI_QUELLEN = ("review", "mail", "fehlstart", "payout", "aktivieren")   # aktivieren (03.12.2026): bestandenes Konto nach Zufallszeit bei der Firma hochstufen (ki_firma_ablauf)
# ZONEN je PC im Backend (Prüfer-Empfehlung 02.12.2026, Restlücke der lokalen Helfer-Config): offen ist nur, was die lokale Datei am PC UND die Admin-
# Einstellung zonen_je_pc erlauben — weder eine lokale Manipulation noch das Backend allein öffnet etwas. browser_eigen ist immer offen (Standard).
KI_ZONEN = ("browser_eigen", "browser_normal", "tippen", "programme", "dateien", "shell", "shell_frei", "system", "installer")   # wie pc-helfer helfer_kern.ZONEN
KI_ZONE_STANDARD = ("browser_eigen",)


def zonen_backend(einst, pc_id):
    """→ Liste der im Backend freigegebenen Zonen dieses PCs: browser_eigen + ki_einstellung.zonen_je_pc[pc_id] (nur bekannte)."""
    z = ((einst or {}).get("zonen_je_pc") or {}).get(str(pc_id or ""), [])
    # Finn 03.12.2026 („Atlas kann Paint doch alleine öffnen“): programme ist immer offen — der Helfer startet nur seine feste Liste (Editor, Paint)
    z = list(z if isinstance(z, (list, tuple)) else []) + ["programme", "tippen"]   # tippen dazu: „Öffne Paint“ = Windows-Suche, Name tippen, Enter — muss ohne Sonderfreigabe gehen
    return list(KI_ZONE_STANDARD) + [x for x in KI_ZONEN if x in z and x not in KI_ZONE_STANDARD]


def zonen_schnitt(helfer, backend):
    """→ Schnittmenge der vom Helfer gemeldeten offenen Zonen mit zonen_backend (Reihenfolge wie KI_ZONEN). Fehlt die Helfer-Liste → nur browser_eigen,
    wenn das Backend es erlaubt (Standard)."""
    h = {str(x).strip().lower() for x in helfer} if isinstance(helfer, (list, tuple)) else set(KI_ZONE_STANDARD)
    b = set(backend or ())
    return [x for x in KI_ZONEN if x in h and x in b]
KI_SEK_GRENZEN = (10, 3600)   # KP1: Untergrenze 10 s (vorher 30)
KI_SCHRITT_FENSTER_S = 20       # KB1: ein Schritt beginnt nur, wenn das freie Fenster noch mindestens so lange offen ist (warten: + sekunden)
KI_WARTEN_MAX_S = 60            # aktion warten: höchstens so lange (der Helfer schläft sonst den PC-Takt weg)
KI_TIPPEN_MAX = 2000
KI_TIPPEN_SCHRITT_MAX = 40   # KA3-Helfer helfer_kern.TEXT_MAX (AL2 03.12.2026: Helfer 0.9.3/KT1 nimmt 40, vorher 60)            # Zeichen je tippen-Schritt
KI_SCHRITT_ZEITLIMIT_S = 120    # so lange wartet ki_schritt_anlegen auf die Meldung des Helfers
KI_WARTET_ERNEUT_S = 120        # PC unfrei → Auftrag wartet, frühestens dann wieder
KI_SIGNAL_FRISCH_MIN = 30       # wartende order_signale der IDs älter als das zählen nicht mehr (laufende Signale des PCs zählen immer, wie DR1)
KI_SCHRITT_ALT_S = KI_SCHRITT_ZEITLIMIT_S + 60   # Prüfer KA1: ein Schritt, älter als das, wird nie mehr ausgeliefert (Kopf-Neustart) — verworfen

_db = {}


def einrichten(**fns):
    """app.py reicht herein: select(table, params) · insert(table, body) · update(table, params, body) · storage_hochladen(pfad, roh, mime) ·
    storage_holen(pfad) → bytes | None · rpc(name, body) → JSON · pc_frei(pc_id) → (frei, grund, frei_bis) · einstellung() → dict · jetzt() → datetime (optional, Test)."""
    _db.update({k: v for k, v in fns.items() if v is not None})


def _f(name):
    f = _db.get(name)
    if not callable(f):
        raise RuntimeError(f"ki_speicher nicht eingerichtet ({name}) — app.py ruft ki_speicher.einrichten(...)")
    return f


def _jetzt():
    f = _db.get("jetzt")
    return f() if callable(f) else datetime.now(timezone.utc)


def _iso(t):
    return t.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _ts(x):
    if not x:
        return None
    try:
        t = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


# ── REIN RECHNEND (testbar) ──────────────────────────────────────────────────────────────────────────────────────────────────────

def einstellung_norm(roh):
    """ki_einstellung.wert → {an, pcs, vorlauf_sek, nachlauf_sek, nach_ende_sek, tagesdeckel_usd}. Nur an = echtes true schaltet ein; pcs nur Texte;
    Sekunden-Werte 10–3600 (kleiner → 10, Unsinn → Standard; das alte start_vorlauf_min zählt nicht mehr), Tagesdeckel 0–1000 $ — sonst Standard."""
    r = roh if isinstance(roh, dict) else {}
    pcs = [str(p).strip() for p in (r.get("pcs") if isinstance(r.get("pcs"), list) else []) if str(p).strip()]
    sek = {}
    for k in ("vorlauf_sek", "nachlauf_sek", "nach_ende_sek"):
        try:
            v = float(r.get(k))
            sek[k] = min(KI_SEK_GRENZEN[1], max(KI_SEK_GRENZEN[0], v)) if v == v and 0 <= v < float("inf") else KI_EINSTELLUNG_STANDARD[k]
        except (TypeError, ValueError):
            sek[k] = KI_EINSTELLUNG_STANDARD[k]
    try:
        d = float(r.get("tagesdeckel_usd"))
        d = d if 0 <= d <= 1000 else KI_EINSTELLUNG_STANDARD["tagesdeckel_usd"]
    except (TypeError, ValueError):
        d = KI_EINSTELLUNG_STANDARD["tagesdeckel_usd"]
    try:
        nv = int(float(r.get("neustart_vorlauf_min")))
        nv = min(240, max(5, nv))
    except (TypeError, ValueError, OverflowError):
        nv = KI_EINSTELLUNG_STANDARD["neustart_vorlauf_min"]
    # KC1: nur bekannte Quellen; Deckel je Quelle 0–200, gesamt 0–500, Wiedervorlage 1–168 h
    quellen = [q for q in (r.get("quellen") if isinstance(r.get("quellen"), list) else []) if q in KI_QUELLEN]
    deckel = dict(KI_EINSTELLUNG_STANDARD["impuls_deckel"])
    for q, v in ((r.get("impuls_deckel") or {}).items() if isinstance(r.get("impuls_deckel"), dict) else ()):
        try:
            if q in deckel:
                deckel[q] = min(200, max(0, int(v)))
        except (TypeError, ValueError):
            pass

    def _int(k, lo, hi):
        try:
            return min(hi, max(lo, int(r.get(k))))
        except (TypeError, ValueError):
            return KI_EINSTELLUNG_STANDARD[k]
    zjp = {}
    for pc, zl in ((r.get("zonen_je_pc") or {}).items() if isinstance(r.get("zonen_je_pc"), dict) else ()):
        if isinstance(zl, list):
            zjp[str(pc)] = [z for z in KI_ZONEN if z in zl]
    return dict({"an": r.get("an") is True, "pcs": pcs, "tagesdeckel_usd": d, "neustart_vorlauf_min": nv, "quellen": quellen, "impuls_deckel": deckel,
                 "zonen_je_pc": zjp,
                 "impuls_deckel_gesamt": _int("impuls_deckel_gesamt", 0, 500), "wiedervorlage_h": _int("wiedervorlage_h", 1, 168),
                 "impuls_review_vorstufe": r.get("impuls_review_vorstufe") is not False,
                 "impuls_fehlstart_vorstufe": r.get("impuls_fehlstart_vorstufe") is not False}, **sek)


def aktion_pruefen(a):
    """→ (aktion bereinigt | None, grund). Form {typ, x, y, text, tasten, sekunden}; Koordinaten in Pixeln des zuletzt gelieferten Fotos."""
    if not isinstance(a, dict) or a.get("typ") not in AKTION_TYPEN:
        return None, "typ ∈ " + "|".join(AKTION_TYPEN)
    typ, out = a["typ"], {"typ": a["typ"]}
    if typ in AKTION_MIT_XY or (typ == "scrollen" and (a.get("x") is not None or a.get("y") is not None)):
        try:
            x, y = int(a.get("x")), int(a.get("y"))
        except (TypeError, ValueError):
            return None, f"{typ}: x/y (ganze Pixel) fehlen"
        if x < 0 or y < 0 or x > 20000 or y > 20000:
            return None, f"{typ}: x/y außerhalb des Bildes"
        out.update(x=x, y=y)
    if typ == "ziehen":   # Finn 03.12.2026: Maus gedrückt halten und ziehen (Paint, Regler) — Endpunkt x2/y2
        try:
            x2, y2 = int(a.get("x2")), int(a.get("y2"))
        except (TypeError, ValueError):
            return None, "ziehen: x2/y2 (ganze Pixel) fehlen"
        if x2 < 0 or y2 < 0 or x2 > 20000 or y2 > 20000:
            return None, "ziehen: x2/y2 außerhalb des Bildes"
        out.update(x2=x2, y2=y2)
    if typ in ("tippen", "url_oeffnen"):
        t = a.get("text")
        if not isinstance(t, str) or not t or len(t) > KI_TIPPEN_MAX:
            return None, f"{typ}: text (1–{KI_TIPPEN_MAX} Zeichen)"
        if typ == "url_oeffnen" and not t.lower().startswith(("https://", "http://")):
            return None, "url_oeffnen: nur http(s)"
        # Abgleich KA3-Helfer 22719a38 (02.12.2026): tippen ≤ KI_TIPPEN_SCHRITT_MAX (seit AL2 40) Zeichen je Schritt, ohne \n/\r/\t (Enter nur als eigene taste) — der Helfer verweigert
        # sonst erst am PC; hier sofort ein klarer Fehler an den Kopf
        if typ == "tippen" and (len(t) > KI_TIPPEN_SCHRITT_MAX or any(c in t for c in "\n\r\t")):
            return None, f"tippen: höchstens {KI_TIPPEN_SCHRITT_MAX} Zeichen je Schritt, ohne Zeilenumbruch/Tab (Enter als eigene taste)"
        out["text"] = t
    if typ in ("tippen", "taste") and a.get("kein_passwortfeld") is True:
        out["kein_passwortfeld"] = True   # KA3-Helfer: Fokus nicht erkennbar (Chrome) → tippt nur mit dieser Zusage des Kopfs
    if typ == "taste":
        # KA2-Kopf schickt tasten als Text (z. B. "ctrl+l", Computer-Use-Schreibweise), Liste geht auch; menge = Wiederholungen 1–20
        k = a.get("tasten")
        k = [k] if isinstance(k, str) else k
        if not isinstance(k, list) or not k or not all(isinstance(z, str) and 0 < len(z) <= 40 for z in k) or len(k) > 4:
            return None, "taste: tasten (Text wie \"ctrl+l\" oder 1–4 Namen)"
        out["tasten"] = k[0] if isinstance(a.get("tasten"), str) else k
        if a.get("menge") is not None:
            try:
                out["menge"] = max(1, min(20, int(a.get("menge"))))
            except (TypeError, ValueError):
                return None, "taste: menge (Wiederholungen 1–20)"
    if typ == "scrollen":
        # KA3-Helfer: menge ±1–15 (+ hoch / − runter); KA2-Kopf schickt richtung up/down + menge ≥ 1 → hier in das Vorzeichen übersetzt (richtung bleibt dabei)
        try:
            m = int(a.get("menge"))
        except (TypeError, ValueError):
            return None, "scrollen: menge (ganze Zahl ±1–15, + hoch / − runter)"
        r = str(a.get("richtung") or "").lower()
        if r:
            if r not in ("up", "down"):
                return None, "scrollen: richtung up|down (seitwärts gibt es nicht)"
            m = abs(m) if r == "up" else -abs(m)
            out["richtung"] = r
        if m == 0 or abs(m) > 15:
            return None, "scrollen: menge ±1–15"
        out["menge"] = m
    if typ == "installer_starten":   # KB3 installer: nur ein Name aus der lokalen Installer-Liste des PCs
        n = str(a.get("name") or "").strip().lower()
        if not n or len(n) > 30:
            return None, "installer_starten: name (1–30 Zeichen)"
        out["name"] = n
    if typ == "befehl_ausfuehren":   # KB3 shell: nur ein Name aus der lokalen Befehls-Liste des PCs
        n = str(a.get("name") or "").strip().lower()
        if not n or len(n) > 30:
            return None, "befehl_ausfuehren: name (1–30 Zeichen)"
        out["name"] = n
    if typ in ("pc_neustart", "pc_herunterfahren"):   # KB3 system: Begründung steht im Schritt (begruendung)
        pass
    if typ == "programm_starten":   # KB3: nur ein Name aus der lokalen Liste des PCs, optional eine Datei (prüft der Helfer)
        n = str(a.get("name") or "").strip().lower()
        if not n or len(n) > 30:
            return None, "programm_starten: name (1–30 Zeichen)"
        out["name"] = n
        if a.get("datei"):
            if not isinstance(a.get("datei"), str) or len(a["datei"]) > 400:
                return None, "programm_starten: datei (Pfad ≤ 400 Zeichen)"
            out["datei"] = a["datei"]
    if typ == "datei":   # KB3: op + Pfade (der Helfer prüft Ordner, Zip-Inhalt, Code-Endungen)
        op = str(a.get("op") or "").strip().lower()
        if op not in ("kopieren", "entpacken", "ordner_anlegen", "auflisten"):
            return None, "datei: op kopieren|entpacken|ordner_anlegen|auflisten"
        out["op"] = op
        for f in ("quelle", "ziel"):
            if a.get(f) is not None:
                if not isinstance(a.get(f), str) or len(a[f]) > 400:
                    return None, f"datei: {f} (Pfad ≤ 400 Zeichen)"
                out[f] = a[f]
    if typ == "warten":
        try:
            s = float(a.get("sekunden"))
        except (TypeError, ValueError):
            return None, "warten: sekunden"
        if not 0 < s <= KI_WARTEN_MAX_S:
            return None, f"warten: 0–{KI_WARTEN_MAX_S} s"
        out["sekunden"] = s
    zt = a.get("ziel_text")   # KB1b: Klartext des Ziels (vom Kopf gesetzt) — nur durchgereicht, für Protokoll und Oberfläche
    if isinstance(zt, str) and zt.strip():
        out["ziel_text"] = zt.strip()[:200]
    return out, ""


def pc_frei_rechnen(einst, pc_id, unruhe, frei_bis=None):
    """REIN RECHNEND (testbar) — die SPERRE, letzter Schritt. → (frei, grund, frei_bis | None).
    einst = einstellung_norm(...). unruhe = Grund, warum der PC gerade nicht angefasst werden darf ('' = ruhig, None = nicht prüfbar) — gerechnet in app.py
    mit derselben Ruhe-Regel wie der tägliche PC-Neustart (pc_neustart_unruhe: alle IDs dieses PCs, Trade open, Überprüfen-Plan mit Hedge offen/öffnet/schließt/
    unklar, Claim < 15 min, Start ab vorlauf_sek vor dem ersten Handgriff bzw. bis 60 min überfällig, Polar-Lauf, laufendes Signal — KB1: kurze Fenster) plus Puls-/Lese-Aufträge der IDs und
    Fehlstart-Doktor-Aufträge. Schalter aus / PC nicht in der Liste / unruhe None → nie frei (fail-closed)."""
    e = einst if isinstance(einst, dict) else KI_EINSTELLUNG_STANDARD
    if not e.get("an"):
        return False, "KI-Agent aus (ki_einstellung.an)", None
    if str(pc_id or "") not in (e.get("pcs") or []):
        return False, "PC nicht freigegeben (ki_einstellung.pcs)", None
    if unruhe is None:
        return False, "Zustand des PCs nicht lesbar — kein Schritt", None
    if unruhe:
        return False, str(unruhe), None
    return True, "", frei_bis   # KB1: bis wann das freie Fenster voraussichtlich offen ist (ISO), None = unbekannt


def foto_pfad(pc_id, auftrag_id, nr, jetzt, endung="jpg"):
    """Pfad im Bucket ki-fotos: <pc_id>/<JJJJ-MM-TT>/<auftrag>/<nr>.<jpg|png> — nur Zeichen, die in Storage-Pfaden sicher sind."""
    pc = "".join(ch for ch in str(pc_id) if ch.isalnum() or ch in "-_")[:40] or "pc"
    au = "".join(ch for ch in str(auftrag_id) if ch.isalnum() or ch == "-")[:40]
    return f"{pc}/{jetzt.strftime('%Y-%m-%d')}/{au}/{int(nr):04d}.{'png' if endung == 'png' else 'jpg'}"


FOTO_TYPEN = {"jpg": (b"\xff\xd8\xff", "image/jpeg"), "png": (b"\x89PNG\r\n\x1a\n", "image/png")}   # KA3: der Helfer liefert jpg (mit Pillow) oder png


# ── KOPF-FUNKTIONEN (ki_kopf.py) ─────────────────────────────────────────────────────────────────────────────────────────────────

def ki_einstellung():
    """Schalter + Vorlauf (einstellung_norm). Nicht lesbar → aus (fail-closed)."""
    try:
        return einstellung_norm(_f("einstellung")())
    except Exception:
        return dict(KI_EINSTELLUNG_STANDARD)


def ki_nur_lesen_naechster():
    """KC2: ältester offener/fälliger Auftrag mit kontext.nur_lesen und ohne PC → laeuft (Guard auf den alten Status) | None."""
    jetzt = _jetzt()
    zeilen = _f("select")("ki_auftraege", {"select": "*", "pc_id": "is.null", "kontext->>nur_lesen": "eq.true", "status": "in.(offen,wartet)",
                                           "order": "erstellt_at.asc", "limit": "20"}) or []
    gv = _db.get("gruppe_von")
    for z in zeilen:
        if not z.get("user_id") or not isinstance(z.get("kontext"), dict) or z["kontext"].get("nur_lesen") is not True:
            continue
        wb = _ts(z.get("wartet_bis"))
        if z.get("status") == "wartet" and wb is not None and wb > jetzt:
            continue
        try:
            if not callable(gv) or gv(str(z["user_id"])) is None:
                continue
        except Exception:
            continue
        neu = _f("update")("ki_auftraege", {"id": f"eq.{z['id']}", "status": f"eq.{z['status']}"}, {"status": "laeuft", "wartet_bis": None}) or []
        if neu:
            return neu[0]
    return None


def ki_auftrag_naechster(ausser_pcs=None):
    """Nächster Auftrag für einen freien, freigegebenen PC → Auftrags-Zeile (jetzt status laeuft) | None. Reihenfolge: älteste zuerst; nie ein PC aus
    ausser_pcs (der Kopf hat dort schon einen Lauf); ein PC mit laufendem Auftrag bekommt keinen zweiten (zusätzlich Teil-Unique-Index in der DB:
    höchstens ein laeuft je PC). Belegt atomar mit Guard auf den alten Status; verliert er das Rennen (Guard/Index), nächster Kandidat."""
    e = ki_einstellung()
    if not e["an"]:
        return None
    # KC2: Aufträge „nur lesen“ (kontext.nur_lesen, pc_id leer) zuerst — ohne PC, ohne Helfer, ohne PC-Sperre; die Regel „ein laufender Auftrag je PC“
    # betrifft sie nicht (pc_id NULL) und sie blockieren keinen PC. Ohne user_id oder ohne Gruppe der ID → nie (Lese-Bereich wäre leer/offen).
    nl = ki_nur_lesen_naechster()
    if nl:
        return nl
    if not e["pcs"]:
        return None
    aus = {str(p) for p in (ausser_pcs or ())}
    jetzt = _jetzt()
    pcs = ",".join(f'"{p}"' for p in e["pcs"] if str(p) not in aus)
    if not pcs:
        return None
    zeilen = _f("select")("ki_auftraege", {"select": "*", "pc_id": f"in.({pcs})", "status": "in.(offen,wartet,laeuft)", "order": "erstellt_at.asc", "limit": "50"}) or []
    belegt = {str(z.get("pc_id")) for z in zeilen if z.get("status") == "laeuft"}
    for z in zeilen:
        if z.get("status") == "laeuft" or str(z.get("pc_id")) in belegt:
            continue
        wb = _ts(z.get("wartet_bis"))
        if z.get("status") == "wartet" and wb is not None and wb > jetzt:
            continue
        # KP1 (03.12.2026): Aufträge werden IMMER angenommen und laufen an — kein Ablehnen/Verschieben wegen eines künftigen Starts. Ist der PC gerade
        # belegt, pausiert der Kopf den Lauf am ersten Schritt (ki_kopf._pausieren) und macht danach weiter; die Sperre bleibt je Schritt (abholen/anlegen).
        try:
            neu = _f("update")("ki_auftraege", {"id": f"eq.{z['id']}", "status": f"eq.{z['status']}"}, {"status": "laeuft", "wartet_bis": None})
        except Exception:
            neu = None            # Teil-Unique-Index: ein anderer Auftrag dieses PCs läuft schon (Rennen) → nicht dieser
        if neu:
            belegt.add(str(z.get("pc_id")))
            return neu[0]
        belegt.add(str(z.get("pc_id")))
    return None


def ki_auftrag_status(auftrag_id, status, ergebnis=None, merkzettel=None, wartet_bis=None):
    """Status eines Auftrags setzen (KI_STATUS). Endstatus (fertig/fehler/abgebrochen) wird nie überschrieben. → neue Zeile | None."""
    if status not in KI_STATUS:
        raise ValueError("status ∈ " + "|".join(KI_STATUS))
    body = {"status": status}
    if ergebnis is not None:
        # Prüfer KA1 (02.12.2026): ergebnis ersetzt die ganze Spalte — bisher gebuchte kosten (Tagesdeckel) bleiben, wenn das neue ergebnis keine nennt
        # (sonst zählt ein abgebrochener Lauf mit 0 $ und der Deckel wäre aushebelbar)
        if isinstance(ergebnis, dict) and ("kosten" not in ergebnis or "ablehnungen" not in ergebnis):
            alt = (_f("select")("ki_auftraege", {"select": "ergebnis", "id": f"eq.{auftrag_id}"}) or [{}])[0].get("ergebnis") or {}
            if isinstance(alt, dict):
                for k in ("kosten", "ablehnungen"):   # KB1b: auch die während des Laufs gemeldeten Ablehnungen bleiben
                    if k not in ergebnis and alt.get(k) is not None:
                        ergebnis = dict(ergebnis, **{k: alt[k]})
        body["ergebnis"] = ergebnis
    if merkzettel is not None:
        body["merkzettel"] = merkzettel
    if wartet_bis is not None or status == "wartet":
        body["wartet_bis"] = _iso(wartet_bis) if isinstance(wartet_bis, datetime) else (wartet_bis or _iso(_jetzt() + timedelta(seconds=KI_WARTET_ERNEUT_S)))
    z = _f("update")("ki_auftraege", {"id": f"eq.{auftrag_id}", "status": "not.in.(" + ",".join(KI_STATUS_ENDE) + ")"}, body) or []
    return z[0] if z else None


LAGE_FELDER = ("fenster", "prozess", "fenster_ziel", "prozess_ziel", "fokus", "text", "code", "fenster_art", "ziel_art", "agent_fenster", "adresse",
               "browser_erlaubt", "atlas_chrome", "zonen", "programme", "programm_prozesse", "ergebnis_text", "befehle", "neustart_erlaubt", "installer")   # KB3: offene Zonen des Helfers (lokal) für die Werkzeug-Wahl des Kopfs   # KA5 (Helfer 0.6.0): normales Chrome lokal freigegeben — der Kopf greift dort nur damit ein   # KA2/KA3: Lage nach dem Schritt, vom Helfer gemeldet, an den Kopf durchgereicht


def _antwort(status, sid=None, nr=None, erg=None, foto=None, fehler=""):
    """Schritt-Antwort an den Kopf (KA2): {status ok|pc_nicht_frei|zeitlimit|fehler, foto, foto_typ, foto{b,h}, fenster, prozess, fenster_ziel, fokus, text, code}
    + schritt_id, nr, ergebnis (roh), fehler, ok (Kurzform)."""
    e = erg if isinstance(erg, dict) else {}
    out = {"status": status, "ok": status == "ok", "schritt_id": sid, "nr": nr, "ergebnis": e, "foto": foto, "fehler": fehler,
           "foto_typ": e.get("foto_typ") if foto else None, "foto_mass": e.get("foto"),
           # KA2-Kopf (72bb377d) liest foto als Bytes ODER foto_b64 — beides mitgeben
           "foto_b64": base64.b64encode(foto).decode("ascii") if isinstance(foto, (bytes, bytearray)) else None}
    out.update({k: e.get(k) for k in LAGE_FELDER})
    return out


def fenster_rest_s(frei_bis):
    """KB1: Sekunden bis frei_bis (ISO/datetime) — None = unbekannt."""
    if not frei_bis:
        return None
    try:
        t = frei_bis if isinstance(frei_bis, datetime) else datetime.fromisoformat(str(frei_bis).replace("Z", "+00:00"))
        return (t - _jetzt()).total_seconds()
    except (TypeError, ValueError):
        return None


def ki_pc_fenster(pc_id, uid=None):
    """Kopf (KB1): → {frei, grund, frei_bis, rest_s} — damit der Kopf keinen Schritt beginnt, der nicht mehr ins freie Fenster passt."""
    try:
        frei, grund, frei_bis = _f("pc_frei")(pc_id, uid)
    except Exception as ex:
        frei, grund, frei_bis = False, f"Sperre nicht prüfbar ({type(ex).__name__})", None
    return {"frei": bool(frei), "grund": grund, "frei_bis": frei_bis, "rest_s": fenster_rest_s(frei_bis) if frei else 0}


def ki_schritt_anlegen(auftrag_id, aktion, begruendung="", zeitlimit_s=KI_SCHRITT_ZEITLIMIT_S, takt_s=0.25):   # Takt 0,25 s statt 1 s (Finn 03.12.2026, Tempo: der Kopf sah die Meldung des Helfers im Schnitt 0,5 s zu spät)
    """Schritt anlegen und warten, bis der Helfer ihn meldet (oder er verworfen wird / das Zeitlimit abläuft). → _antwort(...):
    status ok (Helfer meldet ok) · pc_nicht_frei (verworfen, weil der PC unfrei wurde, oder Auftrag steht auf wartet) · zeitlimit (Helfer meldete nicht →
    Schritt verworfen) · fehler (ungültige Aktion ohne Schritt, Helfer meldet ok:false mit code, Auftrag beendet/abgebrochen). Foto = Bytes NACH der Aktion.
    Hinweis: das Feld „foto“ der Helfer-Meldung (Maße {b,h}) steht hier als foto_mass, weil „foto“ die Bild-Bytes trägt (Kopf-Vertrag)."""
    a, grund = aktion_pruefen(aktion)
    if not a:
        return _antwort("fehler", fehler=f"Aktion ungültig: {grund}")
    au = (_f("select")("ki_auftraege", {"select": "id,status,pc_id,user_id", "id": f"eq.{auftrag_id}"}) or [None])[0]
    if not au or au.get("status") != "laeuft":
        st = (au or {}).get("status")
        return _antwort("pc_nicht_frei" if st == "wartet" else "fehler", fehler=f"Auftrag nicht im Status laeuft ({st})")
    # KB1: nur beginnen, wenn das freie Fenster des PCs noch lange genug offen ist (frei_bis aus der Sperre) — sonst gar nicht erst anlegen
    try:
        frei, fgrund, frei_bis = _f("pc_frei")(au.get("pc_id"), au.get("user_id"))
    except Exception as ex:
        frei, fgrund, frei_bis = False, f"Sperre nicht prüfbar ({type(ex).__name__})", None
    if not frei:
        return _antwort("pc_nicht_frei", fehler=f"PC nicht frei: {fgrund}")
    rest = fenster_rest_s(frei_bis)
    noetig = KI_SCHRITT_FENSTER_S + (float(a.get("sekunden") or 0) if a["typ"] == "warten" else 0)
    if rest is not None and rest < noetig:
        out = _antwort("pc_nicht_frei", fehler=f"PC nicht frei: Fenster schließt in {int(rest)} s — Schritt passt nicht mehr hinein")
        out["frei_bis"] = frei_bis
        return out
    letzte = _f("select")("ki_schritte", {"select": "nr", "auftrag_id": f"eq.{auftrag_id}", "order": "nr.desc", "limit": "1"}) or []
    nr = int(letzte[0]["nr"]) + 1 if letzte else 1
    s = _f("insert")("ki_schritte", {"auftrag_id": str(auftrag_id), "nr": nr, "status": "wartet_helfer", "aktion": a, "begruendung": str(begruendung or "")[:2000]})
    sid = (s or {}).get("id")
    if not sid:
        return _antwort("fehler", nr=nr, fehler="Schritt nicht angelegt")
    ende = time.monotonic() + float(zeitlimit_s)
    while True:
        z = (_f("select")("ki_schritte", {"select": "id,nr,status,ergebnis,foto_pfad", "id": f"eq.{sid}"}) or [None])[0] or {}
        if z.get("status") in ("erledigt", "verworfen"):
            erg = z.get("ergebnis") if isinstance(z.get("ergebnis"), dict) else {}
            if z.get("status") == "verworfen":
                g = str(erg.get("grund") or "")
                # 03.12.2026 (Auftrag 6678e4ba, PC von Aurel): beim Railway-Neustart räumt der NEUE Kopf auf (Schritt → verworfen „Kopf neu gestartet“,
                # Auftrag → wartet), der ALTE lebt noch Sekunden und beendete den Auftrag mit „Erstes Foto fehlt“ → eigener Status, der alte Kopf lässt los
                st = "kopf_neu" if g == KOPF_NEU_GRUND else (
                    "pc_nicht_frei" if g.startswith("PC nicht frei") else ("zeitlimit" if g.startswith("Zeitlimit") else "fehler"))
                return _antwort(st, sid, nr, erg, fehler=g or "verworfen")
            foto = None
            if z.get("foto_pfad"):
                try:
                    foto = _f("storage_holen")(z["foto_pfad"])
                except Exception:
                    foto = None
            ok = erg.get("ok") is not False
            try:   # Zonen-Schnitt: Helfer-Meldung ∩ Backend je PC (aktueller Stand); nicht lesbar → nur browser_eigen ∩ Helfer
                zb = zonen_backend(ki_einstellung(), au.get("pc_id"))
            except Exception:
                zb = list(KI_ZONE_STANDARD)
            erg = dict(erg, zonen=zonen_schnitt(erg.get("zonen_helfer", erg.get("zonen")), zb))
            return _antwort("ok" if ok else "fehler", sid, nr, erg, foto, "" if ok else str(erg.get("fehler") or erg.get("code") or "Helfer meldet Fehler"))
        if time.monotonic() >= ende:
            _f("update")("ki_schritte", {"id": f"eq.{sid}", "status": "in.(wartet_helfer,beim_helfer)"},
                         {"status": "verworfen", "erledigt_at": _iso(_jetzt()), "ergebnis": {"ok": False, "grund": f"Zeitlimit {int(zeitlimit_s)} s — Helfer hat nicht gemeldet"}})
            return _antwort("zeitlimit", sid, nr, None, fehler="Zeitlimit — Helfer hat nicht gemeldet")
        time.sleep(takt_s)


def ki_aufraeumen():
    """Beim Start des Kopf-Threads (Prüfer KA1): ein Railway-Neustart unterbricht den Kopf mitten in ki_schritt_anlegen — der Auftrag stünde für immer auf
    laeuft (der PC bekäme nie wieder einen) und ein alter Schritt bliebe abholbar. Darum: alle laufenden Aufträge → wartet (sofort wieder wählbar), ihre offenen
    Schritte → verworfen. Es gibt genau einen Kopf (Railway). → Zahl der Aufträge."""
    jetzt = _jetzt()
    laufend = _f("select")("ki_auftraege", {"select": "id", "status": "eq.laeuft"}) or []
    for a in laufend:
        _f("update")("ki_schritte", {"auftrag_id": f"eq.{a['id']}", "status": "in.(wartet_helfer,beim_helfer)"},
                     {"status": "verworfen", "erledigt_at": _iso(jetzt), "ergebnis": {"ok": False, "grund": KOPF_NEU_GRUND}})
        ki_auftrag_status(a["id"], "wartet", wartet_bis=jetzt)
    return len(laufend)


def _wissen_schluessel(firma, aufgabe):
    f, a = str(firma or "").strip(), str(aufgabe or "").strip()
    if not 1 <= len(f) <= 80 or not 1 <= len(a) <= 120:
        raise ValueError("ki_wissen: firma 1–80, aufgabe 1–120 Zeichen")
    return f, a


def ki_wissen_lesen(firma, aufgabe):
    """→ {id, inhalt, version, updated_at} des FREIGEGEBENEN Eintrags | None. Vorschläge des Kopfs liest der Kopf nie (Prüfung KA2: ein gelernter Weg wirkt erst
    nach Freigabe durch „Finn + Pascal“). firma 1–80 / aufgabe 1–120 Zeichen; länger → ValueError statt still gekürzt."""
    firma, aufgabe = _wissen_schluessel(firma, aufgabe)
    z = _f("select")("ki_wissen", {"select": "id,inhalt,version,updated_at,quelle_auftrag", "firma": f"eq.{firma}", "aufgabe": f"eq.{aufgabe}",
                                   "status": "eq.freigegeben", "limit": "1"}) or []
    return dict(z[0], freigegeben=True) if z else None   # Kopf 72bb377d: {inhalt, version, freigegeben}


def ki_wissen_vorschlag(firma, aufgabe, inhalt, quelle_auftrag=None):
    """Der Kopf lernt: legt einen VORSCHLAG an (status vorschlag, version = freigegebene + 1) — überschreibt nie einen freigegebenen Eintrag. Gleicher Inhalt
    wie der freigegebene oder wie ein offener Vorschlag → nichts Neues (gibt den vorhandenen zurück). → Zeile."""
    firma, aufgabe = _wissen_schluessel(firma, aufgabe)
    text = str(inhalt or "")[:20000]
    frei = ki_wissen_lesen(firma, aufgabe)
    if frei and str(frei.get("inhalt") or "") == text:
        return frei
    offen = _f("select")("ki_wissen", {"select": "id,inhalt,version,status", "firma": f"eq.{firma}", "aufgabe": f"eq.{aufgabe}", "status": "eq.vorschlag",
                                       "order": "erstellt_at.desc", "limit": "20"}) or []
    for v in offen:
        if str(v.get("inhalt") or "") == text:
            return v
    return _f("insert")("ki_wissen", {"firma": firma, "aufgabe": aufgabe, "inhalt": text, "status": "vorschlag",
                                      "version": int((frei or {}).get("version") or 0) + 1, "quelle_auftrag": str(quelle_auftrag) if quelle_auftrag else None})


def ki_wissen_freigeben(wissen_id, von):
    """Admin (Finn + Pascal): Vorschlag freigeben → der bisher freigegebene Eintrag derselben firma+aufgabe wird verworfen (Verlauf bleibt), dieser freigegeben.
    → Zeile | None (nicht gefunden / kein Vorschlag)."""
    # Prüfer KA1 (02.12.2026): beide Schritte in EINER Transaktion (SQL-Funktion ki_wissen_freigeben, Zeile gesperrt) — getrennt konnte das alte Wissen
    # schon verworfen sein, während das Freigeben scheitert (gleichzeitiges Verwerfen, Netzfehler) → Kopf ohne Wissen
    z = _f("rpc")("ki_wissen_freigeben", {"p_id": str(wissen_id), "p_von": str(von or "")[:80] or None})
    return z if isinstance(z, dict) and z.get("id") else None


def ki_wissen_verwerfen(wissen_id, von):
    """Admin: Vorschlag verwerfen (nur Vorschläge — ein freigegebener Eintrag wird nur durch einen neuen ersetzt). → Zeile | None."""
    n = _f("update")("ki_wissen", {"id": f"eq.{wissen_id}", "status": "eq.vorschlag"},
                     {"status": "verworfen", "freigegeben_von": str(von or "")[:80] or None, "freigegeben_at": _iso(_jetzt())}) or []
    return n[0] if n else None


def ki_wissen_schreiben(firma, aufgabe, inhalt, quelle_auftrag=None):
    """Start-Wissen (ki_kopf.kopf_wissen_einrichten — Kopf-Schnittstelle 72bb377d: „nur Start-Wissen, der Lauf schreibt nie direkt“): FREIGEGEBEN anlegen,
    nur wenn es für firma+aufgabe noch keinen freigegebenen gibt — überschreibt nie. → True, wenn angelegt. Gelerntes aus einem Lauf: ki_wissen_vorschlag."""
    firma, aufgabe = _wissen_schluessel(firma, aufgabe)
    if ki_wissen_lesen(firma, aufgabe):
        return False
    try:
        _f("insert")("ki_wissen", {"firma": firma, "aufgabe": aufgabe, "inhalt": str(inhalt or "")[:20000], "status": "freigegeben", "version": 1,
                                   "freigegeben_von": "start", "freigegeben_at": _iso(_jetzt())})
        return True
    except Exception:
        return False        # Teil-Unique-Index: ein anderer war schneller


ki_wissen_start = ki_wissen_schreiben


def ki_login_weg(user_id, firma):
    """→ {art, weg} | None — Login-Methode dieser ID bei dieser Firma (Tabelle ki_login_weg, Finn 04.12.2026: „Jede einzelne ID bekommt bei jeder
    einzelnen Propfirma ihre eigene Login-Methode, und die gebe ich dir immer“). Firma ohne Groß/Klein verglichen."""
    z = _f("select")("ki_login_weg", {"select": "art,weg", "user_id": f"eq.{user_id}", "firma": f"ilike.{str(firma or '').strip()}",
                                      "limit": "1"}) or []
    return z[0] if z else None


def ki_auftrag_lesen(auftrag_id):
    """Kopf (W3): → {id, status, wartet_bis, updated_at, pause} | None — der Lauf hört still auf, wenn status ≠ laeuft (Neustart/Aufräumen/Abbrechen).
    KP1: pause = ergebnis.pause (der Helfer verlängert/beendet die Mensch-Pause über abholen → ki_helfer_pause)."""
    z = _f("select")("ki_auftraege", {"select": "id,status,wartet_bis,updated_at,pause:ergebnis->pause", "id": f"eq.{auftrag_id}"}) or []
    return z[0] if z else None


# KP1 (03.12.2026, Master/Finn: „es passiert nichts, mir fehlt das Feedback“): Klartext je Pausen-Grund — steht in ergebnis.pause.text
KI_PAUSE_TEXT = {"mensch": "pausiert — jemand bewegt die Maus", "puls": "pausiert — Puls arbeitet", "pc_nicht_frei": "pausiert — Puls arbeitet",
                 "gesperrt": "pausiert — Puls arbeitet"}


def ki_pause_text(code):
    return KI_PAUSE_TEXT.get(str(code or ""), "wartet auf den PC")


def ki_helfer_pause(pc_id, pause=None, weiter=False):
    """KP1/KH1 (Helfer von Slave 4, POST /ki/helfer/abholen): pause = {grund: 'mensch', noch_s} → laufender Auftrag des PCs zeigt die Mensch-Pause mit
    nächstem Versuch (jetzt + noch_s); weiter = True (Finn drückte „Weiter“) → Mensch-Pause sofort beendet, ein wartender Auftrag (wartet_bis) wird sofort
    wieder fällig. → Zahl der geänderten Aufträge."""
    zeilen = _f("select")("ki_auftraege", {"select": "id,status,wartet_bis,pause:ergebnis->pause", "pc_id": f"eq.{pc_id}", "status": "in.(laeuft,wartet)",
                                           "limit": "5"}) or []
    n = 0
    for z in zeilen:
        alt = z.get("pause") if isinstance(z.get("pause"), dict) else {}
        if weiter:
            if alt.get("code") == "mensch" and ki_lauf_melden(z["id"], pause=False):
                n += 1
            wb = _ts(z.get("wartet_bis"))
            if z.get("status") == "wartet" and wb is not None and wb > _jetzt():
                if _f("update")("ki_auftraege", {"id": f"eq.{z['id']}", "status": "eq.wartet"}, {"wartet_bis": _iso(_jetzt())}):
                    n += 1
        elif isinstance(pause, dict) and str(pause.get("grund") or "") == "mensch" and z.get("status") == "laeuft":
            try:
                noch = max(0.0, min(600.0, float(pause.get("noch_s") or 0)))
            except (TypeError, ValueError):
                noch = 0.0
            if ki_lauf_melden(z["id"], pause={"code": "mensch", "grund": "Mensch am PC (Helfer)",
                                              "naechster_versuch": _iso(_jetzt() + timedelta(seconds=noch))}):
                n += 1
    return n


def ki_kosten_heute():
    """Kopf (W2, 72bb377d): $ heute (Dubai-Tag) über alle Aufträge — eine Zahl. Nicht lesbar → unendlich (fail-closed: Kopf startet nichts)."""
    d = ki_tagesdeckel()
    return float("inf") if d["usd"] is None else d["usd"]


def ki_tagesdeckel():
    """Tagesdeckel (Prüfung KA2): Summe der API-Kosten (ki_auftraege.ergebnis.kosten.usd) aller Aufträge, die seit 00:00 Dubai (wie der Kopf) geändert wurden, und der Deckel
    aus ki_einstellung.tagesdeckel_usd → {usd, deckel_usd, erreicht}. Nicht lesbar → erreicht True (fail-closed: der Kopf startet nichts)."""
    e = ki_einstellung()
    try:
        dubai = _jetzt().astimezone(timezone.utc) + timedelta(hours=4)
        heute = dubai.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(hours=4)   # 00:00 Dubai in UTC
        rows = _f("select")("ki_auftraege", {"select": "usd:ergebnis->kosten->>usd", "updated_at": f"gte.{_iso(heute)}", "limit": "2000"}) or []
        summe = 0.0
        for r in rows:
            try:
                summe += float(r.get("usd") or 0)
            except (TypeError, ValueError):
                pass
        return {"usd": round(summe, 4), "deckel_usd": e["tagesdeckel_usd"], "erreicht": summe >= e["tagesdeckel_usd"]}
    except Exception:
        return {"usd": None, "deckel_usd": e["tagesdeckel_usd"], "erreicht": True}


# ══ KB1 Teil 2 (02.12.2026): LESE-WERKZEUGE FÜR DEN KOPF — nur LESEN, Schreiben kommt später als eigene, einzeln freigegebene Türen ══
# Jede Funktion nimmt die auftrag_id und sieht NUR die IDs dieses Auftrags: die ID des Auftrags + die IDs, deren Tabs auf seinem PC laufen (app.py reicht
# ids_des_pcs herein). Eine fremde user_id/account_id → PermissionError. Kontonummern nur als „…1234“ (Konto-Namensregel), nie Zugangsdaten (cred_*, Tokens),
# aus Mails nur Betreff (Zugangsdaten/Codes geschwärzt), Datum, Absender-Domain und die erkannte Kontonummer — nie Text, HTML, Snippet oder Anhänge.
KI_LESE_MAX = 200
# Prüfer KB1: Nummern auch klein geschrieben (ftmo1234567); Geheimnis-Stichwort + Füllwörter („is“, „lautet“, „:“, „-“) + Wert → Wert geschwärzt;
# reine 4–8-stellige Zahlen (Einmal-Codes, PINs) in Texten ganz geschwärzt
# KB1b (Prüfer KB1, 02.12.2026): Schwärzung über Wörter statt über ein festes Muster —
#   · nach einem Geheimnis-Stichwort (Passwort/Password/Kennwort/Code/OTP/PIN/TAN/Token …) wird das nächste Wort, das kein Füllwort ist („für Konto lautet“,
#     „is your“, „:“ …), geschwärzt — auch ohne Doppelpunkt und mehrere Wörter weiter;
#   · VOR dem Stichwort ein code-artiges Wort mit nur Füllwörtern dazwischen („AB12CD is your login code“) → geschwärzt;
#   · Ziffern-Gruppen „12-34-56“ → geschwärzt;
#   · Kontonummern bleiben LESBAR als „…1234“ (auch „[21178534] Phase 1 passed“ → „[…8534] …“), damit der Kopf einen Betreff einem Konto zuordnen kann.
_RE_NUMMER = re.compile(r"(?i)\b(?=[A-Z0-9]*\d)[A-Z]*[0-9][A-Z0-9]{4,}\b")
_RE_STICHWORT = re.compile(r"(?i)^(passw\w*|kennw\w*|pass|pw|pwd|code|codes|otp|pin|tan|token|zugangsdaten|credentials|sicherheitscode|bestätigungscode|"
                           r"einmalcode|anmeldecode|verifizierungscode|2fa)$")
_FUELL = {"id", "sumsub", "für", "fuer", "for", "des", "der", "die", "das", "the", "your", "you", "ihr", "ihre", "ihren", "dein", "deine", "konto", "account", "accounts",
          "lautet", "lauten", "is", "ist", "are", "sind", "neues", "neue", "new", "login", "log-in", "sign-in", "signin", "anmelde", "anmeldung", "verification",
          "bestätigungs", "einmal", "one-time", "temporary", "temporäres", "zum", "zur", "to", "of", "here", "hier", "below", "unten", "and", "und", "with",
          "mit", "this", "dies", "dieser", "will", "wird", "dashboard", "platform", "plattform", "e-mail", "email", "mail", "security", "sicherheits", "follow",
          "following", "folgende", "folgendes", "use", "nutze", "enter", "eingeben", "gib", "ein", "a", "an", "ein", "eine", "einen"}
# Wörter, nach denen KEIN Wert folgt („Password reset“, „Passwort wurde geändert“) — dort wird nichts geschwärzt
_HALT = {"reset", "zurücksetzen", "zurückgesetzt", "has", "have", "had", "was", "were", "been", "wurde", "wurden", "changed", "geändert", "updated",
         "aktualisiert", "expires", "expired", "abgelaufen", "läuft", "sent", "gesendet", "verschickt", "request", "requested", "anfrage", "vergessen",
         "forgot", "forgotten", "change", "ändern", "required", "erforderlich", "needed", "benötigt", "policy", "richtlinie"}
_RE_CODE_WORT = re.compile(r"^(?=.*\d)[A-Za-z0-9][A-Za-z0-9-]{3,15}$")
_RE_ZIFFERN_GRUPPEN = re.compile(r"\b\d{2,4}(?:[- ]\d{2,4}){1,3}\b")
_RE_KONTO_IN_MAIL = re.compile(r"(?i)(?:account|konto|login|acc\.?)\s*(?:no\.?|nr\.?|number|id|#)?\s*[:#]?\s*([A-Z]{0,6}\d{5,14})\b")
_RE_KONTO_KLAMMER = re.compile(r"^\s*[\[(#]\s*([A-Z]{0,6}\d{5,14})\s*[\])]?")
_GESCHW = "[geschwärzt]"
# KF2 (Master 02.12.2026, erster echter Atlas-Lauf f3842e56: „Schritt …rder“ statt „m5order“): feste Prophos-Begriffe (Puls-Schritte, Wege) sehen für
# _RE_NUMMER wie Kennungen aus (Buchstaben+Ziffer+≥ 4 Zeichen). NUR diese bekannten Wörter (klein, genau so) bleiben lesbar — die Stichwort-Regel
# (Passwort/Code … davor/danach) und die Ziffern-Regeln gelten unverändert; ein Code wird nie zu einem dieser Wörter.
PROPHOS_BEGRIFFE = frozenset({"m5order", "m5scharf", "m5still", "m5check", "m5term", "m5login", "m5connect", "m5konto", "v2order", "v2term", "v2link",
                              "v2login", "v2konto", "mt5v2", "tvv2", "tsv2", "mt5", "k4"})


def nummer_kurz(x):
    """„…1234“ aus einer Konto-/Login-Nummer (letzte 4 Zeichen) — None bei leer."""
    s = str(x or "").strip()
    return ("…" + s[-4:]) if s else None


def _kern(w):
    return w.strip(".,;:!?()[]{}\"'„“«»<>*").lower()


_RE_MAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")   # Prüfer-Auflage zu KF1: E-Mail-Adressen nie im Klartext


def text_maskieren(t):
    """Zugangsdaten/Codes → [geschwärzt] (nach und vor ihrem Stichwort, Ziffern-Gruppen); lange Nummern (External IDs, Logins) → „…1234“ (lesbar)."""
    teile = re.split(r"(\s+)", str(t or ""))
    w = [i for i, x in enumerate(teile) if x and not x.isspace()]
    schwarz = set()
    for k, i in enumerate(w):
        kern = _kern(teile[i])
        if not _RE_STICHWORT.match(kern):
            continue
        for j in w[k + 1:k + 8]:                       # vorwärts: erstes Nicht-Füllwort nach dem Stichwort
            kj = _kern(teile[j])
            if not kj or kj in _FUELL or set(kj) <= set(":=#-–") or _RE_STICHWORT.match(kj):
                continue
            if kj in _HALT:
                break
            schwarz.add(j)
            break
        for j in reversed(w[max(0, k - 5):k]):          # rückwärts: Code VOR dem Stichwort, nur Füllwörter dazwischen
            kj = _kern(teile[j])
            if kj in _FUELL or _RE_STICHWORT.match(kj):
                continue
            if _RE_CODE_WORT.match(teile[j].strip(".,;:!?()[]{}\"'")):
                schwarz.add(j)
            break
    for i in schwarz:
        teile[i] = _GESCHW
    s = _RE_ZIFFERN_GRUPPEN.sub(_GESCHW, "".join(teile))
    # Prüfer-Stopp KB1b (02.12.2026): eine REINE 5–8-stellige Zahl ist meist ein Code („876543 is your Sumsub ID sign-in code“, „Verify with 551122“) — sie
    # bleibt nur als „…1234“ lesbar, wenn sie als Konto erkennbar ist (Klammer am Anfang, Account/Login/Konto/Nr davor); sonst ganz geschwärzt.
    # Längere Nummern und Buchstaben+Ziffern (External IDs wie LFE…, ftmo…) → „…1234“ wie bisher.
    s = _RE_MAIL.sub("[Mail]", s)   # Prüfer-Auflage zu KF1 (02.12.2026, Slave 4): E-Mail-Adressen → [Mail] — VOR der Nummern-Regel (gleiche Positionen)

    def _nr(m):
        z = m.group(0)
        if z in PROPHOS_BEGRIFFE:   # KF2: Schritt-/Weg-Namen nicht schwärzen
            return z
        if z.isdigit() and len(z) <= 8:
            vor, nach = s[:m.start()], s[m.end():]
            # KF2 (Prüfer-KANN): Konto in Klammern „[21178534]“/„(21178534)“ auch mitten im Text (z. B. nach „[Mail]: “) — Klammer muss schließen;
            # „#“ nur am Anfang wie bisher
            # mitten im Text erst ab 7 Ziffern (Einmal-Codes sind meist 6-stellig: „Use (551122) to sign in“ bleibt geschwärzt)
            klammer = (len(z) >= 7 and re.search(r"[\[(]\s*$", vor) and re.match(r"\s*[\])]", nach)) or re.fullmatch(r"\s*[\[(#]\s*", vor)
            if not (_RE_KONTO_DAVOR.search(vor) or klammer):
                return _GESCHW
        return nummer_kurz(z)
    return _RE_NUMMER.sub(_nr, s)


_RE_KONTO_DAVOR = re.compile(r"(?i)\b(?:account|konto|login|acc\.?|kontonummer|account\s*(?:no\.?|nr\.?|number|id))\s*(?:no\.?|nr\.?|number|#)?\s*[:#]?\s*$")


def konto_im_text(roh):
    """Kontonummer in Betreff/Snippet: „Account 123456“, „Login: LFE…“ oder „[21178534] …“ am Anfang → Nummer | None."""
    m = _RE_KONTO_IN_MAIL.search(str(roh or "")) or _RE_KONTO_KLAMMER.search(str(roh or ""))
    return m.group(1) if m else None


def _ki_scope(auftrag_id):
    """→ (auftrag, erlaubte user_ids): die ID des Auftrags + die IDs seines PCs — KB1b (STANDING „zwei Unternehmen getrennt“): nur IDs derselben Gruppe wie
    die ID des Auftrags (HT bzw. Emins Gruppe, gruppe_von aus app.py). Auftrag fehlt / ohne ID / Gruppen nicht lesbar → PermissionError."""
    au = (_f("select")("ki_auftraege", {"select": "id,pc_id,user_id,status", "id": f"eq.{auftrag_id}"}) or [None])[0]
    if not au:
        raise PermissionError("Auftrag unbekannt")
    ids = set()
    if au.get("pc_id") and callable(_db.get("ids_des_pcs")):   # KC2: nur_lesen ohne PC → nur die ID des Auftrags
        ids |= {str(i) for i in (_db["ids_des_pcs"](au.get("pc_id")) or [])}
    if not au.get("user_id"):
        raise PermissionError("Auftrag ohne ID — Gruppe nicht bestimmbar")
    ids.add(str(au["user_id"]))
    gv = _db.get("gruppe_von")
    if not callable(gv):
        raise PermissionError("Gruppen nicht prüfbar (gruppe_von fehlt)")
    try:
        g0 = gv(str(au["user_id"]))
        ids = {i for i in ids if g0 is not None and gv(i) == g0}
    except Exception as e:
        raise PermissionError(f"Gruppen nicht lesbar ({type(e).__name__})")
    if not ids:
        raise PermissionError("ID ohne Gruppe — nichts sichtbar (fail-closed)")
    return au, sorted(ids)


def _in(ids):
    return "in.(" + ",".join(ids) + ")"


def _konto_status(k, arch=None):
    if arch:
        return "archiviert" + (f" ({arch.get('reason')})" if arch.get("reason") else "")
    if k.get("deaktiviert_at"):
        return "deaktiviert"
    if k.get("waiting_payout_since"):
        return "wartet auf Payout"
    if k.get("ziel_erreicht_at"):
        return "Ziel erreicht"
    return "aktiv"


# KC3 (02.12.2026, erster echter Lauf 22b49c8a: Kontenliste stumm gekürzt, kein Nachfolger-Feld) — kompakt, gefiltert, geblättert.
KI_KONTEN_SEITE = 40
KI_KONTEN_SPALTEN = ["id8", "firma", "groesse", "konto", "typ", "status", "balance", "ziel_erreicht", "nachfolger", "vorgaenger", "angelegt"]
KI_NACHFOLGER_NOETIG = ("challenge", "phase1", "phase2")   # wie HAND_NACH: bestanden → neues Konto nötig


def _archiv():
    """{konto_id: {reason, successor, at}} aus dem Archiv-Stand (app.py reicht archiv herein; Nachfolger-Assistent trägt successorId ein). Fehlt → {}."""
    f = _db.get("archiv")
    try:
        return f() or {} if callable(f) else {}
    except Exception:
        return {}


def _kurz_konto(k):
    """„Firma 150k …1234 Phase 1“ — für Nachfolger/Vorgänger."""
    try:
        gr = f" {int(float(k.get('account_size')) // 1000)}k" if k.get("account_size") else ""
    except (TypeError, ValueError):
        gr = ""
    return f"{k.get('firm') or '?'}{gr} {nummer_kurz(k.get('external_id')) or '?'} {k.get('account_type') or ''}".strip()


def _nachfolger_je_konto(konten, arch):
    """→ {konto_id: (nachfolger_text|'nein'|'unbekannt'|None, vorgaenger_text|None)} — nur aus dem, was Prophos weiß: Archiv-Verknüpfung (successorId).
    None = kein Nachfolger nötig (Funded/Live …). 'nein' = Ziel erreicht, nicht archiviert, keiner verknüpft. 'unbekannt' = archiviert ohne Verknüpfung."""
    nach_id = {str(kid): str(v.get("successor")) for kid, v in (arch or {}).items() if isinstance(v, dict) and v.get("successor")}
    vor_id = {}
    for kid, sid in nach_id.items():
        vor_id.setdefault(sid, kid)
    nach = {}
    for kid, k in konten.items():
        n = None
        if kid in nach_id:
            s = konten.get(nach_id[kid]) if isinstance(konten, dict) else None
            n = (_kurz_konto(s) + f" angelegt {str(s.get('created_at') or '')[:10]}") if s else "ja (Konto einer anderen Sicht)"
        elif k.get("account_type") in KI_NACHFOLGER_NOETIG and k.get("ziel_erreicht_at"):
            n = "unbekannt" if kid in (arch or {}) else "nein"
        v = konten.get(vor_id[kid]) if isinstance(konten, dict) and kid in vor_id else None
        nach[kid] = (n, _kurz_konto(v) if v else None)
    return nach


def _konten_laden(ids):
    rows = _f("select")("accounts", {"select": "id,user_id,name,firm,account_type,account_size,external_id,balance,tv_balance,ziel_erreicht_at,"
                                               "waiting_payout_since,deaktiviert_at,created_at",
                                     "user_id": _in(ids), "order": "firm.asc,name.asc", "limit": "2000"}) or []
    return {str(k.get("id")): k for k in rows}


def _konto_per_id(konten, account_id):
    """account_id als volle UUID oder als die 8 ersten Zeichen (id8 aus prophos_konten) — nur innerhalb des Lese-Bereichs."""
    a = str(account_id or "").strip().lower()
    if a in {kid.lower() for kid in konten}:
        return next(k for kid, k in konten.items() if kid.lower() == a)
    if not re.fullmatch(r"[0-9a-f-]{8,36}", a):
        return None
    treffer = [k for kid, k in konten.items() if kid.lower() == a or kid.lower().startswith(a)]
    return treffer[0] if len(treffer) == 1 else None


def prophos_konten(auftrag_id, user_id=None, status=None, firma=None, typ=None, nur=None, seite=1):
    """Konten der IDs des Auftrags als KOMPAKTE Tabelle {spalten, zeilen, gesamt, seite, seiten, weitere, hinweis} — eine Zeile je Konto mit festen Feldern
    (KI_KONTEN_SPALTEN), höchstens KI_KONTEN_SEITE je Seite. Filter: status (aktiv | ziel_erreicht | wartet_auf_payout | deaktiviert | archiviert | alle;
    Standard: alles außer archiviert/deaktiviert), firma (Teiltext), typ (challenge/phase1/phase2/funded …), nur = „ohne_nachfolger“ (Ziel erreicht, kein
    Nachfolger verknüpft) bzw. „review“ (Ziel erreicht oder Überprüfen-Plan). nachfolger/vorgaenger aus der Archiv-Verknüpfung des Nachfolger-Assistenten."""
    _au, ids = _ki_scope(auftrag_id)
    if user_id:
        if str(user_id) not in ids:
            raise PermissionError("user_id gehört nicht zu diesem Auftrag/PC")
        ids = [str(user_id)]
    konten, arch = _konten_laden(ids), _archiv()
    nf = _nachfolger_je_konto(konten, arch)
    st = str(status or "").strip().lower().replace(" ", "_")
    f_l = str(firma or "").strip().lower()
    review_kids = set()
    if str(nur or "") == "review":
        review_kids = {str(p.get("master_account_id")) for p in (_f("select")("trade_plans", {"select": "master_account_id", "user_id": _in(ids),
                                                                                                "status": "eq.review", "limit": "500"}) or [])}
    zeilen = []
    for kid, k in konten.items():
        a = arch.get(kid)
        s = _konto_status(k, a)
        s_key = s.split(" (")[0].replace(" ", "_").lower()
        if st and st != "alle" and s_key != st:
            continue
        if not st and s_key in ("archiviert", "deaktiviert"):
            continue
        if f_l and f_l not in str(k.get("firm") or "").lower():
            continue
        if typ and str(k.get("account_type") or "") != str(typ):
            continue
        n, v = nf.get(kid, (None, None))
        if str(nur or "") == "ohne_nachfolger" and n not in ("nein", "unbekannt"):
            continue
        if str(nur or "") == "review" and not (k.get("ziel_erreicht_at") or kid in review_kids):
            continue
        bal = k.get("tv_balance") if k.get("tv_balance") is not None else k.get("balance")
        try:
            gr = int(float(k.get("account_size")) // 1000) if k.get("account_size") else None
        except (TypeError, ValueError):
            gr = None
        try:
            bal = round(float(bal)) if bal is not None else None
        except (TypeError, ValueError):
            bal = None
        zeilen.append([kid[:8], k.get("firm"), f"{gr}k" if gr else None, nummer_kurz(k.get("external_id")), k.get("account_type"), s, bal,
                       str(k.get("ziel_erreicht_at") or "")[:10] or None, n, v, str(k.get("created_at") or "")[:10] or None])
    try:
        seite = max(1, int(seite or 1))
    except (TypeError, ValueError):
        seite = 1
    seiten = max(1, -(-len(zeilen) // KI_KONTEN_SEITE))
    teil = zeilen[(seite - 1) * KI_KONTEN_SEITE: seite * KI_KONTEN_SEITE]
    weitere = max(0, len(zeilen) - seite * KI_KONTEN_SEITE)
    return {"spalten": KI_KONTEN_SPALTEN, "zeilen": teil, "gesamt": len(zeilen), "seite": seite, "seiten": seiten, "weitere": weitere,
            "hinweis": (f"gekürzt: {weitere} weitere — nächste Seite mit seite={seite + 1}" if weitere else "vollständig"),
            "erklaerung": "nachfolger: Text = verknüpftes Folgekonto · nein = Ziel erreicht, keiner verknüpft · unbekannt = archiviert ohne Verknüpfung · "
                          "leer = keiner nötig. id8 = Konto-ID (für prophos_mails account_id)."}


_PLAN_SEL = ("id,user_id,status,route,richtung,master_name,master_firm,master_account_id,start_um,started_at,ended_at,master_pl,planned_for,winning_day,"
             "konto_typ")


def _plan_kurz(p):
    return {"id": p.get("id"), "user_id": p.get("user_id"), "status": p.get("status"), "weg": p.get("route"), "richtung": p.get("richtung"),
            "konto": text_maskieren(p.get("master_name")), "firma": p.get("master_firm"), "konto_id8": str(p.get("master_account_id") or "")[:8] or None,
            "start_um": p.get("start_um"), "started_at": p.get("started_at"), "ended_at": p.get("ended_at"), "ergebnis_usd": p.get("master_pl"),
            "winning_day": p.get("winning_day"), "konto_typ": p.get("konto_typ")}


def prophos_review_liste(auftrag_id):
    """Pläne im Status „Überprüfen“ (review) der IDs des Auftrags — je Eintrag nachfolger: ja (Folgekonto) | nein | unbekannt | nicht nötig."""
    _au, ids = _ki_scope(auftrag_id)
    rows = _f("select")("trade_plans", {"select": _PLAN_SEL, "user_id": _in(ids), "status": "eq.review", "order": "ended_at.desc.nullslast",
                                        "limit": str(KI_LESE_MAX)}) or []
    konten, arch = _konten_laden(ids), _archiv()
    nf = _nachfolger_je_konto(konten, arch)
    out = []
    for p in rows:
        z = _plan_kurz(p)
        n = nf.get(str(p.get("master_account_id") or ""), (None, None))[0]
        k = konten.get(str(p.get("master_account_id") or ""))
        z["nachfolger"] = ("unbekannt" if k is None else n if n in ("nein", "unbekannt") else ("ja: " + n) if n else
                           ("nicht nötig" if str(k.get("account_type") or "") not in KI_NACHFOLGER_NOETIG or not k.get("ziel_erreicht_at") else "nein"))
        z["konto_status"] = _konto_status(k, arch.get(str(k.get("id")))) if k else None
        out.append(z)
    return out


def prophos_plaene_heute(auftrag_id):
    """Heutige Pläne (Dubai-Tag) der IDs des Auftrags-PCs: geplant, laufend, geprüft, fertig — mit Startzeit, Weg, Ergebnis."""
    _au, ids = _ki_scope(auftrag_id)
    dubai = _jetzt().astimezone(timezone.utc) + timedelta(hours=4)
    tag0 = dubai.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(hours=4)
    rows = _f("select")("trade_plans", {"select": _PLAN_SEL, "user_id": _in(ids), "or": f"(planned_for.eq.{dubai.date().isoformat()},"
                                        f"and(start_um.gte.{_iso(tag0)},start_um.lt.{_iso(tag0 + timedelta(days=1))}))",
                                        "order": "start_um.asc.nullslast", "limit": str(KI_LESE_MAX)}) or []
    return [_plan_kurz(p) for p in rows]


def _von_domain(von):
    s = str(von or "")
    teil = s.rsplit("\x40", 1)[1] if "\x40" in s else ""
    return re.sub(r"[^A-Za-z0-9.-].*$", "", teil) or None


KI_MAILS_SEITE = 40


def prophos_mails(auftrag_id, account_id=None, firma=None, seit=None, seite=1):
    """Firmen-Mails, die Prophos schon gelesen hat (Tabelle mails der IDs des Auftrags) → {mails: [{datum, von_domain, betreff (geschwärzt/maskiert),
    konto_erkannt (…4)}], postfach: {verbunden: [IDs mit Postfach], ohne: [IDs ohne]}, gesamt, seite, weitere, hinweis}. Filter: Konto (account_id = UUID oder
    id8 aus prophos_konten; Firma + Nummer), Firma, seit (ISO, Standard 30 Tage). NIE Text/HTML/Snippet/Anhänge.
    KC3 (erster Lauf 22b49c8a): leer hieß vorher „keine Mails“ ODER „kein Postfach“ — jetzt steht es im hinweis."""
    _au, ids = _ki_scope(auftrag_id)
    nummer = None
    if account_id:
        k = _konto_per_id(_konten_laden(ids), account_id)
        if not k:
            raise PermissionError("Konto gehört nicht zu diesem Auftrag/PC (oder id8 nicht eindeutig)")
        firma, nummer = firma or k.get("firm"), str(k.get("external_id") or "") or None
    verbunden = sorted({str(r.get("user_id")) for r in (_f("select")("mail_schluessel", {"select": "user_id", "user_id": _in(ids)}) or [])})
    ohne = [i for i in ids if i not in verbunden]
    ab = seit or _iso(_jetzt() - timedelta(days=30))
    rows = _f("select")("mails", {"select": "user_id,von,betreff,datum,snippet", "user_id": _in(ids), "datum": f"gte.{ab}", "order": "datum.desc",
                                  "limit": "1000"}) or [] if verbunden else []
    f_l = firma_woerter(firma)
    alle = []
    for m in rows:
        roh = f"{m.get('betreff') or ''} {m.get('snippet') or ''}"
        if f_l and not any(w in (str(m.get("von") or "") + " " + str(m.get("betreff") or "")).lower() for w in f_l):
            continue
        k_nr = konto_im_text(m.get("betreff")) or konto_im_text(roh)
        if nummer and nummer not in roh and not (k_nr and nummer.endswith(k_nr[-6:])):
            continue
        alle.append({"datum": str(m.get("datum") or "")[:16], "von_domain": _von_domain(m.get("von")), "betreff": text_maskieren(m.get("betreff"))[:160],
                     "konto_erkannt": nummer_kurz(k_nr) if k_nr else None})
    try:
        seite = max(1, int(seite or 1))
    except (TypeError, ValueError):
        seite = 1
    teil = alle[(seite - 1) * KI_MAILS_SEITE: seite * KI_MAILS_SEITE]
    weitere = max(0, len(alle) - seite * KI_MAILS_SEITE)
    if not verbunden:
        hinweis = ("Für diese ID ist KEIN Postfach mit Prophos verbunden — es gibt keine gelesenen Mails. Ob ein Nachfolger da ist, lässt sich nur im "
                   "Firmen-Dashboard prüfen (oder Finn verbindet das Postfach).")
    elif not alle:
        hinweis = f"Postfach verbunden, aber keine passende Mail seit {str(ab)[:10]}" + (" (Filter Firma/Konto)" if (firma or nummer) else "") + "."
    else:
        hinweis = f"gekürzt: {weitere} weitere — nächste Seite mit seite={seite + 1}" if weitere else "vollständig"
    return {"mails": teil, "postfach": {"verbunden": verbunden, "ohne": ohne}, "gesamt": len(alle), "seite": seite, "weitere": weitere, "hinweis": hinweis}


def fehler_muster_text(schritt, msg):
    """REIN (KC4): genau wie die SQL-Funktion puls_fehler_muster_text — „schritt: msg“ klein, Wörter mit Ziffern → #, „…“-Zitate → „…", Leerraum
    zusammengefasst, höchstens 90 Zeichen. Damit passt jeder Fehlstart zu seiner Zeile in der Sicht puls_fehler_muster."""
    t = re.sub(r"[a-z]*[0-9][a-z0-9.,:/-]*", "#", str(msg or "").lower())
    t = re.sub(r"„[^“”\"]*[“”\"]", "„…\"", t)
    t = re.sub(r"\s+", " ", t).strip()[:90]
    return (str(schritt or "").strip() or "?") + ": " + t


KI_FEHLSTARTS_SEITE = 25


def _muster_zahlen():
    """{muster: {n_24h, n_7d, n_30d}} aus der Sicht puls_fehler_muster (gruppenübergreifend — nur Zahlen, keine Inhalte). Fehler → {}."""
    try:
        return {str(r.get("muster")): {k: r.get(k) for k in ("n_24h", "n_7d", "n_30d")}
                for r in (_f("select")("puls_fehler_muster", {"select": "muster,n_24h,n_7d,n_30d", "limit": "2000"}) or [])}
    except Exception:
        return {}


def prophos_fehlstarts(auftrag_id, seit=None, seite=1, fehlstart_id=None):
    """Fehlstarts (puls_fehlstarts) der IDs des Auftrags seit (Standard 24 h) → {fehlstarts: [{id, at, plan_id8, pc („PC von … (pc-…)“), firma, konto (…4),
    weg, schritt, fehler (maskiert), diagnose (Fehlstart-Doktor: Rezept · Befund kurz), muster, muster_7d, hat_foto}], gesamt, seite, weitere, hinweis}.
    fehlstart_id = genau einer (nur, wenn er zu den IDs des Auftrags gehört). KC4 (KF1): Foto über prophos_fehlstart_foto(auftrag_id, id)."""
    _au, ids = _ki_scope(auftrag_id)
    q = {"select": "id,at,user_id,plan_id,route,firma,konto,pc,schritt,msg,unklar,bild_pfad", "user_id": _in(ids), "order": "at.desc", "limit": "500"}
    if fehlstart_id not in (None, ""):
        try:
            q["id"] = f"eq.{int(fehlstart_id)}"
        except (TypeError, ValueError):
            raise PermissionError("fehlstart_id ungültig")
    else:
        q["at"] = f"gte.{seit or _iso(_jetzt() - timedelta(hours=24))}"
    rows = _f("select")("puls_fehlstarts", q) or []
    try:
        namen = _db["pc_namen"]() if callable(_db.get("pc_namen")) else {}
    except Exception:
        namen = {}
    fids = [str(r.get("id")) for r in rows if r.get("id") is not None]
    dok = {}
    if fids:
        try:
            for d in (_f("select")("fehlstart_doktor", {"select": "fehlstart_id,rezept,befund,status,at", "fehlstart_id": _in(fids), "order": "at.desc"}) or []):
                dok.setdefault(str(d.get("fehlstart_id")), d)
        except Exception:
            dok = {}
    mz = _muster_zahlen() if rows else {}
    alle = []
    for r in rows:
        pc = str(r.get("pc") or "")
        name = (namen.get(pc) or {}).get("name") if isinstance(namen.get(pc), dict) else namen.get(pc)
        d = dok.get(str(r.get("id")))
        muster = fehler_muster_text(r.get("schritt"), r.get("msg"))
        alle.append({"id": r.get("id"), "at": str(r.get("at") or "")[:19], "plan_id8": str(r.get("plan_id") or "")[:8] or None,
                     "pc": (f"PC von {name} ({pc})" if name else pc) or None, "firma": r.get("firma"), "konto": text_maskieren(r.get("konto")),
                     "weg": r.get("route"), "schritt": r.get("schritt"), "fehler": text_maskieren(r.get("msg"))[:300],
                     "diagnose": (f"{d.get('rezept') or '?'} · {text_maskieren(d.get('befund'))[:120]}" if d else None),
                     "muster": text_maskieren(muster), "muster_7d": (mz.get(muster) or {}).get("n_7d"), "hat_foto": bool(r.get("bild_pfad"))})
    try:
        seite = max(1, int(seite or 1))
    except (TypeError, ValueError):
        seite = 1
    teil = alle[(seite - 1) * KI_FEHLSTARTS_SEITE: seite * KI_FEHLSTARTS_SEITE]
    weitere = max(0, len(alle) - seite * KI_FEHLSTARTS_SEITE)
    return {"fehlstarts": teil, "gesamt": len(alle), "seite": seite, "weitere": weitere,
            "hinweis": (f"gekürzt: {weitere} weitere — nächste Seite mit seite={seite + 1}" if weitere else "vollständig")}


KI_FEHLERBILD_JE_MAX = 400 * 1024    # je Bild (wie PULS_FEHLERBILD_MAX beim Hochladen)


def prophos_fehlstart_foto(auftrag_id, fehlstart_id):
    """KC4/KF1 (Form mit Slave 4 abgestimmt): Fehlstart + seine Puls-Fotos →
    {fehlstart: {id, at, firma, konto …4, weg, schritt, msg (maskiert ≤ 400), pc, unklar, quelle, muster, diagnose (≤ 600)},
     bilder: [{art: bildschirm|tab, mime, daten (Bytes)}], hinweis}.
    Nur Fehlstarts der IDs des Auftrags (Gruppe); der Speicherpfad kommt NUR aus puls_fehlstarts.bild_pfad dieser ID — nie vom Modell, nie eine URL.
    Höchstens 2 Bilder, je ≤ KI_FEHLERBILD_JE_MAX (größere werden weggelassen). Verkleinern/base64/Deckel je Auftrag macht der Kopf."""
    _au, ids = _ki_scope(auftrag_id)
    try:
        fid = int(fehlstart_id)
    except (TypeError, ValueError):
        raise PermissionError("fehlstart_id ungültig")
    r = (_f("select")("puls_fehlstarts", {"select": "id,at,user_id,firma,konto,route,schritt,msg,pc,unklar,bild_pfad", "id": f"eq.{fid}"}) or [None])[0]
    if not r or str(r.get("user_id")) not in ids:
        raise PermissionError("Fehlstart gehört nicht zu diesem Auftrag")
    diag = None
    try:
        d = (_f("select")("fehlstart_doktor", {"select": "rezept,befund,at", "fehlstart_id": f"eq.{fid}", "order": "at.desc", "limit": "1"}) or [None])[0]
        if d:
            diag = (f"{d.get('rezept') or '?'} · {text_maskieren(d.get('befund'))}")[:600]
    except Exception:
        diag = None
    muster = fehler_muster_text(r.get("schritt"), r.get("msg"))
    fs = {"id": fid, "at": str(r.get("at") or "")[:19], "firma": r.get("firma"), "konto": text_maskieren(r.get("konto")), "weg": r.get("route"),
          "schritt": r.get("schritt"), "msg": text_maskieren(r.get("msg"))[:400], "pc": r.get("pc"), "unklar": bool(r.get("unklar")), "quelle": "start_um",
          "muster": text_maskieren(muster) if muster in _muster_zahlen() else None, "diagnose": diag}
    bilder, weg = [], []
    if r.get("bild_pfad"):
        f = _db.get("fehlerbild_holen")
        if not callable(f):
            raise RuntimeError("fehlerbild_holen fehlt")
        for art in ("bildschirm", "tab"):
            erg = f(str(r["bild_pfad"]), art)
            if not erg:
                continue
            daten, mime = erg
            if len(daten) > KI_FEHLERBILD_JE_MAX:
                weg.append(f"{art} zu groß")
                continue
            bilder.append({"art": art, "mime": mime, "daten": daten})
    hinweis = ("kein Foto" if not r.get("bild_pfad") else ("Foto nicht gefunden" if not bilder and not weg else "")) + ("; ".join(weg) if weg else "")
    return {"fehlstart": fs, "bilder": bilder, "hinweis": hinweis or "ok"}


KI_ABLEHNUNGEN_MAX = 50


def ki_lauf_melden(auftrag_id, kosten_usd=None, ablehnung=None, pause=None):
    """KB1b — Kopf meldet WÄHREND des Laufs (Oberfläche + Tagesdeckel sehen es sofort): kosten_usd = Gesamtkosten des Laufs bisher (ersetzt
    ergebnis.kosten.usd, zählt damit live in ki_kosten_heute), ablehnung = {nr?, regel?, grund, aktion?} → an ergebnis.ablehnungen angehängt (höchstens
    KI_ABLEHNUNGEN_MAX, die neuesten). Nur solange der Auftrag laeuft/wartet. → True, wenn geschrieben."""
    z = (_f("select")("ki_auftraege", {"select": "id,status,ergebnis", "id": f"eq.{auftrag_id}"}) or [None])[0]
    if not z or z.get("status") not in ("laeuft", "wartet"):
        return False
    erg = dict(z.get("ergebnis") or {}) if isinstance(z.get("ergebnis"), dict) else {}
    if kosten_usd is not None:
        try:
            erg["kosten"] = dict(erg.get("kosten") or {}, usd=round(max(0.0, float(kosten_usd)), 4))
        except (TypeError, ValueError):
            pass
    if isinstance(ablehnung, dict):
        eintrag = {"at": _iso(_jetzt()), "nr": ablehnung.get("nr"), "regel": str(ablehnung.get("regel") or "")[:80] or None,
                   "grund": str(ablehnung.get("grund") or "")[:300], "aktion": ablehnung.get("aktion") if isinstance(ablehnung.get("aktion"), dict) else None}
        erg["ablehnungen"] = (list(erg.get("ablehnungen") or []) + [eintrag])[-KI_ABLEHNUNGEN_MAX:]
    # KP1: pause = {code, grund, seit?, naechster_versuch?} → ergebnis.pause {code, text, grund, seit, naechster_versuch} (Oberfläche zeigt text + nächsten
    # Versuch live); seit bleibt bei derselben Pause erhalten. pause = False → Pause vorbei (Feld weg)
    if isinstance(pause, dict):
        alt = erg.get("pause") if isinstance(erg.get("pause"), dict) else {}
        code = str(pause.get("code") or "")[:40]
        erg["pause"] = {"code": code, "text": ki_pause_text(code), "grund": str(pause.get("grund") or "")[:200],
                        "seit": (alt.get("seit") if alt.get("code") == code else None) or pause.get("seit") or _iso(_jetzt()),
                        "naechster_versuch": pause.get("naechster_versuch")}
    elif pause is False:
        erg.pop("pause", None)
    n = _f("update")("ki_auftraege", {"id": f"eq.{auftrag_id}", "status": "in.(laeuft,wartet)"}, {"ergebnis": erg}) or []
    return bool(n)



def firma_woerter(firma):
    """KC1: kennzeichnende Wörter einer Firma für den Abgleich mit Mail-Absender/Betreff (ohne Allerweltswörter)."""
    return [w for w in re.split(r"[^a-z0-9]+", str(firma or "").lower()) if len(w) >= 3 and w not in ("trading", "capital", "funded", "futures", "trader",
                                                                                                    "the", "group", "fund", "prop")]
