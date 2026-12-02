#!/usr/bin/env python3
"""Selbsttest LS2 „Liq-Schutz für Recovery-Trades aller Firmen“ (Finn 01.12.2026, diktiert: „bei Recovery Trades allgemein sowieso immer: Sobald ein Account …
weniger als 7.500 hat, dann Stop Loss. Bei Recovery Trades, wenn es mehr als 5 MNQ sind, dann immer. Ab 5 MNQ immer alles aufwärts, auch bei einem NQ immer
SL dann.“). Einstellung wd_farmer_regeln.sl_wuerfel.liq_schutz_recovery = {vor_liq, ohne_ab_plus, immer_ab_mnq}.

Ohne Netz/DB, Platzhalter-Konten. Geprüft:
 (1) Einstellung lesen (gültig / kaputt / fehlt / nicht lesbar), eine Lesung für liq_schutz + liq_schutz_recovery
 (2) MNQ-Äquivalent eines Plans (Python und PC-Tab über macOS-jsc gleich)
 (3) R2-Wahrheitstafel Payout × Plus × Menge, SL-Lage 200–500 $ über dem Level
 (4) Tageslimit-Firmen (Lucid 2.700, Apex-Stufen): SL nie hinter dem Tageslimit; fester SL (FTMO Futures) behält Vorrang
 (5) Topstep Express 0-basiert über dieselbe Rechnung wie der Würfel — nie die absolute Rechnung
 (6) fail-closed (Daten, Payout-Stand, Balance vor dem Payout, Abstand zu klein, Einstellung nicht lesbar), Live-Konten ausgenommen
 (7) R3 Tradeify: Regel der Firma + „ab 5 MNQ immer“; normale Tradeify-WDs unverändert
 (8) Nachwürfel-Takt mit Attrappen; Einstellung fehlt → Schreibvorgänge identisch mit dem Stand vor LS2 (app.py aus git, Commit BASIS)
 (9) PC-Tab: Modul-Syntax (jsc), wdRcSlBleibt / wdRcOhneGilt / wdSlwRueckfall / wdSlFestPflicht mit Attrappen, Einbau-Anker; SQL-Datei

Aufruf:  python3 tools/selftest_ls2_recovery_schutz.py"""
import importlib.util
import io
import contextlib
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_N = "app" + ".py"
BASIS = "00cac479"   # origin/main beim Bau von LS2 (Stand vor LS2)
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
app_src = open(os.path.join(W, APP_N), encoding="utf-8").read()
html = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
fehler = []


# SL2 (02.12.2026): reine Grund-Notiz am Plan (wd_sl.nach_grund, Rückfall bleibt, kein SL) zählt hier nicht als „geschrieben“ — eigener Test selftest_sl2_*
_sl2_nur_grund = lambda upd: (set(upd) == {'mt5_baseline'} and isinstance((upd['mt5_baseline'] or {}).get('wd_sl'), dict)
                              and upd['mt5_baseline']['wd_sl'].get('nach_grund') and upd['mt5_baseline']['wd_sl'].get('grund') == 'Rückfall ohne Würfel')


def check(bed, text):
    print(("✓ " if bed else "✗ ") + text)
    if not bed:
        fehler.append(text)


try:
    compile(app_src, APP_N, "exec")
    check(True, "(0) app.py übersetzt ohne Syntaxfehler")
except SyntaxError as e:
    check(False, f"(0) app.py Syntaxfehler Zeile {e.lineno}: {e.msg}")
    print("\n1 FEHLER")
    sys.exit(1)


def modul_laden(name, pfad):
    """app.py als eigenes Modul laden (ohne Netz, Start-Meldungen verschluckt) — einmal dieser Stand, einmal der Stand vor LS2."""
    os.environ.setdefault("PROPHOS_FRONTEND", "1")
    os.environ["SUPABASE_SERVICE_KEY"] = ""
    spec = importlib.util.spec_from_file_location(name, pfad)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        spec.loader.exec_module(m)
    return m


sys.path.insert(0, W)
A = modul_laden("app_ls2_neu", os.path.join(W, APP_N))


class Fest:
    """Zufallsquelle mit festem Wert (0 → unteres, 1 → oberes Ende von vor_liq)."""
    def __init__(self, v):
        self.v = v

    def random(self):
        return self.v


def R(rid, firma, kt, gr, art, betrag=None, lock=None, stufen=None, wie=None, mart="eod_trailing", mlock=100):
    return {"id": rid, "firma": firma, "kontotyp": kt, "groesse": gr, "art": art, "betrag_usd": betrag, "lock_ueber_start_usd": lock, "stufen": stufen,
            "wie_kontotyp": wie, "maxdd_art": mart, "maxdd_lock_ueber_groesse_usd": mlock, "maxdd_usd": None, "dll_schutz": None}


# liq_regeln wie in der DB am 01.12.2026 (nur die Felder, die die Rechnung liest)
LIQ = [R(4, "Apex Trader", "funded", 150000, "stufen", stufen=[
           {"minis": 4, "micros": 40, "ab_balance": 150000, "daily_loss_usd": 2500}, {"minis": 5, "micros": 50, "ab_balance": 152000, "daily_loss_usd": 2500},
           {"minis": 7, "micros": 70, "ab_balance": 153000, "daily_loss_usd": 2500}, {"minis": 10, "micros": 100, "ab_balance": 155000, "daily_loss_usd": 3000},
           {"minis": 10, "micros": 100, "ab_balance": 160000, "daily_loss_usd": 4000}]),
       R(6, None, "winning_days", None, None, wie="funded", mart=None, mlock=None),
       R(7, "Tradeify", "winning_days", None, "boden", lock=100),
       R(12, "Lucid Trading", None, None, None), R(14, "Lucid Trading", "winning_days", None, "boden", lock=100),
       R(18, "Lucid Trading", "winning_days", 150000, "tagesstart", betrag=2700),
       R(19, "FTMO Futures", "winning_days", 50000, "tagesstart", betrag=1000, mlock=None),
       R(26, "Topstep", "funded", None, "tagesstart", betrag=3000, mart=None, mlock=None),
       R(27, "Topstep", "winning_days", None, "tagesstart", betrag=3000, mart=None, mlock=None)]
# nur der Boden Größe + 100 (ohne Tageslimit) — für die reine Wahrheitstafel
LIQ_BODEN = [R(14, "Neutral Futures", "winning_days", None, "boden", lock=100)]

# ══ (1) Einstellung ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
ROH = {"vor_liq": [200, 500], "ohne_ab_plus": 7500, "immer_ab_mnq": 5}
RC = A.wd_sl_schutz_rc_cfg(ROH)
check(RC == {"vor_liq": [200.0, 500.0], "ohne_ab_plus": 7500.0, "immer_ab_mnq": 5.0}, f"(1) Einstellung gelesen: {RC}")
check(A.wd_sl_schutz_rc_cfg(None) == {} and A.wd_sl_schutz_rc_cfg("x") == {} and A.wd_sl_schutz_rc_cfg({}) == {} and A.wd_sl_schutz_rc_cfg({"vor_liq": [500, 200]}) == {}
      and A.wd_sl_schutz_rc_cfg({"vor_liq": [0, 500]}) == {} and A.wd_sl_schutz_rc_cfg({"ohne_ab_plus": 7500, "immer_ab_mnq": 5}) == {},
      "(1) fehlt / kein Objekt / vor_liq ungültig → {} = nicht eingerichtet")
c = A.wd_sl_schutz_rc_cfg({"vor_liq": [200, 500], "immer_ab_mnq": True, "ohne_ab_plus": -1})
check(c == {"vor_liq": [200.0, 500.0], "ohne_ab_plus": None, "immer_ab_mnq": None}, "(1) immer_ab_mnq/ohne_ab_plus kaputt → None (keine Mengen-Regel / nie ohne SL), Eintrag bleibt gültig")
check(A.wd_sl_schutz_rc(None) is None and A.wd_sl_schutz_rc({}) == {} and A.wd_sl_schutz_rc({"tradeify": {}}) == {},
      "(1) wd_sl_schutz_rc: None = nicht lesbar; schlichtes dict (Attrappe älterer Selbsttests) = nicht eingerichtet")
CFG_T = A.wd_sl_schutz_cfg({"tradeify": {"vor_liq": [200, 500], "ohne_ab_plus": 7500}})
check("liq_schutz_recovery" not in A.wd_sl_schutz_cfg({"tradeify": CFG_T["tradeify"]}) and A.wd_sl_schutz_cfg({"liq_schutz_recovery": ROH}) != {},
      "(1) Befund: ein Eintrag INNERHALB von liq_schutz gälte als Firma — darum eigener Schlüssel daneben")
_sel = A.sb_select
A.sb_select = lambda tab, params=None: [{"sl_wuerfel": {"an": True, "liq_schutz": {"tradeify": {"vor_liq": [200, 500], "ohne_ab_plus": 7500}}, "liq_schutz_recovery": ROH}}]
s = A._wd_sl_schutz_lesen()
check(s == CFG_T and A.wd_sl_schutz_rc(s) == RC, "(1) EINE Lesung: Firmen-Einträge wie bisher (dict-gleich) + Recovery-Eintrag als .rc")
A.sb_select = lambda tab, params=None: [{"sl_wuerfel": json.dumps({"an": True, "liq_schutz": {"tradeify": {"vor_liq": [200, 500], "ohne_ab_plus": 7500}}})}]
s = A._wd_sl_schutz_lesen()
check(s == CFG_T and A.wd_sl_schutz_rc(s) == {}, "(1) Eintrag fehlt (auch als JSON-Text) → rc {} = aus")


def _kaputt(*a, **k):
    raise RuntimeError("netz")


A.sb_select = _kaputt
with contextlib.redirect_stdout(io.StringIO()):
    A._wd_sl_schutz_cache.update(wert=None, at=0.0)
    s_un = A._wd_sl_schutz_lesen()
    mit = A.WdSlSchutz(CFG_T)
    mit.rc = RC
    A._wd_sl_schutz_cache.update(wert=mit, at=time.time())
    s_alt = A._wd_sl_schutz_lesen()
check(s_un is None and A.wd_sl_schutz_rc(s_un) is None, "(1) Lesefehler ohne Stand im Speicher → None → rc None (nicht lesbar ≠ nicht eingerichtet)")
check(s_alt == CFG_T and A.wd_sl_schutz_rc(s_alt) == RC, "(1) Lesefehler mit frischem Stand im Speicher → dieser Stand samt Recovery-Eintrag")
A._wd_sl_schutz_cache.update(wert=None, at=0.0)
A.sb_select = _sel

# ══ (2) MNQ-Äquivalent ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
MNQ_FAELLE = [("MNQZ6", 3, 3.0), ("MNQZ6", 5, 5.0), ("MNQ", 7, 7.0), ("mnqh7", 4, 4.0), ("NQZ6", 1, 10.0), ("NQ", 2, 20.0), ("NQM6", 1, 10.0), ("NQ1!", 1, 10.0),
              ("CME_MINI:MNQZ2026", 7, 7.0), ("MNQZ2026", "4.000", 4.0), ("ESZ6", 1, None), ("MESZ6", 3, None), ("", 3, None), (None, 3, None), ("MNQZ6", 0, None),
              ("MNQZ6", None, None), ("NQZ6", True, None), ("NQX", 1, None), ("MNQ6", 2, None)]
schlecht = [(sy, kt, A.wd_plan_mnq_aeq({"master_symbol": sy, "master_contracts": kt}), soll) for sy, kt, soll in MNQ_FAELLE
            if A.wd_plan_mnq_aeq({"master_symbol": sy, "master_contracts": kt}) != soll]
check(not schlecht, f"(2) wd_plan_mnq_aeq: {len(MNQ_FAELLE)} Fälle (MNQ ×1, NQ ×10, Frontmonat, Continuous, Börsen-Präfix; unbekannt → None) {schlecht}")
check(A.wd_plan_mnq_aeq({"master_symbol_root": "NQ", "master_contracts": 1}) == 10.0 and A.wd_plan_mnq_aeq(None) is None, "(2) … auch aus master_symbol_root; kein Plan → None")
check(A.wd_ist_recovery_plan({"mt5_baseline": {"wd_recoverer": True}}) and A.wd_ist_recovery_plan({"mt5_baseline": {"wd_ausgleich": True}})
      and not A.wd_ist_recovery_plan({"mt5_baseline": {"wd_recoverer": False}, "winning_day": True, "master_firm": "Apex Trader", "master_symbol": "NQZ6"})
      and A.wd_ist_recovery_plan({"winning_day": True, "master_firm": "Apex Trader", "master_symbol": "NQZ6"})
      and not A.wd_ist_recovery_plan({"winning_day": True, "master_firm": "Tradeify", "master_symbol": "MNQZ6", "mt5_baseline": {}}) and not A.wd_ist_recovery_plan(None),
      "(2) Recovery-Trade: Marke wd_recoverer / wd_ausgleich (Apex-Altplan auf NQ ohne Marke zählt wie bisher), normaler WD nicht")

# ══ (3) R2-Wahrheitstafel ════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def konto(firm="Neutral Futures", bal=156000.0, pn=0, po=None, kid="k1", name="150k NEUTRAL-1", **mehr):
    a = {"id": kid, "name": name, "firm": firm, "account_type": "winning_days", "max_drawdown": 4500, "tv_balance": bal,
         "tv_balance_at": "2026-12-01T00:00:00+00:00", "payouts_n": pn, "payout_zuletzt": po}
    a.update(mehr)
    return a


def plan(sym="MNQZ6", kt=3, firm="Neutral Futures", marke="wd_ausgleich", kid="k1"):
    return {"master_account_id": kid, "master_firm": firm, "master_symbol": sym, "master_contracts": kt, "start_um": "2026-12-01T09:00:00+00:00", "winning_day": True,
            "mt5_baseline": ({marke: True} if marke else {})}


def rc_sl(p, a, liq=LIQ_BODEN, fr=(), v=0.0, cfg=None, rc=RC):
    return A.wd_sl_recovery_fuer_plan(cfg, rc, p, a, liq, list(fr), Fest(v))


tafel, falsch = 0, []
for pn in (0, 1, None):
    for bal, plus_ueber in ((160000.0, True), (157500.01, True), (157500.0, False), (156000.0, False), (151000.0, False)):
        for sym, kt in (("MNQZ6", 3), ("MNQZ6", 4), ("MNQZ6", 5), ("MNQZ6", 7), ("NQZ6", 1), ("XYZ", 3)):
            aeq = A.wd_plan_mnq_aeq({"master_symbol": sym, "master_contracts": kt})
            soll_ohne = (pn == 0) and plus_ueber and aeq is not None and aeq < 5
            a = konto(bal=bal, pn=pn)
            if pn is None:
                a.pop("payouts_n")   # Zahl unbekannt, payout_zuletzt (None = kein Ereignis) ist da
            w = rc_sl(plan(sym, kt), a)
            tafel += 1
            ok = (w.get("ohne") is True and not w.get("sperre") and w.get("usd") is None) if soll_ohne else (w.get("ohne") is False and w.get("usd", 0) > 0 and not w.get("sperre"))
            ok = ok and w.get("regel") == "liq_schutz" and w.get("recovery") is True and w.get("mnq") == aeq and w.get("immer_ab_mnq") == 5.0
            if not soll_ohne and ok:
                ok = 150300 - 1 <= bal - w["usd"] <= 150600 + 1
            if not ok:
                falsch.append((pn, bal, sym, kt, w.get("ohne"), w.get("usd"), w.get("grund")))
check(tafel == 90 and not falsch, f"(3) R2-Wahrheitstafel {tafel} Fälle (Payout 0/1/unbekannt × Plus über/genau/unter 7.500 × 3/4/5/7 MNQ, 1 NQ, Symbol unbekannt): "
      f"ohne SL NUR bei kein Payout UND > 7.500 Plus UND < 5 MNQ {falsch[:3]}")
w = rc_sl(plan("MNQZ6", 4), konto(bal=160000.0))
check(w["ohne"] is True and "Recovery 4 MNQ (unter 5)" in w["grund"] and "noch kein Payout" in w["grund"], f"(3) Grund „ohne SL“ nennt die Menge: {w['grund']}")
w = rc_sl(plan("NQZ6", 1), konto(bal=160000.0))
check(w["usd"] == 9700 and "Recovery mit 10 MNQ — ab 5 immer SL" in w["grund"], f"(3) 1 NQ über 7.500 Plus ohne Payout: SL {w.get('usd')} $ — {w.get('grund')}")
w5 = rc_sl(plan("MNQZ6", 5), konto(bal=160000.0))
check(w5["ohne"] is False and w5["usd"] == 9700, "(3) genau 5 MNQ: SL („ab 5 MNQ immer alles aufwärts“)")
ok = True
for i in range(300):
    bal = 150800.0 + i * 41
    w = A.wd_sl_recovery_fuer_plan(None, RC, plan("NQZ6", 1), konto(bal=bal, pn=i % 2), LIQ_BODEN, [], random.Random(i))
    if w.get("sperre") or w.get("ohne") or not (150300 - 1 <= bal - w["usd"] <= 150600 + 1):
        ok = False
        break
check(ok, "(3) 300 Zufallsläufe 1 NQ, Balance 150.800–163.059: immer SL, Landung immer 200–500 $ über der Liquidation")
ohne_menge = A.wd_sl_schutz_rc_cfg({"vor_liq": [200, 500], "ohne_ab_plus": 7500})
w = rc_sl(plan("NQZ6", 1), konto(bal=160000.0), rc=ohne_menge)
check(w["ohne"] is True and not w.get("sperre"), "(3) Eintrag ohne immer_ab_mnq: nur die Plus-/Payout-Regel (1 NQ über 7.500 ohne Payout bleibt ohne SL)")

# ══ (4) Tageslimit-Firmen, fester SL ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
luc = konto("Lucid Trading", 157369.5, 2, name="150k LUCID-1")
for v, soll in ((0.0, 2500), (1.0, 2200)):
    w = rc_sl(plan("MNQZ6", 7, "Lucid Trading"), luc, LIQ, v=v)
    check(w["usd"] == soll and w["liq_balance"] == 154669.5, f"(4) Lucid 150k, 7 MNQ, Balance 157.369,50: Level = Tageslimit 2.700 ab Tagesstart ({w.get('liq_balance')}), SL {w.get('usd')} $ (nie hinter dem Tageslimit)")
# früherer Trade am selben CME-Tag: Tagesstart 158.000, jetzt 157.000 → Tageslimit-Level 155.300, Abstand 1.700
FR_HEUTE = [{"id": "f-heute", "master_account_id": "k1", "started_at": "2026-12-01T01:00:00+00:00", "ended_at": "2026-12-01T02:00:00+00:00", "bal_start": 158000.0, "bal_end": 157000.0}]
w = rc_sl(plan("MNQZ6", 7, "Lucid Trading"), dict(luc, tv_balance=157000.0, tv_balance_at="2026-12-01T02:30:00+00:00"), LIQ, FR_HEUTE)
check(w["usd"] == 1500 and w["liq_balance"] == 155300.0, f"(4) Lucid mit Verlust-Trade heute (Tagesstart 158.000): Abstand zum Tageslimit 1.700 → SL {w.get('usd')} $")
w = rc_sl(plan("NQZ6", 1, "Lucid Trading"), dict(luc, tv_balance=151641.5, payouts_n=3), LIQ)
check(w["usd"] == 1341 and w["liq_balance"] == 150100.0, f"(4) Lucid nahe am Boden (151.641,50): Liquidation 150.100 ist näher als das Tageslimit → SL {w.get('usd')} $")
apx = konto("Apex Trader", 158496.68, 0, name="150k APEX-1")
w = rc_sl(plan("MNQZ6", 7, "Apex Trader", "wd_recoverer"), apx, LIQ)
check(w["usd"] == 2800 and w["puffer"] == 3000.0, f"(4) Apex-Recoverer 7 MNQ, Balance 158.496,68: Stufen-Tageslimit 3.000 → SL {w.get('usd')} $")
w = rc_sl(plan("MNQZ6", 4, "Apex Trader", "wd_recoverer"), dict(apx, tv_balance=161953.0), LIQ)
check(w["ohne"] is True and not w.get("sperre"), "(4) Apex-Recoverer 4 MNQ, 11.953 Plus, kein Payout: ohne SL (bleibt wie vor LS2)")
w = rc_sl(plan("MNQZ6", 4, "Apex Trader", "wd_recoverer"), dict(apx, tv_balance=161953.0, payouts_n=1, payout_zuletzt="2026-11-24T10:00:00+00:00"), LIQ)
check(w["usd"] == 3800, f"(4) … dasselbe Konto MIT Payout: SL {w.get('usd')} $ (Tageslimit 4.000 − 200)")
i_fest, i_un, i_s, i_rcun, i_rc, i_kw = (app_src.index("_fest = wd_sl_fest_schluessel(sl_fest, sl_konten.get(mid) or acc[0])"),
                                         app_src.index("elif sl_schutz is None and \"wd_sl_schutz_unlesbar\" in globals() and wd_sl_schutz_unlesbar(sl_schutz"),
                                         app_src.index("elif sl_schutz and wd_sl_schutz_konto(sl_schutz"),
                                         app_src.index("elif sl_rc is None and \"wd_ist_recovery_plan\" in globals() and wd_ist_recovery_plan(body)"),
                                         app_src.index("\n                elif sl_rc and wd_sl_recovery_konto(sl_rc, body, sl_konten.get(mid) or acc[0]):"),
                                         app_src.index("elif sl_regel and (wd_ist_recoverer_plan(body)"))
check(i_fest < i_un < i_s < i_rcun < i_rc < i_kw, "(4) POST /admin/wd-plaene: fester SL → Einstellung unlesbar → Liq-Schutz der Firma → Recovery unlesbar → Recovery-Liq-Schutz → „kein Würfel“")
i_dl2b = app_src.index("if not body.get(\"master_sl\") and (sl_regel or sl_kontext_fehler) and not wd_ist_recoverer_plan(body) and (r or {}).get(\"wd_ausgleich\") is not True:")
check(i_kw < i_dl2b, "(4) DL2b (kein WD-Plan ohne SL bei Tageslimit-Firmen) nimmt Recoverer/Ausgleich weiter aus — kein Doppelgriff auf einen Recovery-Plan")
check("mit_fest=bool(sl_fest or sl_schutz) or bool(sl_rc))" in app_src, "(4) POST: Kontext (Konten/Liq/Trades) lädt auch nur für den Recovery-Liq-Schutz")
i_t = app_src.index("def wd_sl_nach_tick(")
tick_src = app_src[i_t:app_src.index("\ndef _wd_sl_nach_takt(", i_t)]
check(tick_src.index("if _fest:") < tick_src.index("elif schutz is None and") < tick_src.index("elif schutz and wd_sl_schutz_konto(schutz, acc):")
      < tick_src.index("elif rc is None and") < tick_src.index("elif rc and wd_sl_recovery_konto(rc, p, acc):") < tick_src.index("elif not regel:"),
      "(4) Takt: dieselbe Reihenfolge, Recovery-Liq-Schutz VOR „Würfel aus“ und vor wd_sl_nach_rechnen")

# ══ (5) Topstep Express ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
FR_X = [{"id": "f-x", "master_account_id": "kx", "started_at": "2026-11-28T10:00:00+00:00", "ended_at": "2026-11-28T11:00:00+00:00", "mll_start": 0.0, "bal_start": 4800.0, "bal_end": 5000.0}]
exp = konto("Topstep", 5000.0, 0, kid="kx", name="150k EXPRESS-V2-TEST-1")
px = plan("MNQZ6", 7, "Topstep", kid="kx")
check(A.ist_topstep_express(exp), "(5) Platzhalter-Konto ist ein Topstep Express (0-basiert)")
rahmen = A.wd_sl_express_rahmen(px, exp, LIQ, FR_X)
voll = A.wd_sl_fuer_plan({"stufen": [{"anteil": 100.0, "von": 30.0, "bis": 30.0}]}, px, exp, LIQ, FR_X, rnd=Fest(0.0))
check(rahmen.get("bal") == 5000.0 and rahmen.get("liq") == 2100.0 and rahmen.get("puffer") == 2900.0 and voll.get("puffer") == 2900.0 and voll.get("liq_balance") == 2100.0,
      f"(5) Express-Rahmen = die Rechnung des Würfels: Balance 5.000, Level 2.100 (Tageslimit 3.000 ab Tagesstart + 100, näher als MLL 0 + 100), Abstand 2.900 ({rahmen})")
for v, soll in ((0.0, 2700), (1.0, 2400)):
    w = rc_sl(px, exp, LIQ, FR_X, v=v)
    check(w.get("usd") == soll and w.get("liq_balance") == 2100.0 and w.get("balance") == 5000.0 and w.get("plus") == 5000.0 and "Tageslimit" in str(w.get("liq_quelle")),
          f"(5) Express-Recovery 7 MNQ: SL {w.get('usd')} $ → Landung {5000 - (w.get('usd') or 0):.0f} (200–500 über dem Level 2.100), Plus = Balance, nie die absolute Rechnung")
w = rc_sl(plan("MNQZ6", 3, "Topstep", kid="kx"), exp, LIQ, FR_X)
check(w.get("ohne") is False and w.get("usd") == 2700, "(5) Express 3 MNQ, Balance 5.000 (≤ 7.500 Plus): SL")
FR_X9 = [dict(FR_X[0], bal_start=8800.0, bal_end=9000.0)]
w = rc_sl(plan("MNQZ6", 3, "Topstep", kid="kx"), dict(exp, tv_balance=9000.0), LIQ, FR_X9)
check(w.get("ohne") is True and not w.get("sperre") and w.get("plus") == 9000.0, "(5) Express 3 MNQ, Balance 9.000 (> 7.500), kein Payout: ohne SL")
w = rc_sl(px, dict(exp, tv_balance=9000.0), LIQ, FR_X9)
check(w.get("ohne") is False and w.get("usd") == 2700, "(5) Express 7 MNQ, Balance 9.000: SL (ab 5 MNQ immer), Abstand = Tageslimit")
w = rc_sl(px, exp, [R(6, None, "winning_days", None, None, wie="funded", mart=None, mlock=None)], [])
check(w.get("sperre") is True and w.get("sperre_art") == "daten" and "MLL" in w.get("grund", ""), f"(5) Express ohne MLL-Lesung und ohne Tageslimit-Regel: Sperre daten ({w.get('grund')})")
w = rc_sl(px, dict(exp, tv_balance=2150.0), LIQ, [dict(FR_X[0], bal_start=5000.0, bal_end=2150.0, started_at="2026-12-01T01:00:00+00:00", ended_at="2026-12-01T02:00:00+00:00")])
check(w.get("sperre") is True and w.get("sperre_art") == "puffer", f"(5) Express fast am Tageslimit (Abstand < 300): heute kein Trade ({w.get('grund')})")
w = rc_sl(px, dict(exp, payouts_n=1, payout_zuletzt="2026-12-01T05:00:00+00:00"), LIQ, FR_X)
check(w.get("sperre") is True and w.get("sperre_art") == "daten" and "Payout" in w.get("grund", ""), "(5) Express: Balance vor dem letzten Payout gelesen → Sperre daten")
w_abs = A.wd_sl_schutz_fuer_plan({"vor_liq": [200.0, 500.0], "ohne_ab_plus": 7500.0}, px, exp, LIQ, FR_X, Fest(0.0))
check(w_abs.get("liq_balance") != 2100.0, "(5) Gegenprobe: OHNE express=True (LS1-Aufruf) liefe ein Express in die absolute Rechnung — LS2 ruft immer mit express=True")
check("wd_sl_schutz_fuer_plan(cfg, plan, acc, liq_regeln, fruehere, rnd=rnd, immer=immer, express=True)" in app_src, "(5) wd_sl_recovery_fuer_plan ruft mit express=True")

# ══ (6) fail-closed, Live-Konten ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
k0, p0 = konto(bal=156000.0), plan("NQZ6", 1)
f1 = rc_sl(p0, k0, fr=None) if False else A.wd_sl_recovery_fuer_plan(None, RC, p0, k0, LIQ_BODEN, None, Fest(0.0))
f2 = A.wd_sl_recovery_fuer_plan(None, RC, p0, None, LIQ_BODEN, [], Fest(0.0))
f3 = A.wd_sl_recovery_fuer_plan(None, RC, p0, k0, [], [], Fest(0.0))
f4 = rc_sl(p0, dict(k0, tv_balance=None))
f5 = rc_sl(p0, {k: v for k, v in k0.items() if k != "payout_zuletzt"})
f6 = rc_sl(p0, dict(k0, payouts_n=1, payout_zuletzt="2026-12-01T05:00:00+00:00"))
check(all(f.get("sperre") is True and f.get("sperre_art") == "daten" and f.get("usd") is None and f.get("recovery") is True for f in (f1, f2, f3, f4, f5, f6)),
      "(6) frühere Trades / Konto / liq_regeln / Balance / Payout-Stand unklar, Balance vor dem Payout gelesen → Sperre daten (kein Plan in diesem Lauf)")
f7 = rc_sl(p0, dict(k0, tv_balance=150350.0))
f8 = rc_sl(p0, dict(k0, tv_balance=150050.0))
check(f7.get("sperre") is True and f7.get("sperre_art") == "puffer" and f8.get("sperre") is True and f8.get("sperre_art") == "puffer",
      f"(6) nur 250 $ bis zur Liquidation bzw. Balance unter der Liquidation → Sperre puffer = heute kein Trade ({f7.get('grund')})")
live = konto("Tradeify", 3642.0, 0, kid="k5", name="150k TDFY-LIVE-1", echtgeld=True)
check(A.wd_sl_recovery_konto(RC, p0, k0) is True and A.wd_sl_recovery_konto(RC, p0, live) is True and A.wd_sl_recovery_konto({}, p0, k0) is False
      and A.wd_sl_recovery_konto(None, p0, k0) is False and A.wd_sl_recovery_konto(RC, plan(marke=None), k0) is False and A.wd_sl_recovery_konto(RC, p0, None) is False,
      "(6) gilt für: eingerichtet + Recovery-Trade — seit TL4 auch Live-Konto (echtgeld); sonst nicht")

# ══ (7) R3 Tradeify ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
C_T = A.wd_sl_schutz_cfg({"tradeify": {"vor_liq": [300, 300], "ohne_ab_plus": 9000}})["tradeify"]   # absichtlich andere Werte als der Recovery-Eintrag
tdf = konto("Tradeify", 158000.0, 0, name="150k TDFY-1")
w = rc_sl(plan("MNQZ6", 3, "Tradeify"), tdf, LIQ, cfg=C_T)
check(w["ohne"] is False and w["usd"] == 7600, f"(7) Tradeify-Ausgleich 3 MNQ, 8.000 Plus: es gilt die Regel der FIRMA (ohne erst über 9.000, SL 300 vor der Liq) → SL {w.get('usd')} $")
w = rc_sl(plan("MNQZ6", 3, "Tradeify"), dict(tdf, tv_balance=160000.0), LIQ, cfg=C_T)
check(w["ohne"] is True and not w.get("sperre"), "(7) Tradeify-Ausgleich 3 MNQ, 10.000 Plus, kein Payout: ohne SL (wie LS1)")
w = rc_sl(plan("NQZ6", 1, "Tradeify"), dict(tdf, tv_balance=160000.0), LIQ, cfg=C_T)
check(w["ohne"] is False and w["usd"] == 9600, f"(7) NEU: Tradeify-Ausgleich 1 NQ, 10.000 Plus, kein Payout → SL {w.get('usd')} $ (ab 5 MNQ immer)")
n_alt = A.wd_sl_schutz_fuer_plan(C_T, plan("NQZ6", 1, "Tradeify", None), dict(tdf, tv_balance=160000.0), LIQ, [], Fest(0.0))
check(n_alt["ohne"] is True and "recovery" not in n_alt and "mnq" not in n_alt, "(7) normaler Tradeify-WD (keine Marke) läuft weiter über wd_sl_schutz_fuer_plan: ohne SL, keine Recovery-Felder")

# ══ (8) Nachwürfel-Takt mit Attrappen + Vergleich mit dem Stand vor LS2 ══════════════════════════════════════════════════════════════════════════════════════
JETZT = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
KONTEN = {
    "a7": konto("Apex Trader", 158496.68, kid="a7", name="150k APEX-1"), "a4": konto("Apex Trader", 161953.0, kid="a4", name="150k APEX-2"),
    "ap": konto("Apex Trader", 161953.0, kid="ap", name="150k APEX-3"), "an": konto("Apex Trader", 158000.0, kid="an", name="150k APEX-4"),
    "l1": konto("Lucid Trading", 150350.0, kid="l1", name="150k LUCID-1"), "t1": konto("Tradeify", 160000.0, kid="t1", name="150k TDFY-1"),
    "t3": konto("Tradeify", 160000.0, kid="t3", name="150k TDFY-2"), "tn": konto("Tradeify", 153000.0, kid="tn", name="150k TDFY-3"),
    "k5": dict(live), "f1": konto("FTMO Futures", 51500.0, kid="f1", name="50k FTMO-1"), "kx": dict(exp)}
for kk in KONTEN.values():
    kk.pop("payouts_n", None), kk.pop("payout_zuletzt", None)
PP = [{"account_id": "ap", "status": "received", "created_at": "2026-11-09T10:00:00+00:00", "updated_at": "2026-11-24T10:00:00+00:00", "approved_at": "2026-11-12T10:00:00+00:00",
       "requested_at": "2026-11-09", "received_at": "2026-11-24"}]
PLAENE = [("p-a7", "a7", "Apex Trader", "MNQZ6", 7, {"wd_recoverer": True}), ("p-a4", "a4", "Apex Trader", "MNQZ6", 4, {"wd_recoverer": True}),
          ("p-ap", "ap", "Apex Trader", "MNQZ6", 4, {"wd_recoverer": True}), ("p-an", "an", "Apex Trader", "MNQZ6", 3, {"wd_recoverer": False}),
          ("p-l1", "l1", "Lucid Trading", "NQZ6", 1, {"wd_ausgleich": True}), ("p-t1", "t1", "Tradeify", "NQZ6", 1, {"wd_ausgleich": True}),
          ("p-t3", "t3", "Tradeify", "MNQZ6", 3, {"wd_ausgleich": True}), ("p-tn", "tn", "Tradeify", "MNQZ6", 2, {}),
          ("p-k5", "k5", "Tradeify", "NQZ6", 1, {"wd_ausgleich": True}), ("p-f1", "f1", "FTMO Futures", "MNQZ6", 3, {"wd_ausgleich": True}),
          ("p-kx", "kx", "Topstep", "MNQZ6", 7, {"wd_ausgleich": True})]


def plan_zeile(pid, kid, firm, sym, kt, marken):
    return {"id": pid, "status": "planned", "notes": "Winning-Day-Farmer", "master_account_id": kid, "master_name": kid, "master_firm": firm, "master_symbol": sym,
            "master_contracts": kt, "winning_day": True, "start_um": "2026-12-01T09:00:00+00:00", "updated_at": "2026-12-01T07:00:00+00:00",
            "start_um_gestartet_at": None, "started_at": None, "orbit_gesendet_at": None,
            "mt5_baseline": dict(marken, wd_sl={"ohne": True, "regel": "sl_wuerfel", "grund": "Rückfall ohne Würfel"})}


def takt(M, schutz, regel, fest, seed=11):
    """wd_sl_nach_tick des Moduls M mit Attrappen → ({plan_id: upd}, {plan_id: grund übersprungen})."""
    geschrieben = []

    def _fake(tab, params=None):
        if tab == "trade_plans":
            return [plan_zeile(*z) for z in PLAENE]
        if tab == "accounts":
            return [dict(v) for v in KONTEN.values()]
        if tab == "pending_payouts":
            return list(PP)
        return []
    alt = {n: getattr(M, n) for n in ("sb_select", "sb_update", "_liq_regeln_laden", "_wd_fruehere_trades", "_wd_sl_wuerfel_lesen", "_wd_sl_fest_lesen", "_wd_sl_schutz_lesen",
                                      "_liq_verlauf_laden")}
    M.sb_select = _fake
    M._liq_verlauf_laden = lambda ids, streng=False: []   # TL4: Live-Verlauf ohne Netz (frisches Live-Konto: Boden = Stand − 4.500)
    M.sb_update = lambda tab, filt, upd: ((None if _sl2_nur_grund(upd) else geschrieben.append((filt["id"].split(".")[1], upd))) or [{"id": 1}])
    M._liq_regeln_laden = lambda: LIQ
    M._wd_fruehere_trades = lambda mids, streng=False: [dict(f) for f in FR_X]
    M._wd_sl_wuerfel_lesen = lambda: (regel, "db" if regel else "aus")
    M._wd_sl_fest_lesen = lambda: fest
    M._wd_sl_schutz_lesen = lambda: schutz
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            erg = M.wd_sl_nach_tick(JETZT, random.Random(seed))
    finally:
        for n, v in alt.items():
            setattr(M, n, v)
    return dict(geschrieben), {u["id"]: u["grund"] for u in erg.get("uebersprungen", [])}, erg


WUERFEL_OHNE = {"an": True, "stufen": [{"anteil": 100.0, "von": None, "bis": None}]}
WUERFEL_STD = A._wd_sl_std()
FEST = {"ftmofutures": {"usd": [750.0, 850.0]}}
AN = A.WdSlSchutz(CFG_T)
AN.rc = RC
try:
    schr, ueb, _e = takt(A, AN, WUERFEL_OHNE, FEST)
    ws = lambda pid: (schr.get(pid) or {}).get("mt5_baseline", {}).get("wd_sl", {})   # noqa: E731
    u = schr.get("p-a7") or {}
    check(2500 <= (u.get("master_sl") or 0) <= 2800 and ws("p-a7").get("regel") == "liq_schutz" and ws("p-a7").get("recovery") is True and ws("p-a7").get("mnq") == 7.0
          and "start_claim_art" not in u, f"(8) Takt: Apex-Recoverer 7 MNQ → SL {u.get('master_sl')} $ (Stufen-Tageslimit 3.000 − 200…500), regel liq_schutz, recovery")
    u = schr.get("p-a4") or {}
    check("master_sl" not in u and ws("p-a4").get("ohne") is True and ws("p-a4").get("regel") == "liq_schutz" and ws("p-a4").get("recovery") is True
          and not ws("p-a4").get("sperre") and "kein Würfel" not in str(ws("p-a4").get("grund")), f"(8) Takt: Apex-Recoverer 4 MNQ, > 7.500 Plus, kein Payout → ohne SL als Railway-Entscheid ({ws('p-a4').get('grund')})")
    u = schr.get("p-ap") or {}
    check(3500 <= (u.get("master_sl") or 0) <= 3800 and ws("p-ap").get("payouts_n") == 1, f"(8) Takt: dasselbe mit Payout (pending_payouts received) → SL {u.get('master_sl')} $")
    u = schr.get("p-l1") or {}
    check(u.get("start_claim_art") == "verbrauch" and "master_sl" not in u and ws("p-l1").get("sperre_art") == "puffer", "(8) Takt: Lucid-Ausgleich 1 NQ, nur 250 $ bis zur Liquidation → Plan verbraucht (heute kein Trade)")
    u = schr.get("p-t1") or {}
    check(9400 <= (u.get("master_sl") or 0) <= 9700 and ws("p-t1").get("recovery") is True, f"(8) Takt R3: Tradeify-Ausgleich 1 NQ, 10.000 Plus, kein Payout → SL {u.get('master_sl')} $")
    check("master_sl" not in (schr.get("p-t3") or {}) and ws("p-t3").get("ohne") is True and ws("p-t3").get("recovery") is True, "(8) Takt R3: Tradeify-Ausgleich 3 MNQ, 10.000 Plus, kein Payout → ohne SL")
    u = schr.get("p-tn") or {}
    check(2400 <= (u.get("master_sl") or 0) <= 2700 and "recovery" not in ws("p-tn"), "(8) Takt: normaler Tradeify-WD weiter LS1 (SL, keine Recovery-Felder)")
    check(ws("p-an").get("regel") == "sl_wuerfel" and ws("p-an").get("grund") == "gewürfelt: ohne SL", "(8) Takt R4: normaler Apex-WD weiter über den Würfel")
    u = schr.get("p-k5") or {}
    check(4000 <= (u.get("master_sl") or 0) <= 4300 and ws("p-k5").get("regel") == "liq_schutz" and ws("p-k5").get("recovery") is True,
          f"(8) Takt TL4: Live-Konto (echtgeld) mit Ausgleich-Marke, 1 NQ → Recovery-Liq-Schutz nach der Live-Regel, SL {u.get('master_sl')} $ (4.500 − 200…500)")
    u = schr.get("p-f1") or {}
    check(ws("p-f1").get("regel") == "sl_fest" and 750 <= (u.get("master_sl") or 0) <= 850, f"(8) Takt: Firma mit festem SL (FTMO Futures) behält Vorrang auch bei Recovery-Marke → SL {u.get('master_sl')} $")
    u = schr.get("p-kx") or {}
    check(2400 <= (u.get("master_sl") or 0) <= 2700 and ws("p-kx").get("liq_balance") == 2100.0, f"(8) Takt: Topstep-Express-Recovery → SL {u.get('master_sl')} $ vor dem Level 2.100 (0-basiert)")
    check(not any("kein Würfel" in str(ws(pid).get("grund")) for pid in ("p-a7", "p-a4", "p-ap", "p-l1", "p-t1", "p-t3", "p-kx")),
          "(8) Takt: mit eingerichtetem Recovery-Liq-Schutz schreibt kein Recovery-Trade mehr „Recoverer/Ausgleich — kein Würfel“")

    # Würfel AUS, kein fester SL, kein Firmen-Eintrag — nur der Recovery-Eintrag
    NUR = A.WdSlSchutz({})
    NUR.rc = RC
    schr, ueb, erg = takt(A, NUR, None, {})
    check(not erg.get("aus") and "master_sl" in (schr.get("p-a7") or {}) and "p-an" not in schr and "p-tn" not in schr and "master_sl" in (schr.get("p-k5") or {}),
          "(8) Takt bei Würfel aus + nur Recovery-Eintrag: Recovery-Trades (seit TL4 auch Live) werden gerechnet, normale WDs bleiben unangetastet")
    check("master_sl" in (schr.get("p-t1") or {}), "(8) … Tradeify-Recovery ohne Firmen-Eintrag: Werte aus dem Recovery-Eintrag")

    # Einstellung NICHT LESBAR
    schr, ueb, _e = takt(A, None, WUERFEL_OHNE, FEST)
    rec = ("p-a7", "p-a4", "p-ap", "p-l1", "p-kx")
    check(all(pid in ueb and "nicht lesbar" in ueb[pid] and pid not in schr for pid in rec) and all(pid in ueb and pid not in schr for pid in ("p-t1", "p-t3", "p-tn")),
          "(8) Takt, Einstellung nicht lesbar: Recovery-Trades ALLER Firmen und Tradeify übersprungen (Rückfall-Marke bleibt) — nicht still ohne SL")
    check((schr.get("p-an") or {}).get("mt5_baseline", {}).get("wd_sl", {}).get("regel") == "sl_wuerfel" and "p-f1" in schr and "p-k5" in ueb and "p-k5" not in schr,
          "(8) … normale WDs und fester SL laufen dabei weiter; Live-Konto (TL4) wird wie Tradeify übersprungen, nie ohne SL")

    # Einstellung FEHLT → wie vor LS2, belegt gegen app.py des Stands BASIS (git)
    schr_n, ueb_n, _e = takt(A, A.WdSlSchutz(CFG_T), WUERFEL_STD, FEST)
    schr_p, ueb_p, _e = takt(A, dict(CFG_T), WUERFEL_STD, FEST)
    wsn = lambda pid: (schr_n.get(pid) or {}).get("mt5_baseline", {}).get("wd_sl", {})   # noqa: E731
    kern = lambda w: {k: v for k, v in w.items() if k not in ("quelle", "nach_at")}   # noqa: E731
    check(kern(wsn("p-a7")) == A._wd_sl_ohne("Recoverer — kein Würfel") and kern(wsn("p-a4")) == A._wd_sl_ohne("Recoverer — kein Würfel")
          and kern(wsn("p-l1")) == A._wd_sl_ohne("Ausgleich — kein Würfel") and kern(wsn("p-kx")) == A._wd_sl_ohne("Ausgleich — kein Würfel")
          and all("master_sl" not in schr_n[pid] for pid in ("p-a7", "p-a4", "p-l1", "p-kx")),
          "(8) Eintrag fehlt: Recoverer/Ausgleich bekommen genau die alten „kein Würfel“-Einträge, kein master_sl")
    check(schr_n == schr_p and ueb_n == ueb_p, "(8) … schlichtes dict (Attrappe wie selftest_ls1) und WdSlSchutz ohne rc ergeben dasselbe")
    alt_src = subprocess.run(["git", "-C", W, "show", f"{BASIS}:{APP_N}"], capture_output=True, text=True)
    if alt_src.returncode != 0 or "liq_schutz_recovery" in alt_src.stdout:
        check(False, f"(8) Stand vor LS2 ({BASIS}) nicht aus git lesbar — Vergleich nicht geprüft")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            p_alt = os.path.join(tmp, "app_ls2_alt.py")
            open(p_alt, "w", encoding="utf-8").write(alt_src.stdout)
            ALT = modul_laden("app_ls2_alt", p_alt)
        gleich, abw = True, []
        # TL4 (02.12.2026): das Live-Konto p-k5 rechnet seit TL4 gewollt anders (Liq-Schutz nach der Live-Regel, eigener Test oben) und zieht dabei Zufallszahlen,
        # die sonst den Plänen danach (p-f1) gehörten — für diesen Vergleich mit dem Stand vor LS2 läuft der Takt ohne p-k5
        _pl_voll = list(PLAENE)
        PLAENE[:] = [z for z in PLAENE if z[0] != "p-k5"]
        for regel_ab, fest_ab, sch in ((WUERFEL_STD, FEST, CFG_T), (WUERFEL_OHNE, {}, CFG_T), (None, {}, CFG_T), (WUERFEL_STD, FEST, {}), (WUERFEL_STD, {}, None)):
            for seed in (1, 2, 3, 11, 42):
                neu = takt(A, (A.WdSlSchutz(sch) if isinstance(sch, dict) else sch), regel_ab, fest_ab, seed)
                # einziger gewollter Unterschied bei „nicht lesbar“: Recovery-Trades werden übersprungen statt „kein Würfel“ — den Fall unten eigens
                altes = takt(ALT, sch, regel_ab, fest_ab, seed)
                if sch is None:
                    rc_ids = {"p-a7", "p-a4", "p-ap", "p-l1", "p-kx", "p-f1"}   # p-f1: in diesem Lauf ohne festen SL → auch nur ein Recovery-Trade
                    if ({k: v for k, v in neu[0].items() if k not in rc_ids} != {k: v for k, v in altes[0].items() if k not in rc_ids}
                            or any(k in neu[0] for k in rc_ids) or not all(kern(altes[0][k]["mt5_baseline"]["wd_sl"]).get("grund", "").endswith("kein Würfel") for k in rc_ids)):
                        gleich = False
                        abw.append(("unlesbar", seed, [k for k in set(neu[0]) | set(altes[0]) if neu[0].get(k) != altes[0].get(k)], sorted(altes[0])))
                elif neu[0] != altes[0] or neu[1] != altes[1]:
                    gleich = False
                    abw.append((seed, [k for k in set(neu[0]) | set(altes[0]) if neu[0].get(k) != altes[0].get(k)], [k for k in set(neu[1]) | set(altes[1]) if neu[1].get(k) != altes[1].get(k)]))
        PLAENE[:] = _pl_voll
        check(gleich, f"(8) Eintrag fehlt: 20 Takt-Läufe (Würfel Standard/ohne/aus, mit/ohne festen SL und Tradeify-Eintrag, 5 Zufalls-Saaten) schreiben BIT-GLEICH dasselbe wie app.py {BASIS}; "
                      f"bei „nicht lesbar“ weicht nur ab, dass Recovery-Trades stehen bleiben statt „kein Würfel“ zu bekommen {abw[:2]}")
        # die reinen Funktionen, die LS2 angefasst hat: gleiche Eingaben → gleiche Ergebnisse
        gl2 = True
        for i in range(200):
            rn, ra = random.Random(i), random.Random(i)
            bal = 150050.0 + i * 61
            kk = konto("Tradeify", bal, i % 3 % 2, name="150k TDFY-1")
            pl = plan("MNQZ6", 3, "Tradeify", None)
            if A.wd_sl_schutz_fuer_plan(CFG_T["tradeify"], pl, kk, LIQ, [], rn) != ALT.wd_sl_schutz_fuer_plan(CFG_T["tradeify"], pl, kk, LIQ, [], ra):
                gl2 = False
            xk = dict(exp, tv_balance=float(i * 50))
            if A.wd_sl_fuer_plan(WUERFEL_STD, px, xk, LIQ, FR_X, rn) != ALT.wd_sl_fuer_plan(WUERFEL_STD, px, xk, LIQ, FR_X, ra):
                gl2 = False
            if A.wd_sl_schutz(CFG_T["tradeify"], bal - 150100, bal, 150100.0, bal - 150000, i % 2, rnd=rn) != ALT.wd_sl_schutz(CFG_T["tradeify"], bal - 150100, bal, 150100.0, bal - 150000, i % 2, rnd=ra):
                gl2 = False
        check(gl2, f"(8) wd_sl_schutz / wd_sl_schutz_fuer_plan / wd_sl_fuer_plan (Express): 200 Eingaben, Ergebnis gleich dem Stand {BASIS}")
        # Balance-Takt: ohne Recovery-Eintrag wie LS1b nur die Liq-Schutz-Firmen, mit Eintrag alle übergebenen Konten (kein Live)
        basis = {"l1": A._ap_ts("2026-11-20T06:52:13+00:00")}

        def _fake2(tab, params=None):
            if tab == "accounts":
                return []
            if tab == "pending_payouts":
                return [dict(PP[0], account_id="l1")]
            return []
        A.sb_select, s_lesen = _fake2, A._wd_sl_schutz_lesen
        A._wd_sl_schutz_lesen = lambda: A.WdSlSchutz(CFG_T)
        ohne_e = A._wd_sl_schutz_bal_payout([dict(KONTEN["l1"])], dict(basis))
        A._wd_sl_schutz_lesen = lambda: AN
        mit_e = A._wd_sl_schutz_bal_payout([dict(KONTEN["l1"])], dict(basis))
        A.sb_select, A._wd_sl_schutz_lesen = _sel, s_lesen
        check(ohne_e == basis and mit_e["l1"] == A._ap_ts("2026-11-24T10:00:00+00:00"),
              "(8) Balance-Takt: mit Recovery-Eintrag liest auch ein Lucid-Konto nach dem jüngsten Payout-Ereignis nach (sonst bliebe sein Recovery-Plan gesperrt); ohne Eintrag wie LS1b")
except Exception as e:   # pragma: no cover
    import traceback
    traceback.print_exc()
    check(False, f"(8) Takt nicht rechenbar: {type(e).__name__}: {e}")

# ── (8b) POST /admin/wd-plaene über den Flask-Testclient, alles Netz als Attrappe ──
def post_lauf(schutz, regel, fest, kontext_ok=True):
    """→ ({konto_id: angelegter Plan}, {konto_id: grund übersprungen})."""
    UID = "user-0000-0001"
    kid = lambda k: f"konto-{k}-0000"   # noqa: E731 — IDs ≥ 10 Zeichen
    konten = {kid(k): dict(v, id=kid(k), user_id=UID) for k, v in KONTEN.items()}
    for a in konten.values():
        a.setdefault("payouts_n", 1 if a["id"] == kid("ap") else 0)
        a.setdefault("payout_zuletzt", "2026-11-24T10:00:00+00:00" if a["id"] == kid("ap") else None)
    angelegt = []

    def _fake(tab, params=None):
        params = params or {}
        if tab == "accounts":
            i = str(params.get("id", "")).replace("eq.", "")
            return [dict(konten[i])] if i in konten else []
        return []
    namen = ("sb_select", "sb_insert", "_planer_schreib_gate", "_wd_login", "_admin_nur_uid", "_admin_darf_uid", "_ap_sperren", "_sk_lesen", "_payout_offen_ids",
             "tw_pause_grund", "_wd_sl_fest_lesen", "_wd_sl_schutz_lesen", "_wd_sl_kontext", "_liq_regeln_laden", "alarm_senden")
    alt = {n: getattr(A, n) for n in namen}
    A.sb_select = _fake
    A.sb_insert = lambda tab, body: (angelegt.append(dict(body)) or dict(body))
    A._planer_schreib_gate = lambda: None
    A._wd_login = lambda: (UID, None)
    A._admin_nur_uid = lambda: None
    A._admin_darf_uid = lambda uid: True
    A._ap_sperren = lambda: {}
    A._sk_lesen = lambda: ({}, None)
    A._payout_offen_ids = lambda ids: set()
    A.tw_pause_grund = lambda *a, **k: None
    A._wd_sl_fest_lesen = lambda: fest
    A._wd_sl_schutz_lesen = lambda: schutz
    A._liq_regeln_laden = lambda: LIQ
    A.alarm_senden = lambda *a, **k: None
    if kontext_ok:
        # TL4: das Live-Konto trägt seinen Plan-Verlauf wie aus _wd_sl_konten_select (hier leer = frisches Konto, Boden = Stand − 4.500)
        A._wd_sl_kontext = lambda mids, mit_fest=False: (regel, {k: dict(v, **({"_live_verlauf": []} if v.get("echtgeld") is True else {})) for k, v in konten.items()}
                                                          if (regel or mit_fest) else {}, LIQ if (regel or mit_fest) else [],
                                                          [dict(f, master_account_id=kid("kx")) for f in FR_X] if (regel or mit_fest) else [])
    else:
        def _wirft(mids, mit_fest=False):
            raise RuntimeError("netz")
        A._wd_sl_kontext = _wirft
    zeilen = [{"user_id": UID, "master_account_id": kid(k), "master_name": k, "master_firm": firm, "master_symbol": sym, "master_contracts": kt, "master_tp": 1500,
               "route": "tvv2", "richtung": "long", "start_um": "2026-12-01T09:00:00+00:00", "planned_for": "2026-12-01",
               "wd_recoverer": marken.get("wd_recoverer"), "wd_ausgleich": marken.get("wd_ausgleich")} for (_pid, k, firm, sym, kt, marken) in PLAENE]
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            antwort = A.app.test_client().post("/admin/wd-plaene", json={"plaene": zeilen}, headers={"sb-token": "x"})
        d = antwort.get_json() or {}
    finally:
        for n, v in alt.items():
            setattr(A, n, v)
    kurz = lambda i: str(i).split("-")[1]   # noqa: E731
    return ({kurz(b["master_account_id"]): b for b in angelegt}, {kurz(u["master_account_id"]): u["grund"] for u in d.get("uebersprungen", [])}, d)


try:
    an, ueb, d = post_lauf(AN, WUERFEL_OHNE, FEST)
    wsb = lambda k: ((an.get(k) or {}).get("mt5_baseline") or {}).get("wd_sl") or {}   # noqa: E731
    check(not d.get("error") and len(an) + len(ueb) == len(PLAENE), f"(8b) POST läuft durch: {len(an)} angelegt, {len(ueb)} übersprungen {d.get('error') or ''}")
    check((an.get("a7") or {}).get("master_sl") in range(2500, 2801) and wsb("a7").get("regel") == "liq_schutz" and wsb("a7").get("recovery") is True and wsb("a7").get("mnq") == 7.0
          and (an["a7"].get("mt5_baseline") or {}).get("wd_recoverer") is True, f"(8b) POST: Apex-Recoverer 7 MNQ wird MIT SL angelegt ({(an.get('a7') or {}).get('master_sl')} $), Menge/Symbol aus dem Plan-Body")
    check("a4" in an and an["a4"].get("master_sl") is None and wsb("a4").get("ohne") is True and wsb("a4").get("regel") == "liq_schutz" and wsb("a4").get("recovery") is True,
          "(8b) POST: Apex-Recoverer 4 MNQ, > 7.500 Plus, kein Payout → ohne SL als Liq-Schutz-Entscheid (nicht „kein Würfel“)")
    check((an.get("ap") or {}).get("master_sl") in range(3500, 3801), "(8b) POST: dasselbe Konto mit Payout → SL")
    check("l1" in ueb and "l1" not in an and "kein Trade" in ueb["l1"], f"(8b) POST: Lucid 1 NQ mit 250 $ Abstand → kein Plan, Grund sichtbar ({ueb.get('l1')})")
    check((an.get("t1") or {}).get("master_sl") in range(9400, 9701) and wsb("t1").get("recovery") is True and "t3" in an and an["t3"].get("master_sl") is None and wsb("t3").get("ohne") is True,
          "(8b) POST R3: Tradeify-Ausgleich 1 NQ → SL, 3 MNQ über 7.500 ohne Payout → ohne SL")
    check((an.get("tn") or {}).get("master_sl") in range(2400, 2701) and "recovery" not in wsb("tn"), "(8b) POST: normaler Tradeify-WD weiter LS1")
    check(wsb("an").get("regel") == "sl_wuerfel" and an["an"].get("master_sl") is None, "(8b) POST R4: normaler Apex-WD weiter über den Würfel")
    # TL2 (01.12.2026): der normale WD-Farmer plant Live-Konten (echtgeld) gar nicht mehr — übersprungen mit TL_GRUND_WD (vorher „wie vor LS2“ angelegt)
    # TL4 (Finn 02.12.2026: Live bleibt Winning Days): der WD-Farmer plant das Live-Konto wieder — Ausgleich 1 NQ über den Recovery-Liq-Schutz nach der Live-Regel,
    # IMMER mit SL (Vorfall 01.12.2026: 2 MNQ ohne SL)
    check((an.get("k5") or {}).get("master_sl") in range(4000, 4301) and wsb("k5").get("regel") == "liq_schutz" and wsb("k5").get("recovery") is True,
          f"(8b) POST TL4: Live-Konto wird MIT SL angelegt ({(an.get('k5') or {}).get('master_sl')} $ = 4.500 − 200…500), regel liq_schutz ({ueb.get('k5')})")
    check(wsb("f1").get("regel") == "sl_fest" and (an.get("f1") or {}).get("master_sl") in range(750, 851), "(8b) POST: fester SL (FTMO Futures) behält Vorrang")
    check((an.get("kx") or {}).get("master_sl") in range(2400, 2701) and wsb("kx").get("liq_balance") == 2100.0, "(8b) POST: Topstep-Express-Recovery über die 0-basierte Rechnung")
    # Einstellung fehlt → wie vor LS2
    an0, ueb0, _d = post_lauf(A.WdSlSchutz(CFG_T), WUERFEL_OHNE, FEST)
    ws0 = lambda k: ((an0.get(k) or {}).get("mt5_baseline") or {}).get("wd_sl") or {}   # noqa: E731
    alt_dict = lambda g: {"ohne": True, "stufe": None, "pct": None, "usd": None, "puffer": None, "balance": None, "liq_balance": None, "regel": "sl_wuerfel", "grund": g}   # noqa: E731
    check(ws0("a7") == alt_dict("Recoverer — kein Würfel") and ws0("a4") == alt_dict("Recoverer — kein Würfel") and ws0("l1") == alt_dict("Ausgleich — kein Würfel")
          and ws0("kx") == alt_dict("Ausgleich — kein Würfel") and all(an0[k].get("master_sl") is None for k in ("a7", "a4", "l1", "kx")),
          "(8b) POST, Eintrag fehlt: Recoverer/Ausgleich genau die alten „kein Würfel“-Einträge ohne SL")
    # Einstellung nicht lesbar → Recovery-Trades ohne Plan in diesem Lauf
    an1, ueb1, _d = post_lauf(None, WUERFEL_OHNE, FEST)
    check(all(k in ueb1 and k not in an1 and ueb1[k] == A.WD_GRUND_SL_DATEN for k in ("a7", "a4", "ap", "l1", "kx", "t1", "t3", "tn")) and "an" in an1 and ueb1.get("k5") == A.WD_GRUND_SL_DATEN and "k5" not in an1 and "f1" in an1,
          "(8b) POST, Einstellung nicht lesbar: Recovery-Trades aller Firmen, Tradeify und Tradeify Live (TL4) bekommen keinen Plan; normale WDs und fester SL laufen")
    # SL-Kontext nicht lesbar → fail-closed
    an2, ueb2, _d = post_lauf(AN, WUERFEL_OHNE, FEST, kontext_ok=False)
    check(all(k in ueb2 and k not in an2 for k in ("a7", "a4", "ap", "l1", "kx", "t1", "t3")), "(8b) POST, Konten/Liq/Trades nicht lesbar: kein Recovery-Plan (fail-closed)")
except Exception as e:   # pragma: no cover
    import traceback
    traceback.print_exc()
    check(False, f"(8b) POST nicht rechenbar: {type(e).__name__}: {e}")

# ══ (9) PC-Tab ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
check("neu.liq_schutz_recovery = altR" in html, "(9) Speichern des Zufalls-SL nimmt liq_schutz_recovery frisch aus der DB mit (wie firmen und liq_schutz)")
check("const wSl = wdSlwRueckfall(_wd.regeln, wdPlanIstRecovery(row))" in html, "(9) wdPlanAnlegen: Rückfall-Marke kennt den Recovery-Plan")
i_nz = html.index("slBleibt = wdLiqSchutzBleibt((frB.mt5_baseline && typeof frB.mt5_baseline === 'object') ? frB.mt5_baseline.wd_sl : null, accAlt, plan.masterFirm)")
nz = html[i_nz:html.index(".update(Object.assign({}, alt.upd, { mt5_baseline: blNeu }))", i_nz)]
check("await supabase.from('wd_farmer_regeln').select('sl_wuerfel').eq('id', 1).maybeSingle()" in nz and "if(frRE) altFrei = false" in nz
      and "else if(rcS){" in nz and "accAlt.echtgeld" not in nz   # TL4-F (02.12.2026): Live-Konten nicht mehr ausgenommen
      and "slBleibt = wdRcSlBleibt(" in nz and "alt.upd.master_contracts, alt.upd.master_symbol)" in nz
      and "else marke.wd_sl = Object.assign(wdSlRueckfallMarke(), { quelle: 'nachzug_ls2' })" in nz and nz.index("marke.wd_sl = Object.assign(wdSlRueckfallMarke()") < nz.index("blNeu = Object.assign(")
      and "if(slBleibt) delete alt.upd.master_sl" in nz,
      "(9) Nachzug zum Recovery-Plan: Einstellung FRISCH gelesen (Lesefehler → nichts schreiben), statt „kein Würfel“ die Rückfall-Marke + master_sl leer, mit der NEUEN Menge geprüft")
check(html.count("wdSlOhneWuerfel('Ausgleich — kein Würfel')") == 1 and html.count("wdSlOhneWuerfel('Recoverer — kein Würfel')") == 1,
      "(9) „kein Würfel“ schreibt der Tab nur noch an dieser einen Stelle (und dort nur, wenn der Eintrag fehlt oder das Konto Live ist)")
if not os.path.exists(JSC):
    check(False, "(9) jsc fehlt — Frontend-Teil nicht geprüft")
else:
    def schnitt(anfang, ende):
        i = html.index(anfang)
        return html[i:html.index(ende, i) + len(ende)]
    modul = html[html.index('<script type="module">') + len('<script type="module">'):]
    modul = modul[:modul.index("</script>")]
    js = "\n".join([
        "var window = {}; const tradePlans = []; let _lesungen = 0, _dbFehler = false, _db = null;",
        "const supabase = { from(){ return { select(){ return { eq(){ return { maybeSingle: async () => { _lesungen++; return _dbFehler ? { data: null, error: { message: 'netz' } } : { data: { sl_wuerfel: _db }, error: null } } } } } } } } };",
        "const tpIstWdPlan = p => !!p && p.winningDay === true;",
        "const tpWdZaehlt = p => tpIstWdPlan(p) && !(p && p.mt5Baseline && p.mt5Baseline.apex_hedge && p.mt5Baseline.apex_hedge.status === 'mit');",   # WS1 (02.12.2026): der Guard fragt tpWdZaehlt
        "const tpVorplanFirmaKey = f => /ftmo/i.test(f) ? 'ftmofutures' : /apex/i.test(f) ? 'apex' : /lucid/i.test(f) ? 'lucid' : /tradeify/i.test(f) ? 'tradeify' : /topstep/i.test(f) ? 'topstep' : 'sonst';",
        "const wdBasisKey = k => k; const istTradeifyCfd = f => /cfd/i.test(f);",
        "let accounts = []; let _wd = { regeln: null };",
        schnitt("  function tvSymbolWurzel(sym){", "    return w\n  }"),
        schnitt("  function hedgePplFuer(symbol){", "\n"),
        schnitt("  function kontoIstTradeifyLive(konto, firm){", "\n  }"),
        schnitt("  function planIstRecoverer(p){", "\n  }"),
        schnitt("  function wdPlanIstRecovery(p){", "  window._wdPlanIstRecovery = wdPlanIstRecovery;"),
        schnitt("  async function wdSlFestPflicht(plan, sl){", "  window._wdSlFestPflicht = wdSlFestPflicht"),
        schnitt("  function wdSlwRegelAn(roh){", "  window._wdSlwRueckfall = wdSlwRueckfall"),
        "const aus = {};",
        "aus.mnq = " + json.dumps([[sy, kt] for sy, kt, _s in MNQ_FAELLE if not isinstance(kt, bool)]) + ".map(z => wdPlanMnqAeq(z[1], z[0]));",
        "const RC = { vor_liq: [200, 500], ohne_ab_plus: 7500, immer_ab_mnq: 5 };",
        "aus.rcS = [wdRcSchutz({ liq_schutz_recovery: RC }) === RC, wdRcSchutz({ liq_schutz: { tradeify: {} } }), wdRcSchutz(null), wdRcSchutz({ liq_schutz_recovery: { vor_liq: [500, 200] } }), wdRcSchutz({ liq_schutz_recovery: null })];",
        "aus.ist = [wdPlanIstRecovery({ mt5Baseline: { wd_ausgleich: true } }), wdPlanIstRecovery({ mt5_baseline: { wd_recoverer: true } }), wdPlanIstRecovery({ winningDay: true, masterFirm: 'Apex Trader', masterSymbol: 'MNQZ6', mt5Baseline: { wd_recoverer: false } }), wdPlanIstRecovery({ winningDay: true, masterFirm: 'Tradeify', mt5Baseline: {} }), wdPlanIstRecovery(null)];",
        "const SL = { regel: 'liq_schutz', ohne: false, usd: 2800 }, OHNE_RC = { regel: 'liq_schutz', ohne: true, recovery: true, mnq: 4 }, OHNE_WD = { regel: 'liq_schutz', ohne: true };",
        "aus.bleibt = [wdRcSlBleibt(SL, RC, 7, 'MNQZ6'), wdRcSlBleibt(OHNE_RC, RC, 4, 'MNQZ6'), wdRcSlBleibt(OHNE_RC, RC, 7, 'MNQZ6'), wdRcSlBleibt(OHNE_RC, RC, 1, 'NQZ6'), wdRcSlBleibt(OHNE_WD, RC, 3, 'MNQZ6'),",
        "  wdRcSlBleibt({ regel: 'sl_wuerfel', ohne: false, usd: 900, pct: 20 }, RC, 3, 'MNQZ6'), wdRcSlBleibt({ regel: 'sl_wuerfel', ohne: true, grund: 'gewürfelt: ohne SL' }, RC, 3, 'MNQZ6'),",
        "  wdRcSlBleibt({ regel: 'sl_wuerfel', ohne: true, grund: 'Ausgleich — kein Würfel' }, RC, 3, 'MNQZ6'), wdRcSlBleibt({ regel: 'sl_wuerfel', ohne: true, grund: 'Rückfall ohne Würfel' }, RC, 7, 'MNQZ6'),",
        "  wdRcSlBleibt(null, RC, 3, 'MNQZ6'), wdRcSlBleibt({ regel: 'liq_schutz', ohne: true, sperre: true, recovery: true }, RC, 3, 'MNQZ6'), wdRcSlBleibt(OHNE_RC, RC, 3, 'ESZ6'), wdRcSlBleibt(OHNE_RC, { vor_liq: [200, 500] }, 1, 'NQZ6')];",
        "const AN = { sl_wuerfel: { an: true, stufen: [] } }, AUS = { sl_wuerfel: { an: false, stufen: [] } }, AUS_RC = { sl_wuerfel: { an: false, stufen: [], liq_schutz_recovery: RC } };",
        "aus.rueck = [wdSlwRueckfall(AN), wdSlwRueckfall(AUS), wdSlwRueckfall(AUS, true), wdSlwRueckfall(AUS_RC), wdSlwRueckfall(AUS_RC, false), wdSlwRueckfall(AUS_RC, true), wdSlwRueckfall(null, true)].map(x => x && x.grund);",
        "aus.marke = wdSlRueckfallMarke();",
        "const P = (firm, sym, kt, bl, id) => ({ id: 'p', winningDay: true, masterFirm: firm, masterName: '150k X', masterAccountId: id || 'k1', masterSymbol: sym, masterContracts: kt, mt5Baseline: bl });",
        "const SLW_T = { an: true, stufen: [], firmen: { ftmofutures: { usd: [750, 850] } }, liq_schutz: { tradeify: { vor_liq: [200, 500], ohne_ab_plus: 7500 } } };",
        "const SLW_RC = Object.assign({}, SLW_T, { liq_schutz_recovery: RC });",
        "const RUECK = { ohne: true, regel: 'sl_wuerfel', grund: 'Rückfall ohne Würfel' }, KEINW = { ohne: true, regel: 'sl_wuerfel', grund: 'Recoverer — kein Würfel' };",
        "(async () => {",
        "  const f = async (lokal, db, plan, sl) => { _wd = { regeln: lokal ? { sl_wuerfel: lokal } : null }; _db = db; _lesungen = 0; const r = await wdSlFestPflicht(plan, sl); return [r.ok, _lesungen, r.retry === true, String(r.grund || '').slice(0, 40)] };",
        "  accounts = [{ id: 'k1' }, { id: 'k5', echtgeld: true, firm: 'Tradeify' }, { id: 'k6', echtgeld: true, firm: 'Apex Trader' }];",
        "  aus.pf = {",
        "    apex_rec_kein_wuerfel: await f(SLW_RC, SLW_RC, P('Apex Trader', 'MNQZ6', 7, { wd_recoverer: true, wd_sl: KEINW }), 0),",
        "    apex_rec_rueckfall: await f(SLW_RC, SLW_RC, P('Apex Trader', 'MNQZ6', 7, { wd_recoverer: true, wd_sl: RUECK }), 0),",
        "    apex_rec_ohne_entscheid: await f(SLW_RC, SLW_RC, P('Apex Trader', 'MNQZ6', 4, { wd_recoverer: true, wd_sl: OHNE_RC }), 0),",
        "    apex_rec_ohne_aber_7mnq: await f(SLW_RC, SLW_RC, P('Apex Trader', 'MNQZ6', 7, { wd_recoverer: true, wd_sl: OHNE_RC }), 0),",
        "    apex_rec_ohne_aus_wd_zeit: await f(SLW_RC, SLW_RC, P('Apex Trader', 'MNQZ6', 4, { wd_recoverer: true, wd_sl: OHNE_WD }), 0),",
        "    apex_rec_mit_sl: await f(SLW_RC, SLW_RC, P('Apex Trader', 'MNQZ6', 7, { wd_recoverer: true, wd_sl: SL }), 2800),",
        "    apex_normal_ohne_sl: await f(SLW_RC, SLW_RC, P('Apex Trader', 'MNQZ6', 3, { wd_recoverer: false, wd_sl: { ohne: true, regel: 'sl_wuerfel', grund: 'gewürfelt: ohne SL' } }), 0),",
        "    lucid_ausgl_kein_wuerfel: await f(SLW_RC, SLW_RC, P('Lucid Trading', 'NQZ6', 1, { wd_ausgleich: true, wd_sl: { ohne: true, regel: 'sl_wuerfel', grund: 'Ausgleich — kein Würfel' } }), 0),",
        "    live_rec: await f(SLW_RC, SLW_RC, P('Apex Trader', 'MNQZ6', 7, { wd_recoverer: true, wd_sl: KEINW }, 'k6'), 0),",
        "    tradeify_ausgl_ohne_wd_zeit: await f(SLW_RC, SLW_RC, P('Tradeify', 'NQZ6', 1, { wd_ausgleich: true, wd_sl: OHNE_WD }), 0),",
        "    tradeify_ausgl_ohne_rc_3mnq: await f(SLW_RC, SLW_RC, P('Tradeify', 'MNQZ6', 3, { wd_ausgleich: true, wd_sl: OHNE_RC }), 0),",
        "    tradeify_normal_ohne: await f(SLW_RC, SLW_RC, P('Tradeify', 'MNQZ6', 3, { wd_sl: OHNE_WD }), 0),",
        "    tradeify_live_ausgl: await f(SLW_RC, SLW_RC, P('Tradeify', 'NQZ6', 1, { wd_ausgleich: true, wd_sl: KEINW }, 'k5'), 0),",
        "    ftmo_rec: await f(SLW_RC, SLW_RC, P('FTMO Futures', 'MNQZ6', 3, { wd_ausgleich: true, wd_sl: OHNE_RC }), 0),",
        "    alt_tab_db_an: await f(SLW_T, SLW_RC, P('Apex Trader', 'MNQZ6', 7, { wd_recoverer: true, wd_sl: KEINW }), 0),",
        "    alt_tab_db_aus: await f(SLW_T, SLW_T, P('Apex Trader', 'MNQZ6', 7, { wd_recoverer: true, wd_sl: KEINW }), 0),",
        "    alt_tab_normal_wd: await f(SLW_T, SLW_RC, P('Apex Trader', 'MNQZ6', 3, { wd_recoverer: false, wd_sl: { ohne: true, regel: 'sl_wuerfel', grund: 'gewürfelt: ohne SL' } }), 0),",
        "    kein_tab_stand: await f(null, SLW_RC, P('Lucid Trading', 'NQZ6', 1, { wd_ausgleich: true, wd_sl: RUECK }), 0) };",
        "  _dbFehler = true; aus.pf.lesefehler = await f(SLW_T, SLW_RC, P('Apex Trader', 'MNQZ6', 7, { wd_recoverer: true, wd_sl: KEINW }), 0);",
        "  print(JSON.stringify(aus));",
        "})().catch(e => print(JSON.stringify({ fehler: String(e) })));"])
    mod_test = "let ok = true, fehler = ''; try{ checkModuleSyntax(read(arguments[0])) }catch(e){ ok = false; fehler = String(e) } print(JSON.stringify({ ok, fehler }));"
    with tempfile.TemporaryDirectory() as tmp:
        p_mod, p_chk, p_js = (os.path.join(tmp, n) for n in ("modul.js", "check.js", "test.js"))
        open(p_mod, "w", encoding="utf-8").write(modul)
        open(p_chk, "w", encoding="utf-8").write(mod_test)
        open(p_js, "w", encoding="utf-8").write(js)
        r1 = subprocess.run([JSC, p_chk, "--", p_mod], capture_output=True, text=True, timeout=120)
        r2 = subprocess.run([JSC, p_js], capture_output=True, text=True, timeout=60)
    try:
        s1 = json.loads(r1.stdout.strip().splitlines()[-1])
    except Exception:
        s1 = {"ok": False, "fehler": (r1.stdout + r1.stderr)[-300:]}
    check(s1.get("ok") is True, "(9) prophos.html: das Modul-Script besteht die Syntaxprüfung (jsc checkModuleSyntax)" + ("" if s1.get("ok") else f" — {s1.get('fehler')}"))
    try:
        aus = json.loads(r2.stdout.strip().splitlines()[-1])
    except Exception:
        aus = None
    if not aus or aus.get("fehler"):
        check(False, "(9) jsc-Lauf: " + (str((aus or {}).get("fehler")) + " " + r2.stdout + r2.stderr)[-500:])
    else:
        py = [A.wd_plan_mnq_aeq({"master_symbol": sy, "master_contracts": kt}) for sy, kt, _s in MNQ_FAELLE if not isinstance(kt, bool)]
        check(aus["mnq"] == py, f"(9) wdPlanMnqAeq (Tab) = wd_plan_mnq_aeq (Railway) in {len(py)} Fällen {[(a, b) for a, b in zip(aus['mnq'], py) if a != b]}")
        check(aus["rcS"] == [True, None, None, None, None], "(9) wdRcSchutz: Eintrag nur als Objekt mit gültigem vor_liq")
        check(aus["ist"] == [True, True, False, False, False], "(9) wdPlanIstRecovery: Ausgleich-/Recoverer-Marke, normaler WD nicht")
        check(aus["bleibt"] == [True, True, False, False, False, False, False, False, True, False, False, False, True],
              f"(9) wdRcSlBleibt: bleibt = Liq-Schutz-SL, „ohne“ als Recovery unter 5 MNQ, Rückfall-Marke; zurück an Railway = Würfel, „kein Würfel“, „ohne“ aus WD-Zeit, "
              f"„ohne“ bei jetzt ≥ 5 MNQ / NQ / unbekanntem Symbol {aus['bleibt']}")
        R_G = "Rückfall ohne Würfel"
        check(aus["rueck"] == [R_G, None, None, None, None, R_G, None], f"(9) wdSlwRueckfall: bei Würfel aus NUR der Recovery-Plan mit eingerichtetem Eintrag bekommt die Marke {aus['rueck']}")
        check(aus["marke"] == {"ohne": True, "stufe": None, "pct": None, "usd": None, "puffer": None, "balance": None, "liq_balance": None, "regel": "sl_wuerfel", "grund": A.WD_SL_RUECKFALL_GRUND},
              "(9) Rückfall-Marke des Tabs = genau die Form, die wd_sl_nach_tick sucht")
        pf = aus["pf"]
        zu = [k for k in ("apex_rec_kein_wuerfel", "apex_rec_rueckfall", "apex_rec_ohne_aber_7mnq", "apex_rec_ohne_aus_wd_zeit", "lucid_ausgl_kein_wuerfel", "tradeify_ausgl_ohne_wd_zeit",
                          "ftmo_rec", "alt_tab_db_an", "kein_tab_stand",
                          # TL4-F (02.12.2026): Live-Konten stehen jetzt unter derselben Recovery-Pflicht (Finn: …2403 bleibt Winning Days, Konstrukt F4)
                          "live_rec", "tradeify_live_ausgl") if pf[k][0] is not False]
        auf = [k for k in ("apex_rec_ohne_entscheid", "apex_rec_mit_sl", "apex_normal_ohne_sl", "tradeify_ausgl_ohne_rc_3mnq", "tradeify_normal_ohne",
                           "alt_tab_db_aus", "alt_tab_normal_wd") if pf[k][0] is not True]
        check(not zu, f"(9) wdSlFestPflicht SPERRT: Recovery-Trade ohne SL mit „kein Würfel“ / Rückfall-Marke / „ohne“ bei ≥ 5 MNQ / „ohne“ aus der Zeit als normaler WD; fester SL; alter Tab-Stand {zu}")
        check(not auf, f"(9) wdSlFestPflicht LÄSST DURCH: Railway-Entscheid „ohne“ als Recovery unter 5 MNQ, Plan mit SL, normaler WD ohne SL, Live-Konto, Eintrag nicht eingerichtet {auf}")
        check(pf["alt_tab_db_an"][1] == 1 and pf["alt_tab_db_aus"][1] == 1 and pf["alt_tab_normal_wd"][1] == 0 and pf["apex_rec_kein_wuerfel"][1] == 0,
              "(9) alter Tab-Stand (kennt den Eintrag nicht): EINE frische Abfrage je Recovery-Start ohne SL — nie für einen normalen WD, nie wenn der Tab den Eintrag kennt")
        check(pf["lesefehler"][0] is False and pf["lesefehler"][2] is True, "(9) frisches Nachlesen scheitert → nicht senden, erneuter Versuch erlaubt (retry)")

# SQL-Datei
sql = open(os.path.join(W, "sql", "2026-12-01_ls2_recovery_liq_schutz.sql"), encoding="utf-8").read()
code = "\n".join(z for z in sql.splitlines() if not z.lstrip().startswith("--"))
check("'{liq_schutz_recovery}', '{\"vor_liq\": [200, 500], \"ohne_ab_plus\": 7500, \"immer_ab_mnq\": 5}'::jsonb" in code
      and "coalesce(jsonb_typeof(sl_wuerfel->'liq_schutz_recovery'), 'null') <> 'object'" in code and A.wd_sl_schutz_rc_cfg(json.loads('{"vor_liq": [200, 500], "ohne_ab_plus": 7500, "immer_ab_mnq": 5}')) == RC,
      "(9) SQL Schritt 1: Eintrag liq_schutz_recovery {200–500, 7.500, 5 MNQ} nur wenn noch kein Objekt da ist (idempotent, Hand-Wert bleibt)")
check(all(t in code for t in ("begin;", "commit;", "p.status = 'planned'", "p.start_um_gestartet_at is null and p.started_at is null and p.orbit_gesendet_at is null",
                              "p.hand_werte_at is null", "(p.mt5_baseline->>'sl_lauf_at') is null", "p.notes like 'Winning-Day-Farmer%'", "p.start_um >= now() + interval '5 minutes'",
                              "a.echtgeld is not true", "(p.mt5_baseline->>'wd_recoverer') = 'true' or (p.mt5_baseline->>'wd_ausgleich') = 'true'", "master_sl = null",
                              "<> 'Rückfall ohne Würfel'", "(p.mt5_baseline->'wd_sl'->>'recovery') = 'true'", "jsonb_typeof(r.sl_wuerfel->'liq_schutz_recovery') = 'object'"))
      and "'grund', '" + A.WD_SL_RUECKFALL_GRUND + "'" in code and "vor_ls2" in code,
      "(9) SQL Schritt 2: schon geplante Recovery-Trades (nicht Live, nicht geclaimt, keine Sperr-Marke, keine Hand-Werte, Start ≥ 5 min) zurück auf die Rückfall-Marke, eine Transaktion, idempotent")
check(all(t in sql for t in ("R1", "R2", "R3", "R4", "Topstep Express", "ab 5 einschließlich")), "(9) SQL-Kommentar nennt die Lesarten R1–R4 und die Express-Entscheidung zum Korrigieren")

print("\n" + ("ALLE GRÜN" if not fehler else f"{len(fehler)} FEHLER"))
sys.exit(1 if fehler else 0)
