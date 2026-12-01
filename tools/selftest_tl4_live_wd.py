#!/usr/bin/env python3
"""Selbsttest TL4 „Tradeify Live bleibt Winning Days und wird vom WD-Farmer geplant — MIT SL“ (Finn 02.12.2026 zu Jacob · Tradeify 150k …2403 · Elite Live:
„Der soll weiterhin bei Winning Days bleiben … liquidiert erst, wenn er vom End-of-Day-Höchststand −4.500 macht … dass er wieder im Planer geplant wird.“).
Vorfall, der nicht wieder passieren darf: 01.12.2026, Plan c2e01009, 2 MNQ „gewürfelt: ohne SL“ auf Echtgeld.

Ohne Netz (import app, Regel/DB nachgebaut, Platzhalter-Konten; die Balancen des Vorfalls 23,62 → 3.642,14 → 3.926,38 $ sind echt). Stufe 1 (Rechnung):
(a) 3.926,38 $ / EOD-Hoch 3.926,38 → Puffer 4.500, Liq −573,62, Liq-Schutz-SL Pflicht 4.000–4.300 $; (b) Verlauf nicht gelesen / Lesefehler → gesperrt (daten),
nie ohne SL; (c) mit Payout → immer SL; (d) 8.000 $, kein Payout, Hoch ≥ 4.600 (Lock) → ohne SL erlaubt (wie LS1 über 7.500 Plus); (e) an/unter dem Boden →
Sperre puffer; (g) normales Tradeify bitgleich (Puffer aus Größe + 100); (h) Live ohne Liq-Schutz-Eintrag → nie Würfel (wd_sl_live_ohne_schutz); (i) Payout-Takt
liest Live mit.
Aufruf:  python3 tools/selftest_tl4_live_wd.py"""
import os
import random
import sys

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

app._tl_lesen = lambda: ({"dd": 4500, "lock_eod": 4600, "lock_boden": 100}, None)   # wie tl_regeln.tradeify (02.12.2026)
app._liq_verlauf_fehler.clear()
CFG = {"vor_liq": [200.0, 500.0], "ohne_ab_plus": 7500.0}   # wie sl_wuerfel.liq_schutz.tradeify (02.12.2026)
LIQ = [{"id": 7, "firma": "Tradeify", "kontotyp": "winning_days", "groesse": None, "art": "boden", "lock_ueber_start_usd": 100, "maxdd_art": "eod_trailing",
        "maxdd_lock_ueber_groesse_usd": 100}]
P_A = {"id": "A", "master_account_id": "L1", "started_at": "2026-11-30T14:36:47+00:00", "ended_at": "2026-11-30T17:51:45+00:00", "bal_start": 23.62, "bal_end": 3642.14}
P_B = {"id": "B", "master_account_id": "L1", "started_at": "2026-12-01T08:18:34+00:00", "ended_at": "2026-12-01T10:05:11+00:00", "bal_start": 3642.14, "bal_end": 3926.38}
VERLAUF = [P_A, P_B]


def live(**mehr):
    a = {"id": "L1", "firm": "Tradeify", "name": "150k 2332403 → Funded · Elite Live", "account_type": "winning_days", "echtgeld": True, "starting_balance": 0,
         "max_drawdown": 4500, "tv_balance": 3926.38, "tv_balance_at": "2026-12-01T10:10:00+00:00", "payouts_n": 0, "payout_zuletzt": None,
         app.TL4_LIVE_VERLAUF_KEY: [dict(z) for z in VERLAUF]}
    a.update(mehr)
    return a


PLAN = {"master_account_id": "L1", "master_firm": "Tradeify", "start_um": "2026-12-02T09:00:00+00:00", "master_contracts": 2, "master_symbol": "MNQZ6", "winning_day": True}
WD = dict(PLAN, konto_typ="winning_days")

# (a) Vorfall-Konto heute
mv = app.hf_wd_master_verlust(LIQ, live(), WD, None, VERLAUF)
check(mv.get("usd") == 4500.0 and mv.get("liq") == -573.62 and mv.get("art") == "liq" and "150.100" not in str(mv), f"(a) Puffer 4.500, Liq −573,62 (Live-Regel, nie 150.100) → {mv}")
sl = [app.wd_sl_schutz_fuer_plan(CFG, PLAN, live(), LIQ, VERLAUF, rnd=random.Random(s)) for s in range(30)]
check(all(w.get("ohne") is False and 4000 <= (w.get("usd") or 0) <= 4300 and w.get("regel") == "liq_schutz" and w.get("liq_balance") == -573.62 and w.get("live") is True
          and w.get("plus") == 3926.38 for w in sl), f"(a) Liq-Schutz: SL Pflicht 4.000–4.300 $ (4.500 − 200…500), Plus = Live-Balance 3.926,38 → {sl[0].get('usd')} / {sl[0].get('grund')}")
check(len({w["usd"] for w in sl}) > 5, "(a) … gestreut (Puls-Jitter-Regel)")

# (b) Verlauf unbekannt → gesperrt, nie ohne SL
for nm, a in (("Verlauf nicht am Konto", live(**{app.TL4_LIVE_VERLAUF_KEY: None})), ("Schlüssel fehlt", {k: v for k, v in live().items() if k != app.TL4_LIVE_VERLAUF_KEY})):
    w = app.wd_sl_schutz_fuer_plan(CFG, PLAN, a, LIQ, VERLAUF, rnd=random.Random(1))
    check(w.get("sperre") is True and w.get("sperre_art") == "daten" and not w.get("usd"), f"(b) {nm} → Sperre daten, kein Plan ({w.get('grund')})")
app._liq_verlauf_fehler["L1"] = 1.0
w = app.wd_sl_schutz_fuer_plan(CFG, PLAN, live(**{app.TL4_LIVE_VERLAUF_KEY: []}), LIQ, VERLAUF, rnd=random.Random(1))
check(w.get("sperre") is True and w.get("sperre_art") == "daten", "(b) Lesefehler gemerkt (_liq_verlauf_fehler) und stilles [] → Sperre daten, kein Ersatz-Boden")
app._liq_verlauf_fehler.clear()
w = app.wd_sl_schutz_fuer_plan(CFG, PLAN, live(tv_balance_at=None), LIQ, [], rnd=random.Random(1))
check(w.get("sperre") is True and w.get("sperre_art") == "daten", "(b) 0-basiert ohne Lesezeit → Sperre daten (0 könnte „nie gelesen“ heißen)")

# (c) / (d) Lock erreicht, 8.000 $
V_LOCK = VERLAUF + [{"id": "C", "master_account_id": "L1", "started_at": "2026-12-01T14:00:00+00:00", "ended_at": "2026-12-01T15:00:00+00:00", "bal_start": 3926.38,
                     "bal_end": 8000.0}]
a8 = live(tv_balance=8000.0, tv_balance_at="2026-12-01T16:00:00+00:00", **{app.TL4_LIVE_VERLAUF_KEY: V_LOCK})
w = app.wd_sl_schutz_fuer_plan(CFG, PLAN, a8, LIQ, V_LOCK, rnd=random.Random(2))
# TL4b (Finn 02.12.2026, Entscheidung Master): auf Echtgeld nie „ohne SL“ — auch über 7.500 Plus ohne Payout und nach dem Lock
check(w.get("ohne") is False and not w.get("sperre") and w.get("liq_balance") == 100.0 and 7400 <= (w.get("usd") or 0) <= 7700 and "immer SL" in str(w.get("grund")),
      f"(d) TL4b: 8.000 $, Hoch ≥ 4.600 (Boden fest +100), kein Payout → trotzdem SL Pflicht ({w.get('usd')} $, {w.get('grund')})")
rw = app.wd_sl_recovery_fuer_plan(None, {"vor_liq": [200.0, 500.0], "ohne_ab_plus": 7500.0, "immer_ab_mnq": 5.0},
                                  dict(PLAN, master_contracts=2, master_symbol="MNQZ6", mt5_baseline={"wd_ausgleich": True}), a8, LIQ, V_LOCK, rnd=random.Random(2))
check(rw.get("ohne") is False and 7400 <= (rw.get("usd") or 0) <= 7700 and rw.get("recovery") is True,
      f"(d) TL4b: Recovery 2 MNQ (unter 5) auf Live, 8.000 $, kein Payout → trotzdem SL ({rw.get('usd')} $)")
nw = app.wd_sl_schutz_fuer_plan(CFG, dict(PLAN, master_account_id="N1"), {"id": "N1", "firm": "Tradeify", "name": "150k TDFYSL150 → Winning Days",
                                "account_type": "winning_days", "starting_balance": 150000, "max_drawdown": 4500, "tv_balance": 158000.0,
                                "tv_balance_at": "2026-12-01T10:10:00+00:00", "payouts_n": 0, "payout_zuletzt": None}, LIQ, [], rnd=random.Random(2))
check(nw.get("ohne") is True and not nw.get("sperre"), "(d) normales Tradeify 8.000 Plus ohne Payout → weiter ohne SL (LS1 unverändert)")
w = app.wd_sl_schutz_fuer_plan(CFG, PLAN, dict(a8, payouts_n=1, payout_zuletzt="2026-12-01T12:00:00+00:00"), LIQ, V_LOCK, rnd=random.Random(2))
check(w.get("ohne") is False and 7400 <= (w.get("usd") or 0) <= 7700, f"(c) mit Payout → immer SL ({w.get('usd')} $ = 7.900 − 200…500)")
w = app.wd_sl_schutz_fuer_plan(CFG, PLAN, dict(a8, payouts_n=1, payout_zuletzt="2026-12-01T17:00:00+00:00"), LIQ, V_LOCK, rnd=random.Random(2))
check(w.get("sperre") is True and w.get("sperre_art") == "daten", "(c) Payout nach der Balance-Lesung → Sperre daten (erst neu lesen)")

# (e) an/unter dem Boden
V_4K = [{"id": "D", "master_account_id": "L1", "started_at": "2026-11-27T14:00:00+00:00", "ended_at": "2026-11-27T15:00:00+00:00", "bal_start": 0.0, "bal_end": 4000.0}]
for bal in (-500.0, -600.0):
    w = app.wd_sl_schutz_fuer_plan(CFG, PLAN, live(tv_balance=bal, **{app.TL4_LIVE_VERLAUF_KEY: V_4K}), LIQ, V_4K, rnd=random.Random(3))
    check(w.get("sperre") is True and w.get("sperre_art") == "puffer" and not w.get("usd"), f"(e) Balance {bal:.0f} $ bei Boden −500 → Sperre puffer, heute kein Trade")
w = app.wd_sl_schutz_fuer_plan(CFG, PLAN, live(tv_balance=-200.0, **{app.TL4_LIVE_VERLAUF_KEY: V_4K}), LIQ, V_4K, rnd=random.Random(3))
check(w.get("sperre") is True and w.get("sperre_art") == "puffer", "(e) nur 300 $ Luft (SL wäre < Mindest-SL) → Sperre puffer")

# (g) normales Tradeify unverändert (Größe + 100)
norm = {"id": "N1", "firm": "Tradeify", "name": "150k TDFYSL150 → Winning Days", "account_type": "winning_days", "starting_balance": 150000, "max_drawdown": 4500,
        "tv_balance": 153000.0, "tv_balance_at": "2026-12-01T10:10:00+00:00", "payouts_n": 0, "payout_zuletzt": None}
mvn = app.hf_wd_master_verlust(LIQ, norm, dict(WD, master_account_id="N1"), None, [])
check(mvn.get("usd") == 2900.0 and "live" not in mvn, f"(g) normales Tradeify: Puffer 153.000 − 150.100 = 2.900 wie bisher → {mvn.get('usd')}")
wn = app.wd_sl_schutz_fuer_plan(CFG, dict(PLAN, master_account_id="N1"), norm, LIQ, [], rnd=random.Random(4))
check(wn.get("plus") == 3000.0 and "live" not in wn and wn.get("ohne") is False, "(g) normales Tradeify: Plus = Balance − Kontogröße, SL wie LS1")

# (h) Live ohne Liq-Schutz-Eintrag → nie Würfel
check(app.wd_sl_live_ohne_schutz({"lucid": CFG}, live()) is True and app.wd_sl_live_ohne_schutz({"tradeify": CFG}, live()) is False
      and app.wd_sl_live_ohne_schutz(None, live()) is False and app.wd_sl_live_ohne_schutz({}, norm) is False,
      "(h) wd_sl_live_ohne_schutz: Live ohne Tradeify-Eintrag → Riegel; nicht lesbar läuft über wd_sl_schutz_unlesbar; normale Konten nie")
check(app.wd_sl_schutz_konto({"tradeify": CFG}, live()) == CFG and app.wd_sl_schutz_unlesbar(None, live()) is True and app.wd_sl_recovery_konto({"vor_liq": [1, 2]},
      dict(PLAN, mt5_baseline={"wd_ausgleich": True}), live()) is True, "(h) Live im Liq-Schutz (Eintrag tradeify), bei „nicht lesbar“ gesperrt, im Recovery-Schutz")
r = SRC[SRC.index("\ndef wd_sl_nach_tick("):]
r = r[:r.index("\n\n\n")]
check(r.index("wd_sl_live_ohne_schutz(") < r.index("elif not regel:") and r.index("wd_sl_recovery_konto(rc, p, acc):") < r.index("wd_sl_live_ohne_schutz("),
      "(h) Takt: Live-Riegel nach Liq-/Recovery-Schutz, vor Würfel/„kein Würfel“")
i = SRC.index("\ndef admin_wd_plaene(")
r = SRC[i:SRC.index("\n\n\n", i)]
check(r.index("wd_sl_live_ohne_schutz(") < r.index("elif sl_regel and (wd_ist_recoverer_plan(body)"), "(h) POST: Live-Riegel vor „Recoverer/Ausgleich — kein Würfel“ und Würfel")

# (i) Konten-Lesung hängt den Verlauf an, Lesefehler → None
alt_sel, alt_vl = app.sb_select, app._liq_verlauf_laden
app.sb_select = lambda t, p: ([dict(live(), **{app.TL4_LIVE_VERLAUF_KEY: "x"}), dict(norm)] if t == "accounts" else [])
app._liq_verlauf_laden = lambda ids, streng=False: [dict(z) for z in VERLAUF]
rows = app._wd_sl_konten_select({"select": "id", "id": "in.(L1,N1)"})
check(rows[0].get(app.TL4_LIVE_VERLAUF_KEY) == VERLAUF and app.TL4_LIVE_VERLAUF_KEY not in rows[1], "(i) _wd_sl_konten_select: Live bekommt den Verlauf, normale Konten nicht")


def _kaputt(*x, **k):
    raise RuntimeError("weg")


app._liq_verlauf_laden = _kaputt
rows = app._wd_sl_konten_select({"select": "id", "id": "in.(L1)"})
check(rows[0].get(app.TL4_LIVE_VERLAUF_KEY) is None, "(i) Verlauf nicht lesbar → None am Konto (= unbekannt → Sperre)")
app.sb_select, app._liq_verlauf_laden = alt_sel, alt_vl

print()
if FEHLER:
    print(f"✗ {len(FEHLER)} Fehler")
    sys.exit(1)
print("✓ alle Prüfungen bestanden")
