#!/usr/bin/env python3
"""Selbsttest TR1 TRADEIFY LIVE (30.11.2026) — Planer-Weg für Tradeify-Futures-Konten mit Live-Add-on (accounts.echtgeld), 0-basiert in Profit-$.
Prüft: (0) beide Dateien kompilieren (compile(), statt py_compile); (1) tradeify_live.py rein rechnend: Monatsziel fest je Konto × Monat in 4.000–6.000,
Trailing-Boden (EOD 4.500, ab 4.600 fest +100), Netto 0-basiert/absolut, Pump-TP = Rest + Puffer, SL 2.000–2.500 nie hinter den Boden, 1–2 NQ,
Hedge 1.500 € je 4.500 $; (2) tl_konto_rechnen in app.py (Monatsanfang aus dem ersten Trade, Hoch aus den Plan-Balancen, Hedge über fdp_hedge);
(3) fdp_planen mit nachgebauter DB: Live-Konto plant über den eigenen Weg (Kennung funded_plan.tradeify_live, Route tvv2, eigene Notiz), Not-Aus /
fehlende Tabelle → ausgelassen und NIE über den normalen Tradeify-Weg; Ziel erreicht → nie Winning Days; (4) BITGLEICH: ohne Live-Konto liefert
fdp_planen genau dasselbe wie origin/main vor TR1; (5) Kettensimulation Pump über einen Monat mit Verlusttagen (Ziel bleibt, SL nie hinter den Boden).
Platzhalter-IDs, keine echten Konten. Ohne Netz. Aufruf: python3 tools/selftest_tl1_tradeify_live.py"""
import copy
import importlib.util
import json
import os
import random
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, WURZEL)
os.environ.setdefault("PROPHOS_FRONTEND", "1")
os.environ["SUPABASE_SERVICE_KEY"] = ""
FEHLER = []


def check(ok, text):
    print(("  ✓ " if ok else "  ✗ ") + text)
    if not ok:
        FEHLER.append(text)


def modul(pfad, name):
    spec = importlib.util.spec_from_file_location(name, pfad)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


print("0) Kompilieren")
for datei in ("app" + ".py", "tradeify_live.py"):
    try:
        compile(open(os.path.join(WURZEL, datei), encoding="utf-8").read(), datei, "exec")
        check(True, f"{datei} kompiliert")
    except SyntaxError as e:
        check(False, f"{datei}: {e}")

import tradeify_live as TL  # noqa: E402

NEU = modul(os.path.join(WURZEL, "app" + ".py"), "app_neu")
BASIS = os.environ.get("TL1_BASIS", "origin/main")   # Stand vor TR1 (der Commit liegt noch nicht auf main)
_alt_dir = tempfile.mkdtemp(prefix="tl1_alt_")
_alt_src = subprocess.run(["git", "-C", WURZEL, "show", BASIS + ":app" + ".py"], capture_output=True, text=True, check=True).stdout
ALT = None
if "tl_konto_rechnen" not in _alt_src:   # nach dem Push enthält origin/main TR1 schon — dann gibt es kein „vorher“ mehr (Teil 4 entfällt)
    with open(os.path.join(_alt_dir, "app_alt.py"), "w", encoding="utf-8") as f:
        f.write(_alt_src)
    ALT = modul(os.path.join(_alt_dir, "app_alt.py"), "app_alt")

cfg = TL.tl_cfg(None)

print("1) tradeify_live.py — rein rechnend")
z1, z1b, z2 = TL.tl_ziel(cfg, "k1", "2026-12"), TL.tl_ziel(cfg, "k1", "2026-12"), TL.tl_ziel(cfg, "k1", "2027-01")
check(z1 == z1b and 4000 <= z1 <= 6000 and z1 == int(z1), f"Ziel fest je Konto × Monat, ganze $, in 4.000–6.000 ({z1})")
zs = [TL.tl_ziel(cfg, f"k{i}", "2026-12") for i in range(400)]
check(min(zs) >= 4000 and max(zs) <= 6000 and max(zs) - min(zs) > 1500, f"Ziele streuen über die Spanne ({min(zs)}–{max(zs)})")
check(len({TL.tl_ziel(cfg, "k1", f"2027-{m:02d}") for m in range(1, 13)}) > 6, "neuer Monat → neuer Wurf")
check(TL.tl_cfg({"ziel": [5000, 5000], "gibtsnicht": 1})["ziel"] == [5000, 5000] and "gibtsnicht" not in TL.tl_cfg({"gibtsnicht": 1}), "Einstellung überschreibt Standard, Unbekanntes fällt weg")
check(TL.tl_boden(cfg, 0) == -4500 and TL.tl_boden(cfg, -300) == -4500, "Boden frisch: −4.500 (Hoch unter 0 zählt als 0)")
check(TL.tl_boden(cfg, 3000) == -1500 and TL.tl_boden(cfg, 4599) == 99, "Boden trailt mit dem EOD-Hoch")
check(TL.tl_boden(cfg, 4600) == 100 and TL.tl_boden(cfg, 9000) == 100, "ab EOD-Hoch 4.600 fest bei +100")
check(TL.tl_netto(1234.5, 0, 150000) == 1234.5 and TL.tl_netto(151000, 0, 150000) == 1000 and TL.tl_netto(None, 0, 150000) is None,
      "Netto 0-basiert; absolute Lesung (≥ halbe Größe) → − Größe; ohne Lesung None")
r = TL.tl_pump(cfg, 5000, 0, 0, -4500, random.Random(1))
check(r["aktion"] == "planen" and 5025 <= r["tp"] <= 5040 and 2000 <= r["sl"] <= 2500 and r["kontrakte"] in (1, 2), f"erster Trade: TP = Ziel + Puffer, SL 2.000–2.500, 1–2 NQ ({r['tp']}/{r['sl']}/{r['kontrakte']})")
r = TL.tl_pump(cfg, 5000, -2300, -2300, -4500, random.Random(2))
check(r["aktion"] == "planen" and 7325 <= r["tp"] <= 7340 and r["sl"] <= 2200 - 50, f"nach Verlust: Ziel bleibt, TP = Rest + Puffer (~7.300), SL ≤ Luft − 50 ({r['tp']}/{r['sl']})")
r = TL.tl_pump(cfg, 5000, -4300, -4300, -4500, random.Random(3))
check(r["aktion"] == "planen" and r["sl"] == 150, f"200 $ Luft → SL = Luft − 50 = 150 ({r.get('sl')})")
r = TL.tl_pump(cfg, 5000, -4420, -4420, -4500, random.Random(3))
check(r["aktion"] == "aus" and "Boden" in r["grund"], "unter 100 $ SL → kein Trade (zu nah am Boden)")
r = TL.tl_pump(cfg, 5000, -4600, -4600, -4500, random.Random(3))
check(r["aktion"] == "aus" and "geblowt" in r["grund"], "unter dem Boden → aus („geblowt?“)")
check(TL.tl_pump(cfg, 5000, 4950, 4950, 100, random.Random(4))["aktion"] == "ziel", "Rest < 100 $ → Monatsziel erreicht")
check(TL.tl_hedge_basis(cfg, 4500) == 1500 and TL.tl_hedge_basis(cfg, 2250) == 750 and TL.tl_hedge_basis(cfg, 0) is None, "Hedge 1.500 € je 4.500 $ Abstand, anteilig")

print("2) tl_konto_rechnen (app.py)")
KID = "a0000000-0000-4000-a000-000000000001"
K = {"id": KID, "user_id": "u-1", "firm": "Tradeify", "account_type": "funded", "echtgeld": True, "starting_balance": 0, "account_size": 150000}
r = NEU.tl_konto_rechnen(cfg, K, 0.0, 150000, [], [], "2026-12-02", random.Random(5), sppl=0.85)
check(r["aktion"] == "planen" and r["liq"] == -4500 and r["start"] == 0 and r["ziel"] == TL.tl_ziel(cfg, KID, "2026-12"), "frisches Konto: Boden −4.500, Start 0, Ziel = Monatsziel")
check(abs(r["verhaeltnis"] - 1 / 3) < 1e-4 and r["offen_eur"] == 1500 and r["tp_art"] == "tl_pump" and r["tl"]["phase"] == "pump", "Hedge-Verhältnis 1/3 € je $, Basis 1.500 €")
check(r["slave_risk"] == 1500 and r["master_risk"] == 4500 and r["hedge_eur"] > 0, "fdp_hedge-Felder da (master_risk = Abstand zum Boden)")
pl = [{"started_at": "2026-12-01T10:00:00+00:00", "bal_start": 800.0}]
ve = [{"master_account_id": KID, "bal_start": 800.0, "bal_end": -1500.0}, {"master_account_id": "anders", "bal_start": 9000.0, "bal_end": 9500.0}]
r = NEU.tl_konto_rechnen(cfg, K, -1500.0, 150000, pl, ve, "2026-12-02", random.Random(6), sppl=0.85)
z = TL.tl_ziel(cfg, KID, "2026-12")
check(r["start"] == 800 and r["tl"]["monat_profit"] == -2300 and abs(r["tl"]["rest"] - (z + 2300)) < 0.01, "Monatsanfang = Stand vor dem ersten Trade im Monat (800), Rest nach Verlust größer")
check(r["tl"]["hoch_eod"] == 800 and r["liq"] == -3700, "Hoch aus den eigenen Plan-Balancen (800 → Boden −3.700), fremdes Konto zählt nicht")
r = NEU.tl_konto_rechnen(cfg, K, -1500.0, 150000, [{"started_at": "2026-11-30T23:30:00+00:00", "bal_start": 800.0}], ve, "2026-12-02", random.Random(6))
check(r["start"] == 800, "Start am 1. um 03:30 Dubai (UTC noch 30.11.) zählt als Monatsanfang Dezember (CME-Monat)")
r = NEU.tl_konto_rechnen(cfg, dict(K, starting_balance=150000), 1000.0, 150000, [], [], "2026-12-02", random.Random(6))
check(r.get("balance") == 1000 and r["aktion"] == "planen", "Start-Balance als Kontogröße eingetragen + 0-basierte Lesung → Profit 1.000, plant")
check(NEU.tl_konto_rechnen(cfg, K, None, 150000, [], [], "2026-12-02", random.Random(6))["aktion"] == "aus", "ohne Balance → aus")
check(NEU.tl_ist_konto(K) and not NEU.tl_ist_konto(dict(K, echtgeld=False)) and not NEU.tl_ist_konto(dict(K, firm="Tradeify CFD"))
      and not NEU.tl_ist_konto(dict(K, account_type="winning_days")) and not NEU.tl_ist_konto(dict(K, echtgeld=None)), "nur Tradeify Futures + echtgeld + funded")

print("3) fdp_planen mit nachgebauter DB")
U1 = "00000000-0000-4000-a000-000000000001"
TDFY = {"an": True, "name": "Tradeify", "namen": ["tradeify"], "symbol": "NQ", "lock_usd": 100, "tp_modus": "pump2",
        "je_groesse": {"150000": {"dd": 4500, "t1_sl": [4500, 4700], "t1_tp": [4000, 8000], "ein_sl": [4500, 4700], "t1_bis": "15:00", "t1_von": "03:00",
                                  "t2_bis": "18:20", "hedge_eur": 1000, "pump2_pct": 30, "alarm_offen": "18:00", "sl_kein_pct": 50, "ziel_gewinn": [13000, 19000],
                                  "t1_kontrakte": {"2": 0.5, "3": 0.5}, "t2_kontrakte": {"3": 1}, "t2_sl_be_pct": 50, "ein_kontrakte": {"3": 1},
                                  "hedge_auf_usd": 4500, "sl_hinter_liq": True, "t2_abstand_min": [2, 5], "ziel_toleranz_pct": 10, "t2_min_fenster_min": 10}}}
JETZT = datetime(2026, 12, 1, 21, 0, tzinfo=timezone.utc)   # Dienstag 01:00 Dubai → plant den Handelstag 02.12.
LESUNG = (JETZT - timedelta(hours=2)).isoformat()


def konto(i, **x):
    return dict({"id": f"b0000000-0000-4000-a000-0000000000{i:02d}", "user_id": U1, "name": f"150k TDFY{i:04d} → Funded", "firm": "Tradeify", "account_type": "funded",
                 "external_id": f"TDFYSL{i:06d}", "auto_planer": True, "tv_balance": 151200.0, "tv_balance_at": LESUNG, "max_drawdown": 4500,
                 "waiting_payout_since": None, "starting_balance": 150000, "created_at": "2026-11-01T00:00:00+00:00", "account_size": 150000,
                 "echtgeld": False}, **x)


LIVE = konto(9, name="150k 0000009 → Funded · Elite Live", external_id="0000009", echtgeld=True, tv_balance=0.0, starting_balance=0)
NORMAL = konto(1)
TL_ZEILE = {"tradeify": None, "aktiv": True}
VERLAUF_FEHLER = False
VERLAUF = []   # _liq_verlauf_laden-Zeilen (master_account_id, started_at, bal_start, bal_end)
PLAENE = []   # trade_plans der Konten (fdp_planen-Abfrage mit bal_start)


def stubs(app, konten, tl_tabelle=True):
    def sb_select(t, p):
        if t == "funded_plan_regeln":
            return [{"id": 1, "aktiv": False, "auto_bestaetigen": False, "user_ids": [U1], "firmen": [TDFY], "zeiten": dict(app.FDP_ZEITEN_STANDARD)}]
        if t == "auto_plan_regeln":
            return [{"zeiten": {"tz": "Europe/Berlin", "fenster": [["04:00", "20:00", 100]], "fenster_tz": "Asia/Dubai", "start_bis": "20:00"}}]
        if t == "tl_regeln":
            if not tl_tabelle:
                raise RuntimeError("relation tl_regeln does not exist")
            return [dict(TL_ZEILE)]
        return []

    def sb_all(t, p):
        if t == "accounts" and p.get("echtgeld") == "is.true":
            return [dict(k) for k in konten if k.get("echtgeld") is True]
        if t == "accounts" and p.get("account_type") == "eq.funded":
            return [dict(k) for k in konten]
        if t == "id_gruppe_mitglied":
            return [{"user_id": U1, "gruppe_id": "ht"}]
        if t == "trade_plans" and "master_account_id" in p and "bal_start:" in str(p.get("select") or ""):
            return [dict(x) for x in PLAENE if x["master_account_id"] in p["master_account_id"]]
        return []
    app.sb_select, app._sb_all = sb_select, sb_all
    app.sb_insert = lambda t, z: None
    app.sb_update = lambda t, p, b: [{}]
    app._ap_archiviert = lambda streng=False: set()
    app._ap_namen = lambda: ({U1: "Test"}, set())
    def verlauf(ids, streng=False):
        if streng and VERLAUF_FEHLER:
            raise RuntimeError("trade_plans nicht lesbar")
        return [dict(x) for x in VERLAUF if str(x.get("master_account_id")) in {str(i) for i in ids}]
    app._liq_verlauf_laden = verlauf
    app._liq_regeln_laden = lambda: []
    app.admin_gruppen_daten = lambda: {"gruppen": [], "mitglieder": []}
    app.ap_planer_gruppen_ids = lambda: set()
    app._ap_balance_karten = lambda: ({}, {})
    app.fusion_sppl = lambda *a, **k: 0.85
    app.tw_pause_grund = lambda *a, **k: None
    app._fdp_reg_cache = {"at": 0.0} if not hasattr(app, "_fdp_reg_cache") else app._fdp_reg_cache
    app._fdp_reg_cache["at"] = 0.0
    if hasattr(app, "_tl_cache"):
        app._tl_cache["at"] = 0.0
    for c in ("_sk_cache", "_rtp_cache"):
        if hasattr(app, c):
            getattr(app, c)["at"] = 0.0


def lauf(app, konten, **kw):
    stubs(app, konten, **kw)
    return app.fdp_planen(trocken=True, jetzt=JETZT, seed=31)


def je_konto(e):
    return {z.get("konto_id"): z for z in e.get("geplant") or []}, {z.get("konto_id"): z.get("grund") for z in e.get("ausgelassen") or []}


e = lauf(NEU, [NORMAL, LIVE])
gp, aus = je_konto(e)
check(LIVE["id"] in gp, f"Live-Konto geplant ({aus.get(LIVE['id'])})")
if LIVE["id"] in gp:
    g = gp[LIVE["id"]]
    check(g.get("tp_art") == "tl_pump" and g.get("tl", {}).get("phase") == "pump" and 2000 <= g["sl"] <= 2500 and g["kontrakte"] in (1, 2),
          f"eigener Weg: tl_pump, SL {g['sl']}, {g['kontrakte']} NQ")
    check(abs(g["tp"] - (TL.tl_ziel(cfg, LIVE["id"], "2026-12") + 32)) <= 8, f"TP = Monatsziel + Puffer ({g['tp']})")
    check(not g.get("pump") and g.get("liq") == -4500, "keine Pump2-Kennung des normalen Tradeify-Wegs, Boden −4.500")
stubs(NEU, [NORMAL, LIVE])
NEU_zeilen = []
NEU.sb_insert = lambda t, z: NEU_zeilen.append(z) if t == "trade_plans" else None
NEU.sb_select = (lambda alt: (lambda t, p: [] if t == "trade_plans" else alt(t, p)))(NEU.sb_select)
NEU.fdp_planen(trocken=False, jetzt=JETZT, seed=31)
lz = [z for z in NEU_zeilen if z["master_account_id"] == LIVE["id"]]
check(len(lz) == 1 and lz[0]["route"] == "tvv2" and lz[0]["orbit_v3"] is True and "tradeify_live" in lz[0]["mt5_baseline"]["funded_plan"]
      and lz[0]["notes"].startswith("Tradeify Live") and lz[0]["master_symbol"].startswith("NQ"), "angelegter Plan: Route tvv2 (Orbit V3), Kennung tradeify_live, eigene Notiz, NQ")

TL_ZEILE["aktiv"] = False
gp, aus = je_konto(lauf(NEU, [NORMAL, LIVE]))
check(LIVE["id"] not in gp and aus.get(LIVE["id"]) == NEU.TL_GRUND_AUS, "Not-Aus (aktiv = false) → ausgelassen, nie über den normalen Tradeify-Weg")
TL_ZEILE["aktiv"] = True
gp, aus = je_konto(lauf(NEU, [NORMAL, LIVE], tl_tabelle=False))
check(LIVE["id"] not in gp and aus.get(LIVE["id"]) == NEU.TL_GRUND_AUS, "Tabelle fehlt → fail-closed, ausgelassen")
VERLAUF_FEHLER = True
gp, aus = je_konto(lauf(NEU, [NORMAL, LIVE]))
VERLAUF_FEHLER = False
check(LIVE["id"] not in gp and "Verlauf nicht lesbar" in (aus.get(LIVE["id"]) or "") and NORMAL["id"] not in aus,
      "Verlauf-Lesefehler (streng) → Live-Konto kein Trade (Boden unsicher), normales Konto unberührt")
voll = dict(LIVE, tv_balance=TL.tl_ziel(cfg, LIVE["id"], "2026-12") + 10)
# erster Trade des Monats gestern (Stand vorher 0, danach Ziel + 10) — der Monatsanfang kommt aus seinem bal_start
PLAENE[:] = [{"id": "p1", "user_id": U1, "master_account_id": LIVE["id"], "status": "completed", "started_at": "2026-12-01T10:00:00+00:00",
              "ended_at": "2026-12-01T15:00:00+00:00", "completed_at": "2026-12-01T15:05:00+00:00", "bal_start": 0.0, "bal_rel": None,
              "master_pl": voll["tv_balance"], "funded_plan": {"tp_art": "tl_pump", "tradeify_live": {"phase": "pump"}}, "route": "tvv2", "orbit_v3": True}]
e = lauf(NEU, [NORMAL, voll])
gp, aus = je_konto(e)
if os.environ.get("TL1_DEBUG"):
    print("   DEBUG", aus.get(voll["id"]), [z.get("konto_id") for z in e.get("ziel") or []])
g = gp.get(voll["id"]) or {}
check(g.get("tp_art") == "tl_wd" and g.get("tl", {}).get("phase") == "wd" and 260 <= (g.get("tp") or 0) <= 320 and g.get("kontrakte") == 1
      and abs((g.get("verhaeltnis") or 0) - 0.8) < 1e-3,
      f"Monatsziel erreicht → Stufe (b) WD-Trade: TP 260–320, 1 NQ, Hedge 0,8 € je $ ({g.get('tp')}/{g.get('sl')}/{aus.get(voll['id'])})")
check(not any(z.get("konto_id") == voll["id"] for z in e.get("ziel") or []), "nie in ziel[] (keine Umstellung auf den normalen Winning-Days-Weg)")
fertig = dict(LIVE, tv_balance=max(TL.tl_ziel(cfg, LIVE["id"], "2026-12"), 4600) + 300)
VERLAUF[:] = [{"master_account_id": LIVE["id"], "started_at": f"2026-11-{d:02d}T15:00:00+00:00", "bal_start": 0.0, "bal_end": 0.0} for d in (2,)] + \
             [{"master_account_id": LIVE["id"], "started_at": "2026-12-01T15:00:00+00:00", "bal_start": 0.0, "bal_end": fertig["tv_balance"] - 1200}] + \
             [{"master_account_id": LIVE["id"], "started_at": f"2026-12-0{d}T15:00:00+00:00", "bal_start": fertig["tv_balance"] - 1200 + 300 * (i),
               "bal_end": fertig["tv_balance"] - 1200 + 300 * (i + 1)} for i, d in enumerate((2, 3, 4, 7))]
JETZT_ALT, JETZT = JETZT, datetime(2026, 12, 7, 21, 0, tzinfo=timezone.utc)
e = lauf(NEU, [NORMAL, fertig])
JETZT = JETZT_ALT
VERLAUF[:] = []
gp, aus = je_konto(e)
# TL4 (A11, Finn 02.12.2026: Live „soll bei Winning Days bleiben“): Monat fertig → kein Trade mehr hier, Konto geht wie Tradeify in ziel[] (Umstellung auf
# Winning Days, danach plant der WD-Farmer mit Liq-Schutz nach der Live-Regel); bis TL4 blieb es Funded (nie in ziel[])
check(fertig["id"] not in gp and any(z.get("konto_id") == fertig["id"] and "Monat fertig" in str(z.get("grund") or "") for z in e.get("ziel") or []),
      f"5 Tage ≥ 250 $ + Profit ≥ soll → kein Trade, seit TL4 in ziel[] (→ Winning Days) ({[z.get('grund') for z in e.get('ziel') or [] if z.get('konto_id') == fertig['id']]})")
PLAENE[:] = []
gp, aus = je_konto(lauf(NEU, [NORMAL, dict(LIVE, auto_planer=False)]))
check(LIVE["id"] not in gp and "Auto-Planer" in (aus.get(LIVE["id"]) or ""), "Haken „Auto-Planer“ aus → wie jedes Konto ausgelassen")

# Gegenblick (b): Pump-Trade ohne bal_end, danach WD-Verlust mit bal_end → bleibt WD (nie zurück zum Pump)
zz = TL.tl_ziel(cfg, KID, "2026-12")
ve2 = [{"master_account_id": KID, "started_at": "2026-12-01T15:00:00+00:00", "bal_start": 0.0, "bal_end": None},
       {"master_account_id": KID, "started_at": "2026-12-02T15:00:00+00:00", "bal_start": zz + 20, "bal_end": zz - 780}]
pl2 = [{"started_at": "2026-12-01T15:00:00+00:00", "bal_start": 0.0}, {"started_at": "2026-12-02T15:00:00+00:00", "bal_start": zz + 20}]
r = NEU.tl_konto_rechnen(cfg, K, zz - 780, 150000, pl2, ve2, "2026-12-03", random.Random(8))
check(r["tl"]["phase"] == "wd", "Pump-Ende ohne bal_end + WD-Verlust: bleibt WD (Hoch aus bal_start des nächsten Trades)")
pl3 = [dict(pl2[0]), {"started_at": "2026-12-02T15:00:00+00:00", "bal_start": None, "funded_plan": {"tradeify_live": {"phase": "wd"}}}]
r = NEU.tl_konto_rechnen(cfg, K, zz - 780, 150000, pl3, [], "2026-12-03", random.Random(8))
check(r["tl"]["phase"] == "wd", "ohne jede Lesung: ein WD-Plan im Monat hält die WD-Phase")
r = NEU.tl_konto_rechnen(cfg, K, zz - 780, 150000, pl3, [], "2027-01-04", random.Random(8))
check(r["tl"]["phase"] == "pump", "WD-Plan aus dem Vormonat zählt nicht")
ve4 = [{"master_account_id": KID, "started_at": "2026-12-01T10:00:00+00:00", "bal_start": 0.0, "bal_end": 200.0},
       {"master_account_id": KID, "started_at": "2026-12-01T14:00:00+00:00", "bal_start": 200.0, "bal_end": 300.0},
       {"master_account_id": KID, "started_at": "2026-11-30T23:30:00+00:00", "bal_start": 300.0, "bal_end": 600.0},
       {"master_account_id": KID, "started_at": "2026-11-30T21:00:00+00:00", "bal_start": -500.0, "bal_end": 0.0}]
t4, _ = NEU.tl_monat_tage(ve4, KID, "2026-12", 0, 150000)
check(t4 == {"2026-12-01": 600.0} and TL.tl_wd_tage(t4, cfg) == 1, f"WD-Tage: 2 Pläne + 23:30 UTC am 30.11. = ein CME-Tag 01.12., Vormonat zählt nicht ({t4})")

print("4) BITGLEICH ohne Live-Konto")
if ALT is None:
    check(True, "origin/main enthält TR1 schon — kein Vorher-Stand (übersprungen)")
else:
    for name, konten in (("ein normales Tradeify-Konto", [NORMAL]), ("Live-Merkmal aus (echtgeld false)", [NORMAL, dict(LIVE, echtgeld=False)])):
        a = lauf(ALT, copy.deepcopy(konten))
        n = lauf(NEU, copy.deepcopy(konten))
        ka, kn = [json.dumps({k: v for k, v in x.items() if k != "at"}, sort_keys=True, default=str) for x in (a, n)]
        check(ka == kn, f"fdp_planen vorher = nachher ({name})")

print("5) Kettensimulation Pump → WD über einen Monat (Verlusttage, Monatswechsel) — echte tl_konto_rechnen")
from datetime import date  # noqa: E402
TAGE_DEZ = [date(2026, 12, d).isoformat() for d in range(1, 32) if date(2026, 12, d).weekday() < 5]
stat = {"fertig": 0, "wd_tage_ende": [], "verluste": 0}
for seed in range(40):
    rnd, markt = random.Random(seed), random.Random(1000 + seed)
    kid = f"c{seed:07d}-0000-4000-a000-000000000000"
    KS = dict(K, id=kid)
    ver, pl, netto, fehler, phasen, ende = [], [], 0.0, [], [], None
    z = TL.tl_ziel(cfg, kid, "2026-12")
    for tag in TAGE_DEZ:
        r = NEU.tl_konto_rechnen(cfg, KS, netto, 150000, pl, ver, tag, rnd, sppl=0.85)
        s_ = r.get("tl") or {}
        if s_.get("z") is not None and s_["z"] != z:
            fehler.append(f"{tag}: Ziel {s_['z']} ≠ {z}")
        ph = s_.get("phase")
        if phasen and phasen[-1] == "wd" and ph == "pump":
            fehler.append(f"{tag}: nach WD zurück zum Pump")
        phasen.append(ph)
        if r["aktion"] == "ziel":
            ende = r
            if not ("Monat fertig" in r.get("grund", "") and s_.get("wd_tage", 0) >= 5 and netto >= max(r["ziel"], 4600) - 0.01):
                fehler.append(f"{tag}: halten ohne 5 WD/Profit ({r.get('grund')})")
            continue
        if r["aktion"] != "planen":
            continue
        sl, tp = r["sl"], r["tp"]
        if netto - sl < r["liq"] + 49.99:
            fehler.append(f"{tag}: SL {sl} hinter dem Boden {r['liq']}")
        if ph == "wd" and netto >= 4620 and netto - sl < 4519.99:
            fehler.append(f"{tag}: WD-SL drückt den Profit unter 4.500 ({netto} − {sl})")
        if ph == "wd" and not (260 <= tp <= 320 and abs(r["verhaeltnis"] - 0.8) < 1e-3):
            fehler.append(f"{tag}: WD-TP/Hedge falsch ({tp}/{r['verhaeltnis']})")
        if ph == "pump" and not (2000 <= sl <= 2500 or sl <= r["tl"]["luft"] - 50):
            fehler.append(f"{tag}: Pump-SL {sl}")
        vorher = netto
        if markt.random() < 0.4:
            netto, stat["verluste"] = round(netto - sl, 2), stat["verluste"] + 1
        else:
            netto = round(netto + tp, 2)
        ver.append({"master_account_id": kid, "started_at": f"{tag}T15:00:00+00:00", "bal_start": vorher, "bal_end": netto})
        pl.append({"started_at": f"{tag}T15:00:00+00:00", "bal_start": vorher})
    if ende:
        stat["fertig"] += 1
        stat["wd_tage_ende"].append(ende["tl"]["wd_tage"])
    # Monatswechsel: neues Ziel, Zähler zurück, wieder Pump
    r = NEU.tl_konto_rechnen(cfg, KS, netto, 150000, pl, ver, "2027-01-04", rnd, sppl=0.85)
    if netto > TL.tl_boden(cfg, max([0.0] + [v["bal_end"] for v in ver])) + 150 and not (r["tl"]["phase"] == "pump" and r["tl"]["wd_tage"] == 0
                                                                                          and r["tl"]["z"] == TL.tl_ziel(cfg, kid, "2027-01") and r["start"] == netto):
        fehler.append(f"Januar: kein frischer Pump ({r['tl']})")
    if seed < 4 or fehler:
        check(not fehler, f"Kette {seed:02d}: Ziel {z:.0f}, Phasen {''.join('P' if p == 'pump' else 'W' if p == 'wd' else '-' for p in phasen)}, Ende {netto:.0f} $"
              + (f" — {fehler[:2]}" if fehler else ""))
    if fehler:
        break
check(stat["fertig"] >= 10 and stat["verluste"] > 20, f"Ketten mit Verlusttagen gerechnet: {stat['fertig']}/40 Monate fertig (5 WD + Profit), {stat['verluste']} Verlusttrades")

print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
