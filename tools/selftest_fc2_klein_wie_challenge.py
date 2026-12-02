#!/usr/bin/env python3
"""Selbsttest FC2 (Finn 02.12.2026): Funded-Planer CFD — kleiner Rest-Trade mit derselben Logik wie der CFD-Challenge-Klein-Trade (ap_klein_trade).
Echter Fall: Simon Tihar · The5%ers 200k …0032 · Echo, Plan d080ad48 (02.12. 03:47 UTC): Consistency-Rest TP 50 $, SELL 19,12 Lot NAS100 (1 $/Pkt je Lot)
→ ~2,6 Pkt im Spread, +6,88 $, Fusion −4,38 €. fcp_konto_rechnen echt (app importiert, ohne Netz).
Aufruf:  python3 tools/selftest_fc2_klein_wie_challenge.py"""
import os
import random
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


# ── dieselbe Funktion wie die Challenge: Simons Eingang direkt ──
k = app.ap_klein_trade(50.0, 1.0, app.FCP_LOT_SCHRITT, None, normal=(19.12, 1473.0))
check(k["menge"] == 1.29 and k["tp"] == 53 and k["puffer"] == 3, f"ap_klein_trade(50 $, 1 $/Pkt, normal 19,12 Lot / Ziel 1.473 $) → {k['menge']} Lot, TP {k['tp']} $ (Puffer {k['puffer']})")
check(k["tp_punkte"] == 41.1, f"TP-Abstand {k['tp_punkte']} Pkt (vorher 2,6 Pkt) — weit außerhalb des Spreads (NAS100 ~1–2 Pkt)")

# ── echt im Funded-Planer: The5%ers 200k wie Simon (Regel aus der DB, Stand 02.12.) ──
JG = {"lots": [15, 24], "ziel": [1300, 1500], "sl": [3600, 5000], "dd": 20000, "hedge_eur": 1500}
REGEL = {"namen": ["the5ers"], "tp_modus": "ziel"}
P = dict(app.fcp_param_standard(), tp_min_usd=50, ziel_toleranz_pct=0)   # Mindest-TP 50 $ → TP 50 $ wie Simons Consistency-Rest, ohne Ziel-Toleranz
PPL, SPPL = 1.0, 0.85
ZF = {"usd": 1473, "zyklus": 2}


def rechne(balance, seed, jg=JG, param=P):
    return app.fcp_konto_rechnen(jg, balance, 200000, 2, False, PPL, SPPL, random.Random(seed), REGEL, param=param, ziel_fest=ZF)


klein = [rechne(201450.0, s) for s in range(40)]
check(all(r["aktion"] == "planen" and r.get("klein") for r in klein), "Rest-Trade (TP 50 $ < 20 Pkt × 15 Lot × 1 $ = 300 $) → Klein-Trade wie in der Challenge")
gleich = True
for s, r in enumerate(klein):
    lots0 = r["klein"]["lots_vorher"]
    kk = app.ap_klein_trade(50.0, PPL, app.FCP_LOT_SCHRITT, None, normal=(float(lots0), 1473.0))
    gleich &= (r["lots"] == kk["menge"] and r["tp"] == kk["tp"] and r["klein"]["pkt"] == kk["tp_punkte"] and 15 <= lots0 <= 24)
check(gleich, "Lots und TP genau wie ap_klein_trade für denselben Eingang (gewürfelte Lots, Ziel 1.473 $)")
ls = [r["lots"] for r in klein]
pk = [r["tp_pkt"] for r in klein]
check(min(ls) >= 1.01 and max(ls) <= 1.63 and min(pk) >= 32, f"Simon: {min(ls)}–{max(ls)} Lot statt 15–24 (vorher 19,12), TP-Abstand {min(pk)}–{max(pk)} Pkt (vorher 2,6)")
ok_h = True
for r in klein:
    h, g = app.gp_hedge(20000, 1500, r["lots"], PPL, SPPL)
    ok_h &= (g is None and r["hedge_lots"] == h["lots"] and r["hedge_eur"] == h["slave_risk"] and r["hedge_tp_eur"] == round(-1500 / 20000 * r["tp"], 2))
check(ok_h, "Hedge-Lots/-€ aus den neuen Lots (gp_hedge), Hedge-TP aus dem neuen TP")
# ── normaler Trade bitgleich (kein neuer Würfelwurf, gleiche Werte wie vor FC2) ──
n = [rechne(200000.0, s) for s in range(40)]
check(all(a["sl"] == r["sl"] and a["lots"] == r["klein"]["lots_vorher"] for a, r in zip(n, klein)),
      "SL-$ und gewürfelte Lots des Klein-Trades = die des Normal-Trades mit demselben Seed (SL bleibt, nur Lots/TP ändern sich)")
check(all(not r.get("klein") and 15 <= r["lots"] <= 24 and r["tp"] >= 1300 for r in n), "Normal-Trade (TP 1.300–1.500 $ ≥ 300 $): unverändert, kein Klein-Trade")
r1, r2 = random.Random(5), random.Random(5)
app.fcp_konto_rechnen(JG, 201450.0, 200000, 2, False, PPL, SPPL, r1, REGEL, param=P, ziel_fest=ZF)
app.fcp_konto_rechnen(JG, 200000.0, 200000, 2, False, PPL, SPPL, r2, REGEL, param=P, ziel_fest=ZF)
check(r1.random() == r2.random(), "Klein-Trade würfelt nicht mehr als ein Normal-Trade (folgende Konten im Lauf unverändert)")
# Grenze wie in der Challenge: TP genau an 20 Pkt × untere Lot-Grenze × $/Pkt bleibt normal
P300 = dict(P, tp_min_usd=300)
check(not rechne(201450.0, 1, param=P300).get("klein"), "TP 300 $ = Schwelle 20 × 15 × 1 → normal (wie rest < AP_KLEIN_PKT × lo × ppl)")
# FundedNext (10 $/Pkt je Lot, Lots 1–1,75): Schwelle 200 $
JGN = {"lots": [1, 1.75], "ziel": [1500, 1850], "sl": [1750, 2450], "dd": 10000, "hedge_eur": 750}
rn = app.fcp_konto_rechnen(JGN, 101700.0, 100000, 2, False, 10.0, SPPL, random.Random(2), {"namen": ["fundednext"], "tp_modus": "ziel"},
                           param=P, ziel_fest={"usd": 1750, "zyklus": 2})
check(rn["aktion"] == "planen" and rn.get("klein") and rn["lots"] < rn["klein"]["lots_vorher"], f"FundedNext Rest 50 $: Klein-Trade {rn['klein']['lots_vorher']} → {rn['lots']} Lot")
# Hedge unter 0,01 Lot → gewürfelte Lots und TP behalten (nie „aus" wegen FC2)
JG5 = dict(JG, hedge_eur=500)
P2 = dict(P, tp_min_usd=2)
kt = [app.fcp_konto_rechnen(JG5, 201471.0, 200000, 2, False, PPL, SPPL, random.Random(s), REGEL, param=P2, ziel_fest=ZF) for s in range(10)]
check(all(k2["aktion"] == "planen" and k2["klein"].get("verworfen") and k2["lots"] == k2["klein"]["lots_vorher"] and k2["tp"] == 2.0 for k2 in kt),
      "winziger Rest, Hedge zu den Klein-Lots < 0,01 Lot → gewürfelte Lots/TP behalten (Grund vermerkt)")
# Refund (erster Payout) und Gewinntag-Trades behalten ihre eigenen Lots
SRC = open(os.path.join(WURZEL, "app.py"), encoding="utf-8").read()
i = SRC.index("def fcp_konto_rechnen(")
body = SRC[i:SRC.index("\ndef ", i + 10)]
check('not ep and tp_art != "gewinntag"' in body and body.index("ap_klein_trade(tp, mppl") < body.index("mg3_deckel(lots") < body.index("gp_hedge(dd"),
      "Refund/Gewinntag ausgenommen; Reihenfolge Klein-Trade → Marge-Deckel → Hedge")
check("fcp_mini_lots" not in SRC, "FC1-Punkte-Regel (regel.mini) entfernt — sie wurde nie eingespielt")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
