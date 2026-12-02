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


# SL2 (02.12.2026): reine Grund-Notiz am Plan (wd_sl.nach_grund, Rückfall bleibt, kein SL) zählt hier nicht als „geschrieben“ — eigener Test selftest_sl2_*
_sl2_nur_grund = lambda upd: (set(upd) == {'mt5_baseline'} and isinstance((upd['mt5_baseline'] or {}).get('wd_sl'), dict)
                              and upd['mt5_baseline']['wd_sl'].get('nach_grund') and upd['mt5_baseline']['wd_sl'].get('grund') == 'Rückfall ohne Würfel')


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
# LS1b Befund 3: Balance BEKANNT, aber nicht über der Liq → „puffer“ (heute kein Trade), nicht „daten“
w = ruf("wd_sl_schutz", C, 0.0, 150100.0, 150100.0, 100.0, 1, grund="Balance 150100.00 $ liegt nicht über der Liq 150100.00 $")
check(w.get("sperre") is True and w.get("sperre_art") == "puffer" and "liegt nicht über der Liq" in w.get("grund", "") and "nicht lesbar" not in w.get("grund", ""),
      f"Puffer 0 (Balance = Liq): Sperre puffer mit ehrlichem Grund ({w.get('grund')})")
w = ruf("wd_sl_schutz", C, -50.0, 150050.0, 150100.0, 50.0, 0)
check(w.get("sperre") is True and w.get("sperre_art") == "puffer", "Puffer negativ: Sperre puffer")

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
           "tv_balance": 154000.0, "tv_balance_at": "2026-12-01T00:00:00Z", "payouts_n": 2, "payout_zuletzt": "2026-11-20T06:52:13+00:00"}
    w = ruf("wd_sl_schutz_fuer_plan", C, {"master_account_id": "k1", "master_firm": "Tradeify", "start_um": "2026-12-01T08:00:00Z"}, acc, LIQ, [], Fest(0.0))
    check(w.get("ohne") is False and w.get("usd") == 3700 and w.get("liq_balance") == 150100.0,
          f"ganzer Weg: Balance 154.000, Liq {w.get('liq_balance')}, SL {w.get('usd')} → Landung 150.300")
    w = ruf("wd_sl_schutz_fuer_plan", C, {"master_account_id": "k1", "master_firm": "Tradeify", "start_um": "2026-12-01T08:00:00Z"}, dict(acc, tv_balance=162000.0, payouts_n=0), LIQ, [])
    check(w.get("ohne") is True and not w.get("sperre"), "ganzer Weg: 12.000 Plus ohne Payout → ohne SL")

    # ══ LS1b (Prüfer-Befunde, Finn 01.12.2026) ═══════════════════════════════════════════════════════════════════════════════════════════════════════════
    PLAN = {"master_account_id": "k1", "master_firm": "Tradeify", "start_um": "2026-11-23T12:00:00Z"}
    # Befund 1a — Balance VOR dem Payout. Fall …5764 (Platzhalter-Konto): letzter Trade 11.11. mit Schluss-Balance 155.955,08, Anfrage 17.11., approved 20.11.,
    # erhalten 21.11. 11:27 UTC, echte Balance am Start 152.977,54 → mit 155.955 wäre der SL 5.355–5.655 $ bei echten 2.877 $ bis zur Liq
    st = A.wd_sl_payout_stand(["k1", "k2"], [{"account_id": "k1", "created_at": "2026-11-21T11:27:30.026537+00:00", "occurred_at": "2026-11-21"}],
                              [{"account_id": "k1", "status": "received", "created_at": "2026-11-17T19:19:19.779972+00:00", "updated_at": "2026-11-21T11:27:29.946459+00:00",
                                "approved_at": "2026-11-20T06:52:13.459998+00:00", "requested_at": "2026-11-17", "received_at": "2026-11-21"}])
    check(st["k1"]["n"] == 1 and A._ap_ts(st["k1"]["zuletzt"]) == A._ap_ts("2026-11-21T11:27:30.026537+00:00") and st["k2"] == {"n": 0, "zuletzt": None},
          f"Payout-Stand: 1 Payout, jüngstes Ereignis = Buchung 21.11. 11:27 UTC ({st['k1']['zuletzt']}); Konto ohne Payout: 0 / None")
    FRUEH = [{"master_account_id": "k1", "ended_at": "2026-11-11T03:27:51+00:00", "started_at": "2026-11-11T02:43:42+00:00", "bal_end": 155955.08, "bal_start": 155683.84}]
    alt = dict(acc, tv_balance=155955.08, tv_balance_at="2026-11-11T03:28:10+00:00", payouts_n=1, payout_zuletzt=st["k1"]["zuletzt"])
    w = ruf("wd_sl_schutz_fuer_plan", C, PLAN, alt, LIQ, FRUEH, Fest(0.0))
    check(w.get("sperre") is True and w.get("sperre_art") == "daten" and w.get("usd") is None and "vor dem letzten Payout" in w.get("grund", ""),
          f"Balance (Lesung 11.11.) älter als der Payout (21.11.) → Sperre daten, kein SL aus 155.955 ({w.get('grund')})")
    w = ruf("wd_sl_schutz_fuer_plan", C, PLAN, dict(alt, tv_balance_at="2026-11-10T00:00:00+00:00"), LIQ, FRUEH, Fest(0.0))
    check(w.get("sperre") is True and w.get("sperre_art") == "daten" and "Payout" in w.get("grund", ""),
          "Rückfall auf die Schluss-Balance des letzten Trades (Ende 11.11.) vor dem Payout → Sperre daten")
    frisch = dict(alt, tv_balance=152977.54, tv_balance_at="2026-11-21T13:00:00+00:00")
    for v, soll in ((0.0, 150300.0), (1.0, 150600.0)):
        w = ruf("wd_sl_schutz_fuer_plan", C, PLAN, frisch, LIQ, FRUEH, Fest(v))
        check(w.get("ohne") is False and not w.get("sperre") and abs(152977.54 - w["usd"] - soll) <= 1.0,
              f"FRISCHE Lesung nach dem Payout (152.977,54) gibt frei: SL {w.get('usd')} $ → Landung {152977.54 - (w.get('usd') or 0):.2f} (Liq 150.100)")
    nach = FRUEH + [{"master_account_id": "k1", "ended_at": "2026-11-23T13:56:25+00:00", "started_at": "2026-11-23T12:13:15+00:00", "bal_end": 154579.78, "bal_start": 152977.54}]
    w = ruf("wd_sl_schutz_fuer_plan", C, dict(PLAN, start_um="2026-11-24T05:00:00Z"), dict(alt, tv_balance_at="2026-11-11T03:28:10+00:00"), LIQ, nach, Fest(0.0))
    check(w.get("ohne") is False and w.get("balance") == 154579.78, "Trade NACH dem Payout beendet: seine Schluss-Balance (154.579,78) zählt → SL")
    w = ruf("wd_sl_schutz_fuer_plan", C, PLAN, dict(frisch, tv_balance_at=st["k1"]["zuletzt"]), LIQ, FRUEH, Fest(0.0))
    check(w.get("sperre") is True, "Lesung genau zum Payout-Zeitpunkt zählt nicht (muss danach liegen)")
    ohne_key = {k: v for k, v in frisch.items() if k != "payout_zuletzt"}
    w = ruf("wd_sl_schutz_fuer_plan", C, PLAN, ohne_key, LIQ, FRUEH, Fest(0.0))
    check(w.get("sperre") is True and w.get("sperre_art") == "daten" and "Payouts nicht lesbar" in w.get("grund", ""), "Payout-Stand nicht lesbar (Schlüssel fehlt) → Sperre daten")
    w = ruf("wd_sl_schutz_fuer_plan", C, PLAN, dict(frisch, payouts_n=0, payout_zuletzt=None, tv_balance_at="2026-11-01T00:00:00+00:00", tv_balance=153000.0), LIQ, [], Fest(0.0))
    check(w.get("ohne") is False and w.get("usd") == 2700, "kein Payout je (payout_zuletzt None): alte Lesung genügt wie bisher")
    # offene Anfrage (status pending) zählt auch — die Firma bucht irgendwann zwischen Anfrage und Auszahlung ab
    st2 = A.wd_sl_payout_stand(["k1"], [], [{"account_id": "k1", "status": "pending", "created_at": "2026-11-17T19:19:19+00:00", "updated_at": "2026-11-17T19:19:19+00:00",
                                           "approved_at": None, "requested_at": "2026-11-17", "received_at": None}])
    check(st2["k1"]["n"] == 0 and A._ap_ts(st2["k1"]["zuletzt"]) == A._ap_ts("2026-11-17T19:19:19+00:00"), "offene Anfrage: zählt nicht als Payout (n 0), aber als Ereignis")
    # reine Datumsfelder: Datum der Ortszeit (Dubai) = Folgetag in UTC → trägt nichts Späteres; sicher späteres Datum → Tagesende UTC
    st3 = A.wd_sl_payout_stand(["k1"], [], [{"account_id": "k1", "status": "pending", "created_at": "2026-11-09T23:03:41+00:00", "updated_at": None, "approved_at": None,
                                           "requested_at": "2026-11-10", "received_at": None}])
    check(A._ap_ts(st3["k1"]["zuletzt"]) == A._ap_ts("2026-11-09T23:03:41+00:00"), "Datum 10.11. bei Eintrag 09.11. 23:03 UTC (Dubai schon 10.11.): der genaue Stempel gilt")
    st4 = A.wd_sl_payout_stand(["k1"], [{"account_id": "k1", "created_at": "2026-11-09T23:03:41+00:00", "occurred_at": "2026-11-14"}], [])
    check(A._ap_ts(st4["k1"]["zuletzt"]) == A._ap_ts("2026-11-15T00:00:00+00:00"), "vordatierte Buchung (14.11., Eintrag 09.11.): vorsichtig Tagesende 15.11. 00:00 UTC")
    st5 = A.wd_sl_payout_stand(["k1"], [{"account_id": "k1", "created_at": None, "occurred_at": "2026-11-14"}], [])
    check(A._ap_ts(st5["k1"]["zuletzt"]) == A._ap_ts("2026-11-15T00:00:00+00:00"), "Zeile ganz ohne genauen Stempel: Datum als Tagesende")
    check(A.wd_sl_balance_at(alt, FRUEH) == "2026-11-11T03:28:10+00:00" and A.wd_sl_balance_at(dict(alt, tv_balance_at=None), FRUEH) == "2026-11-11T03:27:51+00:00"
          and A.wd_sl_balance_at({"id": "k9"}, []) is None, "Zeitpunkt der Balance: tv_balance_at nach dem Trade, sonst dessen Ende, sonst unbekannt")

    # Befund 3 — ganzer Weg: Balance bekannt und nicht über der Liq → puffer
    w = ruf("wd_sl_schutz_fuer_plan", C, PLAN, dict(frisch, tv_balance=150050.0), LIQ, FRUEH, Fest(0.0))
    check(w.get("sperre") is True and w.get("sperre_art") == "puffer" and w.get("balance") == 150050.0 and w.get("liq_balance") == 150100.0
          and "liegt nicht über der Liq" in w.get("grund", "") and w["grund"].endswith("kein Trade"), f"ganzer Weg: Balance 150.050 ≤ Liq 150.100 → Sperre puffer ({w.get('grund')})")
    mv = A.hf_wd_master_verlust(LIQ, dict(frisch, tv_balance=150100.0), dict(PLAN, konto_typ="winning_days", winning_day=True), None, [])
    check(mv.get("unter_liq") is True and mv.get("liq") == 150100.0 and "usd" not in mv, "hf_wd_master_verlust meldet unter_liq + liq (usd weiter nicht gesetzt)")

    # Befund 2 — Tradeify Live (echtgeld): bis TL4 nie im Liq-Schutz, seit TL4 (Finn 02.12.2026: Live bleibt Winning Days) IM Liq-Schutz (Eintrag tradeify)
    live = {"id": "k5", "name": "150k TDFY-LIVE-1", "firm": "Tradeify", "account_type": "winning_days", "starting_balance": 0, "echtgeld": True, "tv_balance": 3642.0}
    check(A.wd_sl_schutz_konto(CFG, live) == C and A.wd_sl_schutz_konto(CFG, acc) == C and A.wd_sl_schutz_konto(CFG, dict(acc, firm="Tradeify CFD")) is None
          and A.wd_sl_schutz_konto({}, acc) is None and A.wd_sl_schutz_konto(None, acc) is None, "Liq-Schutz: Tradeify ja, Tradeify Live (echtgeld) seit TL4 ja, Tradeify CFD nein")
    # Befund 7 — nicht lesbar ≠ nicht eingerichtet
    check(A.wd_sl_schutz_unlesbar(None, acc) is True and A.wd_sl_schutz_unlesbar(None, live) is True and A.wd_sl_schutz_unlesbar(None, dict(acc, firm="Lucid")) is False
          and A.wd_sl_schutz_unlesbar({}, acc) is False and A.wd_sl_schutz_unlesbar(CFG, acc) is False, "Einstellung nicht lesbar: Tradeify (seit TL4 auch Live) wird ausgelassen")
    _sel = A.sb_select

    def _kaputt(*a, **k):
        raise RuntimeError("netz")
    A.sb_select = _kaputt
    A._wd_sl_schutz_cache.update(wert=None, at=0.0)
    check(A._wd_sl_schutz_lesen() is None, "_wd_sl_schutz_lesen: Lesefehler ohne Stand im Speicher → None (nicht {})")
    A._wd_sl_schutz_cache.update(wert=CFG, at=time.time())
    check(A._wd_sl_schutz_lesen() == CFG, "… mit frischem Stand im Speicher → dieser Stand")
    A._wd_sl_schutz_cache.update(wert=None, at=0.0)
    check(A._wd_sl_payouts(["k1"]) is None, "_wd_sl_payouts: Lesefehler → None (Konten ohne payout_zuletzt → Sperre)")

    # ── Nachwürfel-Takt mit Attrappen (kein Netz): Plan je Konto, Rückfall-Marke, Start in 1 h ──
    JETZT = datetime(2026, 11, 23, 8, 0, tzinfo=timezone.utc)
    KONTEN = {"k1": dict(alt), "k5": dict(live), "k6": dict(alt, id="k6", tv_balance=150050.0, tv_balance_at="2026-11-22T00:00:00+00:00")}
    for kk in KONTEN.values():
        kk.pop("payouts_n", None), kk.pop("payout_zuletzt", None)
    PP = [{"account_id": "k1", "status": "received", "created_at": "2026-11-17T19:19:19+00:00", "updated_at": "2026-11-21T11:27:29+00:00",
           "approved_at": "2026-11-20T06:52:13+00:00", "requested_at": "2026-11-17", "received_at": "2026-11-21"}]
    geschrieben = []

    def plan_zeile(pid, kid):
        return {"id": pid, "status": "planned", "notes": "Winning-Day-Farmer", "master_account_id": kid, "master_name": kid, "master_firm": "Tradeify",
                "start_um": "2026-11-23T09:00:00+00:00", "updated_at": "2026-11-23T07:00:00+00:00", "start_um_gestartet_at": None, "started_at": None,
                "orbit_gesendet_at": None, "mt5_baseline": {"wd_sl": {"ohne": True, "regel": "sl_wuerfel", "grund": "Rückfall ohne Würfel"}}}

    def _fake(tab, params=None):
        params = params or {}
        if tab == "trade_plans":
            return [plan_zeile("p-k1", "k1"), plan_zeile("p-k5", "k5"), plan_zeile("p-k6", "k6")]
        if tab == "accounts":
            check("echtgeld" in params.get("select", ""), "Takt: Konto-Abfrage liest echtgeld") if not _fake.gesehen else None
            _fake.gesehen = True
            return [dict(v) for v in KONTEN.values()]
        if tab == "transactions":
            return []
        if tab == "pending_payouts":
            check("status" not in params, "Takt: pending_payouts in JEDEM Status gelesen (kein Status-Filter)") if not _fake.pp else None
            _fake.pp = True
            return list(PP)
        return []
    _fake.gesehen = _fake.pp = False
    A.sb_select = _fake
    A.sb_update = lambda tab, filt, upd: ((None if _sl2_nur_grund(upd) else geschrieben.append((filt["id"], upd))) or [{"id": 1}])
    A._liq_regeln_laden = lambda: LIQ
    A._wd_fruehere_trades = lambda mids, streng=False: [dict(f) for f in FRUEH]
    A._wd_sl_wuerfel_lesen = lambda: (None, "aus")
    A._wd_sl_fest_lesen = lambda: {}
    A._wd_sl_schutz_lesen = lambda: CFG
    A._liq_verlauf_laden = lambda ids, streng=False: []   # TL4: Live-Verlauf ohne Netz
    erg = A.wd_sl_nach_tick(JETZT, Fest(0.0))
    ueb = {u["id"]: u["grund"] for u in erg.get("uebersprungen", [])}
    schr = dict((a.split(".")[1], b) for a, b in geschrieben)
    check("p-k1" in ueb and "vor dem letzten Payout" in ueb["p-k1"] and "p-k1" not in schr, f"Takt: Balance vor dem Payout → nichts geschrieben, nächster Takt ({ueb.get('p-k1')})")
    check("p-k5" not in schr and "p-k5" in ueb and "Balance" in ueb["p-k5"],
          f"Takt TL4: Tradeify Live im Liq-Schutz — ohne gelesene Balance (0-basiert) gesperrt, nichts geschrieben, nie ohne SL ({ueb.get('p-k5')})")
    u6 = schr.get("p-k6") or {}
    check(u6.get("start_claim_art") == "verbrauch" and "master_sl" not in u6 and u6.get("mt5_baseline", {}).get("wd_sl", {}).get("sperre_art") == "puffer",
          "Takt: Balance ≤ Liq → Plan verbraucht (kein Trade heute), kein master_sl")
    KONTEN["k1"].update(tv_balance=152977.54, tv_balance_at="2026-11-21T13:00:00+00:00")
    geschrieben.clear()
    erg = A.wd_sl_nach_tick(JETZT, Fest(0.0))
    schr = dict((a.split(".")[1], b) for a, b in geschrieben)
    u1 = schr.get("p-k1") or {}
    check(u1.get("master_sl") == 2677 and u1.get("mt5_baseline", {}).get("wd_sl", {}).get("regel") == "liq_schutz" and "start_claim_art" not in u1,
          f"Takt: nach frischer Lesung SL {u1.get('master_sl')} $ (152.977,54 − 150.100 − 200)")
    A._wd_sl_schutz_lesen = lambda: None
    A._wd_sl_wuerfel_lesen = lambda: ({"stufen": [{"anteil": 100, "von": None, "bis": None}]}, "an")   # Würfel an: ohne die Sperre fiele Tradeify hier hinein
    geschrieben.clear()
    try:
        erg = A.wd_sl_nach_tick(JETZT, Fest(0.0))
        ueb = {u["id"]: u["grund"] for u in erg.get("uebersprungen", [])}
        schr = dict((a.split(".")[1], b) for a, b in geschrieben)
        check("p-k1" in ueb and "nicht lesbar" in ueb["p-k1"] and "p-k1" not in schr and "p-k6" not in schr and "p-k5" in ueb and "p-k5" not in schr,
              "Takt: Einstellung nicht lesbar → Tradeify nicht gewürfelt (übersprungen), seit TL4 auch Tradeify Live (nie ohne SL)")
    except Exception as e:
        check(False, f"Takt mit unlesbarer Einstellung: {type(e).__name__}: {e}")

    # ── Balance-Takt: Payout-Ereignis für Liq-Schutz-Konten auf das strengere payout_zuletzt heben ──
    A._wd_sl_schutz_lesen = lambda: CFG

    def _fake2(tab, params=None):
        if tab == "accounts":
            return [{"id": "k5"}]          # echtgeld-Abfrage: nur k5 ist Live
        if tab == "pending_payouts":
            return list(PP) + [dict(PP[0], account_id="k5")]
        return []
    A.sb_select = _fake2
    basis = {"k1": A._ap_ts("2026-11-20T06:52:13+00:00"), "k5": A._ap_ts("2026-11-20T06:52:13+00:00")}
    neu = A._wd_sl_schutz_bal_payout([dict(KONTEN["k1"], id="k1"), dict(live), {"id": "k7", "name": "150k LUCID-1", "firm": "Lucid"}], dict(basis))
    check(neu["k1"] == A._ap_ts("2026-11-21T11:27:29+00:00") and neu["k5"] == A._ap_ts("2026-11-21T11:27:29+00:00") and "k7" not in neu,
          "Balance-Takt: Tradeify-Konto und seit TL4 auch Tradeify Live lesen nach dem jüngsten Ereignis (Erhalten 21.11.) nach, andere Firmen unverändert")
    A.sb_select = _kaputt
    check(A._wd_sl_schutz_bal_payout([dict(KONTEN["k1"], id="k1")], dict(basis)) == basis, "Balance-Takt: Lesefehler → Ereignisse unverändert (Takt wie bisher)")
    A._wd_sl_schutz_lesen = lambda: None
    check(A._wd_sl_schutz_bal_payout([dict(KONTEN["k1"], id="k1")], dict(basis)) == basis, "Balance-Takt: Einstellung nicht lesbar/nicht eingerichtet → unverändert")
    A.sb_select = _sel
except Exception as e:   # pragma: no cover
    import traceback
    traceback.print_exc()
    check(False, f"ganzer Weg nicht rechenbar: {type(e).__name__}: {e}")

check(ruf("fdp_wd_schluessel", "Tradeify", 150000) == "tradeify" and ruf("fdp_wd_schluessel", "Tradeify CFD", 100000) != "tradeify", "Schlüssel: Tradeify ja, Tradeify CFD nein")

# Einbau-Anker
check(app.count("wd_sl_schutz_fuer_plan(wd_sl_schutz_konto(") >= 2 and "wd_sl_schutz_fuer_plan(wd_sl_fest_schluessel(" not in app,
      "eingebaut in POST /admin/wd-plaene und im Nachwürfel-Takt — beide über wd_sl_schutz_konto (Tradeify Live ausgenommen)")
i_un, i_s, i_w = (app.index("elif sl_schutz is None and \"wd_sl_schutz_unlesbar\" in globals() and wd_sl_schutz_unlesbar(sl_schutz"),
                  app.index("elif sl_schutz and wd_sl_schutz_konto(sl_schutz"), app.index("elif sl_regel and (wd_ist_recoverer_plan(body)"))
check(i_un < i_s < i_w, "POST: Einstellung unlesbar → Tradeify übersprungen, dann Liq-Schutz, beides VOR Ausgleich/Würfel")
check("mit_fest=bool(sl_fest or sl_schutz)" in app, "POST: Kontext (Konten/Liq/Trades) lädt auch nur für den Liq-Schutz")
check('a["payouts_n"] = s["n"]' in app and 'a["payout_zuletzt"] = s["zuletzt"]' in app, "Konten tragen payouts_n + payout_zuletzt (transactions + pending_payouts)")
check('"id,user_id,name,firm,waiting_payout_since,account_type,echtgeld,deaktiviert_at"' in app and 'params = dict(params, select=params["select"] + ",echtgeld")' in app,
      "POST und SL-Kontext lesen accounts.echtgeld")
check(app.count("_ls1(") == 3 and '_ls1 = globals().get("_wd_sl_schutz_bal_payout")' in app, "Balance-Takt: Quelle (B) und (E) heben das Payout-Ereignis für Liq-Schutz-Konten — seit SL2 auch im Gruppen-Takt (B)")
check("neu.liq_schutz = altS" in html, "Frontend: Speichern des Zufalls-SL nimmt liq_schutz mit")
check("w.regel === 'liq_schutz' && w.ohne === true && w.sperre !== true" in html, "Frontend: WD ohne SL startet bei Liq-Schutz-Firma nur mit Railway-Entscheid")
# LS1b Frontend-Anker (kein Node auf diesem Mac — Verhalten im Browser prüfen)
i_f = html.index("  async function wdSlFestPflicht(plan, sl){")
fp = html[i_f:html.index("  window._wdSlFestPflicht = wdSlFestPflicht", i_f)]
check("const schutzAlt = firmen !== undefined && !(slwLokal.liq_schutz && typeof slwLokal.liq_schutz === 'object')" in fp and "if(firmen === undefined || schutzAlt){" in fp
      and "return { ok: false, retry: schutzAlt, grund:" in fp, "Frontend 5a: Tab-Stand ohne liq_schutz → frisch aus der DB, Lesefehler = nicht senden")
# TL4-F (02.12.2026, Finn: Tradeify Live …2403 bleibt Winning Days): Live fällt jetzt UNTER die Liq-Schutz-Pflicht — kein Freifahrtschein für echtgeld
check("kontoIstTradeifyLive(accL" not in fp and "accL.echtgeld" not in fp and "const rcS = istRc ? wdRcSchutz({ liq_schutz_recovery: rcRoh }) : null" in fp,
      "Frontend 2: Tradeify Live (echtgeld) fällt unter die Liq-Schutz-Pflicht (TL4-F)")
check("retry_ok: fp.retry === true, _nichtGesendet: true" in html, "Frontend 5a: nur das gescheiterte Nachlesen darf erneut starten, sonst retry_ok false wie bisher")
check("slBleibt = wdLiqSchutzBleibt((frB.mt5_baseline && typeof frB.mt5_baseline === 'object') ? frB.mt5_baseline.wd_sl : null, accAlt, plan.masterFirm)" in html and "if(slBleibt) delete marke.wd_sl" in html and "if(slBleibt) delete alt.upd.master_sl" in html
      and html.index("if(slBleibt) delete alt.upd.master_sl") < html.index(".update(Object.assign({}, alt.upd, { mt5_baseline: blNeu }))"),
      "Frontend 4: Ausgleich-/Recoverer-Nachzug lässt wd_sl und master_sl eines Liq-Schutz-Plans stehen")
check("!(wdSlG && typeof wdSlG === 'object' && wdSlG.regel === 'liq_schutz') && !(planWdSlUsd({ mt5_baseline: { wd_sl: wdSlG } }) > 0)) upd.master_sl = null" in html,
      "Frontend 4: Abgleich nimmt einem Liq-Schutz-Plan den master_sl nicht")
check("function wdLiqSchutzBleibt(wdSl, acc, firm){" in html and "if(wdSl && typeof wdSl === 'object' && wdSl.regel === 'liq_schutz') return true" in html
      and "if(!acc) return false" in html and "if(!acc || kontoIstTradeifyLive(acc, firm)) return false" not in html,
      "Frontend 4: wdLiqSchutzBleibt — Railway-Entscheid oder Firma im Liq-Schutz, Tradeify Live eingeschlossen (TL4-F)")
check("if(!regeln || (!schutzDa && !wdSlwRegelAn(regeln.sl_wuerfel) && !festDa)) return null" in html, "Frontend 6: Rückfall-Marke auch bei eingerichtetem Liq-Schutz (Würfel aus)")
check("text: 'ohne SL (Liq-Schutz)'" in html and "text: `SL ${de(usdS)} $ (Liq-Schutz)`" in html, "Frontend 8: Chip „SL x $ (Liq-Schutz)“ / „ohne SL (Liq-Schutz)“ mit Grund als Tooltip")
sql = open(os.path.join(W, "sql", "2026-12-01_ls1_tradeify_liq_schutz.sql"), encoding="utf-8").read()
code = "\n".join(z for z in sql.splitlines() if not z.lstrip().startswith("--"))
check("case when jsonb_typeof(sl_wuerfel->'liq_schutz') = 'object' then sl_wuerfel->'liq_schutz' else '{}'::jsonb end" in code and "coalesce(sl_wuerfel->'liq_schutz'" not in code,
      "SQL: liq_schutz JSON-null/kein Objekt → wie leer")
check(all(t in code for t in ("begin;", "commit;", "p.status = 'planned'", "p.start_um_gestartet_at is null and p.started_at is null and p.orbit_gesendet_at is null",
                              "a.echtgeld is not true", "a.firm not ilike '%cfd%'", "p.notes like 'Winning-Day-Farmer%'", "master_sl = null",
                              "<> 'liq_schutz'", "<> 'Rückfall ohne Würfel'", "p.start_um >= now() + interval '5 minutes'"))
      and "'grund', '" + A.WD_SL_RUECKFALL_GRUND + "'" in code, "SQL: schon geplante Tradeify-WDs (nicht CFD, nicht Live, nicht geclaimt) zurück auf die Rückfall-Marke, idempotent")
try:
    compile(app, "app.py", "exec")
    check(True, "app.py übersetzt ohne Syntaxfehler")
except SyntaxError as e:
    check(False, f"app.py Syntaxfehler Zeile {e.lineno}: {e.msg}")

print("\n" + ("ALLE GRÜN" if not fehler else f"{len(fehler)} FEHLER"))
sys.exit(1 if fehler else 0)
