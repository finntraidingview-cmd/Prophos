#!/usr/bin/env python3
"""Selbsttest FC1 (Finn 02.12.2026): Funded-Planer CFD — Mini-Trades mit weniger Lots. Echter Fall: Simon Tihar · The5%ers 200k …0032 · Echo, Plan d080ad48
(02.12.2026 03:47 UTC): Consistency-Rest TP 50 $, SELL 19,12 Lot NAS100 (1 $/Pkt je Lot) → TP-Abstand ~2,6 Pkt, Ergebnis +6,88 $, Fusion −4,38 €.
Einstellung regel.mini = {tp_punkte_min: [von, bis], lots_min}; fcp_mini_lots rein + fcp_konto_rechnen echt (app importiert, ohne Netz).
Aufruf:  python3 tools/selftest_fc1_mini_lots.py"""
import json
import os
import random
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, WURZEL)
os.environ.setdefault("PROPHOS_FRONTEND", "1")
os.environ["SUPABASE_SERVICE_KEY"] = ""
import app  # noqa: E402

FEHLER = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        FEHLER.append(text)


SQL = open(os.path.join(WURZEL, "sql", "2026-12-02_fc1_mini_trades.sql"), encoding="utf-8").read()
MINI = json.loads(re.search(r"'(\{\"tp_punkte_min\".*?\})'::jsonb", SQL).group(1))
check(MINI == {"tp_punkte_min": [15, 25], "lots_min": 0.1}, f"SQL-Vorschlag: {MINI}")
M = app.fcp_mini_lots

# ── rein: Simons Fall ──
werte = []
for s in range(200):
    l, info = M(19.12, 50.0, 1.0, MINI, random.Random(s))
    werte.append((l, info))
ls = [l for l, _ in werte]
check(all(i and 2.0 <= l <= 3.34 for l, i in werte), f"Simon (TP 50 $, 19,12 Lot, 1 $/Pkt): Lots {min(ls)}–{max(ls)} statt 19,12")
check(all(i["pkt"] >= 15.0 and i["pkt_vorher"] == 2.6 for _, i in werte), "TP-Abstand danach ≥ 15 Pkt (vorher 2,6 Pkt im Spread)")
check(all(abs(round(l * 100) - l * 100) < 1e-6 for l in ls), "Lots auf den Schritt 0,01 abgerundet")
check(all(50.0 / (l * 1.0) >= 15.0 for l in ls) and all(l <= 50.0 / 15.0 for l in ls), "Lots nie über TP-$ ÷ (Pkt-Wert × 15 Mindest-Punkte)")
prop = 50.0 / 713.0 * 16.94
check(min(ls) > prop, f"Mini behält im Verhältnis MEHR Lots als der reine Dreisatz zum Normal-Trade ({round(prop, 2)} Lot bei 42 Pkt)")
# ── rein: normaler Trade bitgleich, kein Würfelwurf ──
r1, r2 = random.Random(5), random.Random(5)
l, i = M(16.94, 713.0, 1.0, MINI, r1)
check(l == 16.94 and i is None and r1.random() == r2.random(), "Normal-Trade (713 $, 16,94 Lot = 42 Pkt): unverändert, Zufall nicht angefasst")
check(M(19.12, 50.0, 1.0, None, random.Random(1)) == (19.12, None) and M(19.12, 50.0, None, MINI, random.Random(1)) == (19.12, None),
      "ohne Block / ohne Punktwert: unverändert")
check(M(19.12, 1.0, 1.0, MINI, random.Random(1))[0] == 0.1, "TP 1 $: Lots auf lots_min 0,1 (nie 0)")
check(M(0.05, 1.0, 1.0, MINI, random.Random(1)) == (0.05, None), "20 Pkt mit 0,05 Lot: normaler Trade, unverändert")
check(M(0.05, 0.5, 1.0, MINI, random.Random(1)) == (0.05, None), "Mini, aber lots_min 0,1 > gewürfelte 0,05 Lot: nie mehr als die gewürfelten Lots")
r3 = random.Random(9); r4 = random.Random(9); M(19.12, 50.0, 1.0, MINI, r3)
check(r3.random() == r4.random(), "Mini-Trade lässt den gemeinsamen Zufall des Laufs unberührt (folgende Konten würfeln gleich)")
check(M(19.12, 50.0, 1.0, {"tp_punkte_min": [0.01, 0.02]}, random.Random(1)) == (19.12, None), "Punkte rundeten auf 0 → unverändert (kein Teilen durch 0)")
check(M(19.12, 50.0, 1.0, {"tp_punkte_min": [15, 25]}, random.Random(1))[1] is not None, "lots_min darf fehlen")

# ── echt: fcp_konto_rechnen, The5%ers 200k wie Simon (Regel aus der DB, Stand 02.12.) ──
JG = {"lots": [15, 24], "ziel": [1300, 1500], "sl": [3600, 5000], "dd": 20000, "hedge_eur": 1500}
REGEL = {"namen": ["the5ers"], "tp_modus": "ziel"}
P = dict(app.fcp_param_standard(), tp_min_usd=50, ziel_toleranz_pct=0)   # Mindest-TP 50 $ → TP = 50 $ wie Simons Consistency-Rest; ohne Ziel-Toleranz
PPL, SPPL = 1.0, 0.85


def rechne(regel, balance, seed):
    return app.fcp_konto_rechnen(JG, balance, 200000, 2, False, PPL, SPPL, random.Random(seed), regel, param=P, ziel_fest={"usd": 1473, "zyklus": 2})


klein = [rechne(dict(REGEL, mini=MINI), 201450.0, s) for s in range(40)]
ohne = [rechne(REGEL, 201450.0, s) for s in range(40)]
check(all(k["aktion"] == "planen" and k["tp"] == 50.0 for k in klein), "Rest-Trade wie Simon: TP 50 $ geplant")
check(all(o["lots"] >= 15 and "mini" not in o for o in ohne), f"ohne Block wie heute: {min(o['lots'] for o in ohne)}–{max(o['lots'] for o in ohne)} Lot")
check(all(k["lots"] <= 3.34 and k["tp_pkt"] >= 15.0 and k.get("mini", {}).get("lots_vorher") >= 15 for k in klein),
      f"mit Block: {min(k['lots'] for k in klein)}–{max(k['lots'] for k in klein)} Lot, TP-Abstand {min(k['tp_pkt'] for k in klein)}–{max(k['tp_pkt'] for k in klein)} Pkt")
ok_h = True
for k in klein:
    h, g = app.gp_hedge(20000, 1500, k["lots"], PPL, SPPL)
    ok_h &= (g is None and k["hedge_lots"] == h["lots"] and k["hedge_eur"] == h["slave_risk"])
ok_h &= all(k["sl"] == o["sl"] for k, o in zip(klein, ohne))
check(ok_h, "Hedge-Lots/-€ aus den NEUEN Lots gerechnet (gp_hedge), SL-$ bleibt")
check(all(k["sl_pkt"] == round(k["sl"] / (PPL * k["lots"]), 1) for k in klein), "SL-Punkte folgen den neuen Lots")
# normaler Trade mit Block bitgleich (gleicher Seed, gleiche Würfe)
n_mit = [rechne(dict(REGEL, mini=MINI), 200000.0, s) for s in range(40)]
n_ohne = [rechne(REGEL, 200000.0, s) for s in range(40)]
check(n_mit == n_ohne and all(n["tp_pkt"] >= 15 for n in n_ohne), "Normal-Trade (TP ~1.300–1.500 $): mit Block bitgleich zu ohne Block")
# Marge-Deckel wirkt weiter nach dem Mini (kleinere Lots bleiben kleiner)
km = app.fcp_konto_rechnen(JG, 201450.0, 200000, 2, False, PPL, SPPL, random.Random(3), dict(REGEL, mini=MINI), param=P, ziel_fest={"usd": 1473, "zyklus": 2},
                           marge_lot=(1000.0, "test"))
check(km["aktion"] == "planen" and km["lots"] <= 3.34, f"mit lockerer Marge: Mini-Lots bleiben ({km.get('lots')})")
km2 = app.fcp_konto_rechnen(JG, 201450.0, 200000, 2, False, PPL, SPPL, random.Random(3), dict(REGEL, mini=MINI), param=P, ziel_fest={"usd": 1473, "zyklus": 2},
                            marge_lot=(150000.0, "test"))
check(km2["aktion"] == "planen" and km2["lots"] < km["lots"] and km2.get("marge_deckel"), f"enge Marge deckelt die Mini-Lots weiter ({km2.get('lots')} Lot, {km2.get('marge_deckel')})")
# Prüfer: winziger Rest (TP 2 $) → Mini-Lots 0,1 → Fusion-Hedge unter 0,01 Lot → dann wie vor FC1 die gewürfelten Lots, nie „aus"
P2 = dict(P, tp_min_usd=2)
JG9 = dict(JG, hedge_eur=500)   # kleinerer Hedge-Satz: 0,1 Master-Lot → Fusion < 0,01 Lot
check(app.gp_hedge(20000, 500, 0.1, PPL, SPPL)[1] is not None, "Vorbedingung: Hedge zu 0,1 Lot bei 500 € je DD läge unter 0,01 Lot")
kt = [app.fcp_konto_rechnen(JG9, 201471.0, 200000, 2, False, PPL, SPPL, random.Random(s), dict(REGEL, mini=MINI), param=P2, ziel_fest={"usd": 1473, "zyklus": 2})
      for s in range(10)]
kt0 = [app.fcp_konto_rechnen(JG9, 201471.0, 200000, 2, False, PPL, SPPL, random.Random(s), REGEL, param=P2, ziel_fest={"usd": 1473, "zyklus": 2}) for s in range(10)]
check(all(k["aktion"] == "planen" for k in kt) and [k["lots"] for k in kt] == [k["lots"] for k in kt0] and all(k.get("mini", {}).get("verworfen") for k in kt),
      "TP 2 $: Hedge zu den Mini-Lots < 0,01 Lot → gewürfelte Lots behalten (geplant wie vor FC1, Grund vermerkt)")
SRC = open(os.path.join(WURZEL, "app.py"), encoding="utf-8").read()
i = SRC.index("def fcp_konto_rechnen(")
body = SRC[i:SRC.index("\ndef ", i + 10)]
check(body.index("fcp_mini_lots(lots, tp, mppl") < body.index("mg3_deckel(lots") < body.index("gp_hedge(dd"), "Reihenfolge: Mini → Marge-Deckel → Hedge")
check('not ep and tp_art != "gewinntag"' in body, "Refund (eigenes Lots-Verhältnis) und Gewinntag-Trades (eigene Lots) bleiben unberührt")
check("update public.funded_cfd_plan_regeln" in SQL and "not (f ? 'mini')" in SQL and "with ordinality" in SQL, "SQL: idempotent, Reihenfolge der Firmen bleibt")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
