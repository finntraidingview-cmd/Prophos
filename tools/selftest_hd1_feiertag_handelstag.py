#!/usr/bin/env python3
"""Selbsttest HD1 „CME-Feiertag zählt zum Folge-Handelstag“ (Finn 02.12.2026: „Auch die Consistency Rule so machen“).
Apex-Support 02.12.2026: Thanksgiving — der Handel von Do 26.11.2026 zählt mit Fr 27.11.2026 als EIN Handelstag (Payout-Tage und Consistency).
Jacob · Apex 100k …0003 · HT: Prophos zählte 5 Tage / bester Tag 1.946,72 (39 %), Apex 4 Tage / 3.786,94 (76,16 %, Gesamt 4.972,58).

Ohne Netz (import app wie selftest_fx2_fehlstart_doktor). Geprüft: (0) app.py übersetzt; (1) hd_zaehl_tag; (2) Striking/Consistency sk_tage_je_tag mit Jacobs fünf
Trades — Original-Ende 26.11. 12:41 UTC wandert auf den 27.11., das per Daten schon verschobene Ende (26.11. 23:00 UTC = CME 27.11.) bleibt dort, nichts doppelt;
ohne Listeneintrag unverändert 5 Tage; (3) Winning Days wd_auto_tage / wd_gezaehlte_tage / wd_auto_stand inkl. Hand-Tage 26. + 27. = ein Tag;
(4) _cme_handelstag selbst unverändert (Planer, Liq, Marktpause).
Aufruf:  python3 tools/selftest_hd1_feiertag_handelstag.py"""
import os
import sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, W)
FEHLER = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        FEHLER.append(text)


try:
    compile(open(os.path.join(W, "app.py"), encoding="utf-8").read(), "app.py", "exec")
    check(True, "(0) app.py übersetzt")
except SyntaxError as e:
    check(False, f"(0) app.py übersetzt nicht: {e}")

import app  # noqa: E402

# (1) Helfer
Z = app.hd_zaehl_tag
check(Z("2026-11-26", "Apex") == "2026-11-27" and Z("2026-11-27", "Apex Trader") == "2026-11-27" and Z("2026-11-25", "apex") == "2026-11-25",
      "(1) Apex: 26.11.2026 → 27.11.; 25./27.11. bleiben")
# HD1b (Prüfer-Stopp zu c9d82748): nur Firmen mit Beleg — Standard apex
check(Z("2026-11-26", "Tradeify") == "2026-11-26" and Z("2026-11-26", "Topstep") == "2026-11-26" and Z("2026-11-26", "FTMO Futures") == "2026-11-26"
      and Z("2026-11-26", "The5%ers") == "2026-11-26", "(1) HD1b: Tradeify, Topstep, FTMO Futures, CFD-Firma unverändert (kein Beleg)")
check(Z("2026-11-26") == "2026-11-26" and Z("2026-11-26", "") == "2026-11-26", "(1) HD1b: ohne Firma greift kein Eintrag")
check(Z("2026-11-26", "Tradeify", [{"tag": "2026-11-26", "zaehlt_als": "2026-11-27", "firmen": ["apex", "tradeify"]}]) == "2026-11-27"
      and Z("2026-11-26", "Tradeify", [{"tag": "2026-11-26", "zaehlt_als": "2026-11-27"}]) == "2026-11-26",
      "(1) HD1b: Firma per Daten freischaltbar; Eintrag ohne firmen = nur apex")
check(Z("2026-11-26", "Apex", []) == "2026-11-26" and Z(None, "Apex") is None and Z("", "Apex") == "", "(1) ohne Liste unverändert; leer bleibt leer")
check(Z("2027-01-01", "Apex", [{"tag": "2027-01-01", "zaehlt_als": "2027-01-02"}, {"tag": "2027-01-02", "zaehlt_als": "2027-01-03"}]) == "2027-01-03",
      "(1) Liste ist Daten: Kette wird verfolgt")
check(Z("2027-01-01", "Apex", [{"tag": "2027-01-01", "zaehlt_als": "2027-01-02"}, {"tag": "2027-01-02", "zaehlt_als": "2027-01-01"}]) in ("2027-01-01", "2027-01-02"),
      "(1) Kreis in der Liste hängt nicht (höchstens 5 Schritte)")
check(app._cme_handelstag("2026-11-26T12:41:00+00:00") == "2026-11-26", "(4) _cme_handelstag selbst unverändert (26.11. bleibt 26.11.)")

# (2) Jacobs fünf Trades (Apex 100k …0003) — Ende jeweils mittags UTC; der 26.11. einmal im Original (12:41 UTC) und einmal per Daten verschoben (23:00 UTC)
KID = "k-jacob"


def trades(ende_26):
    roh = [("2026-11-23T15:00:00+00:00", 406.88), ("2026-11-24T15:00:00+00:00", 386.38), ("2026-11-25T15:00:00+00:00", 392.38),
           (ende_26, 1946.72), ("2026-11-27T15:00:00+00:00", 1840.22)]
    return [{"master_account_id": KID, "status": "completed", "master_pl": pl, "ended_at": e} for e, pl in roh]


def consistency(tage):
    ges = sum(v for _t, v in tage)
    best = max(v for _t, v in tage)
    return round(best, 2), round(best / ges * 100, 2), round(ges, 2)


for nm, ende in (("Original-Ende 26.11. 12:41 UTC", "2026-11-26T12:41:00+00:00"), ("per Daten verschoben 26.11. 23:00 UTC (= CME 27.11.)", "2026-11-26T23:00:00+00:00")):
    tage = app.sk_tage_je_tag(trades(ende), KID, "2026-11-20T00:00:00+00:00")
    best, pct, ges = consistency(tage)
    check(len(tage) == 4 and [t for t, _v in tage] == ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27"] and best == 3786.94 and pct == 76.16 and ges == 4972.58,
          f"(2) Striking/Consistency, {nm}: 4 Tage, bester 3.786,94, 76,16 % → {len(tage)} / {best} / {pct} %")

alt = app.HD_SITZUNGEN_ZUSAMMEN
app.HD_SITZUNGEN_ZUSAMMEN = ()
try:
    tage = app.sk_tage_je_tag(trades("2026-11-26T12:41:00+00:00"), KID, "2026-11-20T00:00:00+00:00")
    best, pct, _g = consistency(tage)
    check(len(tage) == 5 and best == 1946.72 and pct == 39.15, f"(2) ohne Listeneintrag unverändert: 5 Tage, bester 1.946,72 (39 %) → {len(tage)} / {best} / {pct} %")
    k0 = {"id": KID, "firm": "Apex", "name": "100k APEX0003 → Winning Days", "account_type": "winning_days", "goal_wd_korrektur": 0,
          "goal_wd_seit": "2026-11-20T00:00:00+00:00", "goal_wd_hand_tage": ["2026-11-26", "2026-11-27"]}
    check(app.wd_auto_stand(k0, trades("2026-11-26T12:41:00+00:00")) == 5, "(3) ohne Listeneintrag: Winning Days 5 wie bisher")
finally:
    app.HD_SITZUNGEN_ZUSAMMEN = alt

# (3) Winning Days: dieselben Tage
K = {"id": KID, "firm": "Apex", "name": "100k APEX0003 → Winning Days", "account_type": "winning_days", "goal_wd_korrektur": 0,
     "goal_wd_seit": "2026-11-20T00:00:00+00:00", "goal_wd_hand_tage": []}
for nm, ende in (("Original 12:41 UTC", "2026-11-26T12:41:00+00:00"), ("verschoben 23:00 UTC", "2026-11-26T23:00:00+00:00")):
    at = app.wd_auto_tage(K, trades(ende))
    check([t for t, _v in at] == ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27"] and round(dict(at)["2026-11-27"], 2) == 3786.94,
          f"(3) wd_auto_tage, {nm}: 4 Tage, 27.11. = 3.786,94")
    check(app.wd_auto_stand(K, trades(ende)) == 4, f"(3) wd_auto_stand, {nm}: 4/5")
KH = dict(K, goal_wd_hand_tage=["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27"])
check(app.wd_gezaehlte_tage(KH, []) == ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27"], "(3) Hand-Haken am 26. und 27.11. = ein Tag")
check(app.wd_auto_stand(KH, trades("2026-11-26T12:41:00+00:00")) == 4, "(3) Hand-Tage ∪ Auto-Tage: 4, nicht 5 (nichts doppelt)")
check(app.wd_gezaehlte_tage(dict(K, goal_wd_seit="2026-11-26T14:00:00+00:00", goal_wd_hand_tage=["2026-11-26"]), []) == ["2026-11-27"],
      "(3) Zyklus-Start am 26.11.: Hand-Tag 26.11. zählt als 27.11. (nicht vor dem Zyklus verworfen)")

# (5) HD1b: andere Firmen unberührt
T = {"id": KID, "firm": "Tradeify", "name": "150k TDFY1889 → Winning Days", "account_type": "winning_days", "goal_wd_korrektur": 0, "goal_min_profit": 250,
     "goal_wd_seit": "2026-11-20T00:00:00+00:00", "goal_wd_hand_tage": ["2026-11-26", "2026-11-27"]}
tt = [{"master_account_id": KID, "status": "completed", "master_pl": 295.0, "ended_at": "2026-11-26T15:00:00+00:00"},
      {"master_account_id": KID, "status": "completed", "master_pl": 282.0, "ended_at": "2026-11-27T15:00:00+00:00"}]
check([t for t, _v in app.wd_auto_tage(T, tt)] == ["2026-11-26", "2026-11-27"] and app.wd_auto_stand(T, tt) == 2,
      "(5) Tradeify-WD mit Trades am 26. + 27.11. bleibt 2 Tage (auch die Hand-Haken)")
C = {"id": KID, "firm": "The5%ers", "name": "100k CFD", "account_type": "funded", "goal_kind": "winning_days", "goal_manual": True, "goal_wd_korrektur": 0,
     "goal_wd_seit": "2026-11-20T00:00:00+00:00", "goal_wd_hand_tage": []}
check([t for t, _v in app.wd_auto_tage(C, tt)] == ["2026-11-26", "2026-11-27"], "(5) CFD-Konto (goal_manual) unberührt: 26. und 27.11. getrennt")
check(len(app.sk_tage_je_tag(trades("2026-11-26T12:41:00+00:00"), KID, "2026-11-20T00:00:00+00:00", "Tradeify")) == 5,
      "(5) sk_tage_je_tag mit anderer Firma: 5 Tage (Striking-Standard apex)")

print()
if FEHLER:
    print(f"✗ {len(FEHLER)} Fehler")
    sys.exit(1)
print("✓ alle Prüfungen bestanden")
