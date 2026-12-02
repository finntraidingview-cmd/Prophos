#!/usr/bin/env python3
"""Selbsttest DL2b IM NACHWÜRFEL-TAKT (Prüfer-Befund 02.12.2026 zu PA3: „kein WD ohne SL bei Tageslimit-Firmen“ gab es nur im POST /admin/wd-plaene). Ein
Rückfall-Plan des PC-Tabs (wdPlanAnlegen, wd_sl = Rückfall-Marke) einer Firma MIT Tageslimit (Lucid, FTMO Futures) bekommt im Takt wd_sl_nach_tick nie „ohne SL“:
Würfel „ohne“ → Sperre + verbraucht (startet heute nicht), Würfel mit SL → SL. Firmen ohne Tageslimit (Tradeify, Apex) und Recoverer/Ausgleich wie bisher.

Ohne Netz: echter Takt über import app, DB-Attrappen, Platzhalter-Konten. Aufruf:  python3 tools/selftest_dl2b_takt.py"""
import contextlib
import io
import os
import random
import sys
from datetime import datetime, timezone

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, W)
FEHLER = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        FEHLER.append(text)


SRC = open(os.path.join(W, "app.py"), encoding="utf-8").read()
try:
    compile(SRC, "app.py", "exec")
    check(True, "(0) app.py übersetzt")
except SyntaxError as e:
    check(False, f"(0) app.py übersetzt nicht: {e}")

import app  # noqa: E402

JETZT = datetime(2026, 12, 2, 6, 0, tzinfo=timezone.utc)
LIQ = [{"id": 1, "firma": "Lucid Trading", "kontotyp": "winning_days", "groesse": None, "art": "tagesstart", "betrag_usd": 2700},
       {"id": 2, "firma": "Tradeify", "kontotyp": "winning_days", "groesse": None, "art": "boden", "lock_ueber_start_usd": 100}]


def konto(kid, firm, bal, **mehr):
    a = {"id": kid, "name": f"150k {kid.upper()} → Winning Days", "firm": firm, "account_type": "winning_days", "starting_balance": 150000, "max_drawdown": 4500,
         "tv_balance": bal, "tv_balance_at": "2026-12-02T05:00:00+00:00"}
    a.update(mehr)
    return a


KONTEN = {"l1": konto("l1", "Lucid Trading", 152000.0, dll_usd=2700), "t1": konto("t1", "Tradeify", 152000.0),
          "l2": konto("l2", "Lucid Trading", 152000.0, dll_usd=2700)}
MARKEN = {"l2": {"wd_ausgleich": True}}


def plan(pid, kid):
    return {"id": pid, "status": "planned", "notes": "Winning-Day-Farmer", "master_account_id": kid, "master_name": kid, "master_firm": KONTEN[kid]["firm"],
            "master_symbol": "MNQZ6", "master_contracts": 2, "winning_day": True, "start_um": "2026-12-02T09:00:00+00:00", "updated_at": "2026-12-02T05:00:00+00:00",
            "start_um_gestartet_at": None, "started_at": None, "orbit_gesendet_at": None,
            "mt5_baseline": dict(MARKEN.get(kid, {}), wd_sl={"ohne": True, "regel": "sl_wuerfel", "grund": app.WD_SL_RUECKFALL_GRUND})}


def takt(regel, seed=1):
    geschrieben = {}

    def _fake(tab, params=None):
        if tab == "trade_plans":
            return [plan("p-" + k, k) for k in KONTEN]
        if tab == "accounts":
            return [dict(v) for v in KONTEN.values()]
        return []
    alt = {n: getattr(app, n) for n in ("sb_select", "sb_update", "_liq_regeln_laden", "_wd_fruehere_trades", "_wd_sl_wuerfel_lesen", "_wd_sl_fest_lesen",
                                       "_wd_sl_schutz_lesen", "_liq_verlauf_laden")}
    app.sb_select = _fake
    app.sb_update = lambda tab, filt, upd: (geschrieben.__setitem__(filt["id"].split(".")[1], upd) or [{"id": 1}])
    app._liq_regeln_laden = lambda: LIQ
    app._wd_fruehere_trades = lambda mids, streng=False: []
    app._wd_sl_wuerfel_lesen = lambda: (regel, "db")
    app._wd_sl_fest_lesen = lambda: {}
    app._wd_sl_schutz_lesen = lambda: {}
    app._liq_verlauf_laden = lambda ids, streng=False: []
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            erg = app.wd_sl_nach_tick(JETZT, random.Random(seed))
    finally:
        for n, v in alt.items():
            setattr(app, n, v)
    return geschrieben, erg


OHNE = {"an": True, "stufen": [{"anteil": 100.0, "von": None, "bis": None}]}
MIT = {"an": True, "stufen": [{"anteil": 100.0, "von": 40.0, "bis": 60.0}]}
s, e = takt(OHNE)
ws = lambda pid: ((s.get(pid) or {}).get("mt5_baseline") or {}).get("wd_sl") or {}   # noqa: E731
u = s.get("p-l1") or {}
check(u.get("start_claim_art") == "verbrauch" and "master_sl" not in u and ws("p-l1").get("sperre") is True and str(ws("p-l1").get("grund")).startswith(app.WD_GRUND_DLL_OHNE_SL),
      f"(1) Lucid-Rückfall-Plan, Würfel „ohne“ → nie ohne SL: Sperre + verbraucht ({ws('p-l1').get('grund')})")
check(ws("p-t1").get("ohne") is True and not ws("p-t1").get("sperre") and "start_claim_art" not in (s.get("p-t1") or {}),
      "(2) Tradeify (kein Tageslimit) → wie bisher „gewürfelt: ohne SL“")
check(ws("p-l2").get("grund") == "Ausgleich — kein Würfel" and not ws("p-l2").get("sperre"), "(3) Lucid-Ausgleich (würfelt bewusst nicht) → wie bisher")
s2, _e = takt(MIT)
u2 = s2.get("p-l1") or {}
check((u2.get("master_sl") or 0) > 0 and "start_claim_art" not in u2, f"(4) Lucid mit SL-Stufe → SL gesetzt ({u2.get('master_sl')} $), kein Verbrauch")
# rein: Regeln unbekannt → fail-closed; gesetzter SL bleibt
w0 = {"ohne": True, "grund": "gewürfelt: ohne SL"}
check(app.wd_sl_nach_dll2b(w0, None, {"mt5_baseline": {}}, {"firm": "Lucid Trading"}, [], "x").get("sperre") is True,
      "(5) Tageslimit unbekannt (Regeln leer, kein dll_usd) → Sperre (fail-closed)")
check(app.wd_sl_nach_dll2b({"ohne": False, "usd": 500}, 500, {}, {"firm": "Lucid Trading", "dll_usd": 2700}, LIQ, "x") == {"ohne": False, "usd": 500},
      "(5) gesetzter SL bleibt unverändert")
check(app.wd_sl_nach_dll2b(w0, None, {"mt5_baseline": {}}, {"firm": "Tradeify", "dll_usd": 0}, LIQ, "x") == w0, "(5) dll_usd 0 → kein Tageslimit → unverändert")

print()
if FEHLER:
    print(f"✗ {len(FEHLER)} Fehler")
    sys.exit(1)
print("✓ alle Prüfungen bestanden")
