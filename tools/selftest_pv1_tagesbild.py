#!/usr/bin/env python3
"""Selbsttest PV1 Tagesbild (Futures-Challenges, Finn 22.12.2026): Grenzen und Verteilung des Würfels, Schalter, Mengen-Wache.
Lädt nur die reinen Helfer aus app.py (kein Flask, kein Netz). Abbruch mit Code 1 beim ersten roten Punkt-Block."""
import hashlib
import json
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HIER, "..", "app.py"), encoding="utf-8").read()
rot = []


def ok(b, txt):
    print(("✓ " if b else "✗ ") + txt)
    if not b:
        rot.append(txt)


def stueck(anfang, ende):
    i = src.index(anfang)
    return src[i:src.index(ende, i)]


ns = {"json": json, "re": re, "hashlib": hashlib,
      "AP_PUNKTWERT_FUT": {"NQ": 20.0, "MNQ": 2.0}, "AP_PUFFER_JE_KT_FUT": 20, "AP_GEBUEHR_JE_KT_FUT": 6, "AP_SL_HINTER_BODEN": 50}
exec(stueck("def fest_wurf(text):", "def tw_wurf("), ns)
exec("def _wd_num(x):\n    try:\n        v = float(x)\n        return v if v == v else None\n    except (TypeError, ValueError):\n        return None\n", ns)
exec(stueck("PV_STANDARD = {", "def pv_planer_haken("), ns)
pv_param, pv_gilt, pv_tagesbild = ns["pv_param"], ns["pv_gilt"], ns["pv_tagesbild"]

# ── Schalter ──
p0 = pv_param({})
ok(p0["an"] is False and p0["frei_pct"] == 15.0 and p0["min_usd"] == 100.0, "Standard: aus, frei 15 %, Minimum 100 $")
ok(pv_param({"variation": {"an": "ja"}})["an"] is False, "an nur bei echtem true")
p = pv_param({"variation": {"an": True, "firmen": ["tradeify", "lucidtrading"], "frei_pct": 99, "gewinn": [[0, 200, 1]]}})
ok(p["an"] and p["frei_pct"] == 15.0 and p["gewinn"] == ns["PV_STANDARD"]["gewinn"], "ungültige Felder fallen auf den Standard")
ok(pv_gilt(p, "tradeify", None, "challenge", "u1", "tvv2"), "gilt: HT, Futures-Challenge, Orbit")
ok(not pv_gilt(p, "tradeify", "g-emin", "challenge", "u1", "tvv2"), "anderes Unternehmen: nie")
ok(not pv_gilt(p, "tradeify", None, "funded", "u1", "tvv2") and not pv_gilt(p, "tradeify", None, "challenge", "u1", "tsv2")
   and not pv_gilt(p, "tradeify", None, "phase1", "u1", "mt5"), "Funded, Topstep-Weg und CFD: nie")
ok(not pv_gilt(dict(p, firmen=["apex150"]), "apex150", None, "challenge", "u1", "tvv2"), "Apex: nie, auch wenn eingetragen")
ok(not pv_gilt(p, "ftmofutures", None, "challenge", "u1", "tvv2"), "Firma nicht in der Liste: nie")
pt = dict(p, test_ids=["11111111-1111-1111-1111-111111111111"])
ok(pv_gilt(pt, "tradeify", None, "challenge", "11111111-1111-1111-1111-111111111111", "tvv2") and not pv_gilt(pt, "tradeify", None, "challenge", "u2", "tvv2"),
   "Test-IDs: nur diese IDs")

# ── Unberührt ──
basis = {"groesse": 150000, "ziel": 159000, "rest": 7000, "menge": 2, "puffer": 40, "tp": 3500, "sl": None, "risiko": 4500.0, "stufe": "Etappe"}
for st in ("letzter Trade (Rest bis Ziel)", "Klein-Trade · Rest 200 $", "Gewinntag 1/3 sammeln"):
    w = dict(basis, stufe=st)
    ok(pv_tagesbild(w, "k1", "2026-12-23", p, 2, 3) is w, f"unberührt: {st[:24]}")
ok(pv_tagesbild(dict(basis, symbol="MNQ"), "k1", "2026-12-23", p, 2, 3).get("variation") is None, "unberührt: Plan mit eigenem Symbol")
ok(pv_tagesbild(dict(basis, kette={"nr": 1}), "k1", "2026-12-23", p, 2, 3).get("variation") is None, "unberührt: Kettenplan")
a, b = pv_tagesbild(dict(basis), "k7", "2026-12-23", p, 2, 3), pv_tagesbild(dict(basis), "k7", "2026-12-23", p, 2, 3)
ok(a == b and a is not basis, "gleiches Konto + gleicher Tag = gleiches Tagesbild (Nachplanen ändert nichts)")
ok(pv_tagesbild(dict(basis), "k7", "2026-12-24", p, 2, 3) != a or pv_tagesbild(dict(basis), "k8", "2026-12-23", p, 2, 3) != a, "anderer Tag/anderes Konto würfelt neu")


# ── Massentest je Firmen-Muster ──
def lauf(name, w0, m_min, m_max, n=40000):
    f = {"tp_ueber": 0, "tp_unter": 0, "sl_ueber": 0, "sl_unter": 0, "nq_ueber": 0, "mnq_ueber": 0, "tp_eng": 0, "sl_eng": 0, "stufe": 0, "risiko": 0}
    oben = ohne_sl = mnq = frei = summe = 0
    v_max = w0["sl"] or w0["risiko"]
    for i in range(n):
        w = pv_tagesbild(dict(w0), f"konto-{i}", "2026-12-23", p, m_min, m_max)
        sym = w.get("symbol") or "NQ"
        ppl = 20.0 if sym == "NQ" else 2.0
        f["tp_ueber"] += w["tp"] > w0["tp"]
        f["tp_unter"] += w["tp"] < 100
        f["nq_ueber"] += sym == "NQ" and not (1 <= w["menge"] <= m_max)
        f["mnq_ueber"] += sym == "MNQ" and not (1 <= w["menge"] <= 9)
        f["tp_eng"] += w["tp"] / (w["menge"] * ppl) < 10 - 1e-9
        if w["sl"]:
            f["sl_ueber"] += w["sl"] > v_max
            f["sl_unter"] += w["sl"] < 100
            f["sl_eng"] += w["sl"] / (w["menge"] * ppl) < 10 - 1e-9
            f["risiko"] += w["risiko"] != w["sl"]
        else:
            ohne_sl += 1
            f["risiko"] += w["risiko"] != w0["risiko"]
        f["stufe"] += not (w["stufe"].startswith("Etappe") and "· Tagesbild Ziel" in w["stufe"]) or bool(
            re.search(r"letzter Trade|Rest bis Ziel|Tage sammeln|Gewinntag|Klein|Rest zurück|Mini", w["stufe"], re.I))
        oben += w["tp"] >= 0.9 * w0["tp"]
        mnq += sym == "MNQ"
        frei += bool(w["variation"]["frei"])
        summe += w["tp"]
    ok(not any(f.values()), f"{name}: keine Grenze verletzt ({n} Tage) {'' if not any(f.values()) else f}")
    print(f"   oben (≥ 90 %): {oben / n:.1%} · Schnitt {summe / n / w0['tp']:.1%} vom Optimum · ohne SL {ohne_sl / n:.1%} · MNQ {mnq / n:.1%} · mit freiem Wurf {frei / n:.1%}")
    return oben / n, ohne_sl / n, summe / n / w0["tp"]


o, s, m = lauf("Tradeify 150k (ohne SL, 2–3 NQ)", basis, 2, 3)
ok(0.70 <= o <= 0.78 and 0.55 <= s <= 0.63 and 0.80 <= m <= 0.88, f"Tradeify: Verteilung wie in der Demo (oben {o:.1%}, ohne SL {s:.1%}, Schnitt {m:.1%})")
o, s, m = lauf("FTMO Futures 50k (SL 750, 1 NQ)", dict(basis, groesse=50000, tp=1480, sl=750, risiko=750, menge=1, puffer=20), 1, 1)
ok(s == 0.0, "FTMO Futures: immer ein SL, nie über dem SL des Planers")
lauf("Lucid 50k (ohne SL, 1 NQ, TP 1.150)", dict(basis, groesse=50000, tp=1150, risiko=1200.0, menge=1, puffer=20), 1, 1)
lauf("kleiner Rest-Tag (TP 240)", dict(basis, tp=240), 2, 3, n=10000)
w = dict(basis, tp=90)
ok(pv_tagesbild(w, "k1", "2026-12-23", p, 2, 3) is w, "TP unter dem Minimum: unberührt")

# ── Mengen-Wache und Verdrahtung ──
f = stueck("def ap_menge_fix(plan, regel, phase, balance):", "def ap_menge_wache(jetzt, reg):")
ok("PV_STUFE" in f and f.index("PV_STUFE") < f.index("alt = float(plan.get(\"master_contracts\"))"), "ap_menge_fix lässt Tagesbild-Pläne in Ruhe (vor der Rechnung)")
g = stueck("def ap_menge_wache(jetzt, reg):", "    kids = sorted({str(p.get(\"master_account_id\"))")
ok('.get("variation")' in g, "Mengen-Wache filtert Pläne mit mt5_baseline.variation")
h = stueck("def ap_planen(", "        if not rechnung:\n            continue")
ok(h.index("rv_planer_haken(") < h.index("pv_planer_haken(") < h.index("tt_planer_haken("), "Reihenfolge in ap_planen: Range-Würfel → Tagesbild → Trades pro Tag")
ok('variation=w["variation"]' in src, "Beleg geht als mt5_baseline.variation an den Plan")

print("\nALLES GRÜN" if not rot else f"\n{len(rot)} ROT")
sys.exit(1 if rot else 0)
