#!/usr/bin/env python3
"""Selbsttest PV1 Tagesbild im Planer-Lauf (Finn 22.12.2026: „bitte mach viele Tests“): pv_planer_haken mit der ECHTEN Regel-Rechnung
(ap_konto_rechnen) und den Live-Regeln der Futures-Firmen vom 22.12.2026 — je Firma × Größe × Balance tausende Konten × Tage.
Geprüft: nie über den Planer-Werten, Mindestabstand, Stufen-Texte, Gegenhedge-Firmen unberührt, Mengen-Wache, Trades pro Tag danach."""
import os as _os_mk, sys as _sys_mk
_sys_mk.path.insert(0, _os_mk.path.dirname(_os_mk.path.abspath(__file__)))
import modell_name_test  # noqa: F401
import json
import os
import random
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import selftest_auto_alle_ids as sa  # noqa: E402

rot = []


def ok(b, txt):
    print(("✓ " if b else "✗ ") + txt)
    if not b:
        rot.append(txt)


ns = sa.lade()
src = open(os.path.join(os.path.dirname(HIER), "app.py"), encoding="utf-8").read()


def lade(anfang, ende=None):
    i = src.index(anfang)
    exec(src[i:(src.index(ende, i) if ende else src.index("\n\n\n", i))], ns)


for name, anf in (("fest_wurf", "\ndef fest_wurf("), ("ap_firma_modell", "\ndef ap_firma_modell("), ("ap_menge_fix", "\ndef ap_menge_fix(")):
    if name not in ns or name == "ap_menge_fix":
        lade(anf)
ns.setdefault("AP_MODELLE", ("orbit_v2", "orbit_prio2"))
ns.setdefault("AH_FIRMA", "Apex Trader")
lade("PV_STANDARD = {", "\ndef tt_ein_trade_fest(")
haken, konto_rechnen, menge_fix, notiz = ns["pv_planer_haken"], ns["ap_konto_rechnen"], ns["ap_menge_fix"], ns["ap_notiz"]

FIRMEN = json.loads(r'''[
{"boden": "nachziehend", "namen": ["tradeify"], "route": "tvv2", "dd_usd": 4500, "phasen": {"challenge": {"sl": null, "tp": [3450, 3550], "menge": [1, 3.0], "dd_usd": 4500, "tp_max": 3600, "ziel_pct": 6, "menge_schritt": 1, "puffer_je_menge": {"2": [15, 25], "3": [25, 40]}}}, "symbol": "NQ", "groessen": [150000], "ziel_pct": {"challenge": 6}},
{"boden": "nachziehend", "namen": ["fundednextfutures"], "route": "tvv2", "dd_usd": 4000, "phasen": {"challenge": {"sl": null, "tp": [3050, 3150], "menge": [1, 2], "dd_usd": 4000, "tp_max": 3200, "ziel_pct": 5.333333333333334, "menge_schritt": 1, "puffer_je_menge": {"1": [15, 25], "2": [15, 25]}}}, "symbol": "NQ", "groessen": [50000, 150000], "ziel_pct": {"challenge": 5.333333333333334}, "je_groesse": {"50000": {"dd_usd": 1500, "phasen": {"challenge": {"sl": null, "tp": [900, 980], "menge": [1, 1], "dd_usd": 1500, "tp_max": 1000, "ziel_pct": 5, "menge_schritt": 1, "puffer_je_menge": {"1": [15, 25]}}}, "ziel_pct": {"challenge": 5}}}},
{"boden": "nachziehend", "namen": ["lucidtrading", "lucid"], "route": "tvv2", "dd_usd": 4500, "phasen": {"challenge": {"sl": null, "tp": [3450, 3550], "menge": [2, 2.8], "dd_usd": 4500, "tp_max": 3600, "ziel_pct": 6, "menge_schritt": 1, "puffer_je_menge": {"2": [15, 25], "3": [25, 40]}}}, "symbol": "NQ", "groessen": [50000, 150000], "ziel_pct": {"challenge": 6}, "daily_usd": 2700, "je_groesse": {"50000": {"dd_usd": 2000, "phasen": {"challenge": {"sl": null, "tp": [1150, 1180], "menge": [1, 1], "dd_usd": 2000, "tp_max": 1200, "ziel_pct": 6, "menge_schritt": 1, "puffer_je_menge": {"1": [8, 13]}}}, "daily_usd": 1200}, "150000": {"phasen": {"challenge": {"sl": null, "tp": [3450, 3550], "menge": [2, 3.0], "dd_usd": 4500, "tp_max": 3600, "ziel_pct": 6, "menge_schritt": 1, "puffer_je_menge": {"2": [15, 25], "3": [25, 40]}}}}}},
{"boden": "nachziehend", "namen": ["ftmofutures"], "route": "tvv2", "dd_usd": 3000, "phasen": {"challenge": {"sl": [700, 800], "tp": [1475, 1500], "menge": [1, 1], "dd_usd": 3000, "tp_max": 1500, "ziel_pct": 6, "menge_schritt": 1, "puffer_je_menge": {"1": [15, 25]}}}, "symbol": "NQ", "groessen": [50000], "ziel_pct": {"challenge": 6}, "daily_usd": 1000},
{"boden": "nachziehend", "namen": ["myfundedfutures"], "route": "tvv2", "dd_usd": 4500, "modell": "orbit_prio2", "phasen": {"challenge": {"sl": null, "tp": [4350, 4450], "menge": [1, 2], "dd_usd": 4500, "tp_max": 4500, "ziel_pct": 6, "menge_schritt": 1, "menge_gewichte": {"1": 20, "2": 80}, "puffer_je_menge": {"1": [10, 15], "2": [15, 25]}}}, "symbol": "NQ", "groessen": [150000], "ziel_pct": {"challenge": 6}}
]''')
REGELN = {"variation": {"an": True, "firmen": ["tradeify", "lucidtrading", "fundednextfutures", "ftmofutures", "myfundedfutures", "apextrader"]}}
EIN_TRADE = re.compile(r"letzter Trade|Rest bis Ziel|Tage sammeln|Gewinntag|Klein|Rest zurück|Mini", re.I)
rnd = random.Random(int(os.environ.get("PV_SEED", "2212")))   # PV_SEED=… für weitere Läufe mit anderen Konten/Balancen
gesamt = {"plaene": 0, "tagesbild": 0, "unberuehrt": 0}


def firma(key):
    return next(f for f in FIRMEN if f["namen"][0] == key)


def lauf(key, groesse, n=1500):
    regel = firma(key)
    ziel_pct = ((regel.get("je_groesse") or {}).get(str(groesse)) or {}).get("ziel_pct", regel["ziel_pct"])["challenge"]
    ziel = groesse * (1 + ziel_pct / 100.0)
    f = {"tp_ueber": 0, "tp_unter": 0, "sl_ueber": 0, "nq_ueber": 0, "mnq_ueber": 0, "eng": 0, "stufe": 0, "wache": 0, "final_angefasst": 0, "fehler": 0}
    bild = mnq = mit_sl = 0
    for i in range(n):
        # Balance vom Start bis kurz vors Ziel und auch leicht im Minus — deckt Etappe, letzter Trade, Klein-Trade ab
        bal = round(groesse - 0.3 * regel["dd_usd"] * rnd.random() + (ziel - groesse + 0.3 * regel["dd_usd"]) * rnd.random() ** 1.3, 2)
        u = {x: rnd.random() for x in ("tp", "sl", "menge", "puffer")}
        try:
            w, grund = konto_rechnen(regel, "challenge", bal, u)
        except Exception as e:   # noqa: BLE001
            f["fehler"] += 1
            print("   Regel-Fehler:", type(e).__name__, e)
            continue
        if not w:
            continue
        gesamt["plaene"] += 1
        a = {"id": f"{key}-{groesse}-{i}", "user_id": "u-ht", "account_type": "challenge"}
        w2 = haken(w, {"a": a, "regel": regel, "bal": bal}, "2026-12-23", REGELN, None)
        etappe = str(w["stufe"]).startswith("Etappe") and not w.get("symbol")
        if not etappe:
            f["final_angefasst"] += w2 is not w
            gesamt["unberuehrt"] += 1
            continue
        if not w2.get("variation"):
            if float(w["tp"]) > 100:
                f["fehler"] += 1
            continue
        bild += 1
        gesamt["tagesbild"] += 1
        sym = w2.get("symbol") or "NQ"
        ppl = 20.0 if sym == "NQ" else 2.0
        m_max = int(round(max(konto_rechnen(regel, "challenge", bal, dict(u, menge=1.0))[0]["menge"], 1)))
        v_max = w["sl"] or w["risiko"]
        f["tp_ueber"] += w2["tp"] > w["tp"]
        f["tp_unter"] += w2["tp"] < 100
        f["nq_ueber"] += sym == "NQ" and not (1 <= w2["menge"] <= m_max)
        f["mnq_ueber"] += sym == "MNQ" and not (1 <= w2["menge"] <= 9)
        f["eng"] += w2["tp"] / (w2["menge"] * ppl) < 10 - 1e-9 or bool(w2["sl"] and w2["sl"] / (w2["menge"] * ppl) < 10 - 1e-9)
        f["sl_ueber"] += bool(w2["sl"] and (w2["sl"] > v_max or w2["sl"] < 100)) or bool(w["sl"] and not w2["sl"])
        f["stufe"] += not str(w2["stufe"]).startswith("Etappe") or bool(EIN_TRADE.search(w2["stufe"])) != bool(EIN_TRADE.search(w["stufe"]))
        mnq += sym == "MNQ"
        mit_sl += bool(w2["sl"])
        plan = {"master_contracts": w2["menge"], "master_tp": w2["tp"], "notes": notiz(w2["stufe"], "1.000", bal, "TV")}
        f["wache"] += menge_fix(plan, regel, "challenge", bal)[0] is not None
    ok(not any(f.values()) and bild > 0, f"{key} {groesse // 1000}k: {bild} Tagesbilder, keine Grenze verletzt {'' if not any(f.values()) else f}")
    print(f"   MNQ {mnq / max(bild, 1):.0%} · mit SL {mit_sl / max(bild, 1):.0%}")


for key, gr in (("tradeify", 150000), ("lucidtrading", 150000), ("lucidtrading", 50000), ("fundednextfutures", 150000), ("fundednextfutures", 50000), ("ftmofutures", 50000)):
    lauf(key, gr)
ok(gesamt["tagesbild"] > 3000 and gesamt["unberuehrt"] > 300, f"Abdeckung: {gesamt['plaene']} Pläne, {gesamt['tagesbild']} mit Tagesbild, {gesamt['unberuehrt']} letzte/Klein-Trades unberührt")

# ── Gegenhedge und Ausnahmen: unberührt ──
bal0 = 152000.0
u0 = {"tp": 0.5, "sl": 0.5, "menge": 0.5, "puffer": 0.5}
a0 = {"id": "k-fest", "user_id": "u-ht", "account_type": "challenge"}
wm, _ = konto_rechnen(firma("myfundedfutures"), "challenge", bal0, u0)
ok(wm and haken(wm, {"a": a0, "regel": firma("myfundedfutures"), "bal": bal0}, "2026-12-23", REGELN, None) is wm,
   "MyFundedFutures (Orbit Prio 2 = Hedge je Plan): unberührt, obwohl in der Liste")
wt, _ = konto_rechnen(firma("tradeify"), "challenge", bal0, u0)
kt = {"a": a0, "regel": firma("tradeify"), "bal": bal0}
ok(haken(wt, kt, "2026-12-23", REGELN, "90c616f3-gruppe") is wt, "anderes Unternehmen (Gruppe): unberührt")
ok(haken(wt, kt, "2026-12-23", {"variation": {"an": False, "firmen": ["tradeify"]}}, None) is wt and haken(wt, kt, "2026-12-23", {}, None) is wt,
   "Schalter aus / Einstellung fehlt: unberührt (bitgleich zu vorher)")
ok(haken(wt, dict(kt, a=dict(a0, account_type="funded")), "2026-12-23", REGELN, None) is wt, "Funded-Konto: unberührt")
ok(haken(wt, dict(kt, regel=dict(firma("tradeify"), route="tsv2")), "2026-12-23", REGELN, None) is wt, "Topstep-Weg (tsv2): unberührt")
ok(haken(wt, dict(kt, regel=dict(firma("tradeify"), symbol="MNQ")), "2026-12-23", REGELN, None) is wt, "Regel-Symbol nicht NQ: unberührt")
ok(haken(wt, {"a": a0}, "2026-12-23", REGELN, None) is wt, "kaputter Kandidat: Fehler gefangen, normaler Trade")
w_a, w_b = haken(wt, kt, "2026-12-23", REGELN, None), haken(wt, kt, "2026-12-23", REGELN, None)
ok(w_a == w_b and w_a.get("variation"), "Nachplanen am selben Tag: dasselbe Tagesbild")

# ── Trades pro Tag danach (tt_planer_haken): rechnet mit dem neuen TP als Tagesziel, nie darüber ──
if "tt_planer_haken" not in ns:
    try:
        lade("TT_FIRMEN_STANDARD = (", "# ══ PV1 PLANER-VARIATION")
        lade("\ndef tt_ein_trade_fest(")
        lade("\ndef tt_tagesbild_haupt(")
    except Exception as e:   # noqa: BLE001
        print("   Tagesteilung nicht ladbar:", type(e).__name__, e)
if "tt_planer_haken" in ns and "tt_param" in ns:
    tt_p = ns["tt_param"]({"tagesteilung": {"an": True, "anteile": [60, 22, 10, 8]}})
    f = {"ueber": 0, "fehler": 0, "mnq_falsch": 0}
    geteilt = mnq_tage = mnq_geteilt = 0
    vert = {}
    # 28.12.2026 (Finn: „auch MNQ-Tage dürfen geteilt werden“): Tradeify (selten MNQ) und FTMO Futures (Regel 1 NQ, mnq_weit, 15/40/28/17 — viele MNQ-Tage)
    laeufe = [("tradeify", firma("tradeify"), 150000, 4000, tt_p, REGELN)]
    try:
        _ff = firma("ftmofutures")
        _rf = json.loads(json.dumps(REGELN))
        _rf.setdefault("variation", {}).setdefault("je_firma", {})["ftmofutures"] = {"mnq_weit": True, "frei_pct": 25, "abstand_faktor": [0.5, 1.6]}
        laeufe.append(("ftmofutures", _ff, 50000, 1500, dict(tt_p, anteile=[15.0, 40.0, 28.0, 17.0], haupt_pct=[50.0, 90.0], min_tp_usd=200.0), _rf))
    except Exception as e:   # noqa: BLE001
        print("   FTMO Futures nicht in den Test-Regeln:", type(e).__name__, e)
    for fname, freg, bal0, bspan, ttp, regeln_l in laeufe:
        for i in range(3000):
            bal = bal0 + rnd.random() * bspan
            w, _ = konto_rechnen(freg, "challenge", bal, {x: rnd.random() for x in ("tp", "sl", "menge", "puffer")})
            if not w:
                continue
            w2 = haken(w, {"a": dict(a0, id=f"tt-{fname}-{i}"), "regel": freg, "bal": bal}, "2026-12-23", regeln_l, None)
            try:
                w3 = ns["tt_planer_haken"](w2, freg, "challenge", ttp, rnd)
            except Exception as e:   # noqa: BLE001
                f["fehler"] += 1
                print("   Tagesteilung-Fehler:", type(e).__name__, e)
                continue
            k = w3.get("kette") if isinstance(w3.get("kette"), dict) else None
            geteilt += bool(k)
            vert.setdefault(fname, {}).setdefault(int(k["von"]) if k else 1, [0])[0] += 1
            f["ueber"] += w3["tp"] > w2["tp"] or bool(k and k.get("tagesziel", 0) > w2["tp"])
            if w2.get("symbol") == "MNQ":
                mnq_tage += 1
                if k:
                    mnq_geteilt += 1
                    tb = k.get("tagesbild") or {}
                    # geteilter MNQ-Tag: bleibt MNQ, nie mehr Kontrakte als das Tagesbild, Haupt-Menge in NQ-Einheiten, Beleg für spätere Haupt-Teile
                    f["mnq_falsch"] += bool(w3.get("symbol") != "MNQ" or float(w3["menge"]) > float(w2["menge"]) + 1e-9
                                        or abs(float(k["haupt_menge"]) - float(w2["menge"]) / 10.0) > 1e-9
                                        or tb.get("menge") != w2["menge"] or tb.get("symbol") != "MNQ"
                                        or (w3.get("sl") and w2.get("sl") and float(w3["sl"]) > float(w2["sl"]) + 0.01))
    ok(not any(f.values()) and geteilt > 300, f"Trades pro Tag nach dem Tagesbild: {geteilt} geteilt, Tagesziel nie über dem Tagesbild {'' if not any(f.values()) else f}")
    for _fn, _v in vert.items():
        _s = sum(x[0] for x in _v.values())
        print(f"   {_fn}: Trades pro Tag " + " · ".join(f"{n}: {round(_v[n][0] * 100 / _s)} %" for n in sorted(_v)))
    ok(mnq_tage > 100 and mnq_geteilt > mnq_tage * 0.3, f"MNQ-Tage werden geteilt: {mnq_geteilt} von {mnq_tage}")
    if "tt_tagesbild_haupt" in ns:
        th = ns["tt_tagesbild_haupt"]
        wh = {"menge": 1, "tp": 1490, "sl": 760, "risiko": 760}
        x = th(wh, {"menge": 5, "symbol": "MNQ", "sl": 412})
        ok(x["menge"] == 5 and x["symbol"] == "MNQ" and x["sl"] == 412 and x["risiko"] == 412 and x["tp"] == 1490, "späterer Haupt-Teil: MNQ + SL aus dem Tagesbild, TP-Deckel bleibt")
        ok(th(wh, {"menge": 5, "symbol": "MNQ", "sl": 900})["sl"] == 760, "SL nie über dem Planer-SL")
        ok(th({"menge": 2, "tp": 3000, "sl": None, "risiko": 4500}, {"menge": 7, "symbol": "MNQ", "sl": 600}).get("sl") is None, "Firma ohne SL: bleibt ohne SL")
        ok(th(wh, {"menge": 12, "symbol": "MNQ"}) is wh and th(wh, {"menge": 2, "symbol": "NQ"}) is wh and th(wh, None) is wh, "kaputter Beleg: unverändert")
else:
    print("– Trades pro Tag: Helfer nicht im Lader, übersprungen")

print("\nALLES GRÜN" if not rot else f"\n{len(rot)} ROT")
sys.exit(1 if rot else 0)
