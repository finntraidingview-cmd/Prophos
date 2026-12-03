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
AN = K.einstellung_norm({"an": True, "pcs": ["pc-finn01"], "vorlauf_sek": 60})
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
# ══ KB1 (02.12.2026, Finn: „1 Minute davor, 1 Minute danach … keine 20 oder 30 Minuten Puffer“): kurze Fenster um jeden Vorgang (app.ki_sperre_rechnen) ══
E = K.einstellung_norm({})
check((E["vorlauf_sek"], E["nachlauf_sek"], E["nach_ende_sek"]) == (20, 30, 120) and "start_vorlauf_min" not in E, "KP1: Standard 20 s davor / 30 s danach / 120 s nach Trade-Ende")
check(K.einstellung_norm({"vorlauf_sek": 5})["vorlauf_sek"] == 10 and K.einstellung_norm({"nachlauf_sek": 99999})["nachlauf_sek"] == 3600
      and K.einstellung_norm({"vorlauf_sek": "x"})["vorlauf_sek"] == 20 and K.einstellung_norm({"start_vorlauf_min": 45})["vorlauf_sek"] == 20,
      "KP1: Untergrenze 10 s, Obergrenze 1 h, Unsinn → Standard; die alte 45-min-Untergrenze zählt nicht mehr")
ts = lambda sek: (J + timedelta(seconds=sek)).isoformat()   # noqa: E731
Z = lambda **kw: app.ki_sperre_rechnen(kw, J, E, "pc-finn01")   # noqa: E731
check(Z() == ("", J + timedelta(hours=6)), "nichts los → frei, frei_bis = Horizont 6 h")
g, fb = Z(plaene=[{"status": "planned", "route": "tvv2", "start_um": ts(90)}])
check(g == "" and fb == J + timedelta(seconds=70), f"Orbit-Start in 90 s → noch frei, frei_bis = 20 s vor dem Start ({fb})")
check("Start in 15 s" in Z(plaene=[{"status": "planned", "route": "tvv2", "start_um": ts(15)}])[0] and Z(plaene=[{"status": "planned", "route": "tvv2", "start_um": ts(50)}])[0] == "",
      "KP1: Orbit-Start in 15 s → gesperrt, in 50 s → noch frei (Vorlauf 20 s)")
check(Z(plaene=[{"status": "planned", "route": "mt5", "start_um": ts(100)}], vorwaerm_s=75)[0] != "",
      "Hedge-Vorlauf-Weg: Echo mit Hedge (mt5) in 100 s, Vorwärmen 75 s (+10 Streuung) → erster Handgriff in 15 s → gesperrt")
g, fb = Z(plaene=[{"status": "planned", "route": "mt5", "start_um": ts(200)}], vorwaerm_s=75)
check(g == "" and fb == J + timedelta(seconds=95), f"Echo mit Hedge in 200 s → frei bis 20 s vor dem Vorwärmen ({fb})")
check(Z(plaene=[{"status": "planned", "route": "mt5v2", "start_um": ts(120)}], vorwaerm_s=75)[0] == "", "Echo V2 (ohne Vorwärmen) in 120 s → frei")
check(Z(plaene=[{"status": "open", "route": "tvv2", "started_at": ts(-600), "hedge_status": "offen"}])[0] == "",
      "laufender Trade mit offenem Hedge sperrt NICHT (Finn: „da wird ja nichts dran geändert“)")
check(all("Hedge-Vorgang" in Z(plaene=[{"status": st, "hedge_status": h}])[0] for h in ("oeffnet", "schliesst", "unklar") for st in ("open", "review"))
      and Z(plaene=[{"status": "open", "hedge_status": "schliesst", "hedge_pc": "pc-anderer"}])[0] == "",
      "Hedge-VORGANG (öffnet/schließt/unklar) sperrt; auf einem anderen PC nicht")
check("Start läuft" in Z(plaene=[{"status": "planned", "start_um": ts(-30), "start_um_gestartet_at": ts(-30)}])[0]
      and Z(plaene=[{"status": "planned", "start_um": ts(-1500), "start_um_gestartet_at": ts(-1200)}])[0] == "",
      "geclaimt, Start läuft → gesperrt; Claim 20 min alt (hängt) → frei")
check("Nachlauf" in Z(plaene=[{"status": "open", "started_at": ts(-20)}])[0] and Z(plaene=[{"status": "open", "started_at": ts(-40)}])[0] == "",
      "KP1: Nachlauf 30 s: Start vor 20 s fertig → gesperrt, vor 40 s → frei")
check("überfällig" in Z(plaene=[{"status": "planned", "start_um": ts(-120)}])[0] and Z(plaene=[{"status": "planned", "start_um": ts(-600)}])[0] == ""
      and Z(plaene=[{"status": "planned", "start_um": ts(-120), "auto_plan": True}])[0] == "",
      "KP1: überfällig ungeclaimt (Tab kann nachholen) → gesperrt bis 5 min (nicht mehr 60); unbestätigter Vorschlag nur bis zum Nachlauf")
check("End-Lesung" in Z(plaene=[{"status": "review", "ended_at": ts(-60)}])[0] and Z(plaene=[{"status": "review", "ended_at": ts(-150)}])[0] == "",
      "Lesung nach Trade-Ende: 60 s danach gesperrt, 150 s danach frei")
check("eben beendet" in Z(signale_ende=[{"updated_at": ts(-20)}])[0] and Z(signale_ende=[{"updated_at": ts(-40)}])[0] == "",
      "KP1: Puls-Auftrag eben beendet: Nachlauf 30 s")
check(Z(signale_offen=[{"id": 1}])[0] != "" and Z(polar=[{"id": 1}])[0] != "" and Z(doktor=[{"id": 1}])[0] != "", "offener Puls-Auftrag / Polar / Fehlstart-Doktor → gesperrt")
check("Auto-Close" in Z(zeitfenster=[(J + timedelta(seconds=15), J + timedelta(minutes=20), "Auto-Close vor Market Close")])[0], "Auto-Close in 15 s → gesperrt (Vorlauf)")
g, fb = Z(zeitfenster=[(J + timedelta(minutes=5), J + timedelta(minutes=20), "Auto-Close vor Market Close")])
check(g == "" and fb == J + timedelta(seconds=280), "Auto-Close in 5 min → frei, frei_bis 20 s davor")
fw = app.ki_tageszeit_fenster(datetime(2026, 12, 2, 23, 0, tzinfo=timezone.utc), "Asia/Dubai", "02:30", "05:00")
check(any(a_ == datetime(2026, 12, 2, 22, 30, tzinfo=timezone.utc) and b_ == datetime(2026, 12, 3, 1, 0, tzinfo=timezone.utc) for a_, b_ in fw), "Tageszeit-Fenster in Dubai → UTC")
fw = app.ki_tageszeit_fenster(J, "Asia/Dubai", "23:30", "00:10")
check(any((b_ - a_) == timedelta(minutes=40) for a_, b_ in fw), "Fenster über Mitternacht")
check(app.ki_ac_route_passt("mt5v2", ["mt5"]) and not app.ki_ac_route_passt("tvv2", ["mt5"]) and app.ki_ac_route_passt("tsv2", ["tvplus"]), "Auto-Close-Route wie acTick")
# Prüfer KB1
check("wartet" in Z(plaene=[{"status": "open", "hedge_status": "wartet", "hedge_at": ts(-20)}])[0] and Z(plaene=[{"status": "open", "hedge_status": "wartet"}])[0] != ""
      and Z(plaene=[{"status": "open", "hedge_status": "wartet", "hedge_at": ts(-600)}])[0] == "",
      "Hedge „wartet“ (Wiederholung des Öffnens) < 120 s oder ohne Zeit → gesperrt; 10 min alt → frei")
check(Z(plaene=[{"status": "planned", "start_um": ts(10), "start_um_gestartet_at": ts(-3600)}])[0] != ""
      and Z(plaene=[{"status": "planned", "start_um": ts(-1500), "start_um_gestartet_at": ts(-1200)}])[0] == "",
      "alter Claim: Startzeit danach verlegt → zählt; Startzeit vor dem Claim → frei")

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
        if "->>" in k:   # KC2: JSON-Pfad wie PostgREST (kontext->>nur_lesen → Text)
            sp_, f_ = k.split("->>", 1)
            x = (z.get(sp_) or {}).get(f_) if isinstance(z.get(sp_), dict) else None
            x = ("true" if x is True else "false" if x is False else x)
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
    if "pause:ergebnis->pause" in str(params.get("select")):   # KP1: PostgREST-Pfad nachgebaut
        for z in rows:
            z["pause"] = (z.get("ergebnis") or {}).get("pause") if isinstance(z.get("ergebnis"), dict) else None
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
PHR, AC = [], []
ZUSTAND = {"trade_plans": PLAENE, "order_signale": SIGNALE, "mt5_live": MT5LIVE, "polar_lauf": POLAR, "fehlstart_doktor": DOKTOR, "puls_heim_regel": PHR,
           "auto_close_regeln": AC}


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
             pc_frei=lambda pc, uid=None: app.ki_pc_frei(pc, uid), einstellung=lambda: DB["ki_einstellung"][0]["wert"])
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
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "vorlauf_sek": 60}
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
                                            "adresse": "app.tradeify.co/dashboard", "fokus": "", "foto": {"b": 1280, "h": 720},
                                            "zonen": ["browser_eigen", "programme"], "programme": ["editor"], "programm_prozesse": ["notepad.exe"],
                                            "befehle": ["prophos_einrichten"], "neustart_erlaubt": wert, "ergebnis_text": "Rückgabe 0", "installer": ["mt5"]}, headers=H)
    t10.join(5)
    check(r10.status_code == 200 and erg10.get("browser_erlaubt") is soll and erg10.get("fenster_art") == "browser_fremd" and erg10.get("agent_fenster") is False
          and erg10.get("adresse") == "app.tradeify.co/dashboard", f"KA5: browser_erlaubt {wert!r} → beim Kopf {soll} (Route + ki_speicher)")
    # Zonen je PC im Backend (02.12.2026): ohne Backend-Freigabe sieht der Kopf nur browser_eigen — die Helfer-Meldung steht als zonen_helfer daneben
    check(erg10.get("zonen") == ["browser_eigen"] and erg10.get("programme") == ["editor"] and erg10.get("programm_prozesse") == ["notepad.exe"]
          and d10.get("zonen_backend") == ["browser_eigen"],
          f"KB3 + Zonen je PC: Helfer meldet browser_eigen+programme, Backend leer → Kopf sieht nur browser_eigen ({erg10.get('zonen')})")
    check(erg10.get("befehle") == ["prophos_einrichten"] and erg10.get("neustart_erlaubt") is soll and erg10.get("ergebnis_text") == "Rückgabe 0",
          f"KB3 Zone 2: befehle, neustart_erlaubt ({wert!r} → {soll}), ergebnis_text kommen beim Kopf an")
    check(erg10.get("installer") == ["mt5"], "KB3 Zone 3: installer-Namen kommen beim Kopf an")
# KB3: neue Aktionen programm_starten/datei — Form im Speicher
check(K.aktion_pruefen({"typ": "programm_starten", "name": "Editor", "datei": "C:\\x\\a.txt"})[0] == {"typ": "programm_starten", "name": "editor", "datei": "C:\\x\\a.txt"}
      and K.aktion_pruefen({"typ": "datei", "op": "kopieren", "quelle": "a", "ziel": "b"})[0] == {"typ": "datei", "op": "kopieren", "quelle": "a", "ziel": "b"}
      and K.aktion_pruefen({"typ": "datei", "op": "loeschen"})[0] is None and K.aktion_pruefen({"typ": "programm_starten", "name": ""})[0] is None,
      "KB3: ki_speicher.aktion_pruefen kennt programm_starten/datei (op-Liste, Längen)")
check(K.aktion_pruefen({"typ": "befehl_ausfuehren", "name": "Prophos_Einrichten", "extra": "x"})[0] == {"typ": "befehl_ausfuehren", "name": "prophos_einrichten"}
      and K.aktion_pruefen({"typ": "pc_neustart", "befehl": "format c:"})[0] == {"typ": "pc_neustart"} and K.aktion_pruefen({"typ": "befehl_ausfuehren"})[0] is None,
      "KB3 Zone 2: ki_speicher kennt befehl_ausfuehren/pc_neustart, nur Name, keine freien Felder")
check(K.aktion_pruefen({"typ": "installer_starten", "name": "MT5", "datei": "C:\\x.exe"})[0] == {"typ": "installer_starten", "name": "mt5"},
      "KB3 Zone 3: ki_speicher kennt installer_starten (nur Name, kein Pfad vom Kopf)")
# Ungültige Aktion legt keinen Schritt an
n0 = len(DB["ki_schritte"])
check(K.ki_schritt_anlegen(au["id"], {"typ": "format c:"})["ok"] is False and len(DB["ki_schritte"]) == n0, "ungültige Aktion → kein Schritt")
# PC wird unfrei mitten im Auftrag (Puls-Auftrag) → frei:false, offener Schritt verworfen, Auftrag BLEIBT laeuft (KP1: der Kopf pausiert und macht weiter)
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
check(a_neu["status"] == "laeuft" and not a_neu.get("wartet_bis"), "KP1: Auftrag bleibt laeuft (kein wartet/wartet_bis) — der Kopf pausiert nur")
check(K.ki_auftrag_naechster() is None, "laufender Auftrag am PC → kein zweiter für den Kopf")
SIGNALE.clear()
# KP1: Auftrag auf einem gerade UNFREIEN PC wird trotzdem angenommen (Kopf pausiert am ersten Schritt)
a_neu["status"] = "offen"
SIGNALE.append({"status": "wartet", "created_at": datetime.now(timezone.utc).isoformat()})
check((K.ki_auftrag_naechster() or {}).get("id") == au["id"], "KP1: PC gerade unfrei (Puls-Auftrag) → Auftrag wird trotzdem angenommen und läuft an")
SIGNALE.clear()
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
PLAENE.append({"status": "planned", "route": "tvv2", "start_um": (datetime.now(timezone.utc) + timedelta(seconds=20)).isoformat()})
st, m4 = melden(d4["schritt"]["id"])
t3.join(5)
check(m4["frei"] is False and "Start" in m4["grund"] and erg3.get("status") == "ok", "Trade beginnt während des Schritts: Ergebnis gespeichert, Helfer frei:false")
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
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "vorlauf_sek": 60}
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
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "vorlauf_sek": 60}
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
          ("eben fertig (15 s) — Nachlauf", {"status": "fertig", "updated_at": vor(15)}, False),
          ("eben mit Fehler beendet (15 s) — Nachlauf", {"status": "fehler", "pc": "pc-finn01", "updated_at": vor(15)}, False),
          ("fertig vor 60 s — Nachlauf (30 s) vorbei", {"status": "fertig", "updated_at": vor(60)}, True),
          ("Auftrag einer ANDEREN ID, die nicht an diesem PC ist", {"status": "laeuft", "user_id": "dddddddd-0000-4000-8000-000000000004"}, True)]
for name, sig_, frei_soll in FAELLE:
    SIGNALE[:] = [sig_]
    f_ = app.ki_pc_frei("pc-finn01")
    check(f_[0] is frei_soll, f"Puls-Auftrag: {name} → {'frei' if frei_soll else 'unfrei'} ({f_[1] or 'frei'})")
SIGNALE.clear()
PLAENE[:] = [{"status": "review", "ended_at": vor(60)}]
check("End-Lesung" in app.ki_pc_frei("pc-finn01")[1], "Kette: Trade vor 1 min beendet (End-Lesung startet der Tab selbst) → unfrei")
PLAENE[:] = [{"status": "completed", "ended_at": vor(200)}]
check(app.ki_pc_frei("pc-finn01")[0] is True, "Kette: Trade vor 200 s beendet → frei")
PLAENE[:] = [{"status": "open", "route": "mt5", "started_at": vor(1800), "hedge_status": "offen"}]
f_ = app.ki_pc_frei("pc-finn01")
check(f_[0] is True and f_[2], f"Kette: laufender Echo-Trade mit offenem Hedge sperrt nicht, frei_bis geliefert ({f_[2]})")
PHR[:] = [{"echo_vorwaermen_s": 75, "pc_neustart": None}]
PLAENE[:] = [{"status": "planned", "route": "mt5", "start_um": (J0 + timedelta(seconds=130)).isoformat()}]
check("Start in" in app.ki_pc_frei("pc-finn01")[1], "Kette: Echo mit Hedge in 130 s, Vorwärmen 75 s aus puls_heim_regel → gesperrt")
PHR[:] = [{"echo_vorwaermen_s": 75, "pc_neustart": {"an": True, "von": "00:00", "bis": "23:59", "nur_pcs": ["pc-finn01"]}}]
PLAENE.clear()
check("Tages-Neustart" in app.ki_pc_frei("pc-finn01")[1], "Kette: Tages-Neustart-Fenster des PCs → gesperrt")
PHR[:] = []
AC[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001", "aktiv": True, "start_hhmm": "00:00", "ende_hhmm": "23:59", "tz": "Asia/Dubai", "routen": ["mt5"]}]
PLAENE[:] = [{"status": "open", "route": "tvv2", "started_at": vor(1800), "user_id": "aaaaaaaa-0000-4000-8000-000000000001"}]
check(app.ki_pc_frei("pc-finn01")[0] is True, "Kette: Auto-Close-Fenster, aber nur ein Orbit-Trade offen (Regel nur mt5) → frei")
PLAENE[:] = [{"status": "open", "route": "mt5v2", "started_at": vor(1800), "user_id": "aaaaaaaa-0000-4000-8000-000000000001"}]
check("Auto-Close" in app.ki_pc_frei("pc-finn01")[1], "Kette: Auto-Close-Fenster mit offenem Echo-Trade → gesperrt")
AC[:] = []
PLAENE.clear()
# Prüfer KA1 W3: Herzschlag — alte mt5_live-Zeile → Backend blind → unfrei
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001", "updated_at": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()}]
f_ = app.ki_pc_frei("pc-finn01")
check(f_[0] is False and "PC-Stand zu alt" in f_[1], f"W3: letzter PC-Stand vor 5 min → unfrei ({f_[1]})")
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001", "updated_at": (datetime.now(timezone.utc) - timedelta(seconds=60)).isoformat()}]
check(app.ki_pc_frei("pc-finn01")[0] is True, "W3: Stand vor 60 s → frei")
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001"}]
# Prüfer KB1: Auto-Close nur für die ID, deren Trade offen ist — eine andere ID ohne Regel (Standard) zieht nicht mit
AC[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001", "aktiv": False, "start_hhmm": "00:00", "ende_hhmm": "23:59", "tz": "Asia/Dubai", "routen": ["mt5"]}]
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001"}, {"user_id": "cccccccc-0000-4000-8000-000000000003"}]
PLAENE[:] = [{"status": "open", "route": "mt5", "started_at": vor(1800), "user_id": "aaaaaaaa-0000-4000-8000-000000000001"}]
_ac_std = dict(app.KI_AC_STANDARD)
app.KI_AC_STANDARD.update(start_hhmm="00:00", ende_hhmm="23:59")
check(app.ki_pc_frei("pc-finn01")[0] is True, "Auto-Close: Regel der ID aus (aktiv false), die andere ID hat keinen offenen Trade → frei")
app.KI_AC_STANDARD.clear(); app.KI_AC_STANDARD.update(_ac_std)
AC[:] = []
PLAENE.clear()
MT5LIVE[:] = [{"user_id": "aaaaaaaa-0000-4000-8000-000000000001"}]
# Prüfer KB1: kurz vor dem nächsten Vorgang liefert abholen keinen Schritt mehr aus
_kf = app.ki_pc_frei
app.ki_pc_frei = lambda pc, uid=None: (True, "", (datetime.now(timezone.utc) + timedelta(seconds=8)).isoformat())
st_, d_ = abholen()
check(d_["schritt"] is None and "Fenster schließt" in d_["grund"] and d_["frei_bis"], f"abholen 8 s vor dem nächsten Vorgang → kein Schritt ({d_['grund']})")
app.ki_pc_frei = _kf
# Prüfer KA1 W1 (bleibt mit KB1): unbestätigter Auto-Plan zählt wie jeder Start — in 40 s → unfrei, in 30 min → frei
PLAENE[:] = [{"status": "planned", "start_um": (datetime.now(timezone.utc) + timedelta(seconds=12)).isoformat(), "auto_plan": True}]
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
f_ = app.ki_pc_frei("pc-finn01")
check(f_[0] is False and "Start in" in f_[1], f"W1/KB1: Kette — Auto-Vorschlag in 12 s → unfrei ({f_[1]})")
PLAENE[:] = [{"status": "planned", "start_um": (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat(), "auto_plan": True}]
check(app.ki_pc_frei("pc-finn01")[0] is True, "KB1: Start in 30 min → frei (kein 45-min-Puffer mehr)")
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

# ══ KB1 Teil 2: Lese-Werkzeuge für den Kopf — nur die IDs des Auftrags-PCs, keine Zugangsdaten, Nummern nur …4 ══
import json as _json
UA, UB = "aaaaaaaa-0000-4000-8000-000000000001", "bbbbbbbb-0000-4000-8000-000000000002"
K.einrichten(ids_des_pcs=lambda pc: {"pc-finn01": [UA], "pc-mike02": [UB]}.get(pc, []))
DB["id_gruppen"] = [{"id": "g-ht", "name": "Hermann Technologies", "verwalter_user_id": None}]
DB["id_gruppe_mitglied"] = [{"user_id": UA, "gruppe_id": "g-ht"}, {"user_id": UB, "gruppe_id": "g-ht"}]
app._admin_gruppe_cache.update(bis=0.0, daten=None)
DB["accounts"] = [{"id": "acc-a", "user_id": UA, "name": "150k LFE15084019460007 → Challenge", "firm": "Lucid Trading", "account_type": "challenge",
                   "account_size": 150000, "external_id": "LFE15084019460007", "balance": 150000, "tv_balance": 151234.5, "cred_password": "GEHEIM-pw-1",
                   "cred_login": "LFE15084019460007", "meta_api_token": "tok-geheim"},
                  {"id": "acc-b", "user_id": UB, "name": "100k 265489 → Phase 1", "firm": "Audacity Capital", "external_id": "265489", "cred_password": "GEHEIM-pw-2"}]
DB["mails"] = [{"user_id": UA, "von": "Lucid <support@lucidtrading.com>", "betreff": "Your new account LFE15084019460007 is ready",
                "snippet": "Login: LFE15084019460007 Password: Xy9-GEHEIM", "datum": datetime.now(timezone.utc).isoformat(), "text": "Password: Xy9-GEHEIM"},
               {"user_id": UA, "von": "Lucid <no-reply@lucidtrading.com>", "betreff": "Lucid verification code: 482913", "snippet": "code 482913",
                "datum": datetime.now(timezone.utc).isoformat()},
               {"user_id": UB, "von": "Audacity <x@audacitycapital.co.uk>", "betreff": "Account 265489 passed", "snippet": "",
                "datum": datetime.now(timezone.utc).isoformat()}]
DB["puls_fehlstarts"] = [{"at": datetime.now(timezone.utc).isoformat(), "user_id": UA, "route": "tvv2", "firma": "Lucid Trading", "konto": "LFE15084019460007",
                          "pc": "pc-finn01", "schritt": "konto", "msg": "Konto LFE15084019460007 nicht gefunden"},
                         {"at": datetime.now(timezone.utc).isoformat(), "user_id": UB, "route": "mt5", "firma": "Audacity", "konto": "265489", "pc": "pc-mike02",
                          "schritt": "x", "msg": "y"}]
AF = {"id": str(uuid.uuid4()), "pc_id": "pc-finn01", "user_id": UA, "status": "laeuft", "art": "test", "auftrag": "x"}
AM = {"id": str(uuid.uuid4()), "pc_id": "pc-mike02", "user_id": UB, "status": "fertig", "art": "test", "auftrag": "y"}
DB["ki_auftraege"] += [AF, AM]
IDS_ = lambda r: [z[0] for z in r["zeilen"]]   # noqa: E731
DB["mail_schluessel"] = [{"user_id": UA}, {"user_id": UB}]
ko = K.prophos_konten(AF["id"])
js = _json.dumps(ko, ensure_ascii=False)
check(IDS_(ko) == ["acc-a"] and ko["zeilen"][0][3] == "…0007" and "LFE15084019460007" not in js and "GEHEIM" not in js and "tok-geheim" not in js
      and ko["zeilen"][0][6] in (151234, 151235) and ko["zeilen"][0][5] == "aktiv" and ko["spalten"][0] == "id8", f"prophos_konten: nur Konten des PCs, Nummer …4, keine Zugangsdaten ({js[:120]})")
try:
    K.prophos_konten(AF["id"], user_id=UB)
    r_ = False
except PermissionError:
    r_ = True
check(r_ and IDS_(K.prophos_konten(AM["id"])) == ["acc-b"], "Rechte: fremde user_id → PermissionError; Auftrag des anderen PCs sieht nur dessen Konten")
try:
    K.prophos_konten(str(uuid.uuid4()))
    r_ = False
except PermissionError:
    r_ = True
check(r_, "unbekannter Auftrag → PermissionError")
ma = K.prophos_mails(AF["id"], firma="Lucid Trading")["mails"]
jm = _json.dumps(ma, ensure_ascii=False)
check(len(ma) == 2 and "Xy9" not in jm and "482913" not in jm and "GEHEIM" not in jm and "LFE15084019460007" not in jm and "[geschwärzt]" in jm
      and any(m["konto_erkannt"] == "…0007" for m in ma) and all(m["von_domain"] == "lucidtrading.com" for m in ma) and "snippet" not in jm and "text" not in ma[0],
      f"prophos_mails: Betreff geschwärzt/maskiert, Kontonummer …4, nie Text/Snippet ({jm[:160]})")
check(len(K.prophos_mails(AF["id"], account_id="acc-a")["mails"]) == 1, "prophos_mails nach Konto (Firma + Nummer)")
try:
    K.prophos_mails(AF["id"], account_id="acc-b")
    r_ = False
except PermissionError:
    r_ = True
check(r_ and all(m["von_domain"] != "audacitycapital.co.uk" for m in K.prophos_mails(AF["id"])["mails"]), "Rechte: fremdes Konto/fremde Mails → nicht sichtbar")
fs = K.prophos_fehlstarts(AF["id"])["fehlstarts"]
check(len(fs) == 1 and fs[0]["konto"] == "…0007" and "LFE15084019460007" not in fs[0]["fehler"], "prophos_fehlstarts: nur IDs des PCs, Nummern maskiert")
ABFRAGEN.clear()
K.prophos_plaene_heute(AF["id"]), K.prophos_review_liste(AF["id"])
tq = [q for t_, q in ABFRAGEN if t_ == "trade_plans"]
check(len(tq) == 2 and all(q["user_id"] == f"in.({UA})" for q in tq) and tq[1]["status"] == "eq.review" and "planned_for.eq." in tq[0]["or"],
      "prophos_plaene_heute / prophos_review_liste fragen nur die IDs des PCs ab")
T_ = K.text_maskieren
check(T_("Passwort: abc123 Login 98765432109") == "Passwort: [geschwärzt] Login …2109", f"text_maskieren ({T_('Passwort: abc123 Login 98765432109')})")
# KF2 (Master 02.12.2026): Schritt-/Weg-Namen lesbar, Konto in Klammern auch nach „[Mail]: “ — und kein bisheriger Schwärzungs-Fall wird lesbar
FAELLE_KF2 = [("Schritt m5order: Copier nicht scharf (m5scharf), Weg tvv2/mt5v2, v2order, m5still",
               "Schritt m5order: Copier nicht scharf (m5scharf), Weg tvv2/mt5v2, v2order, m5still"),
              ("support@ftmo.com: [21178534] Phase 1 passed", "[Mail]: […8534] Phase 1 passed"),
              ("[21178534] Phase 1 passed", "[…8534] Phase 1 passed"),
              ("876543 is your Sumsub ID sign-in code", "[geschwärzt] is your Sumsub ID sign-in code"),
              ("Verify with 551122", "Verify with [geschwärzt]"),
              ("Your Google code (G-482913)", "Your Google code [geschwärzt]"),
              ("G-482913 is your Google verification code", "G-[geschwärzt] is your Google verification code"),
              ("Your code (876543)", "Your code [geschwärzt]"),
              ("Use (551122) to sign in", "Use ([geschwärzt]) to sign in"),
              ("Passwort: m5order", "Passwort: [geschwärzt]"),
              ("Passwort für Konto lautet Abc12345!", "Passwort für Konto lautet [geschwärzt]"),
              ("Your password is m5scharf", "Your password is [geschwärzt]"),
              ("AB12CD is your login code", "[geschwärzt] is your login code"),
              ("Code 12-34-56", "Code [geschwärzt]"),
              ("Login 98765432109", "Login …2109"),
              ("M5ORDER9 und xm5order", "…DER9 und …rder")]
_kf2 = [(x, T_(x)) for x, soll in FAELLE_KF2 if T_(x) != soll]
check(not _kf2, f"KF2: Prophos-Begriffe lesbar, Klammer-Konto nach [Mail], alle Code-/Passwort-Fälle bleiben geschwärzt ({_kf2})")
check(T_("Mail an finn.test@example.com, Konto 98765432109") == "Mail an [Mail], Konto …2109", f"Prüfer-Auflage KF1: E-Mail → [Mail] ({T_('Mail an finn.test@example.com, Konto 98765432109')})")
for roh_, geheim_ in (("Your password is Xy9abQ", "Xy9abQ"), ("Passwort lautet: Geheim1", "Geheim1"), ("Kennwort - Ab12cd", "Ab12cd"), ("Pass: Hk29abc", "Hk29abc"),
                      ("PW: hunter2x", "hunter2x"), ("verification code is 4829", "4829"), ("Ihr Code 482913", "2913"), ("Konto ftmo1234567", "ftmo1234567")):
    check(geheim_ not in T_(roh_), f"Prüfer KB1 Schwärzung: „{roh_}“ → „{T_(roh_)}“")
check(T_("150k Challenge, Balance 153.475,02 am 02.12.2026") == "150k Challenge, Balance 153.475,02 am 02.12.2026", "Beträge/Daten bleiben lesbar")
# KB1: ein Schritt beginnt nur, wenn er noch ins freie Fenster passt
_pf = K._db["pc_frei"]
K.einrichten(pc_frei=lambda pc, uid=None: (True, "", (datetime.now(timezone.utc) + timedelta(seconds=10)).isoformat()))
n0 = len(DB["ki_schritte"])
r1 = K.ki_schritt_anlegen(AF["id"], {"typ": "klick", "x": 1, "y": 1})
check(r1["status"] == "pc_nicht_frei" and "passt nicht" in r1["fehler"] and len(DB["ki_schritte"]) == n0, "Fenster schließt in 10 s → kein Schritt angelegt, pc_nicht_frei")
K.einrichten(pc_frei=lambda pc, uid=None: (True, "", (datetime.now(timezone.utc) + timedelta(seconds=40)).isoformat()))
r2 = K.ki_schritt_anlegen(AF["id"], {"typ": "warten", "sekunden": 30})
fen = K.ki_pc_fenster("pc-finn01")
check(r2["status"] == "pc_nicht_frei" and len(DB["ki_schritte"]) == n0 and fen["frei"] and 30 < fen["rest_s"] <= 40, "warten 30 s bei 40 s Fenster → passt nicht; ki_pc_fenster liefert rest_s")
K.einrichten(pc_frei=lambda pc, uid=None: (False, "Start in 20 s (tvv2)", None))
check(K.ki_schritt_anlegen(AF["id"], {"typ": "foto"})["status"] == "pc_nicht_frei" and len(DB["ki_schritte"]) == n0, "PC unfrei → Schritt gar nicht erst angelegt")
K.einrichten(pc_frei=_pf)

# ══ KB1b ══
# (1) HT und Emin getrennt: ein PC mit IDs aus beiden Gruppen — der Auftrag sieht nur die IDs seiner Gruppe
UE = "eeeeeeee-0000-4000-8000-000000000005"
K.einrichten(ids_des_pcs=lambda pc: {"pc-finn01": [UA, UE], "pc-mike02": [UB]}.get(pc, []))
DB["id_gruppen"] = [{"id": "g-ht", "name": "Hermann Technologies", "verwalter_user_id": None}, {"id": "g-emin", "name": "Emin", "verwalter_user_id": UE}]
DB["id_gruppe_mitglied"] = [{"user_id": UE, "gruppe_id": "g-emin"}, {"user_id": UA, "gruppe_id": "g-ht"}, {"user_id": UB, "gruppe_id": "g-ht"}]
app._admin_gruppe_cache.update(bis=0.0, daten=None)
DB["accounts"].append({"id": "acc-e", "user_id": UE, "name": "Emin 100k 77665544", "firm": "FundingPips", "external_id": "77665544"})
check(IDS_(K.prophos_konten(AF["id"])) == ["acc-a"], "KB1b: Auftrag einer HT-ID sieht am gemischten PC nur HT-Konten")
AE = {"id": str(uuid.uuid4()), "pc_id": "pc-finn01", "user_id": UE, "status": "fertig", "art": "test", "auftrag": "e"}
DB["ki_auftraege"].append(AE)
check(IDS_(K.prophos_konten(AE["id"])) == ["acc-e"], "KB1b: Auftrag einer Emin-ID sieht nur Emins Konten")
try:
    K.prophos_konten(AE["id"], user_id=UA)
    r_ = False
except PermissionError:
    r_ = True
check(r_, "KB1b: Emin-Auftrag fragt eine HT-ID ab → PermissionError")
_gv = K._db["gruppe_von"]
K._db["gruppe_von"] = lambda u: (_ for _ in ()).throw(RuntimeError("weg"))
try:
    K.prophos_konten(AF["id"])
    r_ = False
except PermissionError:
    r_ = True
K._db["gruppe_von"] = _gv
check(r_, "KB1b: Gruppen nicht lesbar → PermissionError (fail-closed)")
AO = {"id": str(uuid.uuid4()), "pc_id": "pc-finn01", "user_id": None, "status": "fertig", "art": "test", "auftrag": "o"}
DB["ki_auftraege"].append(AO)
try:
    K.prophos_konten(AO["id"])
    r_ = False
except PermissionError:
    r_ = True
check(r_, "KB1b: Auftrag ohne ID → PermissionError")
# Prüfer KB1b KANN: ID ohne Gruppenzeile → nichts sichtbar (fail-closed)
DB["id_gruppe_mitglied"] = [{"user_id": UB, "gruppe_id": "g-ht"}]
app._admin_gruppe_cache.update(bis=0.0, daten=None)
try:
    K.prophos_konten(AF["id"])
    r_ = False
except PermissionError:
    r_ = True
check(r_, "Prüfer KB1b: Auftrags-ID ohne Gruppenzeile → PermissionError (fail-closed)")
DB["id_gruppe_mitglied"] = [{"user_id": UA, "gruppe_id": "g-ht"}, {"user_id": UB, "gruppe_id": "g-ht"}]
app._admin_gruppe_cache.update(bis=0.0, daten=None)
app._admin_gruppe_cache.update(bis=0.0, daten=None)
K.einrichten(ids_des_pcs=lambda pc: {"pc-finn01": [UA], "pc-mike02": [UB]}.get(pc, []))
# (2) Schwärzung: Zugangsdaten/Codes weg, Kontonummern lesbar
for roh_, geheim_ in (("Ihr Passwort für Konto lautet Xy9!", "Xy9"), ("AB12CD is your login code", "AB12CD"), ("Code: 12-34-56", "34-56"),
                      ("482913 is your verification code", "482913"), ("Use Code XYZ12 for 10% off", "XYZ12"), ("Your PIN 0815 for login", "0815")):
    check(geheim_ not in T_(roh_), f"KB1b Schwärzung: „{roh_}“ → „{T_(roh_)}“")
for roh_, geheim_ in (("876543 is your Sumsub ID sign-in code", "6543"), ("G-482913 is your login code", "2913"), ("Verify with 551122", "1122")):
    check(geheim_ not in T_(roh_), f"Prüfer-Stopp KB1b: „{roh_}“ → „{T_(roh_)}“")
check(T_("Account 265489 passed") == "Account …5489 passed" and T_("Login: 98765432") == "Login: …5432", "Prüfer-Stopp KB1b: Kontonummern mit Account/Login davor bleiben …4")
check(T_("[21178534] Phase 1 passed") == "[…8534] Phase 1 passed" and K.konto_im_text("[21178534] Phase 1 passed") == "21178534",
      "KB1b: Kontonummer im Betreff bleibt lesbar (…4) und wird erkannt")
check(T_("Password reset requested") == "Password reset requested" and T_("Ihr Passwort wurde geändert") == "Ihr Passwort wurde geändert",
      "KB1b: „Passwort zurücksetzen/geändert“ ohne Wert bleibt lesbar")
DB["mails"].append({"user_id": UA, "von": "FTMO <x@ftmo.com>", "betreff": "[21178534] Phase 1 passed", "snippet": "", "datum": datetime.now(timezone.utc).isoformat()})
mf = K.prophos_mails(AF["id"], firma="FTMO")["mails"]
check(len(mf) == 1 and mf[0]["konto_erkannt"] == "…8534" and mf[0]["betreff"] == "[…8534] Phase 1 passed", f"KB1b: FTMO-Betreff einem Konto zuordenbar ({mf})")
# (3) Kosten/Ablehnungen während des Laufs + ziel_text
AL = {"id": str(uuid.uuid4()), "pc_id": "pc-finn01", "user_id": UA, "status": "laeuft", "art": "test", "auftrag": "l", "ergebnis": None,
      "updated_at": datetime.now(timezone.utc).isoformat()}
DB["ki_auftraege"].append(AL)
check(K.ki_lauf_melden(AL["id"], kosten_usd=0.42) and K.ki_lauf_melden(AL["id"], ablehnung={"nr": 3, "regel": "Handelsfenster", "grund": "TradingView vorn"}),
      "ki_lauf_melden schreibt während des Laufs")
la = C.get(f"/admin/ki/auftrag/{AL['id']}").get_json()
check(la["lauf"]["kosten_usd"] == 0.42 and la["lauf"]["ablehnungen"][0]["regel"] == "Handelsfenster", f"GET /admin/ki/auftrag liefert lauf {{kosten_usd, ablehnungen}} ({la['lauf']})")
K.ki_auftrag_status(AL["id"], "fertig", ergebnis={"bericht": "ok"})
check(AL["ergebnis"].get("kosten", {}).get("usd") == 0.42 and AL["ergebnis"].get("ablehnungen") and not K.ki_lauf_melden(AL["id"], kosten_usd=9),
      "Ende ohne kosten/ablehnungen behält beide; nach dem Ende schreibt ki_lauf_melden nichts mehr")
check(A({"typ": "klick", "x": 3, "y": 4, "ziel_text": "  Knopf „Upgrade“  "})[0]["ziel_text"] == "Knopf „Upgrade“" and "ziel_text" not in A({"typ": "foto"})[0],
      "ziel_text wird durchgereicht (gekürzt), sonst nicht gesetzt")
# (4) GET /admin/ki/status je PC
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
app._pc_namen_daten = lambda: {"pc-finn01": {"name": "Finn"}}
DB["ki_schritte"].append({"id": str(uuid.uuid4()), "auftrag_id": AL["id"], "nr": 9, "status": "erledigt", "erledigt_at": datetime.now(timezone.utc).isoformat(),
                          "ergebnis": {"ok": False, "code": "mensch"}})
AL["status"] = "laeuft"
ks = C.get("/admin/ki/status").get_json()
p0 = (ks.get("pcs") or [{}])[0]
check(ks["ok"] and p0["pc_id"] == "pc-finn01" and p0["pc_name"] == "PC von Finn" and p0["helfer"] and p0["helfer"]["version"] is not None
      and "frei" in p0 and "frei_bis" in p0 and p0["letzter_code"]["code"] == "mensch" and p0["laufend"] and p0["laufend"]["status"] in ("laeuft", "wartet"),
      f"GET /admin/ki/status je PC ({str(p0)[:200]})")
_akt_ = app._ki_pc_aktiv_14t
app._ki_pc_aktiv_14t = lambda pc: "Pläne der IDs dieses PCs in den letzten 14 Tagen"
h1_ = C.get("/admin/ki/status").get_json()["pcs"][0]["handel"]
app._ki_pc_aktiv_14t = lambda pc: (_ for _ in ()).throw(RuntimeError("weg"))
h2_ = C.get("/admin/ki/status").get_json()["pcs"][0]["handel"]
app._ki_pc_aktiv_14t = _akt_
check(h1_ == {"aktiv": True, "grund": "Pläne der IDs dieses PCs in den letzten 14 Tagen"} and h2_["aktiv"] is None,
      "KU2b: Status-Tür liefert handel {aktiv, grund}; nicht prüfbar → aktiv None (Oberfläche graut aus)")
ADMIN["ja"] = False
check(C.get("/admin/ki/status").status_code == 403, "Status-Tür nur Admin")
ADMIN["ja"] = True
# ══ KS1 (03.12.2026): Status liefert zustand / schritt_jetzt / letztes_foto / alle_pcs + einstellung_schreibbar; Einstellungs-Tür ══
_hn = datetime.now(timezone.utc).isoformat()
app._ki_helfer["pc-finn01"] = dict(app._ki_helfer.get("pc-finn01") or {}, at=_hn)
app._ki_helfer["pc-neu99"] = {"version": "0.9.3", "at": _hn, "uid": None}
DB["ki_schritte"] = [x for x in DB["ki_schritte"] if x.get("auftrag_id") != AL["id"]]
DB["ki_schritte"] += [{"id": str(uuid.uuid4()), "auftrag_id": AL["id"], "nr": 1, "status": "erledigt", "aktion": {"typ": "foto"}, "begruendung": "schauen",
                       "foto_pfad": "a/1.jpg", "ergebnis": {"foto": {"b": 1280, "h": 720}}, "erledigt_at": _hn},
                      {"id": str(uuid.uuid4()), "auftrag_id": AL["id"], "nr": 2, "status": "beim_helfer", "aktion": {"typ": "klick", "x": 10, "y": 20},
                       "begruendung": "Knopf Upgrade", "foto_pfad": None, "ergebnis": None}]
AL["status"], AL["ergebnis"] = "laeuft", dict(AL.get("ergebnis") or {}, pause={"code": "mensch", "text": "pausiert — jemand bewegt die Maus"})
app._pc_namen_daten = lambda: {"pc-finn01": {"name": "Finn"}, "pc-mike02": {"name": "Mike"}}
_andere = [(z, z["status"]) for z in DB["ki_auftraege"] if z.get("pc_id") == "pc-finn01" and z is not AL and z.get("status") in ("laeuft", "wartet", "braucht_finn")]
for z, _st in _andere:
    z["status"] = "fertig"
ks = C.get("/admin/ki/status").get_json()
for z, _st in _andere:
    z["status"] = _st
p0 = ks["pcs"][0]
check(ks["einstellung_schreibbar"] is True and [p["pc_id"] for p in ks["pcs"]] == ["pc-finn01"]
      and {p["pc_id"] for p in ks["alle_pcs"]} >= {"pc-finn01", "pc-mike02", "pc-neu99"} and next(p for p in ks["alle_pcs"] if p["pc_id"] == "pc-finn01")["atlas"] is True
      and next(p for p in ks["alle_pcs"] if p["pc_id"] == "pc-mike02")["atlas"] is False,
      f"KS1: pcs nur Atlas-PCs, alle_pcs alle bekannten (Einstellung + Helfer + Namen), schreibbar ({[p['pc_id'] for p in ks['alle_pcs']]})")
check(p0["schritt_jetzt"] == {"nr": 2, "aktion": {"typ": "klick", "x": 10, "y": 20}, "begruendung": "Knopf Upgrade", "status": "beim_helfer"}
      and p0["letztes_foto"]["pfad"] == "a/1.jpg" and p0["letztes_foto"]["link"].startswith("https://") and p0["letztes_foto"]["punkt"] is True
      and p0["letztes_foto"]["mass"] == {"b": 1280, "h": 720} and p0["zustand"] in ("arbeitet", "pausiert") and p0["laufend"]["pause"]["code"] == "mensch",
      f"KS1: schritt_jetzt + letztes_foto (Foto VOR dem Klick-Schritt, Zielpunkt) je PC ({p0['schritt_jetzt']}, {p0['letztes_foto']}, {p0['zustand']})")
_n = datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc)
_f = (_n - timedelta(seconds=20)).isoformat()
Zs = app.ki_live_zustand
check(Zs(False, True, _f, True, {"status": "laeuft"}, _n) == ("aus", None) and Zs(True, True, None, True, None, _n) == ("aus", None)
      and Zs(True, True, (_n - timedelta(seconds=200)).isoformat(), True, {"status": "laeuft"}, _n) == ("aus", None)
      and Zs(True, True, _f, True, {"status": "laeuft"}, _n) == ("arbeitet", None)
      and Zs(True, True, _f, False, {"status": "laeuft"}, _n) == ("pausiert", "puls")
      and Zs(True, True, _f, True, {"status": "wartet", "pause": {"code": "mensch"}}, _n) == ("pausiert", "mensch")
      and Zs(True, True, _f, True, {"status": "braucht_finn"}, _n) == ("braucht", None) and Zs(True, True, _f, False, None, _n) == ("wartet", None),
      "KS1: Zustand aus/arbeitet/pausiert(puls|mensch)/braucht/wartet wie im Reiter")
Ls = app.ki_live_schritt
j_, f_ = Ls([{"nr": 3, "status": "erledigt", "aktion": {"typ": "foto"}, "foto_pfad": "p3"}, {"nr": 4, "status": "verworfen", "aktion": {"typ": "foto"}}])
check(j_["nr"] == 4 and j_["status"] == "erledigt" and f_["pfad"] == "p3" and f_["punkt"] is False and Ls([]) == (None, None),
      "KS1: kein laufender Schritt → nächste Nr (macht danach weiter); verworfene zählen nicht")
# Einstellungs-Tür
ADMIN["ja"] = False
check(C.post("/admin/ki/einstellung", json={"an": False}).status_code == 403, "KS1: Einstellungs-Tür nur Admin")
ADMIN["ja"] = True
check(C.post("/admin/ki/einstellung", json={"an": "ja"}).status_code == 400 and C.post("/admin/ki/einstellung", json={"pcs": ["x"]}).status_code == 400
      and C.post("/admin/ki/einstellung", json={}).status_code == 400 and C.post("/admin/ki/einstellung", json={"pcs": "pc-finn01"}).status_code == 400,
      "KS1: Einstellungs-Tür prüft an (nur true/false) und pcs (Liste gültiger IDs)")
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "tagesdeckel_usd": 7, "zonen_je_pc": {"pc-finn01": ["programme"]}}
r1 = C.post("/admin/ki/einstellung", json={"an": False}).get_json()
w_ = DB["ki_einstellung"][0]["wert"]
check(r1["ok"] and r1["einstellung"]["an"] is False and w_["an"] is False and w_["pcs"] == ["pc-finn01"] and w_["tagesdeckel_usd"] == 7
      and w_["zonen_je_pc"] == {"pc-finn01": ["programme"]} and w_["einstellung_protokoll"][-1]["alt"]["an"] is True and w_["einstellung_protokoll"][-1]["von"] == "admin",
      "KS1: Schalter aus — nur an geändert, Rest bleibt, Protokoll alt/neu/von")
r2 = C.post("/admin/ki/einstellung", json={"an": True, "pcs": ["pc-finn01", "pc-mike02", "pc-finn01"]}).get_json()
check(r2["ok"] and DB["ki_einstellung"][0]["wert"]["pcs"] == ["pc-finn01", "pc-mike02"] and DB["ki_einstellung"][0]["wert"]["an"] is True
      and len(DB["ki_einstellung"][0]["wert"]["einstellung_protokoll"]) == 2, "KS1: an + PC-Auswahl (doppelte raus)")
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
app._ki_helfer.pop("pc-neu99", None)
AL["status"] = "fertig"
check(K.aktion_pruefen({"typ": "tippen", "text": "x" * 41})[0] is None and K.aktion_pruefen({"typ": "tippen", "text": "x" * 40})[0], "AL2: tippen ≤ 40 (Helfer 0.9.3)")

# ══ KB1c: neustart_erlaubt (Helfer-Zone „system“) — strenger als frei, DR1-Ruhe-Regel, nur für Aufträge mit Admin-Feld ══
check(K.einstellung_norm({})["neustart_vorlauf_min"] == 30 and K.einstellung_norm({"neustart_vorlauf_min": 1})["neustart_vorlauf_min"] == 5
      and K.einstellung_norm({"neustart_vorlauf_min": "x"})["neustart_vorlauf_min"] == 30, "KB1c: neustart_vorlauf_min Standard 30, 5–240")
for a_ in DB["ki_auftraege"]:
    if a_.get("pc_id") == "pc-finn01" and a_.get("status") in ("laeuft", "wartet", "offen"):
        a_["status"] = "fertig"
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
PLAENE.clear(); SIGNALE.clear()
MT5LIVE[:] = [{"user_id": UA}]
NZ = lambda frei=True: app.ki_neustart_pruefen("pc-finn01", UA, frei)   # noqa: E731
check(NZ(False) == (False, "PC nicht frei"), "KB1c: PC nicht frei → kein Neustart")
check(NZ()[0] is False and "kein laufender Auftrag" in NZ()[1], "KB1c: ohne laufenden Auftrag → kein Neustart")
AN_ = {"id": str(uuid.uuid4()), "pc_id": "pc-finn01", "user_id": UA, "status": "laeuft", "art": "neustart", "auftrag": "PC neu starten", "kontext": {}}
DB["ki_auftraege"].append(AN_)
check(NZ()[0] is False and "neustart_erlaubt fehlt" in NZ()[1], "KB1c: laufender Auftrag OHNE Admin-Feld → kein Neustart")
AN_["kontext"] = {"neustart_erlaubt": True}
check(NZ()[0] is True, f"KB1c: Admin-Feld gesetzt, nichts läuft → Neustart erlaubt ({NZ()[1]})")
jn = datetime.now(timezone.utc)
for name_, plaene_, sig_, soll_ in (
        ("Trade läuft (open)", [{"status": "open"}], [], False),
        ("Überprüfen-Plan mit offenem Hedge", [{"status": "review", "hedge_status": "offen"}], [], False),
        ("bestätigter Start in 20 min", [{"status": "planned", "start_um": (jn + timedelta(minutes=20)).isoformat()}], [], False),
        ("unbestätigter Auto-Plan in 20 min (strenger als DR1)", [{"status": "planned", "auto_plan": True, "start_um": (jn + timedelta(minutes=20)).isoformat()}], [], False),
        ("Start geclaimt vor 2 min", [{"status": "planned", "start_um": (jn - timedelta(minutes=2)).isoformat(), "start_um_gestartet_at": (jn - timedelta(minutes=2)).isoformat()}], [], False),
        ("Start in 40 min", [{"status": "planned", "start_um": (jn + timedelta(minutes=40)).isoformat()}], [], True),
        ("wartender Auftrag an den PC", [], [{"status": "wartet", "pc": "pc-finn01", "created_at": (jn - timedelta(hours=2)).isoformat()}], False),
        ("laufender Auftrag einer ID des PCs", [], [{"status": "laeuft"}], False)):
    PLAENE[:] = plaene_
    SIGNALE[:] = sig_
    e_, g_ = NZ()
    check(e_ is soll_, f"KB1c: {name_} → {'erlaubt' if soll_ else 'nicht erlaubt'} ({g_})")
PLAENE[:] = [{"status": "planned", "start_um": (jn + timedelta(minutes=40)).isoformat()}]
SIGNALE.clear()
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "neustart_vorlauf_min": 60}
check(NZ()[0] is False, "KB1c: neustart_vorlauf_min 60 → Start in 40 min sperrt")
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
PLAENE.clear()
_sel = app.sb_select
app.sb_select = lambda t, q: (_ for _ in ()).throw(RuntimeError("weg")) if t == "trade_plans" else _sel(t, q)
check(NZ()[0] is False and "nicht prüfbar" in NZ()[1], "KB1c: Lesefehler → kein Neustart (fail-closed)")
app.sb_select = _sel
st_, d_ = abholen()
check(d_.get("neustart_erlaubt") is True and d_.get("neustart_grund"), f"KB1c: abholen liefert neustart_erlaubt + Grund ({d_.get('neustart_grund')})")
AN_["kontext"] = {}
st_, d_ = abholen()
check(d_.get("neustart_erlaubt") is False, "KB1c: abholen ohne Admin-Feld → neustart_erlaubt false")
AN_["status"] = "fertig"
r_ = C.post("/admin/ki/auftrag", json={"pc_id": "pc-finn01", "art": "neustart", "auftrag": "PC neu starten", "kontext": {"neustart_erlaubt": True}}).get_json()
check(r_["ok"] and "neustart_erlaubt" not in (r_["auftrag"].get("kontext") or {}), "KB1c: Admin-Tür nimmt das Feld nicht still aus dem Kontext")
r_ = C.post("/admin/ki/auftrag", json={"pc_id": "pc-finn01", "art": "neustart", "auftrag": "PC neu starten", "neustart_erlaubt": True}).get_json()
check(r_["ok"] and r_["auftrag"]["kontext"].get("neustart_erlaubt") is True, "KB1c: Admin-Tür setzt neustart_erlaubt nur über das ausdrückliche Feld")
for a_ in DB["ki_auftraege"]:
    if a_.get("art") == "neustart":
        a_["status"] = "fertig"
src_ = open(os.path.join(os.path.dirname(HIER), "app" + ".py"), encoding="utf-8").read()
mk_ = src_[src_.index("def ki_helfer_melden("):src_.index("def _ki_admin(")]
check("_ki_neustart_feld(pc, wer[0], frei)" in mk_, "KB1c: melden liefert neustart_erlaubt ebenso")

# ══ KC1 „Prophos gibt den Impuls“: Aufträge aus Ereignissen (rein: app.ki_impulse_rechnen; Takt: app.ki_impulse_tick) ══
JI = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)
EI = K.einstellung_norm({"an": True, "pcs": ["pc-finn01", "pc-emin03"], "quellen": list(K.KI_QUELLEN), "impuls_review_vorstufe": False,
                         "impuls_fehlstart_vorstufe": False})   # KC1-Fälle: direkter PC-Weg
check(K.einstellung_norm({})["quellen"] == [] and K.einstellung_norm({"quellen": ["review", "kauf"]})["quellen"] == ["review"], "KC1: Quellen Standard leer, nur bekannte")


def DI(**kw):
    d = {"pcs": ["pc-finn01", "pc-emin03"], "pc_ids": {"pc-finn01": [UA], "pc-emin03": [UE]}, "pc_besitzer": {"pc-finn01": UA, "pc-emin03": UE},
         "gruppe": {UA: "ht", UE: "g-emin", UB: "ht"}, "gruppen_name": {"ht": "Hermann Technologies", "g-emin": "Emin"}, "namen": {UA: "Finn", UE: "Julian"},
         "konten": [], "ext_ids": {}, "doktor": [], "mails": [], "auftraege": []}
    d.update(kw)
    return d


KR = {"id": "acc-r", "user_id": UA, "name": "200k 26962725 → Phase 1", "firm": "The5%ers", "account_type": "phase1", "account_size": 200000,
      "external_id": "26962725", "ziel_erreicht_at": "2026-12-02T06:00:00+00:00"}
r_ = app.ki_impulse_rechnen(DI(konten=[KR]), JI, EI)
z_ = r_["neu"][0] if r_["neu"] else {}
check(len(r_["neu"]) == 1 and z_["art"] == "review_nachsehen" and z_["pc_id"] == "pc-finn01" and z_["account_id"] == "acc-r"
      and z_["auftrag"].startswith("Prüfe für Finn · The5%ers 200k …2725 · Hermann Technologies, ob der Nachfolger da ist") and "Lege nichts an." in z_["auftrag"]
      and z_["kontext"]["wiedervorlage_h"] == 24 and z_["kontext"]["aufgabe"] == "challenge_bestanden",
      f"KC1 review: ein Nachseh-Auftrag mit Klartext und Kontext ({z_.get('auftrag', '')[:90]})")
r2_ = app.ki_impulse_rechnen(DI(konten=[KR], auftraege=[dict(z_, id="x1", status="abgebrochen", erstellt_at="2026-11-30T10:00:00+00:00")]), JI, EI)
check(r2_["neu"] == [], "KC1 review: Anlass schon da (auch abgebrochen) → kein Doppel")
check(app.ki_impulse_rechnen(DI(konten=[KR]), JI, dict(EI, quellen=[]))["neu"] == [], "KC1: Quelle aus → nichts")
viele = [dict(KR, id=f"acc-{i}", external_id=f"2696{i:04d}") for i in range(15)]
check(len(app.ki_impulse_rechnen(DI(konten=viele), JI, EI)["neu"]) == 10, "KC1: Tages-Deckel review 10")
heute_ = [{"id": f"h{i}", "art": "review_nachsehen", "status": "fertig", "erstellt_at": JI.isoformat(), "kontext": {"quelle": "review", "anlass": f"alt{i}"}} for i in range(18)]
check(len(app.ki_impulse_rechnen(DI(konten=viele, auftraege=heute_), JI, dict(EI, impuls_deckel=dict(EI["impuls_deckel"], review=100)))["neu"]) == 2,
      "KC1: Tages-Deckel gesamt 20 (18 heute schon da → noch 2)")
KE = dict(KR, id="acc-e2", user_id=UE)
r_ = app.ki_impulse_rechnen(DI(konten=[KE], pc_ids={"pc-finn01": [UA, UE], "pc-emin03": []}), JI, EI)
check(r_["neu"] == [] and any("Gruppe" in a["grund"] for a in r_["ausgelassen"]), "KC1 Gruppen: Emins Konto an Finns PC → nichts")
r_ = app.ki_impulse_rechnen(DI(konten=[KE]), JI, EI)
check(len(r_["neu"]) == 1 and r_["neu"][0]["pc_id"] == "pc-emin03" and "· Emin" in r_["neu"][0]["auftrag"], "KC1 Gruppen: Emins Konto an Emins PC, Unternehmen Emin")
check(app.ki_impulse_rechnen(DI(konten=[dict(KR, user_id=UB)]), JI, EI)["neu"] == [], "KC1: ID an keinem freigegebenen PC → nichts")
check(app.ki_impulse_rechnen(DI(konten=[KR], gruppe={UA: None}), JI, EI)["neu"] == [], "KC1: ID ohne Gruppe → nichts (fail-closed)")
check(app.ki_impulse_rechnen(DI(konten=[dict(KR, account_type="funded")]), JI, EI)["neu"] == [], "KC1 review: Funded mit Ziel → kein Review (kein Nachfolger nötig)")
# payout: nur Vormerkung
KP = dict(KR, id="acc-p", account_type="funded_cfd", ziel_erreicht_at=None, waiting_payout_since="2026-12-01T08:00:00+00:00")
r_ = app.ki_impulse_rechnen(DI(konten=[KP]), JI, EI)
check(len(r_["neu"]) == 1 and r_["neu"][0]["art"] == "payout_vormerken" and r_["neu"][0]["status"] == "braucht_finn" and r_["neu"][0]["kontext"]["nur_vormerkung"],
      "KC1 payout: nur Vormerkung mit status braucht_finn (nie ausführbar)")
check(app.ki_impulse_rechnen(DI(konten=[KP], auftraege=[dict(r_["neu"][0], id="p1", erstellt_at=JI.isoformat())]), JI, EI)["neu"] == [], "KC1 payout: kein Doppel")
# fehlstart: Doktor ohne Rezept, einer je PC
FD = [{"id": 11, "fehlstart_id": 501, "at": "2026-12-02T09:00:00+00:00", "pc": "pc-finn01", "user_id": UA, "rezept": "unbekannt", "plan_id": "plan-1",
       "msg": "Konto LFE15084019460007 nicht gefunden", "bild_pfad": "fehler/pc-finn01/501.jpg", "firma": "Lucid Trading", "konto": "LFE15084019460007"},
      {"id": 12, "fehlstart_id": 502, "at": "2026-12-02T09:05:00+00:00", "pc": "pc-finn01", "user_id": UA, "rezept": "unklar", "plan_id": "plan-2", "msg": "x"}]
r_ = app.ki_impulse_rechnen(DI(doktor=FD), JI, EI)
z_ = r_["neu"][0] if r_["neu"] else {}
check(len(r_["neu"]) == 1 and z_["art"] == "fehlstart_ansehen" and z_["kontext"]["foto_pfad"] == "fehler/pc-finn01/501.jpg" and z_["kontext"]["plan_id"] == "plan-1"
      and "LFE15084019460007" not in str(z_["kontext"]) and "Nichts anklicken außer zum Ansehen." in z_["auftrag"],
      "KC1 fehlstart: ein Auftrag je PC gleichzeitig, Plan/Fehler/Foto im Kontext, Nummern maskiert")
r2_ = app.ki_impulse_rechnen(DI(doktor=FD, auftraege=[dict(z_, id="f1", status="fertig", erstellt_at=JI.isoformat())]), JI, EI)
check(len(r2_["neu"]) == 1 and r2_["neu"][0]["kontext"]["anlass"] == "fehlstart:502", "KC1 fehlstart: erster fertig → zweiter Fehlstart kommt dran, kein Doppel")
check(app.ki_impulse_rechnen(DI(doktor=FD, auftraege=[dict(z_, id="f1", status="laeuft", erstellt_at=JI.isoformat())]), JI, EI)["neu"] == [],
      "KC1 fehlstart: solange einer an dem PC offen ist, kein zweiter")
check(app.ki_impulse_rechnen(DI(doktor=[dict(FD[0], pc="pc-xyz")]), JI, EI)["neu"] == [], "KC1 fehlstart: PC nicht freigegeben → nichts")
# mail: weckt den wartenden Review-Auftrag
RW = {"id": "rw1", "art": "review_nachsehen", "status": "wartet", "user_id": UA, "erstellt_at": "2026-12-01T10:00:00+00:00",
      "kontext": {"quelle": "review", "anlass": "review:acc-r:x", "firma": "The5%ers", "account_id": "acc-r"}}
ML = [{"id": 901, "user_id": UA, "von": "The5%ers <support@the5ers.com>", "betreff": "Your new account 27001122 is ready", "datum": "2026-12-02T08:00:00+00:00"},
      {"id": 902, "user_id": UA, "von": "FTMO <x@ftmo.com>", "betreff": "Account 55554444 created", "datum": "2026-12-02T08:00:00+00:00"}]
r_ = app.ki_impulse_rechnen(DI(auftraege=[RW], mails=ML, ext_ids={UA: {"26962725"}}), JI, EI)
check(r_["neu"] == [] and len(r_["wecken"]) == 1 and r_["wecken"][0]["id"] == "rw1" and r_["wecken"][0]["konto"] == "…1122"
      and r_["wecken"][0]["kontext"]["geweckt"][0]["mail_id"] == 901, "KC1 mail: neue Nummer derselben Firma weckt den wartenden Auftrag statt neu anzulegen")
check(app.ki_impulse_rechnen(DI(auftraege=[RW], mails=ML, ext_ids={UA: {"26962725", "27001122"}}), JI, EI)["wecken"] == [], "KC1 mail: bekannte Nummer weckt nicht")
check(app.ki_impulse_rechnen(DI(auftraege=[r_["wecken"][0] | {"art": "review_nachsehen", "status": "wartet", "user_id": UA, "erstellt_at": RW["erstellt_at"]}],
                                mails=ML, ext_ids={UA: {"26962725"}}), JI, EI)["wecken"] == [], "KC1 mail: dieselbe Mail weckt nur einmal")
check(app.ki_impulse_rechnen(DI(auftraege=[dict(RW, status="fertig")], mails=ML), JI, EI)["wecken"] == [], "KC1 mail: nur WARTENDE Aufträge")
check(app.ki_impulse_rechnen(DI(auftraege=[RW], mails=ML), JI, dict(EI, quellen=["review"]))["wecken"] == [], "KC1 mail: Quelle aus → nicht wecken")
# Takt: Standard aus = nichts gelesen, nichts angelegt; Trockenlauf-Tür nur Admin
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
n0 = len(DB["ki_auftraege"])
t_ = app.ki_impulse_tick()
check(t_.get("aus") is True and len(DB["ki_auftraege"]) == n0, "KC1 Takt: quellen [] (Standard) → nichts")
_lad = app._ki_impulse_laden
app._ki_impulse_laden = lambda j, e: DI(konten=[KR], pcs=["pc-finn01"])
ti_ = C.get("/admin/ki/impulse").get_json()
check(ti_["ok"] and ti_["quellen_an"] == [] and ti_["je_quelle"]["review"] == 1 and len(DB["ki_auftraege"]) == n0, "KC1 Trockenlauf: zeigt auch bei quellen [] und legt nichts an")
ADMIN["ja"] = False
check(C.get("/admin/ki/impulse").status_code == 403, "KC1 Trockenlauf nur Admin")
ADMIN["ja"] = True
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "quellen": ["review"]}
t_ = app.ki_impulse_tick()
neu_ = [a for a in DB["ki_auftraege"][n0:] if (a.get("kontext") or {}).get("quelle") == "review"]
check(t_.get("angelegt") == 1 and len(neu_) == 1 and neu_[0]["status"] == "offen", "KC1 Takt: Quelle an → genau ein Auftrag angelegt")
app._ki_impulse_laden = lambda j, e: DI(konten=[KR], pcs=["pc-finn01"], auftraege=list(DB["ki_auftraege"]))
check(app.ki_impulse_tick().get("angelegt") == 0, "KC1 Takt: zweiter Takt → kein Doppel")
app._ki_impulse_laden = lambda j, e: (_ for _ in ()).throw(RuntimeError("weg"))
check("fehler" in app.ki_impulse_tick(), "KC1 Takt wirft nie")
app._ki_impulse_laden = _lad
for a_ in DB["ki_auftraege"][n0:]:
    a_["status"] = "fertig"
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
src_ = open(os.path.join(os.path.dirname(HIER), "app" + ".py"), encoding="utf-8").read()
kl_ = src_[src_.index("def _ki_kopf_loop("):src_.index("\n\n\n", src_.index("def _ki_kopf_loop("))]
check("ki_impulse_tick()" in kl_ and "ki_impulse_tick" not in src_[src_.index("def ap_loop("):src_.index("\n\n\n", src_.index("def ap_loop("))],
      "KC1: Impulse laufen im KI-Thread, nie im Planer-/Order-Takt")
sqk_ = open(os.path.join(os.path.dirname(HIER), "sql", "2026-12-02_kc1_ki_impulse.sql"), encoding="utf-8").read()
check("create unique index if not exists ki_auftraege_ein_anlass" in sqk_, "KC1: DB-Riegel je Anlass (idempotent)")

# ══ Zonen je PC: lokale Datei ∩ Admin-Einstellung im Backend ══
check(K.zonen_schnitt(["browser_eigen", "programme", "shell"], ["browser_eigen", "programme"]) == ["browser_eigen", "programme"]
      and K.zonen_schnitt(["browser_eigen"], ["browser_eigen", "programme", "system"]) == ["browser_eigen"]
      and K.zonen_schnitt(None, ["browser_eigen", "programme"]) == ["browser_eigen"] and K.zonen_schnitt(["programme"], ["browser_eigen"]) == [],
      "Zonen: nur die Schnittmenge; lokale Liste allein oder Backend allein öffnet nichts")
check(K.zonen_backend(K.einstellung_norm({}), "pc-finn01") == ["browser_eigen"]
      and K.zonen_backend(K.einstellung_norm({"zonen_je_pc": {"pc-finn01": ["system", "kaputt", "programme"]}}), "pc-finn01") == ["browser_eigen", "programme", "system"]
      and K.zonen_backend(K.einstellung_norm({"zonen_je_pc": {"pc-finn01": ["programme"]}}), "pc-mike02") == ["browser_eigen"],
      "Zonen: Standard nur browser_eigen, unbekannte fallen weg, je PC getrennt")
ADMIN["ja"] = False
check(C.post("/admin/ki/zonen", json={"pc_id": "pc-finn01", "zonen": ["programme"]}).status_code == 403 and C.get("/admin/ki/zonen").status_code == 403,
      "Zonen-Tür nur Admin")
ADMIN["ja"] = True
check(C.post("/admin/ki/zonen", json={"pc_id": "pc-finn01", "zonen": ["programme", "root"]}).status_code == 400, "Zonen-Tür: unbekannte Zone → 400")
zr_ = C.post("/admin/ki/zonen", json={"pc_id": "pc-finn01", "zonen": ["programme", "dateien"]}).get_json()
w_ = DB["ki_einstellung"][0]["wert"]
check(zr_["ok"] and zr_["zonen_backend"] == ["browser_eigen", "programme", "dateien"] and w_["zonen_je_pc"]["pc-finn01"] == ["programme", "dateien"]
      and w_["zonen_protokoll"][-1]["von"] == "admin" and w_["zonen_protokoll"][-1]["neu"] == ["programme", "dateien"] and w_["zonen_protokoll"][-1]["alt"] == []
      and w_.get("an") is True, "Zonen-Tür setzt je PC, Protokoll wer/wann/was, übrige Einstellung bleibt")
st_, d_ = abholen()
check(d_.get("zonen_backend") == ["browser_eigen", "programme", "dateien"], f"abholen liefert zonen_backend ({d_.get('zonen_backend')})")
gz_ = C.get("/admin/ki/zonen").get_json()
check(gz_["ok"] and gz_["zonen_je_pc"]["pc-finn01"] == ["programme", "dateien"] and len(gz_["zonen_protokoll"]) >= 1, "Zonen-Tür GET zeigt Stand und Protokoll")
C.post("/admin/ki/zonen", json={"pc_id": "pc-finn01", "zonen": []})
check("pc-finn01" not in DB["ki_einstellung"][0]["wert"]["zonen_je_pc"] and len(DB["ki_einstellung"][0]["wert"]["zonen_protokoll"]) == 2,
      "Zonen-Tür: leere Liste = zurück auf nur browser_eigen, wieder protokolliert")

# ══ KC2: Aufträge „nur lesen“ (ohne PC) + Review erst als Lese-Vorstufe ══
EV = K.einstellung_norm({"an": True, "pcs": ["pc-finn01", "pc-emin03"], "quellen": list(K.KI_QUELLEN)})
check(EV["impuls_review_vorstufe"] is True and K.einstellung_norm({"impuls_review_vorstufe": False})["impuls_review_vorstufe"] is False, "KC2: Vorstufe Standard an")
r_ = app.ki_impulse_rechnen(DI(konten=[KR]), JI, EV)
z_ = r_["neu"][0] if r_["neu"] else {}
check(len(r_["neu"]) == 1 and z_["pc_id"] is None and z_["kontext"]["nur_lesen"] is True and z_["kontext"]["stufe"] == "vorstufe" and z_["user_id"] == UA
      and "NUR mit den Prophos-Lese-Werkzeugen" in z_["auftrag"], "KC2 review: zuerst Vorstufe nur_lesen ohne PC")
check(len(app.ki_impulse_rechnen(DI(konten=[KE], pc_ids={"pc-finn01": [UA], "pc-emin03": []}), JI, EV)["neu"]) == 1,
      "KC2 review: Vorstufe braucht keinen freien/zugeordneten PC (Gruppe reicht)")
check(app.ki_impulse_rechnen(DI(konten=[KR], gruppe={UA: None}), JI, EV)["neu"] == [], "KC2 review: ID ohne Gruppe → auch keine Vorstufe")
VS = dict(z_, id="vs1", erstellt_at=JI.isoformat())
check(app.ki_impulse_rechnen(DI(konten=[KR], auftraege=[dict(VS, status="laeuft")]), JI, EV)["neu"] == [], "KC2: Vorstufe läuft noch → kein PC-Auftrag")
check(app.ki_impulse_rechnen(DI(konten=[KR], auftraege=[dict(VS, status="fertig", ergebnis={"bericht": "x", "konto_neu": "…7788"})]), JI, EV)["neu"] == [],
      "KC2: Vorstufe hat die Nummer (konto_neu) → kein PC-Auftrag")
check(len(app.ki_impulse_rechnen(DI(konten=[KR], auftraege=[dict(VS, status="fertig", ergebnis={"bericht": "Neues Konto …7788 laut Mail"})]), JI, EV)["neu"]) == 1,
      "KC3: nur ergebnis.konto_neu zählt — eine Nummer im Bericht allein → PC-Auftrag sieht nach")
r_ = app.ki_impulse_rechnen(DI(konten=[KR], auftraege=[dict(VS, status="fertig", ergebnis={"bericht": "In den Mails nur das alte Konto …2725, kein Nachfolger."})]), JI, EV)
z2_ = r_["neu"][0] if r_["neu"] else {}
check(len(r_["neu"]) == 1 and z2_["pc_id"] == "pc-finn01" and z2_["kontext"]["stufe"] == "dashboard" and z2_["kontext"]["vorstufe"] == "vs1"
      and z2_["kontext"]["anlass"].startswith("review_pc:") and "Firmen-Dashboard" in z2_["auftrag"], "KC2: Vorstufe ohne Antwort → genau EIN PC-Auftrag fürs Dashboard")
check(app.ki_impulse_rechnen(DI(konten=[KR], auftraege=[dict(VS, status="fertig", ergebnis={"bericht": "nichts"}), dict(z2_, id="pc1", status="abgebrochen",
                                                                                                                        erstellt_at=JI.isoformat())]), JI, EV)["neu"] == [],
      "KC2: PC-Auftrag schon da → kein Doppel")
check(app.ki_impulse_rechnen(DI(konten=[KR], auftraege=[dict(VS, status="abgebrochen")]), JI, EV)["neu"] == [], "KC2: Vorstufe abgebrochen (Finn) → kein PC-Auftrag")
check(app.ki_review_gefunden({"status": "fertig", "ergebnis": {"bericht": "…2725 und …9911"}}, "26962725") is False
      and app.ki_review_gefunden({"status": "fertig", "ergebnis": {"konto_neu": "…9911"}}, "26962725") is True
      and app.ki_review_gefunden({"status": "fertig", "ergebnis": {"konto_neu": "…2725"}}, "26962725") is False
      and app.ki_review_gefunden({"status": "braucht_finn", "ergebnis": {"konto_neu": "x"}}, "1") is False, "KC2: ki_review_gefunden")
# ki_auftrag_naechster: nur_lesen ohne PC, ohne PC-Sperre; Schalter an gilt; ohne user_id nie
DB["id_gruppen"] = [{"id": "g-ht", "name": "Hermann Technologies", "verwalter_user_id": None}]
DB["id_gruppe_mitglied"] = [{"user_id": UA, "gruppe_id": "g-ht"}]
app._admin_gruppe_cache.update(bis=0.0, daten=None)
for a_ in DB["ki_auftraege"]:
    if a_.get("status") in ("offen", "wartet", "laeuft"):
        a_["status"] = "fertig"
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": []}
NL = {"id": str(uuid.uuid4()), "pc_id": None, "user_id": UA, "status": "offen", "art": "nur_lesen", "auftrag": "Welche Review-Konten haben schon einen Nachfolger?",
      "kontext": {"nur_lesen": True}, "erstellt_at": datetime.now(timezone.utc).isoformat()}
NO = dict(NL, id=str(uuid.uuid4()), user_id=None, erstellt_at=(datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat())
DB["ki_auftraege"] += [NO, NL]
n_ = K.ki_auftrag_naechster(ausser_pcs=["nur_lesen:x"])
check(n_ and n_["id"] == NL["id"] and NL["status"] == "laeuft" and NO["status"] == "offen", "KC2: nur_lesen läuft ohne PC (pcs leer), ohne user_id nie")
check(K.ki_auftrag_naechster() is None, "KC2: nichts Weiteres offen")
NL2 = dict(NL, id=str(uuid.uuid4()), status="offen")
DB["ki_auftraege"].append(NL2)
DB["ki_einstellung"][0]["wert"] = {"an": False, "pcs": []}
check(K.ki_auftrag_naechster() is None and NL2["status"] == "offen", "KC2: Schalter aus → auch nur_lesen nicht")
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
PCA = {"id": str(uuid.uuid4()), "pc_id": "pc-finn01", "user_id": UA, "status": "laeuft", "art": "test", "auftrag": "pc", "kontext": {},
       "erstellt_at": datetime.now(timezone.utc).isoformat()}
DB["ki_auftraege"].append(PCA)
n_ = K.ki_auftrag_naechster(ausser_pcs=["pc-finn01"])
check(n_ and n_["id"] == NL2["id"], "KC2: laufender PC-Auftrag blockiert nur_lesen nicht")
check(IDS_(K.prophos_konten(NL["id"])) == ["acc-a"], "KC2: Lese-Werkzeuge im nur_lesen-Auftrag: nur die ID des Auftrags")
for a_ in (NL, NL2, NO, PCA):
    a_["status"] = "fertig"
# Admin-Tür: nur_lesen anlegen
r_ = C.post("/admin/ki/auftrag", json={"nur_lesen": True, "user_id": UA, "art": "frage", "auftrag": "Welche Review-Konten von Finn haben laut Mails einen Nachfolger?"}).get_json()
check(r_["ok"] and r_["auftrag"]["pc_id"] is None and r_["auftrag"]["kontext"]["nur_lesen"] is True and r_["auftrag"]["user_id"] == UA and r_["auftrag"]["art"] == "frage",
      "KC2 Admin-Tür: nur_lesen mit ID statt PC")
check(C.post("/admin/ki/auftrag", json={"art": "nur_lesen", "auftrag": "Frage ohne ID"}).status_code == 400, "KC2 Admin-Tür: nur_lesen ohne ID → 400")
check(C.post("/admin/ki/auftrag", json={"nur_lesen": True, "user_id": UB, "auftrag": "ID ohne Gruppe"}).status_code == 400, "KC2 Admin-Tür: ID ohne Gruppe → 400")
r_["auftrag"]["status"] = "fertig"
for a_ in DB["ki_auftraege"]:
    if a_.get("id") == r_["auftrag"]["id"]:
        a_["status"] = "fertig"
sq2_ = open(os.path.join(os.path.dirname(HIER), "sql", "2026-12-02_kc2_ki_nur_lesen.sql"), encoding="utf-8").read()
check("alter column pc_id drop not null" in sq2_ and "kontext->>'nur_lesen' = 'true' and user_id is not null" in sq2_, "KC2 SQL: pc_id leer nur bei nur_lesen mit ID")
# Status-Tür: Zonen lokal/Backend/wirksam
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"], "zonen_je_pc": {"pc-finn01": ["programme"]}}
DB["ki_schritte"].append({"id": str(uuid.uuid4()), "auftrag_id": PCA["id"], "nr": 1, "status": "erledigt", "erledigt_at": datetime.now(timezone.utc).isoformat(),
                          "ergebnis": {"ok": True, "zonen_helfer": ["browser_eigen", "programme", "dateien"]}})
PCA["updated_at"] = datetime.now(timezone.utc).isoformat()
ks_ = C.get("/admin/ki/status").get_json()
zo_ = (ks_.get("pcs") or [{}])[0].get("zonen") or {}
check(zo_.get("lokal") == ["browser_eigen", "programme", "dateien"] and zo_.get("backend") == ["browser_eigen", "programme"]
      and zo_.get("wirksam") == ["browser_eigen", "programme"], f"KC2 Status-Tür: Zonen lokal/Backend/wirksam ({zo_})")
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
DB["id_gruppen"], DB["id_gruppe_mitglied"] = [], []
app._admin_gruppe_cache.update(bis=0.0, daten=None)

# ══ KC3: Lese-Werkzeuge nach dem ersten echten Lauf (22b49c8a) — Konten kompakt/gefiltert/geblättert, Nachfolger, Mails mit Postfach-Hinweis ══
DB["id_gruppen"] = [{"id": "g-ht", "name": "Hermann Technologies", "verwalter_user_id": None}]
DB["id_gruppe_mitglied"] = [{"user_id": UA, "gruppe_id": "g-ht"}, {"user_id": UB, "gruppe_id": "g-ht"}]
app._admin_gruppe_cache.update(bis=0.0, daten=None)
K.einrichten(ids_des_pcs=lambda pc: {"pc-finn01": [UA], "pc-mike02": [UB]}.get(pc, []))
FIRMEN_ = ["Blue Guardian", "FundedNext Futures", "Lucid Trading", "MyFundedFutures", "Goat Funded Trader", "FTMO Futures"]
alt_konten = DB["accounts"]
DB["accounts"] = [{"id": f"{i:08x}-0000-4000-8000-{i:012x}", "user_id": UA, "firm": FIRMEN_[i % 6], "account_type": ["challenge", "phase1", "phase2", "funded"][i % 4],
                   "account_size": 100000, "external_id": f"88{i:06d}", "balance": 100000 + i, "name": f"100k 88{i:06d} → Phase",
                   "ziel_erreicht_at": "2026-11-20T10:00:00+00:00" if i % 5 == 0 else None, "created_at": f"2026-11-{(i % 28) + 1:02d}T10:00:00+00:00"}
                  for i in range(95)]
KA_ = {k["id"]: k for k in DB["accounts"]}
NACH_ = DB["accounts"][5]["id"]   # Konto 0 (Ziel erreicht) archiviert mit Nachfolger Konto 5
ARCH_ = {DB["accounts"][0]["id"]: {"reason": "passed", "successor": NACH_, "at": "2026-11-21"}, DB["accounts"][10]["id"]: {"reason": "blown", "successor": "", "at": ""}}
K.einrichten(archiv=lambda: ARCH_)
k1 = K.prophos_konten(AF["id"])
check(k1["gesamt"] == 93 and len(k1["zeilen"]) == 40 and k1["seiten"] == 3 and k1["weitere"] == 53 and "seite=2" in k1["hinweis"]
      and len(_json.dumps(k1, ensure_ascii=False)) < 6000, f"KC3: 95 Konten (2 archiviert) → Seite 1 mit 40 Zeilen, klar „gekürzt, 53 weitere, seite=2“, < 6000 Zeichen ({len(_json.dumps(k1, ensure_ascii=False))})")
k3 = K.prophos_konten(AF["id"], seite=3)
check(len(k3["zeilen"]) == 13 and k3["weitere"] == 0 and k3["hinweis"] == "vollständig", "KC3: letzte Seite vollständig")
check(K.prophos_konten(AF["id"], firma="lucid")["gesamt"] == len([k for k in DB["accounts"] if k["firm"] == "Lucid Trading" and k["id"] not in ARCH_]),
      "KC3: Filter firma (Teiltext)")
zo_ = K.prophos_konten(AF["id"], nur="ohne_nachfolger")
check(zo_["gesamt"] >= 1 and all(z[8] in ("nein", "unbekannt") for z in zo_["zeilen"]) and DB["accounts"][0]["id"][:8] not in IDS_(zo_),
      "KC3: nur=ohne_nachfolger — Ziel erreicht ohne verknüpften Nachfolger; das archivierte mit Nachfolger fehlt")
ka_ = K.prophos_konten(AF["id"], status="archiviert")
z0_ = [z for z in ka_["zeilen"] if z[0] == DB["accounts"][0]["id"][:8]][0]
z5_ = [z for z in K.prophos_konten(AF["id"], status="alle", seite=1)["zeilen"] + K.prophos_konten(AF["id"], status="alle", seite=2)["zeilen"]
       + K.prophos_konten(AF["id"], status="alle", seite=3)["zeilen"] if z[0] == NACH_[:8]][0]
check(ka_["gesamt"] == 2 and z0_[5].startswith("archiviert") and "…0005" in z0_[8] and "angelegt" in z0_[8] and z5_[9] and "…0000" in z5_[9],
      f"KC3: Nachfolger/Vorgänger aus der Archiv-Verknüpfung ({z0_[8]} / {z5_[9]})")
check(K.prophos_konten(AF["id"], typ="funded")["gesamt"] == len([k for k in DB["accounts"] if k["account_type"] == "funded" and k["id"] not in ARCH_]),
      "KC3: Filter typ")
# Review-Liste mit Nachfolger je Eintrag
PLAENE[:] = [{"id": "r1", "user_id": UA, "status": "review", "master_account_id": DB["accounts"][0]["id"], "master_name": "x", "master_firm": "Blue Guardian"},
             {"id": "r2", "user_id": UA, "status": "review", "master_account_id": DB["accounts"][20]["id"], "master_name": "y", "master_firm": "Lucid Trading"},
             {"id": "r3", "user_id": UA, "status": "review", "master_account_id": DB["accounts"][3]["id"], "master_name": "z", "master_firm": "Lucid Trading"}]
rl_ = {z["id"]: z for z in K.prophos_review_liste(AF["id"])}
check(rl_["r1"]["nachfolger"].startswith("ja: ") and rl_["r2"]["nachfolger"] == "nein" and rl_["r3"]["nachfolger"] == "nicht nötig",
      f"KC3: Review-Liste nachfolger ja/nein/nicht nötig ({[z['nachfolger'] for z in rl_.values()]})")
PLAENE.clear()
# Mails: kein Postfach → klarer Hinweis statt leerer Liste; id8 als account_id
DB["mail_schluessel"] = [{"user_id": UB}]
mk_ = K.prophos_mails(AF["id"])
check(mk_["mails"] == [] and UA in mk_["postfach"]["ohne"] and "KEIN Postfach" in mk_["hinweis"], "KC3 (1): ID ohne Postfach → „KEIN Postfach verbunden“ statt stumm leer")
DB["mail_schluessel"] = [{"user_id": UA}, {"user_id": UB}]
DB["mails"].append({"user_id": UA, "von": "FTMO <x\x40ftmo.com>", "betreff": "Account 88000005 passed", "snippet": "", "datum": datetime.now(timezone.utc).isoformat()})
mi_ = K.prophos_mails(AF["id"], account_id=NACH_[:8])
check(len(mi_["mails"]) == 1 and mi_["mails"][0]["konto_erkannt"] == "…0005" and mi_["hinweis"] == "vollständig", "KC3: prophos_mails mit id8 aus prophos_konten")
check("keine passende Mail" in K.prophos_mails(AF["id"], firma="Alpha Future")["hinweis"], "KC3: Postfach da, aber nichts passt → eigener Hinweis")
try:
    K.prophos_mails(AF["id"], account_id="acc-b")
    r_ = False
except PermissionError:
    r_ = True
check(r_, "KC3: fremdes Konto als account_id → PermissionError")
DB["accounts"] = alt_konten
K.einrichten(archiv=lambda: {})
# Zonen: shell/system/installer an einem PC mit Handel (14 Tage) nur mit erzwingen + Protokoll
_akt = app._ki_pc_aktiv_14t
app._ki_pc_aktiv_14t = lambda pc: "Pläne der IDs dieses PCs in den letzten 14 Tagen"
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
rz_ = C.post("/admin/ki/zonen", json={"pc_id": "pc-finn01", "zonen": ["programme", "system"]})
check(rz_.status_code == 409 and rz_.get_json().get("erzwingen_noetig") and "zonen_je_pc" not in DB["ki_einstellung"][0]["wert"],
      "KC3: system an einem PC mit Handel → 409 ohne erzwingen, nichts gespeichert")
rz_ = C.post("/admin/ki/zonen", json={"pc_id": "pc-finn01", "zonen": ["programme", "system"], "erzwingen": True}).get_json()
w_ = DB["ki_einstellung"][0]["wert"]
check(rz_["ok"] and w_["zonen_je_pc"]["pc-finn01"] == ["programme", "system"] and w_["zonen_protokoll"][-1].get("erzwungen") == ["system"],
      "KC3: mit erzwingen gespeichert, im Protokoll als erzwungen vermerkt")
check(C.post("/admin/ki/zonen", json={"pc_id": "pc-finn01", "zonen": ["programme", "dateien"]}).status_code == 200, "KC3: programme/dateien brauchen kein erzwingen")
app._ki_pc_aktiv_14t = lambda pc: ""
check(C.post("/admin/ki/zonen", json={"pc_id": "pc-finn01", "zonen": ["shell"]}).status_code == 200, "KC3: PC ohne Handel → shell ohne erzwingen")
app._ki_pc_aktiv_14t = _akt
DB["ki_einstellung"][0]["wert"] = {"an": True, "pcs": ["pc-finn01"]}
DB["id_gruppen"], DB["id_gruppe_mitglied"] = [], []
app._admin_gruppe_cache.update(bis=0.0, daten=None)

# ══ KC4: Fehlstart-Werkzeuge für KF1 (Foto, Diagnose, Muster), fehlstart als nur-lesen-Vorstufe ══
for sch_, msg_, soll_ in (("konto", "Nichts platziert · Tradovate-Login 'LTT2B0TJ3H7' nicht geschafft (dialog): TradingView ist mit ?trade-now=TRADOVATE neu offen, aber der Tradovate-Dialog erscheint nicht (40 s). (auch nach frisch geöffnetem TradingView-Tab) [Liste 0: ]",
                           "konto: nichts platziert · tradovate-login '#' nicht geschafft (dialog): tradingview ist mit ?trad"),
                          ("big_trade_nah", "⛔ Big Trade Tradeify …2952 (BUY 3 NQ) ist 1.500 $ vor dem TP (Grenze 2.000 $) — Puls bleibt im Konto, nichts gesendet — Plan bleibt Geplant.",
                           "big_trade_nah: ⛔ big trade tradeify …# (buy # nq) ist # $ vor dem tp (grenze # $) — puls bleibt im konto,"),
                          ("asset", "Nichts platziert · Symbol NQ nicht einstellbar (Ticket zeigt 'MNQ', Watchlist-Treffer 0). — nichts gesendet.",
                           "asset: nichts platziert · symbol nq nicht einstellbar (ticket zeigt 'mnq', watchlist-treffer #). ")):
    check(K.fehler_muster_text(sch_, msg_) == soll_, f"KC4: Muster wie SQL puls_fehler_muster_text ({K.fehler_muster_text(sch_, msg_)!r})")
DB["id_gruppen"] = [{"id": "g-ht", "name": "Hermann Technologies", "verwalter_user_id": None}]
DB["id_gruppe_mitglied"] = [{"user_id": UA, "gruppe_id": "g-ht"}, {"user_id": UB, "gruppe_id": "g-ht"}]
app._admin_gruppe_cache.update(bis=0.0, daten=None)
K.einrichten(ids_des_pcs=lambda pc: {"pc-finn01": [UA], "pc-mike02": [UB]}.get(pc, []), pc_namen=lambda: {"pc-finn01": {"name": "Finn"}})
DB["puls_fehlstarts"] = [{"id": 2126, "at": datetime.now(timezone.utc).isoformat(), "user_id": UA, "plan_id": "9ec3b724-d0e4-499c-bedf-84563f586346", "route": "tvv2",
                          "firma": "Lucid Trading", "konto": "LFE15084019460006", "pc": "pc-finn01", "schritt": "asset",
                          "msg": "Nichts platziert · Symbol NQ nicht einstellbar (Ticket zeigt 'MNQ', Watchlist-Treffer 0). — nichts gesendet.",
                          "bild_pfad": "pc-finn01/2026-12-02/20261202-105956-61a313"},
                         {"id": 2127, "at": datetime.now(timezone.utc).isoformat(), "user_id": UB, "plan_id": "x", "pc": "pc-mike02", "schritt": "konto", "msg": "y",
                          "bild_pfad": "pc-mike02/2026-12-02/20261202-105956-61a314"}]
DB["fehlstart_doktor"] = []
DOKTOR[:] = []
DB["puls_fehler_muster"] = [{"muster": "asset: nichts platziert · symbol nq nicht einstellbar (ticket zeigt 'mnq', watchlist-treffer #). ", "n_24h": 3, "n_7d": 9, "n_30d": 20}]
_sel0 = app.sb_select
def _sel_kc4(t, q):
    if t == "fehlstart_doktor" and "fehlstart_id" in q:
        return [{"fehlstart_id": 2126, "rezept": "unbekannt", "befund": "Ticket zeigt MNQ statt NQ", "status": "nichts", "at": datetime.now(timezone.utc).isoformat()}]
    return _sel0(t, q)
K.einrichten(select=_sel_kc4)
fz_ = K.prophos_fehlstarts(AF["id"])
f0_ = fz_["fehlstarts"][0] if fz_["fehlstarts"] else {}
check(fz_["gesamt"] == 1 and f0_["id"] == 2126 and f0_["pc"] == "PC von Finn (pc-finn01)" and f0_["plan_id8"] == "9ec3b724" and f0_["hat_foto"] is True
      and f0_["muster_7d"] == 9 and f0_["diagnose"].startswith("unbekannt · Ticket") and f0_["konto"] == "…0006" and "bild_pfad" not in f0_,
      f"KC4: prophos_fehlstarts je Zeile id, Plan, PC von …, Fehler, Diagnose, Muster (+7 Tage), hat_foto — kein Pfad ({f0_})")
check(K.prophos_fehlstarts(AF["id"], fehlstart_id=2127)["gesamt"] == 0, "KC4: Fehlstart einer anderen ID über fehlstart_id → nicht sichtbar")
BILD_ = {}
JPG_ = b"\xff\xd8\xff" + b"j" * 100
K.einrichten(fehlerbild_holen=lambda praefix, art: (BILD_.setdefault("gefragt", []).append((praefix, art)) or ((PNG, "image/png") if art == "bildschirm" else (JPG_, "image/jpeg"))))
fo_ = K.prophos_fehlstart_foto(AF["id"], 2126)
check([b_["art"] for b_ in fo_["bilder"]] == ["bildschirm", "tab"] and fo_["bilder"][0]["daten"] == PNG and fo_["bilder"][1]["mime"] == "image/jpeg"
      and BILD_["gefragt"] == [("pc-finn01/2026-12-02/20261202-105956-61a313", "bildschirm"), ("pc-finn01/2026-12-02/20261202-105956-61a313", "tab")]
      and fo_["fehlstart"]["id"] == 2126 and fo_["fehlstart"]["konto"] == "…0006" and fo_["fehlstart"]["muster"] and "url" not in str(fo_).lower()
      and fo_["hinweis"] == "ok", "KC4/KF1: prophos_fehlstart_foto — Fehlstart + bis zu 2 Bilder (Bytes + Typ), Pfad nur aus puls_fehlstarts der ID, keine URL")
for ziel_ in (2127, "../x", 999999):
    try:
        K.prophos_fehlstart_foto(AF["id"], ziel_)
        r_ = False
    except PermissionError:
        r_ = True
    check(r_, f"KC4: Foto eines fremden/ungültigen Fehlstarts ({ziel_!r}) → PermissionError")
K.einrichten(fehlerbild_holen=lambda praefix, art: (b"\x89PNG\r\n\x1a\n" + b"0" * (K.KI_FEHLERBILD_JE_MAX + 1), "image/png") if art == "bildschirm" else None)
fg_ = K.prophos_fehlstart_foto(AF["id"], 2126)
check(fg_["bilder"] == [] and "bildschirm zu groß" in fg_["hinweis"], "KC4: Bild über 400 KB → weggelassen, im Hinweis")
DB["puls_fehlstarts"][0]["bild_pfad"] = None
fk_ = K.prophos_fehlstart_foto(AF["id"], 2126)
check(fk_["bilder"] == [] and fk_["hinweis"] == "kein Foto" and fk_["fehlstart"]["diagnose"].startswith("unbekannt"), "KC4: ohne Foto → bilder leer, „kein Foto“")
check(app._ki_fehlerbild_holen("../geheim", "bildschirm") is None and app._ki_fehlerbild_holen("pc-finn01/2026-12-02/20261202-105956-61a313", "x") is None,
      "KC4: _ki_fehlerbild_holen nimmt nur Ablage-Präfixe und bildschirm|tab")
K.einrichten(select=sel_alles)
# Admin-Tür: fehlstart_ansehen als nur-lesen-Variante
r_ = C.post("/admin/ki/auftrag", json={"nur_lesen": True, "user_id": UA, "fehlstart_id": 2126, "auftrag": "Was stand bei diesem Fehlstart auf dem Bildschirm?"}).get_json()
check(r_["ok"] and r_["auftrag"]["art"] == "fehlstart_ansehen" and r_["auftrag"]["pc_id"] is None and r_["auftrag"]["kontext"]["fehlstart_id"] == 2126
      and r_["auftrag"]["kontext"]["nur_lesen"] is True, "KC4: Admin-Tür legt fehlstart_ansehen als nur-lesen an")
check(C.post("/admin/ki/auftrag", json={"nur_lesen": True, "user_id": UA, "fehlstart_id": 2127, "auftrag": "fremder Fehlstart"}).status_code == 400,
      "KC4: Fehlstart einer anderen ID → 400")
for a_ in DB["ki_auftraege"]:
    if a_.get("art") == "fehlstart_ansehen":
        a_["status"] = "fertig"
# Impuls fehlstart: Vorstufe ohne PC (Standard)
EF = K.einstellung_norm({"an": True, "pcs": [], "quellen": ["fehlstart"]})
FDK = [{"id": 11, "fehlstart_id": 501, "at": "2026-12-02T09:00:00+00:00", "pc": "pc-xyz", "user_id": UA, "rezept": "unbekannt", "plan_id": "plan-1",
        "msg": "Konto LFE15084019460007 nicht gefunden", "firma": "Lucid Trading", "konto": "LFE15084019460007"},
       {"id": 12, "fehlstart_id": 502, "at": "2026-12-02T09:05:00+00:00", "pc": "pc-xyz", "user_id": UA, "rezept": "unklar", "plan_id": "plan-2", "msg": "x"}]
r_ = app.ki_impulse_rechnen(DI(doktor=FDK, pcs=[]), JI, EF)
check(len(r_["neu"]) == 2 and all(z["pc_id"] is None and z["kontext"]["nur_lesen"] and z["kontext"]["stufe"] == "vorstufe" for z in r_["neu"])
      and r_["neu"][0]["kontext"]["fehlstart_id"] == 501 and "LFE15084019460007" not in str(r_["neu"][0]["kontext"]),
      "KC4: Impuls fehlstart als Vorstufe ohne PC (auch ohne freigegebenen PC, mehrere je PC)")
check(app.ki_impulse_rechnen(DI(doktor=FDK, pcs=[], gruppe={UA: None}), JI, EF)["neu"] == [], "KC4: Vorstufe — ID ohne Gruppe → nichts")
check(app.ki_impulse_rechnen(DI(doktor=FDK, pcs=[], auftraege=[{"id": "x", "art": "fehlstart_ansehen", "status": "fertig", "erstellt_at": "2026-11-01T00:00:00+00:00",
                                                                  "kontext": {"anlass": "fehlstart:501"}}]), JI, EF)["neu"][0]["kontext"]["fehlstart_id"] == 502,
      "KC4: kein Doppel je Fehlstart")
DB["id_gruppen"], DB["id_gruppe_mitglied"] = [], []
app._admin_gruppe_cache.update(bis=0.0, daten=None)
K.einrichten(ids_des_pcs=lambda pc: {"pc-finn01": [UA], "pc-mike02": [UB]}.get(pc, []))

# ══ KP1/KH1 (03.12.2026): Helfer meldet Mensch-Pause / „Weiter“ über abholen → ergebnis.pause des laufenden Auftrags ══
_kp = {"id": str(uuid.uuid4()), "pc_id": "pc-kp1", "status": "laeuft", "ergebnis": {}, "erstellt_at": datetime.now(timezone.utc).isoformat()}
_kw = {"id": str(uuid.uuid4()), "pc_id": "pc-kp1", "status": "wartet", "ergebnis": {}, "erstellt_at": _kp["erstellt_at"],
       "wartet_bis": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()}
DB["ki_auftraege"] += [_kp, _kw]
app._ki_helfer_pause_uebernehmen("pc-kp1", {"pause": {"grund": "mensch", "noch_s": 12}})
pz = _kp["ergebnis"].get("pause") or {}
nv = datetime.fromisoformat(pz.get("naechster_versuch").replace("Z", "+00:00")) if pz.get("naechster_versuch") else None
check(pz.get("code") == "mensch" and pz.get("text") == "pausiert — jemand bewegt die Maus" and nv and 8 < (nv - datetime.now(timezone.utc)).total_seconds() <= 12
      and not _kw["ergebnis"].get("pause"), f"KP1: Helfer-Pause mensch → laufender Auftrag zeigt Klartext + nächsten Versuch in ~12 s ({pz})")
seit0 = pz["seit"]
app._ki_helfer_pause_uebernehmen("pc-kp1", {"pause": {"grund": "mensch", "noch_s": 13}})
check(_kp["ergebnis"]["pause"]["naechster_versuch"] == pz["naechster_versuch"], "KP1: kleine Verschiebung (≤ 5 s) schreibt nicht neu")
app._ki_helfer_pause_uebernehmen("pc-kp1", {"pause": {"grund": "mensch", "noch_s": 40}})
check(_kp["ergebnis"]["pause"]["naechster_versuch"] != pz["naechster_versuch"] and _kp["ergebnis"]["pause"]["seit"] == seit0,
      "KP1: neue Eingabe verlängert den nächsten Versuch, „seit“ bleibt")
app._ki_helfer_pause_uebernehmen("pc-kp1", {"mensch_weiter": True})
check("pause" not in _kp["ergebnis"] and datetime.fromisoformat(_kw["wartet_bis"].replace("Z", "+00:00")) <= datetime.now(timezone.utc),
      "KP1: „Weiter“ im Helfer-Fenster → Mensch-Pause sofort weg, wartender Auftrag sofort wieder fällig")
app._ki_helfer_pause_uebernehmen("pc-kp1", {"pause": "kaputt", "mensch_weiter": "ja"})
check("pause" not in _kp["ergebnis"], "KP1: unsinnige Felder → nichts geschrieben")
DB["ki_auftraege"] = [z for z in DB["ki_auftraege"] if z["id"] not in (_kp["id"], _kw["id"])]

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
