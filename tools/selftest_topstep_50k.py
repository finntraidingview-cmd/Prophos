#!/usr/bin/env python3
"""Selbsttest TOPSTEP 50K (Finn 14.12.2026, sql/2026-12-14_topstep_50k_rtp.sql): Challenge 50k ohne Kette, MNQ 10–20, Ziel 3.000 $ in zwei Tagen
(TP 1.450–1.480, Tag 2 der Rest), kein SL, Modell Orbit ohne Gegenhedge je Größe; 150k weiter mit Kette und NQ (bitgleich); RTP-ID kauft nur 50k.
Aufruf: python3 tools/selftest_topstep_50k.py — ohne Netz."""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import modell_name_test  # noqa: F401,E402
import selftest_auto_delta as sd  # noqa: E402

FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


# Topstep-Regel wie in der DB nach der Migration (gekürzt auf das, was die Rechnung liest)
ALT = {"namen": ["topstep"], "route": "tsv2", "symbol": "NQ", "boden": "nachziehend", "dd_usd": 4500, "groessen": [150000], "modell": "orbit_prio2",
       "ziel_pct": {"challenge": 6}, "planen": True, "tp_max": 4500, "kauf_eur": 237,
       "kette": {"menge": [2, 2.6667], "t1_sl": [1250, 1750], "t1_tp": [1950, 2650], "daily_usd": 3000, "tagesziel_usd": 4500},
       "phasen": {"challenge": {"sl": None, "tp": [4350, 4450], "menge": [2, 2.6667], "dd_usd": 4500, "tp_max": 4500, "ziel_pct": 6}}}
NEU = dict(ALT, groessen=[50000, 150000], kauf_eur={"50000": 79, "150000": 237},
           je_groesse={"50000": {"dd_usd": 2000, "modell": "orbit_v2", "kette": None, "symbol": "MNQ", "tp_max": 1500,
                                 "phasen": {"challenge": {"sl": None, "tp": [1450, 1480], "menge": [10, 20], "menge_schritt": 1, "dd_usd": 2000,
                                                          "tp_max": 1500, "ziel_pct": 6}}}})


def main():
    a = sd.lade()
    R = a["ap_konto_rechnen"]
    us = [{"tp": u, "sl": 1 - u, "menge": u, "puffer": u} for u in (0.0, 0.2, 0.5, 0.8, 0.999)]
    # 50k, Tag 1: MNQ, 10–20 Kontrakte, TP 1.450–1.480, kein SL, keine Kette
    w = [R(NEU, "challenge", 50000.0, u) for u in us]
    check(all(g is None and x and x.get("symbol") == "MNQ" and 10 <= x["menge"] <= 20 and 1450 <= x["tp"] <= 1480 and x["sl"] is None
              and "kette" not in x and x["groesse"] == 50000 and x["ziel"] == 53000 for x, g in w),
          f"50k Tag 1: MNQ 10–20, TP 1.450–1.480, kein SL, keine Kette ({[(x and (x['menge'], x['tp'], x.get('symbol')), g) for x, g in w]})")
    # 50k, Tag 2 (51.465): letzter Trade = Rest + Puffer, Puffer in MNQ klein (≤ 40 $), TP höchstens Deckel + 100
    w2 = [R(NEU, "challenge", 51465.0, u)[0] for u in us]
    check(all(x and "letzter Trade" in x["stufe"] and 1535 <= x["tp"] <= 1600 and x["puffer"] <= 40 and x.get("symbol") == "MNQ" for x in w2),
          f"50k Tag 2: Rest bis Ziel in einem Trade ({[(x['tp'], x['puffer'], x['stufe']) for x in w2]})")
    # 50k am Max Loss (48.000) → kein Plan
    x, g = R(NEU, "challenge", 48000.0, us[2])
    check(x is None and g, f"50k auf dem Max Loss: kein Plan ({g})")
    # 150k: bitgleich zur Regel ohne 50k — Kette, kein Symbol am Ergebnis
    for u in us:
        alt, neu = R(ALT, "challenge", 150000.0, dict(u)), R(NEU, "challenge", 150000.0, dict(u))
        if alt != neu or "symbol" in (neu[0] or {}) or not isinstance((neu[0] or {}).get("kette"), dict):
            check(False, f"150k nicht bitgleich: {alt} ≠ {neu}")
            break
    else:
        check(True, "150k bitgleich (Kette, NQ)")
    # Modell je Größe: 50k Orbit ohne Hedge, 150k Nova (Orbit Prio 2)
    if "ap_plan_modell" in a:
        pm = a["ap_plan_modell"]
        gr = {"k50": 50000, "k150": 150000}
        m50 = pm({"master_firm": "Topstep", "user_id": "u", "master_account_id": "k50"}, [NEU], {}, groesse_von=gr.get)
        m150 = pm({"master_firm": "Topstep", "user_id": "u", "master_account_id": "k150"}, [NEU], {}, groesse_von=gr.get)
        check(m50 == "orbit_v2" and m150 == "orbit_prio2", f"Modell je Größe: 50k {m50}, 150k {m150}")
    # Nachkauf: RTP-ID kauft bei Topstep 50k, alle anderen unverändert
    if "vorrat_rtp_kauf_groesse" in a:
        vk = a["vorrat_rtp_kauf_groesse"]
        z = {"art": "plus_ueber_start", "kauf_groesse": 150000, "kauf_einheit": None}
        check(vk(z, "Topstep", "u1", (frozenset({"u1"}), None))["kauf_groesse"] == 50000 and vk(z, "Topstep", "u1", (frozenset({"u1"}), None))["kauf_einheit"] == "50k"
              and vk(z, "Topstep", "u2", (frozenset({"u1"}), None)) is z and vk(z, "Apex", "u1", (frozenset({"u1"}), None)) is z
              and vk(z, "Topstep", "u1", (frozenset(), None)) is z and z["kauf_groesse"] == 150000, "Nachkauf: RTP-ID × Topstep → 50k, sonst unverändert")
    print("\nOK selftest_topstep_50k" if not FEHLER else f"\nFEHLER: {FEHLER}")
    sys.exit(1 if FEHLER else 0)


if __name__ == "__main__":
    main()
