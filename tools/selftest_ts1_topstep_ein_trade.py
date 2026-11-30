#!/usr/bin/env python3
"""Selbsttest TS1 TOPSTEP EIN-TRADE-TAG (app.py ts1_*, ap_kette_trade1/2, ap_planen — Finn 30.11.2026: „beim Topstep-Planer … Aktuell werden immer zwei
Trades gemacht, bitte ändere das zu 75 %: immer nur ein Trade wird gemacht, also +4.500 oder halt − dieses Daily Loss. Zu 25 % wird das Ganze in zwei Trades
gemacht, wie es gerade ist.“).

Aufruf:  python3 tools/selftest_ts1_topstep_ein_trade.py
Ohne Netz, Platzhalter-IDs. Prüft:
 1 Würfel: fest je Konto × Tag, gleichverteilt (75 % ≈ 75 %), unabhängig vom Handels-Würfel, 0/keine Zeile = nie, 100 = immer; Anteil je Unternehmen
   (HT-Zeile gilt nicht für ein Unternehmen ohne eigene Zeile), Kontext/Werte nicht lesbar = 0; tw_werte liest die neue Zeile, die Karte (TW_EINST) nicht.
 2 Rechnung: Ein-Trade-Tag = TP Tagesziel / SL Verlustgrenze des Tages, Flags ein_trade + ein_wurf, Lots wie Trade 1; Zwei-Trade-Tag bitgleich zu vorher;
   Reparatur-Tag unverändert; letzter Tag (Rest ≤ Tagesziel) = Rest + Puffer; Kette ohne DLL.
 3 Kein Trade 2: ap_kette_trade2 riegelt, ap_kette_letzter_trade = letzter Trade, ap_kette_lesen_bis = None, ap_kette_tick legt nichts an (Zwei-Trade-Tag schon).
 4 ap_planen (Probelauf, nachgebaute DB): je Topstep-Konto genau EIN Plan; die gewürfelten Konten Ein-Trade (TP 4.450–4.550 fest je Konto × Tag / SL 2.700–2.850), die übrigen
   „Topstep-Kette 1/2“ mit den Trade-1-Spannen; mit 0 % kein einziger Ein-Trade-Tag; zweiter Lauf am selben Tag = dieselben Konten.
 5 SQL-Datei: Check erweitert, HT 75, idempotent, keine Zeile für ein Unternehmen.
(Mit „--wo <regex>“ druckt die Datei Zeilennummern aus app.py — Suchhilfe beim Bauen.)"""
import os
import random
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import selftest_auto_delta as sd  # noqa: E402

if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "--wo":
    _s = open(sd.APP, encoding="utf-8").read()
    for _m in re.finditer(sys.argv[2], _s, re.M):
        print(_s.count("\n", 0, _m.start()) + 1, _m.group(0)[:330])
    sys.exit(0)

SQL = os.path.join(os.path.dirname(HIER), "sql", "2026-11-30_ts1_topstep_ein_trade.sql")
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


TOPSTEP = {"namen": ["topstep"], "route": "tsv2", "symbol": "NQ", "boden": "nachziehend", "dd_usd": 4500, "groessen": [150000],
           "ziel_pct": {"challenge": 6}, "planen": True,
           "phasen": {"challenge": {"sl": None, "tp": [4350, 4450], "menge": [2, 3], "dd_usd": 4500, "tp_max": 4500, "ziel_pct": 6,
                                    "menge_schritt": 1, "puffer_je_menge": {"2": [15, 25], "3": [25, 40]}}}}
KETTE = dict(TOPSTEP, kette={"menge_gewichte": {"1": 20, "2": 70, "3": 10}})
HT1, HT2, EMIN_ID, GID = sd.U1, sd.U2, "00000000-0000-0000-0000-0000000000e1", "00000000-0000-0000-0000-0000000000a9"
TAG = "2026-12-01"


def ts1_laden(ns):
    """Den TS1-Block (Konstanten + ts1_*) und fest_wurf aus app.py in den Namensraum des Laders ziehen."""
    src = open(sd.APP, encoding="utf-8").read()

    def block(name):
        i = src.index(f"\ndef {name}(") + 1
        return src[i:src.find("\n\n\n", i)]
    for k in ("TS1_PLANER", "TS1_STANDARD_PCT"):
        exec(re.search(rf"^{k} = .*$", src, re.M).group(0), ns)
    for f in ("fest_wurf", "ts1_wurf", "ts1_tp_wurf", "ts1_ein_trade", "ts1_pct_von", "ts1_pct", "ts1_ein_trade_konto"):
        exec(block(f), ns)
    for f in ("ap_kette_trade1", "ap_kette_trade2", "ap_kette_letzter_trade", "ap_kette_lesen_bis", "ap_kette_angefressen"):
        if f not in ns:
            exec(block(f), ns)
    return src


def main():
    a = sd.lade()
    src = ts1_laden(a)
    R = a["ap_konto_rechnen"]
    try:   # ganze Datei übersetzen (wie tools/selftest_fn2_fnf_payout.py) — ein Syntaxfehler irgendwo in app.py fällt hier auf, nicht erst auf Railway
        compile(src, "app.py", "exec")
        check(True, "app.py übersetzt als Ganzes (Syntax)")
    except SyntaxError as e:
        check(False, f"app.py übersetzt als Ganzes (Syntax) — Zeile {e.lineno}: {e.msg}")

    # ── 1 Würfel + Einstellung ────────────────────────────────────────────────────────────────────────────────────────────
    W, E, PV, PCT, EK = a["ts1_wurf"], a["ts1_ein_trade"], a["ts1_pct_von"], a["ts1_pct"], a["ts1_ein_trade_konto"]
    w1 = W("konto-1", TAG)
    check(w1 == W("konto-1", TAG) == W("konto-1", TAG + "T03:00:00Z") and 0 <= w1 < 1 and w1 != W("konto-1", "2026-12-02") and w1 != W("konto-2", TAG),
          "Wurf fest je Konto × Tag (jeder Lauf gleich), anderer Tag / anderes Konto = anderer Wurf")
    n = 20000
    ein = sum(1 for x in range(n) if E(f"konto-{x}", TAG, 75))
    check(0.735 <= ein / n <= 0.765, f"75 % → {ein / n:.3%} der Konto-Tage sind Ein-Trade-Tage (Toleranz ±1,5 %)")
    tage = [(datetime(2026, 12, 1) + timedelta(days=d)).strftime("%Y-%m-%d") for d in range(400)]
    je_konto = sum(1 for t in tage if E("konto-fest", t, 75)) / len(tage)
    check(0.68 <= je_konto <= 0.82, f"ein Konto über 400 Tage: {je_konto:.1%} Ein-Trade-Tage (≈ 75 %, jeden Tag neu gewürfelt)")
    TPW = a["ts1_tp_wurf"]
    tps = [round(4450 + 100 * TPW(f"konto-{x}", TAG)) for x in range(n)]
    check(TPW("konto-1", TAG) == TPW("konto-1", TAG + "T05:00:00Z") and TPW("konto-1", TAG) != W("konto-1", TAG)
          and min(tps) == 4450 and max(tps) == 4550 and 4490 <= sum(tps) / n <= 4510 and all(4450 <= t <= 4550 for t in tps),
          f"TP-Wurf: fest je Konto × Tag, eigener Schlüssel (≠ Ein-Trade-Wurf), gleichverteilt 4.450–4.550 (Mittel {sum(tps) / n:.0f})")
    check(not any(E(f"k{x}", TAG, 0) or E(f"k{x}", TAG, None) or E(f"k{x}", TAG, "") for x in range(300)) and all(E(f"k{x}", TAG, 100) for x in range(300))
          and not E("", TAG, 100), "0 % / keine Zeile → nie, 100 % → immer, ohne Konto-ID → nie")
    tw = lambda k: int(__import__("hashlib").sha256(f"tw1|challenge_futures|{k}|{TAG}".encode()).hexdigest()[:13], 16) / float(16 ** 13)   # noqa: E731
    beide = [(E(f"konto-{x}", TAG, 75), tw(f"konto-{x}") * 100 < 85) for x in range(n)]
    p_ein_wenn_handelt = sum(1 for e, h in beide if e and h) / max(1, sum(1 for _e, h in beide if h))
    check(0.73 <= p_ein_wenn_handelt <= 0.77, f"unabhängig vom Handels-Würfel: unter den Konten, die heute handeln, {p_ein_wenn_handelt:.1%} Ein-Trade (eigener Schlüssel „ts1|“)")
    werte = {("topstep_ein_trade", ""): 75.0, ("challenge_futures", ""): 85.0}
    ktx = {"ok": True, "gid_von": {EMIN_ID: GID}}
    check(PV(werte, None) == 75.0 and PV(werte, "") == 75.0 and PV(werte, GID) == 0.0 and PV({}, None) == 0.0 and PV({("topstep_ein_trade", ""): 140}, None) == 0.0,
          "Anteil je Unternehmen: HT 75, Unternehmen ohne eigene Zeile 0 (erbt nicht), ohne Werte 0, ungültiger Wert 0")
    check(PCT(HT1, werte, ktx) == 75.0 and PCT(EMIN_ID, werte, ktx) == 0.0 and PCT(EMIN_ID, {**werte, ("topstep_ein_trade", GID): 40.0}, ktx) == 40.0
          and PCT(HT1, {}, ktx) == 0.0 and PCT(HT1, werte, {"ok": False}) == 0.0 and PCT(HT1, werte, {}) == 0.0,
          "ts1_pct: HT 75 · Mitglied eines Unternehmens 0 bzw. dessen eigene Zeile · Werte leer / Kontext nicht sicher lesbar → 0 (zwei Trades wie bisher)")
    kid_ein = next(f"k{x}" for x in range(999) if E(f"k{x}", TAG, 75))
    kid_zwei = next(f"k{x}" for x in range(999) if not E(f"k{x}", TAG, 75))
    _ktx_alt, _pr_alt = a.get("ap_unt_kontext"), a.get("print")

    def _wirft(frisch=False):
        raise RuntimeError("weg")
    a["ap_unt_kontext"], a["print"] = _wirft, (lambda *x, **k: None)
    wirft_falsch = EK({"id": kid_ein, "user_id": HT1}, TAG, werte, None) is False      # ohne Kontext liest ts1_pct ihn selbst — Fehler → zwei Trades
    a["ap_unt_kontext"] = _ktx_alt
    if _pr_alt is None:
        a.pop("print", None)
    else:
        a["print"] = _pr_alt
    check(EK({"id": kid_ein, "user_id": HT1}, TAG, werte, ktx) is True and EK({"id": kid_zwei, "user_id": HT1}, TAG, werte, ktx) is False
          and EK({"id": kid_ein, "user_id": EMIN_ID}, TAG, werte, ktx) is False and EK(None, TAG, werte, ktx) is False and wirft_falsch,
          "ts1_ein_trade_konto: HT-Konto nach Wurf, Unternehmens-Konto nie, kein Konto / Kontext wirft → False")
    # tw_werte nimmt die neue Zeile mit, die Karte „Handels-Würfel“ (TW_EINST) kennt sie nicht
    i = src.index("# ══ TW1 HANDELS-WÜRFEL")
    j = src.index('@app.route("/admin/handel-wuerfel"', i)
    zeilen = [{"planer": "topstep_ein_trade", "gruppe": "", "pct": 75}, {"planer": "challenge_futures", "gruppe": "", "pct": 85}, {"planer": "fremd", "gruppe": "", "pct": 1}]
    b = {"hashlib": __import__("hashlib"), "time": __import__("time"), "threading": __import__("threading"), "_wd_num": a["_wd_num"],
         "sb_select": lambda tab, prm: list(zeilen), "ap_unt_kontext": lambda frisch=False: ktx, "print": lambda *x, **k: None}
    exec(src[i:j], b)
    gelesen = b["tw_werte"](frisch=True)
    check(gelesen == {("topstep_ein_trade", ""): 75.0, ("challenge_futures", ""): 85.0} and "topstep_ein_trade" not in b["TW_EINST"]
          and b["tw_pct"]("challenge_futures", HT1, gelesen, ktx) == 85.0 and b["ts1_pct"](HT1, None, ktx) == 75.0,
          f"tw_werte liest die Zeile topstep_ein_trade mit (fremde Arten nicht), TW_EINST/Karte unverändert, Handels-Würfel-Wert bleibt 85 ({gelesen})")

    # ── 2 Rechnung in ap_kette_trade1 ─────────────────────────────────────────────────────────────────────────────────────
    us = [{"tp": u, "sl": 1 - u, "menge": u, "puffer": u} for u in (0.0, 0.19, 0.37, 0.5, 0.81, 0.999)]
    alt = [R(KETTE, "challenge", 150000.0, dict(u)) for u in us]
    check(all(R(KETTE, "challenge", 150000.0, dict(u, ein_trade=False)) == x for u, x in zip(us, alt))
          and all("ein_trade" not in x[0]["kette"] and "ein_wurf" not in x[0]["kette"] and "t2_grund" not in x[0]["kette"]
                  and 1950 <= x[0]["tp"] <= 2650 and 1250 <= x[0]["sl"] <= 1750 and "Topstep-Kette 1/2 (Tagesziel +4.500 $)" == x[0]["stufe"] for x in alt),
          "Zwei-Trade-Tag: ohne Wurf bzw. ein_trade False bitgleich zu vorher (Trade 1 TP 1.950–2.650 / SL 1.250–1.750, „Topstep-Kette 1/2“, keine neuen Felder)")
    neu = [R(KETTE, "challenge", 150000.0, dict(u, ein_trade=True, ein_tp=u["tp"]))[0] for u in us]
    check(all(4450 <= w["tp"] <= 4550 and w["tp"] == round(w["tp"]) and w["tp"] == round(4450 + 100 * u["tp"]) and w["tp"] == w["kette"]["tagesziel"]
              and w["sl"] == w["kette"]["verlust_grenze"] == 3000 - w["kette"]["dll_puffer"] and 2700 <= w["sl"] <= 2850 and w["risiko"] == w["sl"]
              for u, w in zip(us, neu)) and len({w["sl"] for w in neu}) > 1 and len({w["tp"] for w in neu}) > 3,
          f"Ein-Trade-Tag frisch (150.000): TP 4.450–4.550 aus u[ein_tp] (ganze $, = kette.tagesziel), SL = Verlustgrenze 2.700–2.850 ({[(w['tp'], w['sl']) for w in neu]})")
    check([R(KETTE, "challenge", 150000.0, dict(us[3], ein_trade=True, ein_tp=x))[0]["tp"] for x in (0.0, 0.5, 0.9999)] == [4450, 4500, 4550]
          and R(KETTE, "challenge", 150000.0, dict(us[3], ein_trade=True))[0]["tp"] == 4500
          and R(dict(TOPSTEP, kette=dict(KETTE["kette"], ein_trade_tp=[4400, 4600])), "challenge", 150000.0, dict(us[3], ein_trade=True, ein_tp=0.0))[0]["tp"] == 4400,
          "TP-Spanne: u 0 → 4.450, 0,5 → 4.500, ~1 → 4.550; ohne ein_tp Mitte 4.500; Spanne aus kette.ein_trade_tp (Einstellung) gilt, Standard sonst")
    check(all(w["kette"].get("ein_trade") is True and w["kette"].get("ein_wurf") is True and w["kette"].get("t2_grund") == a["AP_KETTE_EIN_GRUND"]
              and not w["kette"].get("reparatur") and w["kette"].get("angefressen") is False and w["kette"]["nr"] == 1 and "von" not in w["kette"]
              and w["kette"]["tag_typ"] == "erster" for w in neu),
          "Block kette: ein_trade + ein_wurf + t2_grund, nicht reparatur/angefressen, nr 1 ohne von (bleibt im Ketten-Weg, nicht WS2), Tag-Typ wie bisher")
    check(all(w["stufe"] == f"Topstep-Kette Ein-Trade-Tag · 1 Trade (+{w['tp']:,} $ oder −{w['sl']:,} $)".replace(",", ".") for w in neu),
          f"Stufe im Planer: „{neu[0]['stufe']}“")
    check([w["menge"] for w in neu] == [x[0]["menge"] for x in alt] and {w["menge"] for w in neu} <= {1, 2, 3},
          f"Lots wie Trade 1 (gleiche Spanne/Gewichte, gleicher Zufallsanteil): {[w['menge'] for w in neu]}")
    # nach Gewinn-/Verlusttag gesund (Abstand MLL ≥ DLL)
    wv = R(KETTE, "challenge", 148750.0, dict(us[3], ein_trade=True, ein_tp=0.2), peak=150000.0)[0]
    check(wv["tp"] == 4470 and wv["sl"] == 2775 and wv["kette"]["mll"] == 145500.0 and wv["kette"]["ein_wurf"] is True and wv["kette"]["tag_typ"] == "normal",
          f"148.750 (gesund, Abstand MLL 3.250): Ein-Trade TP 4.470 (u 0,2) / SL 2.775 ({wv['tp']}, {wv['sl']})")
    # letzter Tag: Rest ≤ Tagesziel → TP = Rest + Puffer (wie bisher das Tagesziel des letzten Tags)
    wf = R(KETTE, "challenge", 156000.0, dict(us[3], ein_trade=True), peak=156000.0)[0]
    check(3025 <= wf["tp"] <= 3040 and wf["tp"] == wf["kette"]["tagesziel"] and wf["sl"] == 2775 and wf["kette"]["tag_typ"] == "final" and wf["kette"]["ein_wurf"] is True,
          f"letzter Tag (156.000, Rest 3.000): Ein-Trade TP = Rest + Puffer {wf['tp']}, SL 2.775")
    # TS1b: gewürfelter TP unter dem Rest darf die Kette nie knapp unter dem Ziel stehen lassen (AP_REST_MIN = Rest von Hand)
    wr1 = R(KETTE, "challenge", 154480.0, dict(us[3], ein_trade=True, ein_tp=0.1), peak=154480.0)[0]       # Rest 4.520, gewürfelt 4.460 → 60 $ übrig
    check(wr1["tp"] == wr1["kette"]["tagesziel"] and 4545 <= wr1["tp"] <= 4560 and wr1["kette"]["tag_typ"] == "final",
          f"Rest 4.520, gewürfelt 4.460 (60 $ blieben übrig < AP_REST_MIN): TP = Rest + Puffer {wr1['tp']}, Finaler Tag")
    wr2 = R(KETTE, "challenge", 154350.0, dict(us[3], ein_trade=True, ein_tp=0.0), peak=154350.0)[0]       # Rest 4.650, gewürfelt 4.450 → 200 $ übrig ≥ 100
    check(wr2["tp"] == 4450 and wr2["kette"]["tag_typ"] == "normal", f"Rest 4.650, gewürfelt 4.450 (200 $ bleiben ≥ AP_REST_MIN): TP 4.450 ({wr2['tp']})")
    wr3 = R(KETTE, "challenge", 154400.0, dict(us[3], ein_trade=True, ein_tp=0.0), peak=154400.0)[0]       # Rest 4.600 = Grenze → letzter Tag (TS1c)
    check(wr3["tp"] == wr3["kette"]["tagesziel"] and 4625 <= wr3["tp"] <= 4640 and wr3["kette"]["tag_typ"] == "final",
          f"Rest 4.600 (= Tagesziel + AP_REST_MIN): letzter Tag, TP = Rest + Puffer {wr3['tp']}")
    haengt = []
    for x in (0.0, 0.05, 0.1, 0.33, 0.5, 0.77, 0.9999):
        for start in (150000.0, 150013.0, 150060.0, 150110.0, 150150.0, 150480.0, 152000.0):
            bal, tage_n = start, 0
            while bal < 159000.0 and tage_n < 10:
                w_, g_ = R(KETTE, "challenge", bal, dict(us[3], ein_trade=True, ein_tp=x), peak=bal)
                if not w_:
                    haengt.append((x, start, bal, g_))
                    break
                bal, tage_n = bal + w_["tp"], tage_n + 1
            if bal < 159000.0 and not (haengt and haengt[-1][1] == start and haengt[-1][0] == x):
                haengt.append((x, start, bal, "nach 10 Tagen nicht am Ziel"))
    check(not haengt, f"Kette nur aus Ein-Trade-Gewinntagen (TP-Anteil 0 … 1, 7 Startstände): erreicht 159.000 immer, nie „Rest von Hand“ ({haengt[:3]})")

    # TS1c (Prüfer zu TS1b): nach einem Ein-Trade-Tag mit TP ≠ 4.500 holt auch ein ZWEI-Trade-Tag den Rest — letzter Tag ab Rest ≤ Tagesziel + AP_REST_MIN
    KR_ = a["ap_kette_regel"](KETTE)
    z1 = R(KETTE, "challenge", 154460.0, dict(us[3]), peak=154460.0)[0]          # 150.000 → Ein-Trade 4.460 → Rest 4.540, nächster Tag zwei Trades
    check(z1["kette"]["tagesziel"] >= 4540 + 25 and z1["kette"]["tag_typ"] == "final" and "1/2" in z1["stufe"],
          f"Rest 4.540 am Zwei-Trade-Tag: Tagesziel = Rest + Puffer {z1['kette']['tagesziel']} (vorher fest 4.500 → 40 $ „Rest von Hand“), Finaler Tag")
    t2z, _g = a["ap_kette_trade2"](z1["kette"], 154460.0, 154460.0 + 2000, KETTE, KR_, 0.5)
    check(t2z and 154460.0 + 2000 + t2z["tp"] >= 159000.0, f"… Trade 2 nach T1 +2.000 holt das Ziel 159.000 (TP2 {t2z and t2z['tp']})")
    z2 = R(KETTE, "challenge", 154540.0, dict(us[3]), peak=154540.0)[0]          # umgekehrt: Ein-Trade 4.540 → Rest 4.460
    check(z2["kette"]["tagesziel"] >= 4460 + 25 and z2["kette"]["tag_typ"] == "final", f"umgekehrt Rest 4.460 (nach TP 4.540): Rest + Puffer {z2['kette']['tagesziel']}")
    z3 = R(KETTE, "challenge", 154390.0, dict(us[3]), peak=154390.0)[0]          # Rest 4.610 > 4.600 → normaler Tag 4.500, danach 110 $ ≥ AP_REST_MIN
    check(z3["kette"]["tagesziel"] == 4500 and 4610 - 4500 >= 100, f"Rest 4.610: Zwei-Trade-Tag weiter 4.500 (übrig 110 ≥ AP_REST_MIN) ({z3['kette']['tagesziel']})")
    z4 = R(KETTE, "challenge", 154500.0, dict(us[3]), peak=154500.0)[0]
    check(4525 <= z4["kette"]["tagesziel"] <= 4540, f"Rest genau 4.500: wie vor TS1c Rest + Puffer ({z4['kette']['tagesziel']})")
    for b_, rest_ in ((149950.0, 9050), (149920.0, 9080), (149990.0, 9010)):    # knapp über 2 × Tagesziel
        z5 = R(KETTE, "challenge", b_, dict(us[3]), peak=150000.0)[0]
        check(z5["kette"]["tagesziel"] == 4500 and rest_ - 4500 <= 4600, f"Rest {rest_}: erster Tag 4.500, danach Rest {rest_ - 4500} ≤ 4.600 = letzter Tag")
    # Kettensimulation: zufällige Folge Ein/Zwei, TP über die ganze Spanne, Gewinn/Verlust je Trade — nie „Rest von Hand“
    sim = random.Random(20261130)
    stats, haengt2 = {"ziel": 0, "blow": 0, "offen": 0}, []
    for lauf_ in range(3000):
        bal = peak = 150000.0
        for _tag in range(40):
            if bal >= 159000.0:
                stats["ziel"] += 1
                break
            u_ = {"tp": sim.random(), "sl": sim.random(), "menge": sim.random(), "puffer": sim.random()}
            if sim.random() < 0.75:
                u_.update(ein_trade=True, ein_tp=sim.random())
            w_, g_ = R(KETTE, "challenge", bal, u_, peak=peak)
            if not w_:
                if "geblowt" in str(g_) or "Boden" in str(g_):
                    stats["blow"] += 1
                else:
                    haengt2.append((lauf_, round(bal, 2), g_))
                break
            start = bal
            if sim.random() < 0.5:
                bal += w_["tp"]
            else:
                bal -= w_["sl"]
            k_ = w_["kette"]
            if not (k_.get("ein_trade") or k_.get("reparatur")):
                w2_, g2_ = a["ap_kette_trade2"](k_, start, bal, KETTE, KR_, sim.random())
                if w2_:
                    bal += w2_["tp"] if sim.random() < 0.5 else -w2_["sl"]
            peak = max(peak, bal)
        else:
            stats["offen"] += 1
    check(not haengt2 and stats["ziel"] > 300 and stats["blow"] > 300,
          f"Kettensimulation 3.000 Konten (gemischte Ein-/Zwei-Trade-Tage, TP 4.450–4.550, Gewinn/Verlust): nie ein anderer Grund als geblowt/Ziel — {stats} {haengt2[:3]}")

    # Reparatur-Tag bleibt genau wie vorher — der Wurf ändert dort nichts
    ra = R(KETTE, "challenge", 147000.0, dict(us[3]), peak=150000.0)
    rb = R(KETTE, "challenge", 147000.0, dict(us[3], ein_trade=True), peak=150000.0)
    check(ra == rb and ra[0]["kette"].get("reparatur") is True and "ein_wurf" not in ra[0]["kette"] and ra[0]["sl"] == 1700
          and "Reparatur-Tag · 1 Trade" in ra[0]["stufe"], "Reparatur-Tag (angefressen): mit und ohne Wurf bitgleich, kein ein_wurf")
    ga = R(KETTE, "challenge", 147400.0, dict(us[3], ein_trade=True), peak=152000.0)
    check(ga[0] is None and "geblowt?" in ga[1], "Balance unter dem MLL: weiter kein Plan, auch mit Wurf")
    # Kette ohne DLL (alte Regel): Verlustgrenze DD + blow_puffer
    ALT = dict(TOPSTEP, kette={"daily_usd": 0})
    wo = R(ALT, "challenge", 150000.0, dict(us[3], ein_trade=True, ein_tp=0.9999))[0]
    check(wo["tp"] == 4550 and wo["sl"] == 4700 and wo["kette"]["ein_wurf"] is True, f"Kette ohne DLL: Ein-Trade TP 4.550 / SL 4.700 (DD + 200) ({wo['tp']}, {wo['sl']})")
    ohne, _ = R(TOPSTEP, "challenge", 150000.0, dict(us[3], ein_trade=True))
    check(ohne["sl"] is None and "kette" not in ohne, "Firma ohne Kette: der Wurf ändert nichts (ein Trade ohne SL wie bisher)")

    # ── 3 Kein Trade 2 ────────────────────────────────────────────────────────────────────────────────────────────────────
    KR = a["ap_kette_regel"](KETTE)
    T2 = lambda k, b0, b1: a["ap_kette_trade2"](k, b0, b1, KETTE, KR, 0.3)   # noqa: E731
    k_ein, k_zwei = neu[3]["kette"], alt[3][0]["kette"]
    for b1 in (147225.0, 154500.0, 150000.0, 151800.0):
        g = T2(k_ein, 150000.0, b1)
        check(g == (None, a["AP_KETTE_EIN_GRUND"]), f"Ein-Trade-Tag, Ende {b1:,.0f}: kein Trade 2 ({g[1]})".replace(",", "."))
    v, g = T2(k_zwei, 150000.0, 148750.0)
    check(v and not g and v["tp"] == 5750 and v["sl"] == k_zwei["verlust_grenze"] - 1250, f"Zwei-Trade-Tag: Trade 2 wie bisher (T1 −1.250 → TP 5.750 / SL {v and v['sl']})")
    v2, _ = T2({"nr": 1, "tagesziel": 4500, "verlust_grenze": 2775, "ein_trade": True}, 150000.0, 148750.0)
    check(v2 is not None, "alter Plan nur mit ein_trade (ohne ein_wurf, ohne reparatur): Riegel greift nicht — läuft wie vor TS1")
    L = a["ap_kette_letzter_trade"]
    check(L(k_ein, (150000.0, 151000.0), KETTE, KR) is True and L(k_zwei, (150000.0, 151000.0), KETTE, KR) is False,
          "ap_kette_letzter_trade: Ein-Trade-Tag = letzter Trade des Tages (Tagesergebnis zum Abhaken), Zwei-Trade-Tag nach T1 +1.000 nicht")
    BER = ZoneInfo("Europe/Berlin")
    lb = a["ap_kette_lesen_bis"]
    ende = datetime(2026, 12, 1, 9, 58, tzinfo=BER).isoformat()
    check(lb(k_ein, ende, KR, BER) is None and lb(k_zwei, ende, KR, BER) is not None, "ap_kette_lesen_bis: Ein-Trade-Tag None (kein Warten auf Trade 2), Zwei-Trade-Tag bis t2_bis")

    # ap_kette_tick: Trade 1 fertig gelesen → Ein-Trade-Tag legt nichts an, Zwei-Trade-Tag legt Trade 2 an
    jetzt = datetime(2026, 12, 1, 10, 2, tzinfo=BER).astimezone(timezone.utc)
    mitt = datetime(2026, 12, 1, tzinfo=BER)

    def t1(pid, kette):
        return {"id": pid, "user_id": HT1, "master_account_id": "k-ts", "master_firm": "Topstep", "master_name": "TS-000000", "master_symbol": "NQZ6",
                "richtung": "buy", "auto_plan": True, "auto_bestaetigt_at": "2026-11-30T22:00:00Z", "planned_for": TAG, "status": "review",
                "ended_at": (mitt + timedelta(hours=9, minutes=58)).isoformat(),
                "mt5_baseline": {"kette": dict(kette), "tv": {"balance_start": 150000}, "final": {"balance_end": 148750, "quelle": "puls", "plattform": "tsx"}}}
    zustand = {"t1": [], "ins": []}
    gruende = []

    def sb_select(table, params):
        if table == "auto_plan_regeln":
            return [{"id": 1, "zeiten": {"tz": "Europe/Berlin", "fenster": [["00:00", "14:30", 50], ["14:30", "16:30", 50]], "start_bis": "16:30"},
                     "regeln": {"firmen": [KETTE], "ausgleich": {"laufzeit_min": 180}}}]
        if table == "trade_plans" and params.get("route") == "eq.tsv2" and params.get("status") == "in.(review,completed)":
            return [dict(x) for x in zustand["t1"]]
        if table == "trade_plans" and "mt5_baseline->kette->>vor" in params:
            return [{"id": "x", "vor": x["mt5_baseline"]["kette"]["vor"]} for x in zustand["ins"]]
        return []
    c = sd.lade()
    ts1_laden(c)
    c.update({"sb_select": sb_select, "requests": __import__("requests"), "sb_insert": lambda t, z: zustand["ins"].append(z) or z,
              "_ap_kette_grund": lambda t1_, g: gruende.append((t1_["id"], g)), "_ap_sperren": lambda: set(),
              "ap_kette_abhaken": lambda j=None: [], "ap_kette_startwert_neu": lambda j=None: [],
              "_ap_stand_laden": lambda reg, j=None, *x, **k: {"mitternacht": mitt, "jetzt_min": (j - mitt).total_seconds() / 60.0, "zeiten": reg["zeiten"], "offen": [],
                                                               "geplant": [], "folgetag": [], "starts_heute": [], "id_fest": {}, "firmen": [KETTE]}})
    c.setdefault("_firm_norm", lambda x: str(x or ""))
    zustand["t1"] = [t1("00000000-0000-0000-0000-0000000e0001", k_ein)]
    e1 = c["ap_kette_tick"](jetzt, random.Random(3))
    check(not zustand["ins"] and any(g == a["AP_KETTE_EIN_GRUND"] for _i, g in gruende) and not e1.get("neu"),
          f"ap_kette_tick, Ein-Trade-Tag nach genauer Lesung: KEIN Trade 2 angelegt, Grund an Trade 1 ({(e1.get('gruende') or {})})")
    zustand.update(t1=[t1("00000000-0000-0000-0000-0000000e0002", k_zwei)], ins=[])
    c["ap_kette_tick"](jetzt, random.Random(3))
    z = zustand["ins"][0] if zustand["ins"] else {}
    check(len(zustand["ins"]) == 1 and z["mt5_baseline"]["kette"]["nr"] == 2 and z["master_tp"] == 5750 and "Topstep-Kette 2/2" in z.get("notes", ""),
          f"ap_kette_tick, Zwei-Trade-Tag: Trade 2 wie bisher angelegt (TP {z.get('master_tp')} / SL {z.get('master_sl')})")

    # ── 3b Abhaken (ap_kette_abhaken, Fixture aus selftest_kette_tagesende): letzter Trade des Tages, Blow-Urteil ─────────────────────────
    import selftest_kette_tagesende as kt
    ke = dict(k_ein, verlust_grenze=2775, dll_puffer=225)
    weg, u, r = kt.abhaken([kt.plan("e1", ke, 150000, 147225)])
    te = (r.get("e1") or {}).get("p_patch", {}).get("tagesende", {})
    check(not weg and "status" not in u["e1"] and u["e1"]["master_pl"] == -2775.0 and not u["e1"].get("blown") and te.get("trades") == 1 and te.get("blown") is False
          and te.get("tag_pl") == -2775.0, f"Abhaken Ein-Trade-Tag am SL (−2.775, gesund): NICHT blown, bleibt in Überprüfen mit Tagesergebnis (1 Trade) ({te})")
    weg, u, r = kt.abhaken([kt.plan("e2", ke, 150000, 154500)])
    te = (r.get("e2") or {}).get("p_patch", {}).get("tagesende", {})
    check(not weg and u["e2"]["master_pl"] == 4500.0 and not u["e2"].get("blown") and te.get("trades") == 1 and te.get("tag_pl") == 4500.0,
          f"Abhaken Ein-Trade-Tag am TP (+4.500): Tagesergebnis +4.500, kein Warten auf Trade 2 ({te})")
    weg, u, r = kt.abhaken([kt.plan("e3", ke, 147800, 145500)])
    check(u["e3"].get("blown") is True and (r.get("e3") or {}).get("p_patch", {}).get("tagesende", {}).get("blown") is True,
          f"Abhaken Ein-Trade-Tag, echte Start-Balance 147.800 (Abstand MLL 2.300 < DLL), Ende am MLL → blown erkannt ({u['e3']})")
    weg, u, r = kt.abhaken([kt.plan("e4", ke, 147800, 147000)])
    check(not u["e4"].get("blown"), "… dieselbe Start-Balance, Ende über dem MLL → nicht blown")
    weg, u, r = kt.abhaken([kt.plan("z1", dict(k_zwei, verlust_grenze=2775, dll_puffer=225, nr=2, vor="t1", balance_start_tag=147800), 147800, 145500)])
    weg2, u2, r2 = kt.abhaken([kt.plan("z1", dict(k_zwei, verlust_grenze=2775, dll_puffer=225, nr=2, vor="t1", balance_start_tag=147800, ein_wurf=False), 147800, 145500)])
    check(u["z1"].get("blown") == u2["z1"].get("blown") and not u["z1"].get("blown"), "Zwei-Trade-Plan ohne ein_wurf: Blow-Urteil unverändert (die Nachbesserung greift nur am Ein-Trade-Tag)")

    # ── 4 ap_planen (Probelauf): genau ein Plan je Konto, Verteilung, zweiter Lauf gleich ─────────────────────────────────────────
    N = 60
    alt_fix, alt_firmen = sd.fixture, sd.FIRMEN

    def fixture(j):
        konten, bal, offen = alt_fix(j)
        for x in range(N):
            kid = f"ts-{x:03d}"
            konten.append({"id": kid, "user_id": (HT1, HT2)[x % 2], "name": f"TS {x:03d}", "firm": "Topstep", "account_type": "challenge", "external_id": f"TS-{x:06d}"})
            bal[kid] = 150000
        return konten, bal, offen
    sd.fixture, sd.FIRMEN = fixture, list(alt_firmen) + [KETTE]
    try:
        jz = datetime.now(timezone.utc)
        tg = jz.astimezone(BER) + timedelta(days=1)
        while tg.weekday() >= 5:
            tg += timedelta(days=1)
        tag_s = tg.strftime("%Y-%m-%d")

        def lauf(pct, seed):
            p = sd.lade()
            ts1_laden(p)
            sd.db_stubs(p, jz)
            p["tw_werte"] = lambda frisch=False: ({("topstep_ein_trade", ""): float(pct)} if pct is not None else {})
            p["ap_unt_kontext"] = lambda frisch=False: {"ok": True, "gid_von": {}}
            p["tw_pause_grund"] = lambda *x, **k: None
            p["_ap_peaks"] = lambda konten, streng=False, heute=None: {}
            p["_ap_kette_mlls"] = lambda tripel, streng=False, peaks=None, heute=None: {}
            erg = p["ap_planen"](tag_s, trocken=True, seed=seed)
            return p, erg, [g for g in erg.get("geplant", []) if g.get("firma") == "Topstep"]
        p75, erg, ts = lauf(75, 4711)
        check(erg.get("ok") and not erg.get("probelauf_fehler") and len(ts) > 0, f"Probelauf mit {N} Topstep-Konten läuft durch ({erg.get('msg') or erg.get('probelauf_fehler') or len(ts)})")
        ids = [g["konto_id"] for g in ts]
        check(len(ids) == len(set(ids)), f"je Topstep-Konto genau EIN Plan ({len(ids)} Pläne, {len(set(ids))} Konten)")
        soll = {g["konto_id"]: p75["ts1_ein_trade"](g["konto_id"], tag_s, 75) for g in ts}
        ein_g = [g for g in ts if "Ein-Trade-Tag" in str(g.get("stufe"))]
        zwei_g = [g for g in ts if "Ein-Trade-Tag" not in str(g.get("stufe"))]
        check({g["konto_id"] for g in ein_g} == {k for k, v in soll.items() if v} and len(ein_g) + len(zwei_g) == len(ts),
              f"genau die gewürfelten Konten sind Ein-Trade-Tage ({len(ein_g)} von {len(ts)} = {len(ein_g) / max(1, len(ts)):.0%})")
        # Der Anteil selbst hängt am Plan-Tag (jeden Tag andere Würfe) — die Verteilung prüft Teil 1 fest mit 20.000 Würfen; hier nur: beide Arten kommen vor
        check(len(ts) == N, f"alle {N} Topstep-Konten im Lauf ({len(ts)})")
        check(all(g["tp"] == round(4450 + 100 * p75["ts1_tp_wurf"](g["konto_id"], tag_s)) and 2700 <= g["sl"] <= 2850 and g["menge"] in (1, 2, 3) for g in ein_g)
              and ein_g and len({g["tp"] for g in ein_g}) > len(ein_g) // 2,
              f"Ein-Trade-Pläne: TP 4.450–4.550 genau aus dem festen TP-Wurf je Konto × Tag, gestreut, SL 2.700–2.850 ({sorted({(g['tp'], g['sl']) for g in ein_g})[:4]} …)")
        check(all("Topstep-Kette 1/2 (Tagesziel +4.500 $)" in str(g.get("stufe")) and 1950 <= g["tp"] <= 2650 and 1250 <= g["sl"] <= 1750 for g in zwei_g),
              f"Zwei-Trade-Pläne ({len(zwei_g)}): „Topstep-Kette 1/2“, Trade 1 TP 1.950–2.650 / SL 1.250–1.750 wie bisher")
        st = {}
        for g in ts:
            st.setdefault(g["user_id"], []).append(g["start"])
        check(len({s for v in st.values() for s in v}) > 5, f"Startzeiten weiter gestreut ({len({s for v in st.values() for s in v})} verschiedene Minuten)")
        _p, _e, ts_b = lauf(75, 99)
        check({g["konto_id"] for g in ts_b if "Ein-Trade-Tag" in str(g.get("stufe"))} == {g["konto_id"] for g in ein_g if g["konto_id"] in {x["konto_id"] for x in ts_b}}
              | ({g["konto_id"] for g in ts_b if soll.get(g["konto_id"], p75["ts1_ein_trade"](g["konto_id"], tag_s, 75)) and "Ein-Trade-Tag" in str(g.get("stufe"))}),
              "zweiter Lauf am selben Tag (anderer Zufall): dieselben Konten sind Ein-Trade-Tage")
        check(all(("Ein-Trade-Tag" in str(g.get("stufe"))) == p75["ts1_ein_trade"](g["konto_id"], tag_s, 75) for g in ts_b), "zweiter Lauf: jedes Konto folgt wieder seinem festen Wurf")
        tp_a = {g["konto_id"]: g["tp"] for g in ein_g}
        check(all(tp_a[g["konto_id"]] == g["tp"] for g in ts_b if g["konto_id"] in tp_a and "Ein-Trade-Tag" in str(g.get("stufe"))),
              "zweiter Lauf: dieselben TPs je Konto (TP fest je Konto × Tag, nicht je Lauf)")
        _p0, erg0, ts0 = lauf(0, 4711)
        check(ts0 and not any("Ein-Trade-Tag" in str(g.get("stufe")) for g in ts0) and all("Topstep-Kette 1/2" in str(g.get("stufe")) for g in ts0),
              f"0 %: kein einziger Ein-Trade-Tag, alle {len(ts0)} „Topstep-Kette 1/2“")
        _pn, _en, tsn = lauf(None, 4711)
        check(tsn and not any("Ein-Trade-Tag" in str(g.get("stufe")) for g in tsn), "Würfel-Tabelle leer / nicht lesbar: alles wie bisher (zwei Trades)")
        _p1, _e1, ts100 = lauf(100, 4711)
        check(ts100 and all("Ein-Trade-Tag" in str(g.get("stufe")) for g in ts100), f"100 %: alle {len(ts100)} Ein-Trade-Tage")
    finally:
        sd.fixture, sd.FIRMEN = alt_fix, alt_firmen

    # Verdrahtung im Quelltext: nur ap_planen setzt den Wurf, kein rnd-Zug dafür
    i = src.index("\ndef ap_planen(")
    planen = src[i:src.index("\ndef ", i + 5)]
    check(planen.count('u_k["ein_tp"] = ts1_tp_wurf(k["a"].get("id"), tag)') == 2 and planen.count('u_k["ein_trade"] = True') == 2 and "ts1_ein_trade_konto(k[\"a\"], tag, _tw_w, _tw_k)" in planen,
          "ap_planen: Wurf am ersten Satz UND am neu gezogenen Satz gesetzt, aus Tag + Werten des Laufs")
    i = src.index("\ndef gp_planen(")
    check("ein_trade" not in src[i:src.index("\ndef ", i + 5)], "Gruppen-Planer (gp_planen) unberührt")

    # ── 5 SQL-Datei ───────────────────────────────────────────────────────────────────────────────────────────────────────
    sql = open(SQL, encoding="utf-8").read()
    aktiv = "\n".join(z for z in sql.splitlines() if not z.strip().startswith("--"))
    check("drop constraint if exists planer_handel_wuerfel_planer_check" in aktiv and "'topstep_ein_trade'::text" in aktiv
          and all(f"'{x}'::text" in aktiv for x in ("challenge_cfd", "challenge_futures", "funded_cfd", "funded_futures", "winning_days", "firma_je_id")),
          "SQL: Check erweitert um topstep_ein_trade, alle bisherigen Arten bleiben erlaubt")
    check(re.search(r"values \('topstep_ein_trade', '', 75\)\s+on conflict \(planer, gruppe\) do nothing;", aktiv) is not None
          and aktiv.count("insert into") == 1 and "delete" not in aktiv.lower() and aktiv.lower().count("update ") == 1,
          "SQL: genau eine Zeile (HT, 75 %), idempotent, keine Zeile für ein Unternehmen, nichts gelöscht/überschrieben")

    check("jsonb_set(f.elem, '{kette,ein_trade_tp}', '[4450, 4550]'::jsonb)" in aktiv and "not (f.elem->'kette' ? 'ein_trade_tp')" in aktiv
          and "not (e->'kette' ? 'ein_trade_tp')" in aktiv and "where r.id = 1" in aktiv,
          "SQL: Spanne kette.ein_trade_tp [4450, 4550] an der Topstep-Kette, nur wenn noch nicht gesetzt (idempotent, Handwert bleibt)")
    check('"ein_trade_tp": [4450, 4550]' in src, "Code-Standard AP_KETTE_STANDARD.ein_trade_tp = [4450, 4550]")

    print()
    if FEHLER:
        print(f"✗ {len(FEHLER)} Fehler")
        sys.exit(1)
    print("✓ alles grün")


if __name__ == "__main__":
    main()
