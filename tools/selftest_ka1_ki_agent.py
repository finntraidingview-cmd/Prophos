#!/usr/bin/env python3
"""Selbsttest KA1 (02.12.2026): PC-Agent Version 0 — Prophos-Teil (ki_speicher.py + Türen in app.py). Ohne Netz: app.py wird importiert, Supabase-Tabellen und
Storage sind im Speicher nachgebaut, die Türen laufen über den Flask-Testclient, der Kopf-Schritt (ki_schritt_anlegen) in einem eigenen Thread gegen den Helfer.
Prüft: Sperre in allen Fällen · Schritt-Übergabe Kopf ↔ Helfer mit Foto · PC wird unfrei → Schritt verworfen, Auftrag wartet · Schalter aus = nichts ·
Rechte (PC-Schlüssel, fremder PC, Admin) · Aktionen · Wissen · Kopf-Thread ohne Schlüssel tut nichts.
Aufruf:  python3 tools/selftest_ka1_ki_agent.py"""
import base64
import contextlib
import io
import os
import re
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
os.environ.setdefault("PROPHOS_FRONTEND", "1")
os.environ["SUPABASE_SERVICE_KEY"] = ""
with contextlib.redirect_stdout(io.StringIO()):
    import app  # noqa: E402
import ki_speicher as K  # noqa: E402

FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


# ══ 1) Sperre: Schalter (ki_speicher.pc_frei_rechnen) + Ruhe-Regel DR1 (app.pc_neustart_unruhe, dieselbe wie der tägliche PC-Neustart) ══
J = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
AN = K.einstellung_norm({"an": True, "pcs": ["pc-finn01"], "start_vorlauf_min": 10})
R = K.pc_frei_rechnen
check(R(K.einstellung_norm({}), "pc-finn01", "")[0] is False and "aus" in R(K.einstellung_norm({}), "pc-finn01", "")[1], "Schalter fehlt/aus → nie frei")
check(R(K.einstellung_norm({"an": "true", "pcs": ["pc-finn01"]}), "pc-finn01", "")[0] is False, "an nur bei echtem true")
check(R(K.einstellung_norm({"an": True, "pcs": ["pc-andere"]}), "pc-finn01", "")[0] is False, "PC nicht in der Liste → nie frei")
check(R(AN, "pc-finn01", "") == (True, "", None) and R(AN, "pc-finn01", "Trade läuft (open)")[0] is False and R(AN, "pc-finn01", None)[0] is False,
      "frei nur ohne Unruhe; Unruhe nicht prüfbar (None) → unfrei")
U = lambda plaene=(), signale=(), polar=(): app.pc_neustart_unruhe(list(plaene), list(signale), list(polar), J, 10, "pc-finn01")   # noqa: E731
iso = lambda m: (J + timedelta(minutes=m)).isoformat()   # noqa: E731
check(U() == "", "nichts los → ruhig")
check(U([{"status": "open"}]) != "", "Trade läuft (open) → unruhig")
check(all(U([{"status": "review", "hedge_status": h}]) != "" for h in ("offen", "oeffnet", "schliesst", "unklar")) and U([{"status": "review", "hedge_status": "geschlossen"}]) == "",
      "Überprüfen-Plan mit Hedge offen/öffnet/schließt/unklar → unruhig (Prüfer KA1: alle Hedge-Zustände)")
check(U([{"status": "review", "hedge_status": "offen", "hedge_pc": "pc-anderer"}]) == "", "Hedge auf einem ANDEREN PC blockiert diesen nicht")
check(U([{"status": "planned", "start_um": iso(-2), "start_um_gestartet_at": iso(-2)}]) != "", "Plan geclaimt (< 15 min) → unruhig")
check(U([{"status": "planned", "start_um": iso(5)}]) != "" and U([{"status": "planned", "start_um": iso(15)}]) == "", "Start in 5 min (Vorlauf 10) → unruhig, in 15 min → ruhig")
check(U([{"status": "planned", "start_um": iso(-50)}]) != "" and U([{"status": "planned", "start_um": iso(-70)}]) == "",
      "überfällig bis 60 min (Nachholen/Farmer-Fenster) → unruhig, danach nicht")
check(U([{"status": "planned", "start_um": iso(5), "auto_plan": True}]) == "", "unbestätigter Auto-Vorschlag startet nie → zählt nicht (wie DR1)")
check(U(signale=[{"id": 1}]) != "" and U(polar=[{"id": 1}]) != "", "laufendes Signal / Polar-Lauf → unruhig")
check(K.einstellung_norm({"an": True, "pcs": ["x"], "start_vorlauf_min": 999})["start_vorlauf_min"] == 45, "Vorlauf außerhalb 0–240 → Standard 45")
# Prüfer KA1 W2: Standard 45 min, kleiner wird angehoben (Fusion-Hedge öffnet 20 min vorher)
check(K.einstellung_norm({})["start_vorlauf_min"] == 45 and K.einstellung_norm({"start_vorlauf_min": 10})["start_vorlauf_min"] == 45
      and K.einstellung_norm({"start_vorlauf_min": 90})["start_vorlauf_min"] == 90, "W2: Vorlauf Standard 45, 10 → 45, 90 bleibt")
# Prüfer KA1 W1: eigene KI-Startprüfung — auch unbestätigte Auto-Pläne/Vorschläge zählen; die Neustart-Regel bleibt wie sie ist
S = lambda plaene: app.ki_start_im_vorlauf(list(plaene), J, 45)   # noqa: E731
check(S([{"status": "planned", "start_um": iso(30), "auto_plan": True}]) != "" and U([{"status": "planned", "start_um": iso(5), "auto_plan": True}]) == "",
      "W1: unbestätigter Auto-Plan in 30 min → KI unfrei; Neustart-Regel unverändert (zählt ihn nicht)")
check(S([{"status": "planned", "start_um": iso(40)}]) != "" and S([{"status": "planned", "start_um": iso(50)}]) == ""
      and S([{"status": "planned", "start_um": iso(-50)}]) != "" and S([{"status": "planned", "start_um": iso(-70)}]) == ""
      and S([{"status": "planned", "start_um": iso(5), "start_um_gestartet_at": iso(-1)}]) == "" and S([{"status": "completed", "start_um": iso(5)}]) == "",
      "W1: Fenster −60 … +45 min, geclaimte (die zählt DR1) und andere Status außen vor")

# ══ 2) Aktionen ══
A = K.aktion_pruefen
check(A({"typ": "klick", "x": 10, "y": 20})[0] == {"typ": "klick", "x": 10, "y": 20} and A({"typ": "klick"})[0] is None, "klick braucht x/y")
check(A({"typ": "tippen", "text": "x" * 61})[0] is None and A({"typ": "tippen", "text": "a\nb"})[0] is None
      and A({"typ": "tippen", "text": "abc", "kein_passwortfeld": True})[0].get("kein_passwortfeld") is True
      and "kein_passwortfeld" not in A({"typ": "tippen", "text": "abc", "kein_passwortfeld": "ja"})[0], "tippen ≤ 60 ohne Umbruch (Helfer), kein_passwortfeld nur echtes true")
check(A({"typ": "tippen", "text": "abc"})[0] and A({"typ": "tippen", "text": ""})[0] is None and A({"typ": "url_oeffnen", "text": "javascript:x"})[0] is None,
      "tippen braucht Text; url_oeffnen nur http(s)")
check(A({"typ": "taste", "tasten": ["ctrl", "l"]})[0]["tasten"] == ["ctrl", "l"] and A({"typ": "taste", "tasten": "enter"})[0]["tasten"] == "enter",
      "taste: Liste oder ein Text (Kopf-Schreibweise wie \"ctrl+l\" bleibt Text)")
check(A({"typ": "warten", "sekunden": 2})[0] and A({"typ": "warten", "sekunden": 999})[0] is None, "warten 0–60 s")
check(A({"typ": "scrollen", "menge": -3})[0] == {"typ": "scrollen", "menge": -3} and A({"typ": "scrollen", "menge": 16})[0] is None and A({"typ": "scrollen"})[0] is None,
      "scrollen: menge ±1–15 (KA3)")
check(A({"typ": "scrollen", "richtung": "down", "menge": 3})[0]["menge"] == -3 and A({"typ": "scrollen", "richtung": "up", "menge": 3})[0]["menge"] == 3
      and A({"typ": "scrollen", "richtung": "left", "menge": 3})[0] is None, "scrollen vom Kopf (richtung up/down + menge) → Vorzeichen für den Helfer")
check(A({"typ": "taste", "tasten": "ctrl+l", "menge": 3})[0] == {"typ": "taste", "tasten": "ctrl+l", "menge": 3}, "taste vom Kopf: Text + Wiederholungen")
check(A({"typ": "rm -rf"})[0] is None and A(None)[0] is None and A({"typ": "foto"})[0] == {"typ": "foto"}, "unbekannter Typ abgelehnt, foto ohne Felder")

# ══ 3) Türen + Kopf gegen nachgebaute DB ══
DB = {"ki_auftraege": [], "ki_schritte": [], "ki_wissen": [], "ki_einstellung": [{"id": 1, "wert": {"an": False, "pcs": []}}]}
STORE = {}
LOCK = threading.Lock()


def _wert(v):
    v = str(v)
    return v[1:-1] if len(v) > 1 and v[0] == '"' and v[-1] == '"' else v


def _passt(z, params):
    for k, v in params.items():
        if k in ("select", "order", "limit"):
            continue
        x = z.get(k)
        v = str(v)
        if v.startswith("eq."):
            if str(x) != v[3:]:
                return False
        elif v.startswith("not.in.("):
            if str(x) in [_wert(t) for t in v[8:-1].split(",")]:
                return False
        elif v.startswith("in.("):
            if str(x) not in [_wert(t) for t in v[4:-1].split(",")]:
                return False
        elif v == "is.null":
            if x is not None:
                return False
        elif v.startswith("gte."):
            if str(x or "") < v[4:]:
                return False
        else:
            raise AssertionError(f"Filter nicht nachgebaut: {k}={v}")
    return True


def sel(t, params):
    with LOCK:
        rows = [dict(z) for z in DB.get(t, []) if _passt(z, params)]
    o = params.get("order")
    if o:
        f, r = o.split(",")[0].split(".")
        rows.sort(key=lambda z: (z.get(f) is None, z.get(f)), reverse=(r == "desc"))
    if params.get("select") == "usd:ergebnis->kosten->>usd":   # PostgREST-Pfad nachgebaut (Tagesdeckel)
        rows = [{"usd": (((z.get("ergebnis") or {}).get("kosten") or {}).get("usd"))} for z in rows]
    return rows[:int(params.get("limit", 10 ** 6))]


def ins(t, body):
    with LOCK:
        z = dict({"id": str(uuid.uuid4()), "erstellt_at": datetime.now(timezone.utc).isoformat()}, **body)
        if t == "ki_auftraege":
            z.setdefault("status", "offen"), z.setdefault("merkzettel", {}), z.setdefault("wartet_bis", None)
        if t == "ki_wissen":
            z.setdefault("status", "freigegeben")
        if t == "ki_wissen" and z["status"] == "freigegeben" and any(w["firma"] == z["firma"] and w["aufgabe"] == z["aufgabe"] and w["status"] == "freigegeben"
                                                                     for w in DB[t]):
            raise RuntimeError("409 eindeutig")
        DB[t].append(z)
        return dict(z)


def upd(t, params, body):
    with LOCK:
        out = []
        for z in DB.get(t, []):
            if _passt(z, params):
                z.update(body)
                out.append(dict(z))
        return out


PLAENE, SIGNALE, MT5LIVE, POLAR, DOKTOR, ABFRAGEN = [], [], [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001"}], [], [], []
ZUSTAND = {"trade_plans": PLAENE, "order_signale": SIGNALE, "mt5_live": MT5LIVE, "polar_lauf": POLAR, "fehlstart_doktor": DOKTOR}


def sel_alles(t, params):
    """Zustands-Tabellen des PCs: Filter werden nur mitgeschrieben (ABFRAGEN) — die echte Kette ki_pc_unruhe/_pc_neustart_laden läuft dabei."""
    if t in ZUSTAND:
        ABFRAGEN.append((t, dict(params)))
        if t == "order_signale":   # echt gefiltert: status, pc, user_id (in.), created_at/updated_at (gte.)
            voll = [dict({"user_id": "aaaaaaaa-0000-4000-8000-000000000001", "pc": None, "created_at": datetime.now(timezone.utc).isoformat(),
                          "updated_at": datetime.now(timezone.utc).isoformat()}, **z) for z in SIGNALE]
            return [z for z in voll if _passt(z, {k: v for k, v in params.items() if k not in ("limit",)})]
        if t == "trade_plans" and params.get("ended_at"):
            return [z for z in PLAENE if z.get("ended_at") and z["ended_at"] >= params["ended_at"][4:]]
        if t == "trade_plans" and params.get("mt5_baseline->hedge->>pc"):
            return []
        if t == "mt5_live":   # Herzschlag (Prüfer KA1 W3): ohne Angabe frisch
            return [dict({"updated_at": datetime.now(timezone.utc).isoformat()}, **z) for z in MT5LIVE]
        return [dict(z) for z in ZUSTAND[t]]
    return sel(t, params)


app.sb_select, app.sb_insert, app.sb_update = sel_alles, ins, upd
app._ki_foto_hochladen = lambda pfad, roh, mime="image/jpeg": (STORE.__setitem__(pfad, roh), pfad)[1]
app._ki_foto_holen = lambda pfad: STORE.get(pfad)
app._ki_foto_link = lambda pfad, sek=600: f"https://signiert/{pfad}?ttl={sek}"
app._pc_feed_besitzer = lambda pc: "aaaaaaaa-0000-4000-8000-000000000001" if pc == "pc-finn01" else None
app.SUPABASE_SERVICE_KEY = "test"
app.KI_FREI_CACHE_S = 0.0
def rpc(name, body):
    """SQL-Funktion ki_wissen_freigeben nachgebaut (eine Transaktion = unter LOCK)."""
    assert name == "ki_wissen_freigeben", name
    with LOCK:
        z = [w for w in DB["ki_wissen"] if w["id"] == body["p_id"] and w["status"] == "vorschlag"]
        if not z:
            return None
        for w in DB["ki_wissen"]:
            if w["firma"] == z[0]["firma"] and w["aufgabe"] == z[0]["aufgabe"] and w["status"] == "freigegeben":
                w["status"] = "verworfen"
        z[0].update({"status": "freigegeben", "freigegeben_von": body["p_von"], "freigegeben_at": datetime.now(timezone.utc).isoformat()})
        return dict(z[0])


K.einrichten(rpc=rpc, select=sel_alles, insert=ins, update=upd, storage_hochladen=app._ki_foto_hochladen, storage_holen=app._ki_foto_holen,
             pc_frei=lambda pc: app.ki_pc_frei(pc), einstellung=lambda: DB["ki_einstellung"][0]["wert"])
SCHLUESSEL = {"tok-finn": ("aaaaaaaa-0000-4000-8000-000000000001", "pc-finn01"), "tok-mike": ("bbbbbbbb-0000-4000-8000-000000000002", "pc-mike02")}
app._code_zugang = lambda: SCHLUESSEL.get(app.request.headers.get("X-Code-Token") or "")
ADMIN = {"ja": True}
app._admin_voll = lambda: ("admin", None) if ADMIN["ja"] else (None, (app.jsonify({"error": "Kein Zugriff"}), 403))
C = app.app.test_client()
H = {"X-Code-Token": "tok-finn"}
JPG = b"\xff\xd8\xff\xe0" + b"bild" * 100


def abholen(tok="tok-finn", pc="pc-finn01"):
    r = C.post("/ki/helfer/abholen", json={"pc_id": pc, "helfer_version": "0.1", "bildschirm": {"b": 1920, "h": 1080}}, headers={"X-Code-Token": tok})
    return r.status_code, r.get_json()


def melden(sid, ok=True, foto=JPG, tok="tok-finn", pc="pc-finn01"):
    r = C.post("/ki/helfer/melden", json={"pc_id": pc, "schritt_id": sid, "ok": ok, "foto_b64": base64.b64encode(foto).decode() if foto else None,
                                          "fenster_titel": "TradingView", "bildschirm": {"b": 1920, "h": 1080}}, headers={"X-Code-Token": tok})
    return r.status_code, r.get_json()


# Rechte
check(abholen(tok="")[0] == 403 and abholen(tok="falsch")[0] == 403, "Helfer ohne/mit falschem PC-Schlüssel → 403")
check(abholen(tok="tok-mike", pc="pc-finn01")[0] == 403, "Schlüssel eines anderen PCs → 403 (pc_id muss zum Schlüssel passen)")
ADMIN["ja"] = False
check(C.post("/admin/ki/auftrag", json={"pc_id": "pc-finn01", "art": "test", "auftrag": "x y z"}).status_code == 403
      and C.get("/admin/ki/auftraege").status_code == 403, "Admin-Türen nur für die Admin-ID")
ADMIN["ja"] = True
# Schalter aus = nichts
r = C.post("/admin/ki/auftrag", json={"pc_id": "pc-finn01", "art": "test", "auftrag": "Öffne das Dashboard und mach ein Foto"})
au = r.get_json()["auftrag"]
check(r.status_code == 200 and au["status"] == "offen" and au["user_id"] == "aaaaaaaa-0000-4000-8000-000000000001", "Admin legt Test-Auftrag an (Besitzer aus den PC-Meldungen)")
st, d = abholen()
check(st == 200 and d["frei"] is False and "aus" in d["grund"] and d["schritt"] is None, f"Schalter aus → Helfer bekommt frei:false → {d}")
check(K.ki_auftrag_naechster() is None, "Schalter aus → Kopf bekommt keinen Auftrag")
# Einschalten (nur dieser PC)
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "start_vorlauf_min": 10}
lauf = K.ki_auftrag_naechster()
check(lauf and lauf["id"] == au["id"] and lauf["status"] == "laeuft", "Kopf holt den Auftrag (PC frei), Status laeuft")
check(K.ki_auftrag_naechster() is None, "derselbe PC bekommt keinen zweiten Auftrag")
check(K.ki_auftrag_naechster(ausser_pcs=["pc-finn01"]) is None, "ausser_pcs: PC mit laufendem Kopf-Lauf wird übersprungen (KA2)")
# Schritt-Übergabe: Kopf wartet in eigenem Thread, Helfer holt + meldet
erg = {}
t = threading.Thread(target=lambda: erg.update(K.ki_schritt_anlegen(au["id"], {"typ": "klick", "x": 100, "y": 200}, "Knopf Dashboard", zeitlimit_s=10, takt_s=0.05)))
t.start()
for _ in range(100):
    st, d = abholen()
    if d.get("schritt"):
        break
    time.sleep(0.05)
check(d.get("frei") is True and d["schritt"]["aktion"] == {"typ": "klick", "x": 100, "y": 200}, f"Helfer holt den Schritt ({d.get('schritt')})")
check(DB["ki_schritte"][0]["status"] == "beim_helfer" and abholen()[1]["schritt"] is None, "Schritt jetzt beim Helfer — kein zweites Ausliefern")
st, m = melden(d["schritt"]["id"])
t.join(5)
check(st == 200 and m["frei"] is True, f"Helfer meldet → frei:true ({m})")
check(erg.get("status") == "ok" and erg.get("foto") == JPG and erg.get("nr") == 1 and erg["fenster"] == "TradingView" and erg["foto_typ"] == "jpg",
      "Kopf bekommt status ok, Foto-Bytes, fenster (KA2-Vertrag)")
s1 = DB["ki_schritte"][0]
check(s1["status"] == "erledigt" and re.fullmatch(r"pc-finn01/\d{4}-\d{2}-\d{2}/" + au["id"] + r"/0001\.jpg", s1["foto_pfad"] or ""), f"Foto im Bucket-Pfad pc/datum/auftrag/nr.jpg → {s1['foto_pfad']}")
check(melden(d["schritt"]["id"], tok="tok-mike", pc="pc-mike02")[0] in (403, 404), "fremder PC kann den Schritt nicht melden")
st, m2 = melden(d["schritt"]["id"])
check(st == 200 and "nicht mehr beim Helfer" in m2["grund"] and DB["ki_schritte"][0]["ergebnis"]["fenster_titel"] == "TradingView", "doppelte Meldung überschreibt nichts")
check(melden(d["schritt"]["id"], foto=b"GIF89")[0] == 200, "kein JPEG → Foto verworfen, kein Absturz")
# KA3: PNG annehmen (richtige Endung), code und Foto-Maße im Ergebnis
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 50
erg9 = {}
t9 = threading.Thread(target=lambda: erg9.update(K.ki_schritt_anlegen(au["id"], {"typ": "foto"}, "png", zeitlimit_s=10, takt_s=0.05)))
t9.start()
for _ in range(100):
    st, d9 = abholen()
    if d9.get("schritt"):
        break
    time.sleep(0.05)
r9 = C.post("/ki/helfer/melden", json={"schritt_id": d9["schritt"]["id"], "ok": False, "foto_b64": base64.b64encode(PNG).decode(),
                                       "fenster": "Tradeify — Chrome", "prozess": "chrome.exe", "fenster_ziel": "Tradeify — Chrome", "fokus": "text", "text": "Dashboard",
                                       "prozess_ziel": "chrome.exe", "fenster_art": "ki_browser", "foto_typ": "png", "code": "mensch_am_pc", "foto": {"b": 1280, "h": 720}, "bildschirm": {"b": 2560, "h": 1440}}, headers=H)
t9.join(5)
s9 = [z for z in DB["ki_schritte"] if z["id"] == d9["schritt"]["id"]][0]
check(r9.status_code == 200 and s9["foto_pfad"].endswith(".png") and STORE[s9["foto_pfad"]] == PNG, "PNG-Foto mit Endung .png abgelegt (KA3)")
check(erg9["fenster"] == "Tradeify — Chrome" and erg9["prozess"] == "chrome.exe" and erg9["fenster_ziel"] == "Tradeify — Chrome" and erg9["fokus"] == "text"
      and erg9["text"] == "Dashboard" and erg9["prozess_ziel"] == "chrome.exe" and s9["ergebnis"]["prozess_ziel"] == "chrome.exe",
      "Lage (fenster, prozess, fenster_ziel, prozess_ziel, fokus, text) kommt beim Kopf an und steht in ki_schritte.ergebnis (KA2/KA3)")
check(r9.status_code == 200 and erg9["agent_fenster"] is True and erg9["fenster_art"] == "ki_browser" and erg9["foto_b64"] == base64.b64encode(PNG).decode(),
      "Helfer meldet ohne pc_id (PC aus dem Schlüssel); fenster_art ki_browser → agent_fenster True; foto_b64 für den Kopf")
check(erg9["status"] == "fehler" and erg9["code"] == "mensch_am_pc" and erg9["foto_mass"] == {"b": 1280, "h": 720} and erg9["foto"] == PNG and erg9["foto_typ"] == "png",
      "code (Abbruch-Grund), Foto-Maße und -Typ kommen beim Kopf an, status fehler")
# KA5 (Gegenblick: Feld ging in der Route verloren): browser_erlaubt des Helfers kommt beim Kopf an — nur echtes True zählt
for wert, soll in ((True, True), ("true", False), (None, False)):
    erg10 = {}
    t10 = threading.Thread(target=lambda: erg10.update(K.ki_schritt_anlegen(au["id"], {"typ": "foto"}, "ka5", zeitlimit_s=10, takt_s=0.05)))
    t10.start()
    for _ in range(100):
        st, d10 = abholen()
        if d10.get("schritt"):
            break
        time.sleep(0.05)
    r10 = C.post("/ki/helfer/melden", json={"schritt_id": d10["schritt"]["id"], "ok": True, "foto_b64": base64.b64encode(PNG).decode(), "foto_typ": "png",
                                            "fenster": "Tradeify — Chrome", "prozess": "chrome.exe", "fenster_ziel": "Tradeify — Chrome", "prozess_ziel": "chrome.exe",
                                            "fenster_art": "browser_fremd", "ziel_art": "browser_fremd", "agent_fenster": False, "browser_erlaubt": wert,
                                            "adresse": "app.tradeify.co/dashboard", "fokus": "", "foto": {"b": 1280, "h": 720}}, headers=H)
    t10.join(5)
    check(r10.status_code == 200 and erg10.get("browser_erlaubt") is soll and erg10.get("fenster_art") == "browser_fremd" and erg10.get("agent_fenster") is False
          and erg10.get("adresse") == "app.tradeify.co/dashboard", f"KA5: browser_erlaubt {wert!r} → beim Kopf {soll} (Route + ki_speicher)")
# Ungültige Aktion legt keinen Schritt an
n0 = len(DB["ki_schritte"])
check(K.ki_schritt_anlegen(au["id"], {"typ": "format c:"})["ok"] is False and len(DB["ki_schritte"]) == n0, "ungültige Aktion → kein Schritt")
# PC wird unfrei mitten im Auftrag (Puls-Auftrag) → frei:false, offener Schritt verworfen, Auftrag wartet
erg2 = {}
t2 = threading.Thread(target=lambda: erg2.update(K.ki_schritt_anlegen(au["id"], {"typ": "foto"}, "nachsehen", zeitlimit_s=10, takt_s=0.05)))
t2.start()
time.sleep(0.2)
SIGNALE.append({"status": "wartet", "created_at": datetime.now(timezone.utc).isoformat()})
st, d3 = abholen()
t2.join(5)
a_neu = [z for z in DB["ki_auftraege"] if z["id"] == au["id"]][0]
check(d3["frei"] is False and "Puls" in d3["grund"] and d3["schritt"] is None, f"Puls-Auftrag offen → Helfer frei:false ({d3['grund']})")
check(erg2.get("status") == "pc_nicht_frei" and erg2.get("ok") is False, "offener Schritt verworfen, Kopf bekommt status pc_nicht_frei")
check(a_neu["status"] == "wartet" and a_neu["wartet_bis"], "Auftrag geht auf wartet (mit wartet_bis)")
check(K.ki_auftrag_naechster() is None, "solange unfrei: kein Auftrag für den Kopf")
SIGNALE.clear()
a_neu["wartet_bis"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
check((K.ki_auftrag_naechster() or {}).get("id") == au["id"], "PC wieder frei, Wartezeit vorbei → Kopf nimmt den Auftrag wieder")
# Zeitlimit: Helfer meldet nie
z = K.ki_schritt_anlegen(au["id"], {"typ": "foto"}, "x", zeitlimit_s=0.2, takt_s=0.05)
check(z["status"] == "zeitlimit" and DB["ki_schritte"][-1]["status"] == "verworfen", "Helfer meldet nicht → status zeitlimit, Schritt verworfen")
# Melden, während der PC unfrei wird → Ergebnis gespeichert, Antwort frei:false
erg3 = {}
t3 = threading.Thread(target=lambda: erg3.update(K.ki_schritt_anlegen(au["id"], {"typ": "taste", "tasten": ["enter"]}, "x", zeitlimit_s=10, takt_s=0.05)))
t3.start()
for _ in range(100):
    st, d4 = abholen()
    if d4.get("schritt"):
        break
    time.sleep(0.05)
PLAENE.append({"status": "open"})
st, m4 = melden(d4["schritt"]["id"])
t3.join(5)
check(m4["frei"] is False and "Trade" in m4["grund"] and erg3.get("status") == "ok", "Trade beginnt während des Schritts: Ergebnis gespeichert, Helfer frei:false")
PLAENE.clear()
# Admin-Türen: Liste, Einzelansicht mit befristeten Links, Abbrechen
ls = C.get("/admin/ki/auftraege").get_json()
check(ls["ok"] and ls["einstellung"]["an"] is True and "pc-finn01" in ls["helfer"], "Liste mit Schalter und letzter Helfer-Abfrage")
ein = C.get(f"/admin/ki/auftrag/{au['id']}").get_json()
check(ein["ok"] and ein["schritte"][0]["foto_link"].startswith("https://signiert/") and "ttl=600" in ein["schritte"][0]["foto_link"], "Einzelansicht: Foto nur als befristeter Link")
ab = C.post(f"/admin/ki/auftrag/{au['id']}/abbrechen").get_json()
a_end = [z for z in DB["ki_auftraege"] if z["id"] == au["id"]][0]
check(ab["ok"] and a_end["status"] == "abgebrochen" and all(s["status"] in ("erledigt", "verworfen") for s in DB["ki_schritte"]), "Abbrechen: Endstatus, offene Schritte verworfen")
check(K.ki_auftrag_status(au["id"], "laeuft") is None and a_end["status"] == "abgebrochen", "Endstatus wird nie überschrieben")
check(K.ki_schritt_anlegen(au["id"], {"typ": "foto"})["ok"] is False, "abgebrochener Auftrag: kein neuer Schritt")
check(C.post("/admin/ki/auftrag", json={"pc_id": "x", "art": "test", "auftrag": "abc"}).status_code == 400, "Admin-Auftrag: Eingaben geprüft")
# Wissen
# Prüfung KA2 (02.12.2026): Kopf schreibt nur Vorschläge, liest nur Freigegebenes; Freigabe/Verwerfen nur Admin
check(K.ki_wissen_schreiben is K.ki_wissen_start and K.ki_wissen_lesen("Tradeify", "konto_nachfolger") is None, "ki_wissen_schreiben = Start-Wissen (Kopf-Schnittstelle)")
check(K.ki_wissen_start("Tradeify", "konto_nachfolger", "Start: erst Dashboard") is True and K.ki_wissen_start("Tradeify", "konto_nachfolger", "anders") is False,
      "Start-Wissen: freigegeben angelegt, zweiter Start überschreibt nicht")
w1 = K.ki_wissen_vorschlag("Tradeify", "konto_nachfolger", "Gelernt: erst Dashboard, dann Accounts", au["id"])
check(w1["status"] == "vorschlag" and w1["version"] == 2 and K.ki_wissen_lesen("Tradeify", "konto_nachfolger")["inhalt"] == "Start: erst Dashboard",
      "Vorschlag (Version 2) überschreibt das Freigegebene nicht — Kopf liest weiter Version 1")
check(K.ki_wissen_vorschlag("Tradeify", "konto_nachfolger", "Gelernt: erst Dashboard, dann Accounts")["id"] == w1["id"]
      and len([w for w in DB["ki_wissen"] if w["status"] == "vorschlag"]) == 1, "gleicher Vorschlag doppelt → kein zweiter Eintrag")
check(K.ki_wissen_vorschlag("Tradeify", "konto_nachfolger", "Start: erst Dashboard")["status"] == "freigegeben", "Inhalt wie freigegeben → kein Vorschlag")
check(K.ki_wissen_lesen("Apex", "x") is None and K.ki_wissen_vorschlag("Apex", "x", "neu")["status"] == "vorschlag" and K.ki_wissen_lesen("Apex", "x") is None,
      "ohne Freigegebenes: Vorschlag wird nie gelesen")
ADMIN["ja"] = False
check(C.get("/admin/ki/wissen").status_code == 403 and C.post(f"/admin/ki/wissen/{w1['id']}/freigeben").status_code == 403
      and C.post(f"/admin/ki/wissen/{w1['id']}/verwerfen").status_code == 403 and w1["id"] in [w["id"] for w in DB["ki_wissen"] if w["status"] == "vorschlag"],
      "Wissen-Türen ohne Admin → 403, nichts geändert")
ADMIN["ja"] = True
wl = C.get("/admin/ki/wissen").get_json()
check(wl["ok"] and {w["id"] for w in wl["vorschlaege"]} >= {w1["id"]} and [w["inhalt"] for w in wl["freigegeben"] if w["firma"] == "Tradeify"] == ["Start: erst Dashboard"],
      "Admin-Liste: Vorschläge und Freigegebenes getrennt")
fr = C.post(f"/admin/ki/wissen/{w1['id']}/freigeben").get_json()
alt = [w for w in DB["ki_wissen"] if w["firma"] == "Tradeify" and w["inhalt"] == "Start: erst Dashboard"][0]
check(fr["ok"] and fr["wissen"]["freigegeben_von"] == "admin" and alt["status"] == "verworfen"
      and K.ki_wissen_lesen("Tradeify", "konto_nachfolger")["inhalt"] == "Gelernt: erst Dashboard, dann Accounts",
      "Freigeben: alter freigegebener Eintrag verworfen, Vorschlag gilt (freigegeben_von gesetzt)")
check(C.post(f"/admin/ki/wissen/{w1['id']}/verwerfen").get_json()["ok"] is False and K.ki_wissen_lesen("Tradeify", "konto_nachfolger")["id"] == w1["id"],
      "Verwerfen geht nur bei Vorschlägen — Freigegebenes bleibt")
wa = [w for w in DB["ki_wissen"] if w["firma"] == "Apex"][0]
check(C.post(f"/admin/ki/wissen/{wa['id']}/verwerfen").get_json()["ok"] and wa["status"] == "verworfen" and K.ki_wissen_lesen("Apex", "x") is None,
      "Vorschlag verwerfen")
check(C.post("/admin/ki/wissen/kaputt/freigeben").status_code == 400, "Wissen-Tür: id geprüft")
# Prüfung KA2: Tagesdeckel (Summe ergebnis.kosten.usd heute)
for au_ in DB["ki_auftraege"]:
    au_["updated_at"] = datetime.now(timezone.utc).isoformat()
DB["ki_auftraege"].append({"id": str(uuid.uuid4()), "status": "fertig", "pc_id": "pc-finn01", "ergebnis": {"kosten": {"usd": 4.5}},
                           "updated_at": datetime.now(timezone.utc).isoformat()})
DB["ki_auftraege"].append({"id": str(uuid.uuid4()), "status": "fertig", "pc_id": "pc-finn01", "ergebnis": {"kosten": {"usd": 99}},
                           "updated_at": (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()})
kh = K.ki_tagesdeckel()
check(kh["usd"] == 4.5 and kh["deckel_usd"] == 10.0 and kh["erreicht"] is False, f"Tagesdeckel: heute 4,5 $ von 10 $ (gestern zählt nicht) → {kh}")
DB["ki_auftraege"][-2]["ergebnis"] = {"kosten": {"usd": 10.2}}
check(K.ki_tagesdeckel()["erreicht"] is True and K.ki_kosten_heute() == 10.2, "Tagesdeckel erreicht bei ≥ 10 $; ki_kosten_heute für den Kopf als Zahl")
check(K.ki_auftrag_lesen(DB["ki_auftraege"][-2]["id"])["status"] == "fertig" and K.ki_auftrag_lesen(str(uuid.uuid4())) is None, "ki_auftrag_lesen (Kopf W3)")
DB["ki_auftraege"][-2]["ergebnis"] = {"kosten": {"usd": 0}}
# Prüfer KA1: Abbrechen behält die gebuchten Kosten (sonst Deckel aushebelbar)
k_au = C.post("/admin/ki/auftrag", json={"pc_id": "pc-finn01", "art": "test", "auftrag": "Kosten-Test"}).get_json()["auftrag"]
[z for z in DB["ki_auftraege"] if z["id"] == k_au["id"]][0].update({"ergebnis": {"kosten": {"usd": 8}}, "updated_at": datetime.now(timezone.utc).isoformat()})
C.post(f"/admin/ki/auftrag/{k_au['id']}/abbrechen")
k_end = [z for z in DB["ki_auftraege"] if z["id"] == k_au["id"]][0]
check(k_end["status"] == "abgebrochen" and k_end["ergebnis"].get("kosten") == {"usd": 8} and "grund" in k_end["ergebnis"] and K.ki_tagesdeckel()["usd"] == 8.0,
      "Abbrechen: gebuchte Kosten bleiben (zählen weiter für den Tagesdeckel)")
k_end["ergebnis"] = {"kosten": {"usd": 0}}
check(K.einstellung_norm({"tagesdeckel_usd": 3})["tagesdeckel_usd"] == 3.0 and K.einstellung_norm({"tagesdeckel_usd": -1})["tagesdeckel_usd"] == 10.0
      and K.einstellung_norm({"tagesdeckel_usd": "x"})["tagesdeckel_usd"] == 10.0 and K.einstellung_norm({})["tagesdeckel_usd"] == 10.0,
      "tagesdeckel_usd: Wert übernommen, Unsinn → Standard 10")
check(app.ki_pc_frei("pc-unbekannt")[0] is False, "PC nicht in der Liste → unfrei")
# Prüfer KA1: mehrere IDs am PC — die Pläne ALLER IDs aus mt5_live zählen
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "start_vorlauf_min": 10}
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001"}, {"user_id": "cccccccc-0000-4000-8000-000000000003"}]
ABFRAGEN.clear()
app.ki_pc_frei("pc-finn01", "aaaaaaaa-0000-4000-8000-000000000001")
tp = [p for t_, p in ABFRAGEN if t_ == "trade_plans" and "user_id" in p]
check(tp and "aaaaaaaa-0000-4000-8000-000000000001" in tp[0]["user_id"] and "cccccccc-0000-4000-8000-000000000003" in tp[0]["user_id"],
      f"Pläne aller IDs des PCs (mt5_live + Schlüssel) → {tp[0]['user_id'] if tp else None}")
check(any(t_ == "trade_plans" and p.get("mt5_baseline->hedge->>pc") == "eq.pc-finn01" for t_, p in ABFRAGEN) and any(t_ == "polar_lauf" for t_, _ in ABFRAGEN),
      "dazu Hedges, die dieser PC hält, und Polar-Läufe (DR1)")
PLAENE.append({"status": "review", "hedge_status": "schliesst"})
check(app.ki_pc_frei("pc-finn01")[0] is False, "Hedge schließt gerade (fremde ID am PC) → unfrei")
PLAENE.clear()
DOKTOR.append({"id": 1})
check("Fehlstart-Doktor" in app.ki_pc_frei("pc-finn01")[1], "Fehlstart-Doktor arbeitet am PC → unfrei")
DOKTOR.clear()
MT5LIVE[:] = []
check(app.ki_pc_frei("pc-finn01")[0] is False and "nicht lesbar" in app.ki_pc_frei("pc-finn01")[1], "keine ID am PC bekannt (kein Schlüssel, kein mt5_live) → unfrei")
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001"}]
# Prüfer KA1: alter Schritt (Kopf neu gestartet) wird nie ausgeliefert; Kopf-Start räumt auf
au2 = C.post("/admin/ki/auftrag", json={"pc_id": "pc-finn01", "art": "test", "auftrag": "Zweiter Test"}).get_json()["auftrag"]
check(K.ki_auftrag_naechster(ausser_pcs=["pc-finn01"]) is None, "ausser_pcs nimmt den einzigen freien PC aus → nichts")
check((K.ki_auftrag_naechster() or {}).get("id") == au2["id"], "zweiter Auftrag läuft")
DB["ki_schritte"].append({"id": str(uuid.uuid4()), "auftrag_id": au2["id"], "nr": 1, "status": "wartet_helfer", "aktion": {"typ": "klick", "x": 1, "y": 1},
                          "erstellt_at": (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()})
st, d5 = abholen()
check(d5["schritt"] is None and DB["ki_schritte"][-1]["status"] == "verworfen", "10 min alter Schritt → verworfen, nie ausgeliefert")
DB["ki_schritte"].append({"id": str(uuid.uuid4()), "auftrag_id": au2["id"], "nr": 2, "status": "beim_helfer", "aktion": {"typ": "foto"},
                          "erstellt_at": datetime.now(timezone.utc).isoformat()})
check(K.ki_aufraeumen() == 1 and [z for z in DB["ki_auftraege"] if z["id"] == au2["id"]][0]["status"] == "wartet" and DB["ki_schritte"][-1]["status"] == "verworfen",
      "Kopf-Start: laufender Auftrag → wartet, offene Schritte verworfen")
try:
    K.ki_wissen_vorschlag("x" * 81, "a", "i")
    zu_lang = False
except ValueError:
    zu_lang = True
check(zu_lang, "Wissen: zu lange firma/aufgabe → Fehler statt still gekürzt")
check(C.post("/ki/helfer/abholen", data="x" * 5000, headers=dict(H, **{"Content-Type": "application/json"})).status_code == 413, "Abholen: Körper > 4 KB → 413")
# Master KA1: je Puls-Auftragsart ein Fall — Backend-Zustand ist die Hauptlinie (der Helfer sieht TradingView-Läufe unter TV_ORDER_LOCK nicht)
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "start_vorlauf_min": 10}
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001"}]
J0 = datetime.now(timezone.utc)
vor = lambda s_: (J0 - timedelta(seconds=s_)).isoformat()   # noqa: E731
FAELLE = [("Start (orbit/tv-konto), PC hat ihn geclaimt", {"status": "laeuft", "pc": "pc-finn01", "params": {"aktion": "start"}}, False),
          ("Close (Jetzt schließen)", {"status": "laeuft", "params": {"aktion": "close"}}, False),
          ("Auto-Close vor Marktschluss", {"status": "wartet", "params": {"aktion": "close", "auto": True}}, False),
          ("Justage TP/SL", {"status": "laeuft", "params": {"aktion": "aendern"}}, False),
          ("Balance-Lesung (konto_balance)", {"status": "wartet", "params": {"aktion": "konto_balance"}}, False),
          ("End-Lesung (endlesung)", {"status": "laeuft", "pc": "pc-finn01", "params": {"aktion": "endlesung"}}, False),
          ("Rundgang", {"status": "wartet", "params": {"aktion": "rundgang"}}, False),
          ("Neuladen / Selbstheiler (tab_neu_laden)", {"status": "laeuft", "params": {"aktion": "tab_neu_laden"}}, False),
          ("Konto-weg-Prüfung (mt5_balance)", {"status": "wartet", "params": {"aktion": "mt5_balance"}}, False),
          ("laufender Auftrag, 3 h alt (hängt?) — im Zweifel nicht frei", {"status": "laeuft", "created_at": vor(3 * 3600)}, False),
          ("wartender Auftrag, 40 min alt — verfallen", {"status": "wartet", "created_at": vor(40 * 60)}, True),
          ("eben fertig (60 s) — Nachlauf", {"status": "fertig", "updated_at": vor(60)}, False),
          ("eben mit Fehler beendet (60 s) — Nachlauf", {"status": "fehler", "pc": "pc-finn01", "updated_at": vor(60)}, False),
          ("fertig vor 100 s — Nachlauf vorbei", {"status": "fertig", "updated_at": vor(100)}, True),
          ("Auftrag einer ANDEREN ID, die nicht an diesem PC ist", {"status": "laeuft", "user_id": "dddddddd-0000-4000-8000-000000000004"}, True)]
for name, sig_, frei_soll in FAELLE:
    SIGNALE[:] = [sig_]
    f_ = app.ki_pc_frei("pc-finn01")
    check(f_[0] is frei_soll, f"Puls-Auftrag: {name} → {'frei' if frei_soll else 'unfrei'} ({f_[1] or 'frei'})")
SIGNALE.clear()
PLAENE[:] = [{"status": "review", "ended_at": vor(120)}]
check("End-Lesung" in app.ki_pc_frei("pc-finn01")[1], "Trade vor 2 min beendet (End-Lesung startet der Tab selbst) → unfrei")
PLAENE[:] = [{"status": "completed", "ended_at": vor(400)}]
check(app.ki_pc_frei("pc-finn01")[0] is True, "Trade vor 6,5 min beendet → frei")
PLAENE.clear()
# Prüfer KA1 W3: Herzschlag — alte mt5_live-Zeile → Backend blind → unfrei
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001", "updated_at": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()}]
f_ = app.ki_pc_frei("pc-finn01")
check(f_[0] is False and "PC-Stand zu alt" in f_[1], f"W3: letzter PC-Stand vor 5 min → unfrei ({f_[1]})")
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001", "updated_at": (datetime.now(timezone.utc) - timedelta(seconds=60)).isoformat()}]
check(app.ki_pc_frei("pc-finn01")[0] is True, "W3: Stand vor 60 s → frei")
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001"}]
# Prüfer KA1 W1 in der echten Kette: unbestätigter Auto-Plan in 30 min (Standard-Vorlauf 45) sperrt
PLAENE[:] = [{"status": "planned", "start_um": (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat(), "auto_plan": True}]
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
f_ = app.ki_pc_frei("pc-finn01")
check(f_[0] is False and "unbestätigter Auto-Plan" in f_[1], f"W1: Kette — Auto-Vorschlag in 30 min, Standard-Vorlauf 45 → unfrei ({f_[1]})")
PLAENE.clear()
# Prüfer KA1 W4: Grenze der Sperre im Kopf der Funktion dokumentiert
import inspect as _insp
doc_ = app.ki_pc_unruhe.__doc__ or ""
check("NICHT lückenlos" in doc_ and "/api/beschaeftigt" in doc_ and "nie abschalten" in doc_, "W4: Grenze der Backend-Sperre im Kopf von ki_pc_unruhe dokumentiert")
# Kopf-Thread: ohne ANTHROPIC_API_KEY wird ki_kopf nie geladen
src = open(os.path.join(os.path.dirname(HIER), "app.py"), encoding="utf-8").read()
kl = src[src.index("def _ki_kopf_loop("):src.index("\n\n\n", src.index("def _ki_kopf_loop("))]
check(kl.index('os.environ.get("ANTHROPIC_API_KEY")') < kl.index("import ki_kopf") and 'ki_speicher.ki_einstellung()["an"]' in kl and "except ImportError" in kl
      and "random.uniform(*KI_KOPF_TAKT_S)" in kl, "Kopf-Thread: nur mit Schlüssel und Schalter an, fehlende ki_kopf.py stört nicht, Takt gestreut")
check("threading.Thread(target=_ki_kopf_loop, daemon=True).start()" in src[src.index("def start_auto_planer("):src.index("def _ap_eingriff(")], "Kopf-Thread startet nur mit dem Planer (Railway)")
sql = open(os.path.join(os.path.dirname(HIER), "sql", "2026-12-02_ka1_ki_agent.sql"), encoding="utf-8").read()
check(all(f"alter table public.{t} enable row level security" in sql for t in ("ki_auftraege", "ki_schritte", "ki_wissen", "ki_einstellung"))
      and "create policy" not in sql.lower() and "'ki-fotos', 'ki-fotos', false" in sql and '"an": false' in sql and "if not exists" in sql and "where status = 'laeuft'" in sql
      and "where status = 'freigegeben'" in sql and "function public.ki_wissen_freigeben" in sql
      and "ki_wissen_freigeben(uuid, text) from public, anon, authenticated" in sql and '"tagesdeckel_usd": 10' in sql,
      "SQL: RLS ohne Policies (nur Service-Key), privater Bucket, Schalter Standard aus, idempotent")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
