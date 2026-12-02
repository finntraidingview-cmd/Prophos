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
import time
from datetime import datetime, timedelta, timezone

KI_STATUS = ("offen", "laeuft", "wartet", "braucht_finn", "fertig", "fehler", "abgebrochen")
KI_STATUS_ENDE = ("fertig", "fehler", "abgebrochen")
KI_SCHRITT_STATUS = ("wartet_helfer", "beim_helfer", "erledigt", "verworfen")
AKTION_TYPEN = ("foto", "maus_bewegen", "klick", "doppelklick", "rechtsklick", "tippen", "taste", "scrollen", "url_oeffnen", "warten")
AKTION_MIT_XY = ("maus_bewegen", "klick", "doppelklick", "rechtsklick")
KI_EINSTELLUNG_STANDARD = {"an": False, "pcs": [], "start_vorlauf_min": 45, "tagesdeckel_usd": 10.0}   # Tagesdeckel: Prüfung Kopf KA2 (Standard 10 $)
# Prüfer KA1 W2 (02.12.2026): Start-Vorlauf 45 min (Zielbild KI2-C; Fusion-Hedge öffnet 20 min vor dem Start) — kleiner wird auf 45 angehoben
KI_VORLAUF_MIN_MIN = 45
KI_WARTEN_MAX_S = 60            # aktion warten: höchstens so lange (der Helfer schläft sonst den PC-Takt weg)
KI_TIPPEN_MAX = 2000
KI_TIPPEN_SCHRITT_MAX = 60   # KA3-Helfer helfer_kern.TEXT_MAX            # Zeichen je tippen-Schritt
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
    """ki_einstellung.wert → {an, pcs, start_vorlauf_min, tagesdeckel_usd}. Nur an = echtes true schaltet ein; pcs nur Texte; Vorlauf 45–240 min (kleiner → 45),
    Tagesdeckel 0–1000 $ — sonst Standard."""
    r = roh if isinstance(roh, dict) else {}
    pcs = [str(p).strip() for p in (r.get("pcs") if isinstance(r.get("pcs"), list) else []) if str(p).strip()]
    try:
        v = float(r.get("start_vorlauf_min"))
        v = max(KI_VORLAUF_MIN_MIN, v) if 0 <= v <= 240 else KI_EINSTELLUNG_STANDARD["start_vorlauf_min"]
    except (TypeError, ValueError):
        v = KI_EINSTELLUNG_STANDARD["start_vorlauf_min"]
    try:
        d = float(r.get("tagesdeckel_usd"))
        d = d if 0 <= d <= 1000 else KI_EINSTELLUNG_STANDARD["tagesdeckel_usd"]
    except (TypeError, ValueError):
        d = KI_EINSTELLUNG_STANDARD["tagesdeckel_usd"]
    return {"an": r.get("an") is True, "pcs": pcs, "start_vorlauf_min": v, "tagesdeckel_usd": d}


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
    if typ in ("tippen", "url_oeffnen"):
        t = a.get("text")
        if not isinstance(t, str) or not t or len(t) > KI_TIPPEN_MAX:
            return None, f"{typ}: text (1–{KI_TIPPEN_MAX} Zeichen)"
        if typ == "url_oeffnen" and not t.lower().startswith(("https://", "http://")):
            return None, "url_oeffnen: nur http(s)"
        # Abgleich KA3-Helfer 22719a38 (02.12.2026): tippen ≤ 60 Zeichen je Schritt, ohne \n/\r/\t (Enter nur als eigene taste) — der Helfer verweigert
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
    if typ == "warten":
        try:
            s = float(a.get("sekunden"))
        except (TypeError, ValueError):
            return None, "warten: sekunden"
        if not 0 < s <= KI_WARTEN_MAX_S:
            return None, f"warten: 0–{KI_WARTEN_MAX_S} s"
        out["sekunden"] = s
    return out, ""


def pc_frei_rechnen(einst, pc_id, unruhe):
    """REIN RECHNEND (testbar) — die SPERRE, letzter Schritt. → (frei, grund, frei_bis | None).
    einst = einstellung_norm(...). unruhe = Grund, warum der PC gerade nicht angefasst werden darf ('' = ruhig, None = nicht prüfbar) — gerechnet in app.py
    mit derselben Ruhe-Regel wie der tägliche PC-Neustart (pc_neustart_unruhe: alle IDs dieses PCs, Trade open, Überprüfen-Plan mit Hedge offen/öffnet/schließt/
    unklar, Claim < 15 min, Start bis start_vorlauf_min voraus bzw. bis 60 min überfällig, Polar-Lauf, laufendes Signal) plus Puls-/Lese-Aufträge der IDs und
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
    return True, "", None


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


def ki_auftrag_naechster(ausser_pcs=None):
    """Nächster Auftrag für einen freien, freigegebenen PC → Auftrags-Zeile (jetzt status laeuft) | None. Reihenfolge: älteste zuerst; nie ein PC aus
    ausser_pcs (der Kopf hat dort schon einen Lauf); ein PC mit laufendem Auftrag bekommt keinen zweiten (zusätzlich Teil-Unique-Index in der DB:
    höchstens ein laeuft je PC). Belegt atomar mit Guard auf den alten Status; verliert er das Rennen (Guard/Index), nächster Kandidat."""
    e = ki_einstellung()
    if not e["an"] or not e["pcs"]:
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
        frei, _grund, _bis = _f("pc_frei")(z.get("pc_id"))
        if not frei:
            continue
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
        if isinstance(ergebnis, dict) and "kosten" not in ergebnis:
            alt = (_f("select")("ki_auftraege", {"select": "ergebnis", "id": f"eq.{auftrag_id}"}) or [{}])[0].get("ergebnis") or {}
            if isinstance(alt, dict) and alt.get("kosten") is not None:
                ergebnis = dict(ergebnis, kosten=alt["kosten"])
        body["ergebnis"] = ergebnis
    if merkzettel is not None:
        body["merkzettel"] = merkzettel
    if wartet_bis is not None or status == "wartet":
        body["wartet_bis"] = _iso(wartet_bis) if isinstance(wartet_bis, datetime) else (wartet_bis or _iso(_jetzt() + timedelta(seconds=KI_WARTET_ERNEUT_S)))
    z = _f("update")("ki_auftraege", {"id": f"eq.{auftrag_id}", "status": "not.in.(" + ",".join(KI_STATUS_ENDE) + ")"}, body) or []
    return z[0] if z else None


LAGE_FELDER = ("fenster", "prozess", "fenster_ziel", "prozess_ziel", "fokus", "text", "code", "fenster_art", "ziel_art", "agent_fenster", "adresse",
               "browser_erlaubt")   # KA5 (Helfer 0.6.0): normales Chrome lokal freigegeben — der Kopf greift dort nur damit ein   # KA2/KA3: Lage nach dem Schritt, vom Helfer gemeldet, an den Kopf durchgereicht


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


def ki_schritt_anlegen(auftrag_id, aktion, begruendung="", zeitlimit_s=KI_SCHRITT_ZEITLIMIT_S, takt_s=1.0):
    """Schritt anlegen und warten, bis der Helfer ihn meldet (oder er verworfen wird / das Zeitlimit abläuft). → _antwort(...):
    status ok (Helfer meldet ok) · pc_nicht_frei (verworfen, weil der PC unfrei wurde, oder Auftrag steht auf wartet) · zeitlimit (Helfer meldete nicht →
    Schritt verworfen) · fehler (ungültige Aktion ohne Schritt, Helfer meldet ok:false mit code, Auftrag beendet/abgebrochen). Foto = Bytes NACH der Aktion.
    Hinweis: das Feld „foto“ der Helfer-Meldung (Maße {b,h}) steht hier als foto_mass, weil „foto“ die Bild-Bytes trägt (Kopf-Vertrag)."""
    a, grund = aktion_pruefen(aktion)
    if not a:
        return _antwort("fehler", fehler=f"Aktion ungültig: {grund}")
    au = (_f("select")("ki_auftraege", {"select": "id,status,pc_id", "id": f"eq.{auftrag_id}"}) or [None])[0]
    if not au or au.get("status") != "laeuft":
        st = (au or {}).get("status")
        return _antwort("pc_nicht_frei" if st == "wartet" else "fehler", fehler=f"Auftrag nicht im Status laeuft ({st})")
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
                st = "pc_nicht_frei" if g.startswith("PC nicht frei") else ("zeitlimit" if g.startswith("Zeitlimit") else "fehler")
                return _antwort(st, sid, nr, erg, fehler=g or "verworfen")
            foto = None
            if z.get("foto_pfad"):
                try:
                    foto = _f("storage_holen")(z["foto_pfad"])
                except Exception:
                    foto = None
            ok = erg.get("ok") is not False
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
                     {"status": "verworfen", "erledigt_at": _iso(jetzt), "ergebnis": {"ok": False, "grund": "Kopf neu gestartet"}})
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


def ki_auftrag_lesen(auftrag_id):
    """Kopf (W3): → {id, status, wartet_bis, updated_at} | None — der Lauf hört still auf, wenn status ≠ laeuft (Neustart/Aufräumen/Abbrechen)."""
    z = _f("select")("ki_auftraege", {"select": "id,status,wartet_bis,updated_at", "id": f"eq.{auftrag_id}"}) or []
    return z[0] if z else None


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
