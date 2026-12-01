#!/usr/bin/env python3
"""Selbsttest TL2 „Tradeify Live: Liquidation nur nach der Live-Regel, Konto bleibt Funded“ (Finn 01.12.2026, Radar → Abhaken: Jacob · Tradeify 150k …2403 ·
Elite Live stand mit „💀 geblowt“ da, Balance 3.926,38 $ — das Konto lebt).

Prüft die REIN RECHNENDEN Teile aus app.py ohne Netz/DB (Lader-Muster selftest_ls1_liq_schutz.py), die Einbau-Anker in app.py/prophos.html/SQL und den echten
Frontend-Code über macOS-jsc (wdlBlowStand, hedgeLiqAusRadarWert, hedgeLiqLevel, kontoLiveBleibtFunded) samt Modul-Syntaxprüfung. Platzhalter-Konten; die
Zahlen des Vorfalls (23,62 → 3.642,14 → 3.926,38 $) sind die echten.

Aufruf:  python3 tools/selftest_tl2_live_liq.py"""
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone, timedelta

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, W)
import tradeify_live as tl_mod   # noqa: E402 — das echte Modul (reine Rechnung)

app = open(os.environ.get("SELFTEST_APP") or os.path.join(W, "app.py"), encoding="utf-8").read()
html = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
SQL = open(os.path.join(W, "sql", "2026-12-01_tl2_live_konto_bleibt_funded.sql"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
fehler = []


def check(bed, text):
    print(("✓ " if bed else "✗ ") + text)
    if not bed:
        fehler.append(text)


try:
    compile(app, "app.py", "exec")
    check(True, "(0) app.py übersetzt (compile)")
except SyntaxError as e:
    check(False, f"(0) app.py übersetzt nicht: {e}")

ns = {"re": re, "datetime": datetime, "timezone": timezone, "timedelta": timedelta, "random": random, "hashlib": hashlib, "math": math, "json": json, "time": time,
      "tl_mod": tl_mod,
      # Firmen-Normalisierung ohne die große Tabelle _FIRM_RULES (mehrzeilige Konstante, nicht als Block ladbar) — hier gibt es nur „Tradeify“
      "_firm_norm": lambda f: str(f or "").strip()}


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
    for _ in range(300):
        try:
            if fn not in ns:
                lade(fn)
            return ns[fn](*a, **k)
        except NameError as e:
            lade(str(e).split("'")[1])
    raise RuntimeError(fn)


CFG = tl_mod.tl_cfg({"dd": 4500, "lock_eod": 4600, "lock_boden": 100})   # wie tl_regeln.tradeify (01.12.2026)
LIVE = {"id": "L1", "user_id": "U1", "name": "150k 2332403 → Funded · Elite Live", "firm": "Tradeify", "account_type": "winning_days", "echtgeld": True,
        "starting_balance": 0, "max_drawdown": 4500, "tv_balance": 3926.38}
NORMAL = {"id": "N1", "user_id": "U1", "name": "150k TDFYSL150 → Winning Days", "firm": "Tradeify", "account_type": "winning_days",
          "starting_balance": 0, "max_drawdown": 4500, "tv_balance": 153000.0}
P_A = {"id": "A", "master_account_id": "L1", "konto_typ": "funded", "route": "tvv2", "started_at": "2026-11-30T14:36:47.38+00:00",
       "ended_at": "2026-11-30T17:51:45.168+00:00", "bal_start": 23.62, "bal_end": 3642.14}
P_B = {"id": "B", "master_account_id": "L1", "konto_typ": "winning_days", "route": "tvv2", "started_at": "2026-12-01T08:18:34.823+00:00",
       "ended_at": "2026-12-01T10:05:11.807+00:00", "bal_start": 3642.14, "bal_end": 3926.38, "hedge_eur": 199.74, "winning_day": True}
VERLAUF = [P_A, P_B]
REGELN = [{"id": 1, "firma": "Tradeify", "kontotyp": "challenge", "groesse": None, "art": "fest", "betrag_usd": 4500, "maxdd_art": "eod_trailing"},
          {"id": 2, "firma": "Tradeify", "kontotyp": "funded", "groesse": None, "art": "fest", "betrag_usd": 4500, "maxdd_art": "eod_trailing", "maxdd_lock_ueber_groesse_usd": 100},
          {"id": 7, "firma": "Tradeify", "kontotyp": "winning_days", "groesse": None, "art": "boden", "lock_ueber_start_usd": 100, "maxdd_art": "eod_trailing",
           "maxdd_lock_ueber_groesse_usd": 100}]

# ── (1) Live-Regel: der Vorfall ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
check(ruf("tl_ist_live", LIVE) and ruf("tl_ist_live", dict(LIVE, account_type="funded")) and not ruf("tl_ist_live", NORMAL)
      and not ruf("tl_ist_live", dict(LIVE, firm="Tradeify CFD")) and not ruf("tl_ist_live", dict(LIVE, echtgeld="true")) and not ruf("tl_ist_live", None),
      "(1) tl_ist_live: echtgeld + Tradeify Futures, egal welche Kontoart; nie CFD, nie ohne echtes true")
check(ruf("tl_ist_konto", dict(LIVE, account_type="funded")) and not ruf("tl_ist_konto", LIVE), "(1) tl_ist_konto (Planer) verlangt weiter account_type funded")
lv_b = ruf("tl_live_liq", CFG, LIVE, 3642.14, VERLAUF, P_B)
check(lv_b["status"] == "ok" and lv_b["hoch"] == 3642.14 and lv_b["boden"] == -857.86 and lv_b["luft"] == 4500.0,
      f"(1) Trade vom 01.12. (Start 3.642,14 $): Boden −857,86 $ (Hoch 3.642,14 − 4.500), Luft 4.500 → {lv_b.get('boden')} / {lv_b.get('status')}")
lv_j = ruf("tl_live_liq", CFG, LIVE, 3926.38, VERLAUF)
check(lv_j["status"] == "ok" and lv_j["boden"] == -573.62 and lv_j["netto"] == 3926.38, f"(1) Stand jetzt 3.926,38 $: nicht geblowt, Boden −573,62 $ → {lv_j.get('boden')}")
check("Trailing-Boden" in lv_j["text"] and "150.100" not in lv_j["text"], "(1) Text nennt den Trailing-Boden, nie 150.100")
lv_a = ruf("tl_live_liq", CFG, LIVE, 23.62, VERLAUF, P_A)
check(lv_a["boden"] == -4476.38 and lv_a["status"] == "ok", f"(1) Trade vom 30.11. (Start 23,62 $): Boden −4.476,38 $ — spätere Pläne heben ihn nicht → {lv_a.get('boden')}")
cfg2 = tl_mod.tl_cfg({"dd": 4000, "lock_eod": 5000, "lock_boden": 250})
check(ruf("tl_live_liq", cfg2, LIVE, 3926.38, VERLAUF)["boden"] == -73.62 and ruf("tl_live_liq", cfg2, LIVE, 5100.0, VERLAUF)["boden"] == 250.0,
      "(1) Werte kommen aus der Einstellung (dd 4.000 → −73,62; Lock 5.000 → +250), nicht aus dem Code")
lv_abs = ruf("tl_live_liq", CFG, LIVE, 153926.38, VERLAUF)
check(lv_abs["netto"] == 3926.38 and lv_abs["boden"] == 149426.38 and lv_abs["status"] == "ok", "(1) absolut gelesene Balance (153.926,38): Boden in derselben Basis (149.426,38)")

# ── (2) Lock, geblowt, unbekannt ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
V_LOCK = VERLAUF + [{"id": "C", "master_account_id": "L1", "started_at": "2026-12-02T08:00:00+00:00", "ended_at": "2026-12-02T10:00:00+00:00", "bal_start": 3926.38, "bal_end": 4700.0}]
lk = ruf("tl_live_liq", CFG, LIVE, 4300.0, V_LOCK)
check(lk["boden"] == 100.0 and lk["status"] == "ok" and "fest" in lk["text"], f"(2) EOD-Hoch 4.700 ≥ 4.600 → Boden fest bei +100 $, 4.300 $ lebt → {lk.get('boden')}")
check(ruf("tl_live_liq", CFG, LIVE, 4600.0, VERLAUF)["boden"] == 100.0 and ruf("tl_live_liq", CFG, LIVE, 4599.99, VERLAUF)["boden"] == 99.99, "(2) Grenze: ab genau 4.600 fest, darunter trailing")
check(ruf("tl_live_liq", CFG, LIVE, 90.0, V_LOCK)["status"] == "geblowt" and ruf("tl_live_liq", CFG, LIVE, 100.0, V_LOCK)["status"] == "geblowt"
      and ruf("tl_live_liq", CFG, LIVE, 100.01, V_LOCK)["status"] == "ok", "(2) nach dem Lock: Balance ≤ 100 $ = geblowt, 100,01 $ lebt")
V_2K = [{"id": "D", "master_account_id": "L1", "started_at": "2026-11-20T08:00:00+00:00", "ended_at": "2026-11-20T10:00:00+00:00", "bal_start": 0.0, "bal_end": 2000.0}]
check(ruf("tl_live_liq", CFG, LIVE, -2600.0, V_2K)["status"] == "geblowt" and ruf("tl_live_liq", CFG, LIVE, -2400.0, V_2K)["status"] == "ok"
      and ruf("tl_live_liq", CFG, LIVE, -2400.0, V_2K)["boden"] == -2500.0, "(2) Trailing: Hoch 2.000 → Boden −2.500; −2.600 geblowt, −2.400 lebt (negative Balance ist echt)")
check(ruf("tl_live_liq", CFG, LIVE, -1990.74, [])["status"] == "ok" and ruf("tl_live_liq", CFG, LIVE, -1990.74, [])["boden"] == -4500.0, "(2) frisches Konto nach Verlust −1.990,74: Boden −4.500, lebt")
V_SPAET = [{"id": "E", "master_account_id": "L1", "started_at": "2026-11-25T08:00:00+00:00", "ended_at": "2026-11-25T10:00:00+00:00", "bal_start": 0.0, "bal_end": -1990.74},
           {"id": "F", "master_account_id": "L1", "started_at": "2026-11-27T08:00:00+00:00", "ended_at": "2026-11-27T10:00:00+00:00", "bal_start": -1990.74, "bal_end": 5000.0}]
alt = ruf("tl_live_liq", CFG, LIVE, 0.0, V_SPAET, V_SPAET[0])
check(alt["boden"] == -4500.0 and alt["status"] == "ok", "(2) alter Verlust-Trade wird durch ein späteres Hoch (Lock +100) nicht nachträglich „geblowt“")
for nm, lv in (("Verlauf nicht gelesen (None)", ruf("tl_live_liq", CFG, LIVE, 3926.38, None)), ("Balance fehlt", ruf("tl_live_liq", CFG, LIVE, None, VERLAUF)),
               ("Regel fehlt", ruf("tl_live_liq", None, LIVE, 3926.38, VERLAUF))):
    check(lv["status"] == "unbekannt" and lv["boden"] is None and lv.get("text"), f"(2) {nm} → Status unbekannt, kein Boden, nie geblowt")
check(ruf("tl_live_liq", CFG, LIVE, 3926.38, [dict(P_A, master_account_id="X9", bal_end=9000.0)])["boden"] == -573.62, "(2) Pläne fremder Konten zählen nicht")

# ── (3) Die Liq-Funktionen des Radars ────────────────────────────────────────────────────────────────────────────────────────────────────────
f = ruf("liq_regel_felder", REGELN, LIVE, P_B, 3642.14, 3642.14, 27153.5, "buy", 2.0, 2.0, live=lv_b)
check(f["liq_regel_balance"] == -857.86 and f["liq_boden_balance"] == -857.86 and f["liq_regel_art"] == "tradeify_live" and f["liq_regel_soft"] is False
      and f["liq_live"] == "ok", f"(3) liq_regel_felder Live: Liq −857,86 $ (nicht 150.100), Art tradeify_live → {f.get('liq_regel_balance')}")
check(f["liq_regel_level_nq"] == 26028.5, f"(3) … Level 27.153,50 − 4.500 $ ÷ (2 $ × 2 MNQ) = 26.028,50 → {f.get('liq_regel_level_nq')}")
f0 = ruf("liq_regel_felder", REGELN, LIVE, P_B, 3642.14, 3642.14, 27153.5, "buy", 2.0, 2.0)
check(f0["liq_regel_balance"] is None and f0["liq_regel_level_nq"] is None and f0["liq_boden_balance"] is None and f0["liq_live"] == "unbekannt"
      and "unbekannt" in f0["liq_regel_text"], "(3) liq_regel_felder Live OHNE Live-Boden: alles leer + Text (unbekannt), nie 150.100")
fn_ = ruf("liq_regel_felder", REGELN, NORMAL, {"id": "Q", "konto_typ": "winning_days"}, 153000.0, 153000.0, 27000.0, "buy", 2.0, 2.0)
check(fn_["liq_regel_balance"] == 150100.0 and fn_.get("liq_regel_art") == "boden" and "liq_live" not in fn_, f"(3) normales Tradeify 150k WD unverändert: 150.100 → {fn_.get('liq_regel_balance')}")
check(ruf("_lt_liq_balance", LIVE, P_B, 3642.14)[0] is None and ruf("_lt_liq_balance", LIVE, P_B, 3642.14, lv_b)[0] == -857.86, "(3) _lt_liq_balance Live: ohne Live-Boden None, mit −857,86")
check(ruf("_lt_liq_balance", NORMAL, {"id": "Q", "konto_typ": "winning_days"}, 153000.0)[0] == 150100.0, "(3) _lt_liq_balance normal: Kontogröße + 100 wie bisher")
l1 = ruf("_lt_liq", LIVE, P_B, 3642.14, 27153.5, "buy", 2.0, 2.0, live=lv_b)
check(l1["balance"] == -857.86 and l1["level"] == 26028.5 and l1["pl_usd"] == -4500.0, f"(3) _lt_liq Live: Level 26.028,50, −4.500 $ an der Liq → {l1}")
l1f = ruf("_lt_liq", dict(LIVE, account_type="funded"), dict(P_A, hedge_eur=0), 23.62, 27079.5, "buy", 20.0, 1.0, live=lv_a)
check(l1f["balance"] == -4476.38 and l1f["level"] == 26854.5, f"(3) _lt_liq Live als Funded-Plan: ebenfalls über den Boden (27.079,50 − 4.500 ÷ 20) → {l1f.get('level')}")
l0 = ruf("_lt_liq", LIVE, P_B, 3642.14, 27153.5, "buy", 2.0, 2.0)
check(l0["balance"] is None and l0["level"] is None, "(3) _lt_liq Live ohne Live-Boden: kein Level, keine Balance")
check(ruf("liq_konto_boden", REGELN[2], LIVE, 150000.0, None, None)[0] is None and ruf("liq_konto_boden", REGELN[2], NORMAL, 150000.0, None, None)[0] == 145500.0,
      "(3) liq_konto_boden: Live nie Größe − DD; normales Konto wie bisher 145.500")
check(ruf("wd_start_balance", P_B, {"balance_start": 0.0}, LIVE, None)[0] == 0.0 and ruf("wd_start_balance", P_B, {"balance_start": -1990.74}, LIVE, None)[0] == -1990.74
      and ruf("wd_start_balance", {"id": "Q"}, {"balance_start": 0.0}, NORMAL, None)[0] is None, "(3) Start-Balance 0 / negativ gilt bei Live (0-basiert), bei normalen Konten weiter nicht")
check(ruf("konto_basis_balance", LIVE) == 0.0 and ruf("konto_basis_balance", NORMAL) == 150000.0, "(3) Basis-Balance: Live 0 $, normal die Kontogröße")
mv = ruf("hf_wd_master_verlust", REGELN, LIVE, {"konto_typ": "winning_days"}, None, [])
check(set(mv) == {"grund"} and "Tradeify Live" in mv["grund"], "(3) hf_wd_master_verlust Live ohne Verlauf: nur Grund (unbekannt), kein „unter der Liq 150.100“")
# TL4 (02.12.2026): mit Verlauf am Konto rechnet der WD-Puffer nach der Live-Regel (selftest_tl4_live_wd)
ns["_tl_lesen"] = lambda: ({"dd": 4500, "lock_eod": 4600, "lock_boden": 100}, None)
ns["_liq_verlauf_fehler"] = {}
lade("tl_live_fuer")   # hf_wd_master_verlust_live fragt globals() — der Lader lädt sonst erst bei NameError
mvl = ruf("hf_wd_master_verlust", REGELN, dict(LIVE, _live_verlauf=VERLAUF), {"konto_typ": "winning_days", "master_account_id": "L1"}, None, [])
check(mvl.get("usd") == 4500.0 and mvl.get("liq") == -573.62, f"(3) TL4: hf_wd_master_verlust Live mit Verlauf: Puffer = Luft 4.500, Liq −573,62 → {mvl}")
mvn = ruf("hf_wd_master_verlust", REGELN, NORMAL, {"konto_typ": "winning_days"}, None, [])
check(mvn.get("usd") == 2900.0, f"(3) hf_wd_master_verlust normal unverändert: 153.000 − 150.100 = 2.900 → {mvn}")

# ── (4) Konto bleibt Funded, Farmer lässt es aus ─────────────────────────────────────────────────────────────────────────────────────────────
upd, grund = ruf("wd_erl_konto_umstellen_upd", {"id": "L1", "name": LIVE["name"], "firm": "Tradeify", "account_type": "funded", "echtgeld": True}, "winning_days", "2026-12-01T00:00:00Z", "01.12.2026")
check(isinstance(upd, dict) and upd.get("account_type") == "winning_days", f"(4) TL4 (Finn 02.12.2026: Live bleibt Winning Days): Radar-Abhaken „→ Winning Days“ stellt ein Live-Konto um ({grund})")
upd_n, _g = ruf("wd_erl_konto_umstellen_upd", {"id": "N2", "name": "150k T1 → Funded", "firm": "Tradeify", "account_type": "funded"}, "winning_days", "2026-12-01T00:00:00Z", "01.12.2026")
check(isinstance(upd_n, dict) and upd_n.get("account_type") == "winning_days" and upd_n.get("name") == "150k T1 → Winning Days", "(4) normales Tradeify-Funded stellt wie bisher um")
JG = {"regel": {"tp_modus": "pump2", "je_groesse": {"150000": {"dd": 4500, "ziel_gewinn": [13000, 19000], "t1_tp": [4000, 8000], "ziel_toleranz_pct": 10}}}, "pay": []}
check(ruf("kz_fdp_abhak", dict(LIVE, account_type="funded"), JG, 3642.14, []) is None, "(4) Konto-Ziele: kein Schritt „→ Winning Days“ für ein Live-Konto (kz_fdp_abhak None)")
try:
    kn = ruf("kz_fdp_abhak", {"id": "N2", "name": "150k T1 → Funded", "firm": "Tradeify", "account_type": "funded"}, JG, 152000.0, [])
    check(isinstance(kn, dict) and kn.get("schritt") == "winning_days", "(4) … normales Funded-Konto bekommt den Schritt wie bisher")
except Exception as e:   # der Vergleichslauf hängt an vielen Planer-Funktionen — ein Ladefehler dort ist kein TL2-Fehler, aber sichtbar
    check(False, f"(4) kz_fdp_abhak normal nicht ladbar ({type(e).__name__}: {e})")
i_post = app.index('if sk_ist_konto(acc[0], _sk_u):\n                    uebersprungen.append({"master_account_id": mid, "grund": SK_GRUND_WD}); continue')
post = app[i_post:i_post + 1400]
check("TL_GRUND_WD" not in app and 'if acc[0].get("echtgeld") is True:' not in post and "wd_sl_live_ohne_schutz(" in app[i_post:],
      "(4) TL4: POST /admin/wd-plaene überspringt Echtgeld-Konten nicht mehr pauschal — ohne Liq-Schutz-Eintrag kein Plan (wd_sl_live_ohne_schutz)")
check('"select": "id,user_id,name,firm,waiting_payout_since,account_type,echtgeld,deaktiviert_at", "id": f"eq.{mid}"' in app, "(4) … das Konto dafür wird mit echtgeld gelesen")
check("_wd_live_ids = _tl_live_ids()" not in app and 'if str(a["id"]) in _wd_live_ids:' not in app, "(4) TL4: GET /admin/wd-plaene: Echtgeld-Konten stehen wieder in der Farmer-Kontoliste")
i_fz = app.index("# Ziel erreicht → Winning Days wie bisher von Hand (Finn 27.10.2026)")
check("if tl_ist_live(next((a for a in konten" not in app[i_fz:i_fz + 500], "(4) TL4: fdp_planen „Ziel erreicht → Winning Days“ stellt auch ein Echtgeld-Konto um")
i_z = app.index("def _lt_zeile(")
zs = app[i_z:app.index("\n# ══ ECHO IM RADAR", i_z)]
check("live_liq = tl_live_fuer(acc, p, start_bal, verlauf)" in zs and zs.count("live=live_liq") == 3 and 'z["konto_live"] = True' in zs and 'z["boden_usd"] = None' in zs,
      "(4) _lt_zeile (Radar): Live-Liq an _lt_liq (2×) und liq_regel_felder, Kennung konto_live, boden_usd der Ziel-Wache weg")
check(app.count("tl_live_markieren(") >= 6 and ",ziel_erreicht_at,echtgeld\"" in app, "(4) Radar-Abfrage liest echtgeld; Heim-Wache, wd-heute, Hedge-Freigabe, Konto-Ziele markieren Live-Konten")
ns["_tl_live_ids"] = lambda: frozenset({"L1"})
ks = ruf("tl_live_markieren", {"L1": {"id": "L1"}, "N1": {"id": "N1"}, "L2": {"id": "L1", "echtgeld": False}})
check(ks["L1"].get("echtgeld") is True and "echtgeld" not in ks["N1"] and ks["L2"]["echtgeld"] is False, "(4) tl_live_markieren: setzt nur fehlendes echtgeld bei Live-IDs")
check("accounts_live_bleibt_funded" in SQL and "where id = '12785746-597a-4cc0-8848-be058990e8bc'\n   and account_type = 'winning_days'\n   and echtgeld is true;" in SQL
      and "set account_type = 'funded'" in SQL, "(4) SQL: Korrektur nur für das eine Konto, nur solange winning_days + echtgeld; Riegel als eigener Teil")

# ── (5) Frontend (echter Code über jsc) ──────────────────────────────────────────────────────────────────────────────────────────────────────
# TL4-F (Finn 02.12.2026: Tradeify Live …2403 „soll weiterhin bei Winning Days bleiben“): die TL2-Sperren sind aufgehoben. Die Anker der Aufrufer bleiben
# (kontoLiveBleibtFunded sagt jetzt immer false), die direkten Live-Ausschlüsse im WD-Farmer sind weg.
for anker, text in (("if(a.type === 'funded' && futures && kontoLiveBleibtFunded(a)) return ''", "Knopf „→ Winning Days“ fragt kontoLiveBleibtFunded (jetzt immer false)"),
                    ("if(ziel === 'winning_days' && kontoLiveBleibtFunded(acc)){", "accWdUmstellen fragt kontoLiveBleibtFunded (jetzt immer false)")):
    check(anker in html, "(5) prophos.html: " + text)
for anker, text in (("&& !(pw.konto_live === true || k.echtgeld === true) }", "Zeile 🏆 im Radar-Dialog auch für Live angeboten"),
                    ("if(kontoIstTradeifyLive(k.acc)) continue", "wdKandidaten (PC-Tab) nimmt Live mit"),
                    ("if(kontoIstTradeifyLive(acc)) return { fehler: WD_HINWEIS_LIVE }", "wdPlanAnlegen (Rückfall) legt auch für Live an"),
                    ("if(kd.echtgeld === true){ k.aktiv = false; k.hinweis = WD_HINWEIS_LIVE; ge = true; continue }", "wdPlaeneAnlegen (Mac) nimmt Live mit")):
    check(anker not in html, "(5) prophos.html (TL4-F): " + text)


def fn(name):
    i = html.index(f"  function {name}(")
    return html[i:html.index("\n  }\n", i) + 4]


if not os.path.exists(JSC):
    check(False, "(5) jsc fehlt — Frontend-Teil nicht geprüft")
else:
    modul = html[html.index('<script type="module">') + len('<script type="module">'):]
    modul = modul[:modul.index("</script>")]
    js = "\n".join([
        "var window = {};",
        "const istTradeifyCfd = f => /tradeify/i.test(String(f || '')) && /cfd/i.test(String(f || ''));",
        "const LIVE = { id: 'L1', name: '150k 2332403 → Funded · Elite Live', firm: 'Tradeify', type: 'winning_days', startingBalance: 0, echtgeld: true };",
        "const NORMAL = { id: 'N1', name: '150k T1 → Winning Days', firm: 'Tradeify', type: 'winning_days', startingBalance: 0 };",
        "let accounts = [LIVE, NORMAL], tradePlans = [];",
        "const wdlTsxBlowSchaetzung = () => null, wdlKetteBodenBlow = () => false, WDL_TSX_SCHAETZ_TIP = '';",
        fn("kontoIstTradeifyLive"), fn("kontoLiveBleibtFunded"), fn("wdlBlowStand"), fn("hedgeLiqAusRadarWert"),
        # hedgeLiqLevel mit Platzhaltern für alles, was nicht zur Live-/Boden-Rechnung gehört
        "const planWdSlUsd = () => 0, hedgeWdSlRiskBelegt = () => true, kontoIstTopstepExpress = () => false, hedgeIstTradeifyFinal = () => false, tpIstApexHedge = () => false;",
        "const tpKontoGroesseAusName = n => { const m = String(n || '').match(/(\\d{2,3})\\s*k\\b/i); return m ? Number(m[1]) * 1000 : 0 };",
        "const liqRegelnLaden = () => Promise.resolve(), _liqRegeln = [], hedgeLiqDll = () => null, hedgeLiqDllApex = () => null, HEDGE_DLL_VOR_PKT = 5;",
        "const hedgeDllVorPkt = () => 0, hedgeDllVorEff = (a, b) => b, hedgeTopstepDll = () => null;",
        "const hedgeLiqStart = p => (p && p._bs != null) ? { balance: p._bs, quelle: 'balance_start' } : null;",
        fn("hedgeLiqLevel"),
        "const Z = o => Object.assign({ status: 'review', route: 'tvv2', konto_id: 'X', balance_start: 3642.14, balance_end: 3926.38 }, o);",
        "const B = t => { const b = wdlBlowStand(t); return b ? [b.geblowt, b.liq, b.bal, !!b.live, !!b.liveUnbekannt] : null };",
        "const aus = {};",
        # der Vorfall: altes Backend (150.100, ohne Kennung) am eigenen Live-Konto; neues Backend mit Live-Boden; unbekannt; unter dem Boden
        "aus.alt_backend_eigen = B(Z({ konto_id: 'L1', liq_regel_balance: 150100, liq_balance: 150100 }));",
        "aus.alt_backend_fremd = B(Z({ liq_regel_balance: 150100, liq_balance: 150100 }));",
        "aus.live_ok = B(Z({ konto_live: true, liq_regel_art: 'tradeify_live', liq_regel_balance: -857.86, liq_balance: -857.86 }));",
        "aus.live_unbekannt = B(Z({ konto_live: true, liq_regel_art: null, liq_regel_balance: null, liq_balance: null, boden_usd: 145500 }));",
        "aus.live_lock_lebt = B(Z({ konto_live: true, liq_regel_art: 'tradeify_live', liq_regel_balance: 100, balance_end: 100.01 }));",
        "aus.live_lock_blow = B(Z({ konto_live: true, liq_regel_art: 'tradeify_live', liq_regel_balance: 100, balance_end: 90 }));",
        "aus.live_minus_lebt = B(Z({ konto_live: true, liq_regel_art: 'tradeify_live', liq_regel_balance: -4500, balance_start: 0, balance_end: -1990.74 }));",
        "aus.live_minus_blow = B(Z({ konto_live: true, liq_regel_art: 'tradeify_live', liq_regel_balance: -2500, balance_start: -500, balance_end: -2600 }));",
        "aus.normal_lebt = B(Z({ konto_id: 'N1', liq_regel_balance: 150100, balance_start: 153000, balance_end: 153284 }));",
        "aus.normal_blow = B(Z({ konto_id: 'N1', liq_regel_balance: 150100, balance_start: 153000, balance_end: 150050 }));",
        "aus.normal_null = B(Z({ konto_id: 'N1', liq_regel_balance: 150100, balance_end: 0 }));",
        "aus.bleibt = [kontoLiveBleibtFunded(LIVE), kontoLiveBleibtFunded(Object.assign({}, LIVE, { type: 'funded' })), kontoLiveBleibtFunded(NORMAL), kontoLiveBleibtFunded(null),"
        " kontoLiveBleibtFunded({ firm: 'Tradeify CFD', echtgeld: true }), kontoLiveBleibtFunded({ firm: 'Apex', echtgeld: true })];",
        "const H = { status: 'offen', liq_radar: true, einstieg_nq: 27153.5 }, P = { richtung: 'buy', masterContracts: 2, masterSl: null };",
        "const T = o => Object.assign({ konto_live: true, liq_regel_art: 'tradeify_live', liq_regel_level_nq: 26028.5, balance_start: 3642.14, liq_regel_balance: -857.86,"
        " symbol_root: 'MNQ', kt: 2, liq_regel_text: 'Tradeify Live: Trailing-Boden' }, o);",
        "const R = x => x ? [x.sl_level_nq, x.sl_punkte, x.liq_balance, x.liq_art || null, x.sl_art] : null;",
        "aus.radar_live = R(hedgeLiqAusRadarWert(P, H, T({})));",
        "aus.radar_ohne_kennung = R(hedgeLiqAusRadarWert(P, H, T({ konto_live: false })));",
        "aus.radar_unbekannt = R(hedgeLiqAusRadarWert(P, H, T({ liq_regel_art: null, liq_regel_balance: null, liq_regel_level_nq: null })));",
        "aus.radar_unter_boden = R(hedgeLiqAusRadarWert(P, H, T({ balance_start: -900 })));",
        "aus.radar_start_null = R(hedgeLiqAusRadarWert({ richtung: 'buy', masterContracts: 1, masterSl: null }, { status: 'offen', liq_radar: true, einstieg_nq: 27000 },"
        " T({ balance_start: 0, liq_regel_balance: -4500, liq_regel_level_nq: 26775, symbol_root: 'NQ', kt: 1 })));",
        "aus.radar_normal = R(hedgeLiqAusRadarWert({ richtung: 'sell', masterContracts: 3, masterSl: null }, { status: 'offen', liq_radar: true, einstieg_nq: 25000 },"
        " { liq_regel_level_nq: 25075, balance_start: 155000, liq_regel_balance: 150500, symbol_root: 'NQ', kt: 3, liq_regel_text: 'fest 4.500 $ ab Tagesstart (End-of-Day)' }));",
        "const L = x => [x.sl_level_nq || null, x.liq_balance == null ? null : x.liq_balance, x.liq_art || null, x.hinweis || null];",
        "aus.hedge_live_hand = L(hedgeLiqLevel({ masterAccountId: 'L1', richtung: 'buy', _bs: 3642.14, mt5Baseline: {} }, 27153.5, 2, 2));",
        "aus.hedge_live_tr1 = L(hedgeLiqLevel({ masterAccountId: 'L1', richtung: 'buy', _bs: 3642.14, mt5Baseline: { funded_plan: { tradeify_live: { boden: -857.86 } } } }, 27153.5, 2, 2));",
        "aus.hedge_live_abs = L(hedgeLiqLevel({ masterAccountId: 'L1', richtung: 'buy', _bs: 153642.14, mt5Baseline: { funded_plan: { tradeify_live: { boden: -857.86 } } } }, 27153.5, 2, 2));",
        "aus.hedge_normal = L(hedgeLiqLevel({ masterAccountId: 'N1', richtung: 'buy', _bs: 153000, mt5Baseline: {} }, 27000, 2, 2));",
        "print(JSON.stringify(aus));"])
    mod_test = "let ok = true, fehler = ''; try{ checkModuleSyntax(read(arguments[0])) }catch(e){ ok = false; fehler = String(e) } print(JSON.stringify({ ok, fehler }));"
    with tempfile.TemporaryDirectory() as tmp:
        p_mod, p_chk, p_js = (os.path.join(tmp, n) for n in ("modul.js", "check.js", "test.js"))
        open(p_mod, "w", encoding="utf-8").write(modul)
        open(p_chk, "w", encoding="utf-8").write(mod_test)
        open(p_js, "w", encoding="utf-8").write(js)
        r1 = subprocess.run([JSC, p_chk, "--", p_mod], capture_output=True, text=True, timeout=180)
        r2 = subprocess.run([JSC, p_js], capture_output=True, text=True, timeout=60)
    try:
        s1 = json.loads(r1.stdout.strip().splitlines()[-1])
    except Exception:
        s1 = {"ok": False, "fehler": (r1.stdout + r1.stderr)[-300:]}
    check(s1.get("ok") is True, "(5) prophos.html: das Modul-Script besteht die Syntaxprüfung (jsc checkModuleSyntax)" + ("" if s1.get("ok") else f" — {s1.get('fehler')}"))
    try:
        aus = json.loads(r2.stdout.strip().splitlines()[-1])
    except Exception:
        aus = None
        check(False, "(5) jsc-Lauf: " + (r2.stdout + r2.stderr)[-600:])
    if aus:
        check(aus["alt_backend_eigen"] == [False, None, 3926.38, True, True], f"(5) Radar, eigenes Live-Konto vor dem neuen Backend (Zeile sagt 150.100): KEIN geblowt, Urteil unbekannt → {aus['alt_backend_eigen']}")
        check(aus["alt_backend_fremd"][0] is True, "(5) … Zeile ohne jede Live-Kennung verhält sich wie bisher (darum braucht es das Backend: konto_live)")
        check(aus["live_ok"] == [False, -857.86, 3926.38, True, False], f"(5) Radar mit Live-Boden −857,86: 3.926,38 $ nicht geblowt → {aus['live_ok']}")
        check(aus["live_unbekannt"] == [False, None, 3926.38, True, True], "(5) Live ohne Boden (auch mit boden_usd 145.500 der Ziel-Wache): unbekannt, nie geblowt")
        check(aus["live_lock_lebt"][0] is False and aus["live_lock_blow"][0] is True, "(5) nach dem Lock: 100,01 $ lebt, 90 $ geblowt (exakt ≤ Boden, ohne 25-$-Toleranz)")
        check(aus["live_minus_lebt"] == [False, -4500, -1990.74, True, False] and aus["live_minus_blow"][0] is True, "(5) negative Balance zählt bei Live: −1.990,74 lebt (Boden −4.500), −2.600 ≤ −2.500 geblowt")
        check(aus["normal_lebt"][:2] == [False, 150100] and aus["normal_blow"][0] is True and aus["normal_null"] is None, "(5) normales Tradeify-WD-Konto unverändert (150.100, +25 $, Balance 0 = nicht gelesen)")
        check(aus["bleibt"] == [False, False, False, False, False, False], f"(5) kontoLiveBleibtFunded (TL4-F): Sperre aufgehoben, immer false → {aus['bleibt']}")
        check(aus["radar_live"] == [26028.5, 1125, -857.86, "tradeify_live", "liquidation"], f"(5) Hedge-Level aus dem Radar: 26.028,50 (1.125 Pkt, Boden −857,86) → {aus['radar_live']}")
        check(aus["radar_ohne_kennung"] is None and aus["radar_unbekannt"] is None and aus["radar_unter_boden"] is None, "(5) … nur mit Kennung, belegtem Boden und Start über dem Boden")
        check(aus["radar_start_null"] == [26775, 225, -4500, "tradeify_live", "liquidation"], f"(5) … frisches Live-Konto (Start 0 $, Boden −4.500): 225 Pkt bei 1 NQ → {aus['radar_start_null']}")
        check(aus["radar_normal"] == [25075, 75, 150500, None, "liquidation"], "(5) … normales Funded-Konto wie bisher")
        check(aus["hedge_live_hand"][0] is None and aus["hedge_live_hand"][1] is None and aus["hedge_live_hand"][2] == "tradeify_live" and "Radar" in (aus["hedge_live_hand"][3] or ""),
              f"(5) hedgeLiqLevel Live ohne Plan-Boden: kein Level aus 150.100, Hinweis „kommt aus dem Radar“ → {aus['hedge_live_hand']}")
        check(aus["hedge_live_tr1"] == [26028.5, -857.86, "tradeify_live", None], f"(5) hedgeLiqLevel Live mit Boden am Plan (TR1): 26.028,50 → {aus['hedge_live_tr1']}")
        check(aus["hedge_live_abs"][0] is None, "(5) … Boden (Profit-$) nie gegen eine absolut gelesene Start-Balance")
        check(aus["hedge_normal"][:3] == [26275, 150100, "boden"], f"(5) hedgeLiqLevel normales WD-Konto unverändert: Größe + 100 → {aus['hedge_normal']}")

# ── (6) TL3 (02.12.2026): drei Punkte der Gegenprüfung ──────────────────────────────────────────────────────────────────────────────────────
# (6a) zweiter Trade am selben CME-Tag: der Gewinn des ersten Trades ist ein Zwischenstand — der Boden trailt erst mit dem Tagesschluss
T1 = {"id": "T1", "master_account_id": "L1", "started_at": "2026-12-02T14:00:00+00:00", "ended_at": "2026-12-02T15:00:00+00:00", "bal_start": 0.0, "bal_end": 4000.0}
T2 = {"id": "T2", "master_account_id": "L1", "started_at": "2026-12-02T16:00:00+00:00", "ended_at": None, "bal_start": 4000.0, "bal_end": None}
zw = ruf("tl_live_liq", CFG, LIVE, 4000.0, [T1, T2], T2)
check(zw["boden"] == -4500.0 and zw["hoch"] == 0.0 and zw["status"] == "ok",
      f"(6a) 2. Trade am selben Tag nach +4.000: Boden bleibt −4.500 (Tagesschluss Vortag 0), nicht −500 → {zw.get('boden')}")
check(ruf("tl_live_liq", CFG, LIVE, -600.0, [T1, T2], T2)["status"] == "ok", "(6a) … ein Rücksetzer auf −600 $ ist damit nicht „geblowt“")
T3 = {"id": "T3", "master_account_id": "L1", "started_at": "2026-12-03T14:00:00+00:00", "bal_start": 4000.0}
check(ruf("tl_live_liq", CFG, LIVE, 3000.0, [dict(T2, ended_at="2026-12-02T17:00:00+00:00", bal_end=4000.0), T1, dict(T3, bal_start=3000.0)], dict(T3, bal_start=3000.0))["boden"] == -500.0,
      "(6a) am nächsten Tag zählt der Tagesschluss (+4.000 → Boden −500), auch wenn der Stand jetzt darunter liegt")
# Gegenprüfung TL3: Schluss eines früheren Tages nicht belegt → dessen Zwischenstände sichern den Boden wie vor TL3 nach oben ab
G1 = {"id": "G1", "master_account_id": "L1", "started_at": "2026-11-26T14:00:00+00:00", "ended_at": "2026-11-26T15:00:00+00:00", "bal_start": 0.0, "bal_end": 3000.0}
G2 = {"id": "G2", "master_account_id": "L1", "started_at": "2026-11-26T16:00:00+00:00", "ended_at": None, "bal_start": 3000.0, "bal_end": None}
G3 = {"id": "G3", "master_account_id": "L1", "started_at": "2026-11-27T14:00:00+00:00", "ended_at": "2026-11-27T15:00:00+00:00", "bal_start": None, "bal_end": 2000.0}
G4 = {"id": "G4", "master_account_id": "L1", "started_at": "2026-11-27T16:00:00+00:00", "bal_start": 2000.0}
check(ruf("tl_live_liq", CFG, LIVE, 2000.0, [G1, G2, G3, G4], G4)["boden"] == -1500.0, "(6a) Tagesschluss des Vortags fehlt (Ende nicht gelesen): Hoch 3.000 bleibt (Boden −1.500, nicht −4.500)")
# noch nicht gestarteter 2. Trade (Radar „Wartet“): Tag aus start_um
T2P = {"id": "T2P", "master_account_id": "L1", "start_um": "2026-12-02T16:00:00+00:00", "status": "planned"}
check(ruf("tl_live_liq", CFG, LIVE, 4000.0, [T1], T2P)["boden"] == -4500.0, "(6a) geplanter 2. Trade (ohne started_at): Tag aus start_um, Boden −4.500 statt −500")
T1V = dict(T1, bal_end=-1000.0)
T2V = dict(T2, bal_start=-1000.0)
v2 = ruf("tl_live_liq", CFG, LIVE, -1000.0, [T1V, T2V], T2V)
check(v2["boden"] == -4500.0 and v2["luft"] == 3500.0, f"(6a) Verlust des 1. Trades steckt in der Start-Balance: Luft 3.500 statt 4.500 → {v2.get('luft')}")
D2 = [{"id": "U1", "master_account_id": "L1", "started_at": "2026-11-26T14:00:00+00:00", "ended_at": "2026-11-26T15:00:00+00:00", "bal_start": 0.0, "bal_end": 3000.0},
      {"id": "U2", "master_account_id": "L1", "started_at": "2026-11-26T16:00:00+00:00", "ended_at": "2026-11-26T17:00:00+00:00", "bal_start": 3000.0, "bal_end": 1000.0}]
P_X = {"id": "X", "master_account_id": "L1", "started_at": "2026-11-27T14:00:00+00:00", "bal_start": 1000.0}
check(ruf("tl_live_liq", CFG, LIVE, 1000.0, D2 + [P_X], P_X)["boden"] == -3500.0, "(6a) früherer Tag mit 2 Trades: nur der Tagesschluss 1.000 zählt (Boden −3.500, nicht −1.500)")
check(ruf("tl_live_liq", CFG, LIVE, 3926.38, VERLAUF)["boden"] == -573.62, "(6a) ohne Plan (Stand jetzt) unverändert")

# (6b) Lesefehler der Historie → „unbekannt“, nie ein Ersatz-Boden
ns["_tl_lesen"] = lambda: ({"dd": 4500, "lock_eod": 4600, "lock_boden": 100}, None)
ns["_liq_verlauf_fehler"] = {}
check(ruf("tl_live_fuer", LIVE, P_B, 3642.14, [P_A])["boden"] == -857.86, "(6b) Verlauf gelesen: Boden wie gerechnet")
ns["_liq_verlauf_fehler"] = {"L1": 1.0}
lf = ruf("tl_live_fuer", LIVE, P_B, -600.0, [])
check(lf["status"] == "unbekannt" and lf["boden"] is None, f"(6b) Verlauf nicht lesbar (stilles []): Status unbekannt, kein Boden, nie geblowt → {lf.get('status')}")
fl = ruf("liq_regel_felder", REGELN, LIVE, P_B, -600.0, -600.0, 27153.5, "buy", 2.0, 2.0, live=lf)
check(fl["liq_regel_balance"] is None and fl["liq_live"] == "unbekannt", "(6b) Radar-Felder: kein Liq-Level, Status unbekannt")
check(ruf("_lt_liq_balance", LIVE, P_B, -600.0, lf)[0] is None, "(6b) _lt_liq_balance: kein Liq-Wert")
ns["_liq_verlauf_fehler"] = {"ANDERES": 1.0}
check(ruf("tl_live_fuer", LIVE, P_B, 3642.14, [P_A])["status"] == "ok", "(6b) Lesefehler eines anderen Kontos stört nicht")
# der Lader merkt sich den Fehler je Konto und löscht ihn beim nächsten Erfolg
ns["_liq_verlauf_cache"], ns["_liq_verlauf_fehler"] = {}, {}
ns["_liq_reset_infos"] = lambda ids: {}


def _kaputt(*a, **k):
    raise RuntimeError("Supabase weg")


ns["_sb_all"] = _kaputt
check(ruf("_liq_verlauf_laden", ["L1"]) == [] and "L1" in ns["_liq_verlauf_fehler"], "(6b) _liq_verlauf_laden: Fehler → [] wie bisher, Konto als „nicht gelesen“ gemerkt")
ns["_sb_all"] = lambda *a, **k: [dict(P_A)]
check(ruf("_liq_verlauf_laden", ["L1"]) and "L1" not in ns["_liq_verlauf_fehler"], "(6b) nächster Abruf gelingt → Merker weg")

# (6c) Radar-Abhaken (Erledigt-Weg → Umstellen): echtgeld steht im Select, tl_live_markieren ist nur noch der Rückfall
i_um = app.index("def _umstellen():")
um = app[i_um:app.index("wd_erl_konto_umstellen_upd(", i_um)]
check('"select": "id,name,account_type,firm,notes,waiting_payout_since,echtgeld"' in um and "tl_live_markieren(kr)" in um,
      "(6c) Abhaken → Umstellen liest echtgeld mit (kein fail-open über tl_live_markieren)")
check((ruf("wd_erl_konto_umstellen_upd", dict(LIVE, account_type="funded"), "winning_days", "2026-12-02T10:00:00+00:00", "02.12.2026")[0] or {}).get("account_type") == "winning_days",
      "(6c) TL4: mit echtgeld aus dem Select stellt das Live-Konto wie Tradeify auf Winning Days um (Liq-Schutz nach der Live-Regel)")

print()
if fehler:
    print(f"✗ {len(fehler)} Fehler")
    sys.exit(1)
print("✓ alles grün")
