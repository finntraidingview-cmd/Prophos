#!/usr/bin/env python3
"""Selbsttest LS1 „Liq-Schutz je Firma“ (Finn 01.12.2026, Tradeify-Winning-Days: Konto mit Payout immer SL; ohne Payout über 7.500 $ Plus ohne SL; sonst SL —
SL so, dass die Balance im Verlustfall 200–500 $ über der Liquidation landet; zu wenig Abstand → kein Trade).

Prüft die REIN RECHNENDEN Teile aus app.py ohne Netz/DB (Muster selftest_ts2_topstep_pump.py) und die Einbau-Anker. Platzhalter-Konten.

Aufruf:  python3 tools/selftest_ls1_liq_schutz.py"""
import hashlib
import json
import math
import os
import random
import re
import sys
import time
from datetime import datetime, timezone, timedelta

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = open(os.environ.get("SELFTEST_APP") or os.path.join(W, "app.py"), encoding="utf-8").read()
html = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
fehler = []


def check(bed, text):
    print(("✓ " if bed else "✗ ") + text)
    if not bed:
        fehler.append(text)


ns = {"re": re, "datetime": datetime, "timezone": timezone, "timedelta": timedelta, "random": random, "hashlib": hashlib, "math": math, "json": json, "time": time}


def quelle(name):
    m = re.search(r"^def " + re.escape(name) + r"\(.*?(?=^\S)", app, re.S | re.M) or re.search(r"^" + re.escape(name) + r"\s*=.*?(?=^\S)", app, re.S | re.M)
    if not m:
        raise LookupError(name)
    return m.group(0)


def lade(name):
    src = quelle(name)
    for _ in range(60):
        try:
            exec(src, ns)
            return
        except NameError as e:
            lade(str(e).split("'")[1])


def ruf(fn, *a, **k):
    for _ in range(200):
        try:
            if fn not in ns:
                lade(fn)
            return ns[fn](*a, **k)
        except NameError as e:
            lade(str(e).split("'")[1])
    raise RuntimeError(fn)


class Fest:
    """Zufallsquelle mit festem Wert (0 → unteres, 1 → oberes Ende von vor_liq)."""
    def __init__(self, v):
        self.v = v

    def random(self):
        return self.v


CFG = ruf("wd_sl_schutz_cfg", {"tradeify": {"vor_liq": [200, 500], "ohne_ab_plus": 7500}, "kaputt": {"vor_liq": [500, 200]}, "leer": {}})
check(CFG == {"tradeify": {"vor_liq": [200.0, 500.0], "ohne_ab_plus": 7500.0}}, "Einstellung: nur gültige Einträge (von ≤ bis), Tradeify 200–500 / 7.500")
C = CFG["tradeify"]

# Tradeify WD 150k: Liq 150.100. Puffer = Balance − 150.100, Plus = Balance − 150.000
def s(bal, pn, v=0.5):
    return ruf("wd_sl_schutz", C, bal - 150100.0, bal, 150100.0, bal - 150000.0, pn, rnd=Fest(v))


w = s(153000.0, 0, 0.0)
check(w["ohne"] is False and w["usd"] == 2700 and 153000 - w["usd"] == 150300, f"≤ 7.500 Plus, kein Payout: SL {w.get('usd')} → Balance landet bei 150.300 (200 über Liq)")
w = s(153000.0, 0, 1.0)
check(w["usd"] == 2400 and 153000 - w["usd"] == 150600, f"… oberes Ende: SL {w.get('usd')} → 150.600 (500 über Liq)")
ok = True
for i in range(300):
    bal = 150800.0 + i * 37
    w = ruf("wd_sl_schutz", C, bal - 150100.0, bal, 150100.0, bal - 150000.0, 1, rnd=random.Random(i))
    lande = bal - (w.get("usd") or 0)
    if w.get("sperre") or w.get("ohne") or not (150300 - 1 <= lande <= 150600 + 1):
        ok = False
        break
check(ok, "Konto mit Payout, Balance 150.800–161.900: immer SL, Landung immer 200–500 $ über der Liq")
w = s(160000.0, 0)
check(w["ohne"] is True and not w.get("sperre") and w.get("usd") is None, "ohne Payout, 10.000 Plus (> 7.500): ohne SL")
w = s(157500.0, 0)
check(w["ohne"] is False and w["usd"] > 0, "ohne Payout, genau 7.500 Plus: SL (Schwelle ist „mehr als“)")
w = s(160000.0, 3)
check(w["ohne"] is False and 150300 <= 160000 - w["usd"] <= 150600, "MIT Payout, 10.000 Plus: trotzdem SL, Landung 200–500 über Liq")
w = s(160000.0, None)
check(w["ohne"] is False and w["usd"] > 0, "Payouts nicht lesbar (None): wie „hatte Payout“ → SL")
w = s(150500.0, 1)
check(w.get("sperre") is True and w.get("sperre_art") == "puffer" and w.get("usd") is None, f"nur 400 $ bis zur Liq: kein Trade ({w.get('grund')})")
w = ruf("wd_sl_schutz", C, None, 153000.0, None, 3000.0, 1)
check(w.get("sperre") is True and w.get("sperre_art") == "daten", "Puffer unbekannt: Sperre (Daten) — kein Plan ohne belegten Abstand")
w = ruf("wd_sl_schutz", C, 5000.0, 155100.0, 150100.0, None, 0)
check(w["ohne"] is False, "Plus unbekannt (Kontogröße fehlt): SL")

# fail-closed im Plan-Weg
zu = ruf("wd_sl_schutz_fuer_plan", C, {}, {"id": "k1", "firm": "Tradeify", "tv_balance": 153000}, [{"x": 1}], None)
check(zu.get("sperre") is True and zu.get("sperre_art") == "daten", "frühere Trades nicht lesbar → Sperre (Daten)")
zu = ruf("wd_sl_schutz_fuer_plan", C, {}, None, [{"x": 1}], [])
check(zu.get("sperre") is True, "Konto nicht lesbar → Sperre")
zu = ruf("wd_sl_schutz_fuer_plan", C, {}, {"id": "k1", "firm": "Tradeify", "tv_balance": 153000}, [], [])
check(zu.get("sperre") is True, "liq_regeln nicht geladen → Sperre")
zu = ruf("wd_sl_schutz_fuer_plan", C, {}, {"id": "k1", "firm": "Tradeify", "tv_balance": None}, [{"x": 1}], [])
check(zu.get("sperre") is True, "keine Balance → Sperre")

# ganzer Weg mit der echten Liq-Regel (Tradeify winning_days: Boden Kontogröße + 100)
LIQ = [{"id": 7, "firma": "Tradeify", "kontotyp": "winning_days", "groesse": None, "art": "boden", "betrag_usd": None, "lock_ueber_start_usd": 100, "stufen": None,
        "wie_kontotyp": None, "maxdd_art": "eod_trailing", "maxdd_lock_ueber_groesse_usd": 100, "maxdd_usd": None, "dll_schutz": None}]
try:
    # der ganze Weg braucht hf_wd_master_verlust samt Liq-Rechnung — dafür das echte Modul (Muster selftest_ft2_ftmo_wd.py), ohne Netz
    sys.path.insert(0, W)
    os.environ.setdefault("PROPHOS_FRONTEND", "1")
    os.environ["SUPABASE_SERVICE_KEY"] = ""
    import app as A   # noqa: E402
    ruf = lambda fn, *a, **k: getattr(A, fn)(*a, **k)   # noqa: E731
    acc = {"id": "k1", "name": "150k TDFY-TEST-1", "firm": "Tradeify", "account_type": "winning_days", "starting_balance": 150000, "account_size": 150000,
           "tv_balance": 154000.0, "tv_balance_at": "2026-12-01T00:00:00Z", "payouts_n": 2}
    w = ruf("wd_sl_schutz_fuer_plan", C, {"master_account_id": "k1", "master_firm": "Tradeify", "start_um": "2026-12-01T08:00:00Z"}, acc, LIQ, [], Fest(0.0))
    check(w.get("ohne") is False and w.get("usd") == 3700 and w.get("liq_balance") == 150100.0,
          f"ganzer Weg: Balance 154.000, Liq {w.get('liq_balance')}, SL {w.get('usd')} → Landung 150.300")
    w = ruf("wd_sl_schutz_fuer_plan", C, {"master_account_id": "k1", "master_firm": "Tradeify", "start_um": "2026-12-01T08:00:00Z"}, dict(acc, tv_balance=162000.0, payouts_n=0), LIQ, [])
    check(w.get("ohne") is True and not w.get("sperre"), "ganzer Weg: 12.000 Plus ohne Payout → ohne SL")
except Exception as e:   # pragma: no cover
    check(False, f"ganzer Weg nicht rechenbar: {type(e).__name__}: {e}")

check(ruf("fdp_wd_schluessel", "Tradeify", 150000) == "tradeify" and ruf("fdp_wd_schluessel", "Tradeify CFD", 100000) != "tradeify", "Schlüssel: Tradeify ja, Tradeify CFD nein")

# Einbau-Anker
check(app.count("wd_sl_schutz_fuer_plan(wd_sl_fest_schluessel(") >= 2, "eingebaut in POST /admin/wd-plaene und im Nachwürfel-Takt")
check(app.index("elif sl_schutz and wd_sl_fest_schluessel(sl_schutz") < app.index("elif sl_regel and (wd_ist_recoverer_plan(body)"), "POST: Liq-Schutz VOR Ausgleich/Würfel")
check("mit_fest=bool(sl_fest or sl_schutz)" in app, "POST: Kontext (Konten/Liq/Trades) lädt auch nur für den Liq-Schutz")
check('a["payouts_n"] = pn[' in app, "Konten tragen payouts_n (transactions + pending_payouts)")
check("neu.liq_schutz = altS" in html, "Frontend: Speichern des Zufalls-SL nimmt liq_schutz mit")
check("w.regel === 'liq_schutz' && w.ohne === true && w.sperre !== true" in html, "Frontend: WD ohne SL startet bei Liq-Schutz-Firma nur mit Railway-Entscheid")
try:
    compile(app, "app.py", "exec")
    check(True, "app.py übersetzt ohne Syntaxfehler")
except SyntaxError as e:
    check(False, f"app.py Syntaxfehler Zeile {e.lineno}: {e.msg}")

print("\n" + ("ALLE GRÜN" if not fehler else f"{len(fehler)} FEHLER"))
sys.exit(1 if fehler else 0)
