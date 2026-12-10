#!/usr/bin/env python3
"""Selbsttest ID1 „Deckel je ID“ im Funded-Planer Futures (Finn 01.12.2026, Topstep: „ein Big Trade wird im Minimum +13.000 gemacht. Wenn eine ID 20.000 hat,
wird kein Big Trade gemacht. Bei 16.500 wird ein Big Trade gemacht, mit so viel, dass die ID auf [den Deckel] kommt … mach Deckel bei 29.000“; dazu nur noch
EIN Trade je Pump-Tag, Ziel 13–18k, Hedge 900 € auf 4.500 $).

Prüft die REIN RECHNENDEN Teile aus app.py ohne Netz/DB (Muster selftest_ts2_topstep_pump.py). Platzhalter-Konten, keine echten Kennungen.

Aufruf:  python3 tools/selftest_id1_id_deckel.py"""
import hashlib
import math
import os
import random
import re
import sys
from datetime import datetime, timezone, timedelta

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = open(os.environ.get("SELFTEST_APP") or os.path.join(W, "app.py"), encoding="utf-8").read()
fehler = []


def check(bed, text):
    print(("✓ " if bed else "✗ ") + text)
    if not bed:
        fehler.append(text)


ns = {"re": re, "datetime": datetime, "timezone": timezone, "timedelta": timedelta, "random": random, "hashlib": hashlib, "math": math}


def quelle(name):
    m = re.search(r"^def " + re.escape(name) + r"\(.*?(?=^\S)", app, re.S | re.M) or re.search(r"^" + re.escape(name) + r"\s*=.*?(?=^\S)", app, re.S | re.M)
    if not m:
        raise LookupError(name)
    return m.group(0)


def lade(name):
    src = quelle(name)
    for _ in range(40):
        try:
            exec(src, ns)
            return
        except NameError as e:   # Standardwerte (Konstanten) zur Definitionszeit
            lade(str(e).split("'")[1])


def ruf(fn, *a, **k):
    for _ in range(120):
        try:
            if fn not in ns:
                lade(fn)
            return ns[fn](*a, **k)
        except NameError as e:
            lade(str(e).split("'")[1])
    raise RuntimeError(fn)


# Einstellung wie sql/2026-12-01_id1_topstep_ein_big_trade_id_deckel.sql (Topstep 150k)
JG = {"dd": 4500, "t1_sl": [4500, 4700], "t1_tp": [4000, 8000], "ein_sl": [4500, 4700], "t1_bis": "15:00", "t1_von": "03:00", "t2_bis": "18:20", "daily_usd": 3000,
      "hedge_eur": 900, "pump2_pct": 0, "sl_kein_pct": 50, "ziel_gewinn": [13000, 18000], "t1_kontrakte": {"2": 0.5, "3": 0.5}, "t2_kontrakte": {"3": 1},
      "t2_sl_be_pct": 50, "ein_kontrakte": {"3": 1}, "hedge_auf_usd": 4500, "sl_hinter_liq": True, "ziel_toleranz_pct": 10, "id_deckel_usd": 29000}
REGEL = {"name": "Topstep", "namen": ["topstep"], "tp_modus": "pump2", "symbol": "NQ", "lock_usd": 100}
G = 150000.0


def konto(i, typ, bal):
    return {"id": f"k{i}", "firm": "Topstep", "account_type": typ, "name": f"150k EXPRESS-V2-TEST-{i}", "external_id": f"EXPRESS-V2-TEST-{i}",
            "tv_balance": bal, "account_size": 150000, "starting_balance": 150000}


def pump(stand, balance=G, start=G, konto_id="k0", seed=1, mit=True):
    idd = {"bal_max": G + JG["id_deckel_usd"] - stand, "deckel": JG["id_deckel_usd"], "stand": stand} if mit else None
    return ruf("fdp_pump_konto", REGEL, JG, balance, None, start, G, konto_id, 1, "2026-12-02", random.Random(seed), liq_fest=(G - 4400.0, "Test-MLL"), id_deckel=idd)


# 1) Stand der anderen Konten: WD-Plus zählt, Minus zählt 0, eigenes Konto nie, offener TP eines anderen Funded-Trades obendrauf
ks = [konto(0, "funded", 0), konto(1, "winning_days", 10125), konto(2, "winning_days", 6871), konto(3, "funded", -2486), konto(4, "funded", None)]
check(ruf("fdp_id_deckel_stand", ks, "k0") == 16996.0, "Stand: 10.125 + 6.871, Minus und leere Balance zählen 0")
check(ruf("fdp_id_deckel_stand", ks, "k1") == 6871.0, "Stand: das eigene Konto zählt nie mit")
check(ruf("fdp_id_deckel_stand", ks, "k0", {"k3": 15000}) == 16996.0 + 12514.0, "Stand: offener TP eines anderen Funded-Trades (−2.486 + 15.000) zählt")
check(ruf("fdp_id_deckel_stand", ks, "k0", {"k0": 15000}) == 16996.0, "Stand: eigener offener TP zählt nicht")

# 1b) 10.12.2026 (Simon Topstep …62629289): ein beendeter Plan auf „review“ belegt den Deckel nicht mehr mit seinem TP, sondern mit dem bekannten Ergebnis
OFF = lambda st, tp, pl: ruf("fdp_id_deckel_offen", {"status": st, "master_tp": tp, "master_pl": pl})   # noqa: E731
check(OFF("planned", 19513.08, None) == 19513.08 and OFF("open", 19513.08, -500) == 19513.08, "offen: planned/open zählen weiter den vollen TP")
check(OFF("review", 19513.08, -2900) == 0.0, "offen: review mit Verlust (−2.900) zählt 0")
check(OFF("review", 19513.08, 8000) == 8000.0 and OFF("review", 19513.08, 25000) == 19513.08, "offen: review mit Gewinn zählt das Ergebnis, nie mehr als den TP")
check(OFF("review", 19513.08, None) == 19513.08, "offen: review ohne master_pl (Hand-Ende, Tages-Reset) zählt weiter den vollen TP")
ks2 = [konto(0, "funded", 0), konto(1, "winning_days", 6933.34), konto(2, "winning_days", 5691.76), konto(3, "funded", -2981.34)]
st_alt = ruf("fdp_id_deckel_stand", ks2, "k0", {"k3": OFF("open", 19513.08, None)})
st_neu = ruf("fdp_id_deckel_stand", ks2, "k0", {"k3": OFF("review", 19513.08, -2900)})
check(st_alt == 29156.84 and st_neu == 12625.1, f"Vorfall nachgerechnet: Stand {st_alt} (TP zählt) → {st_neu} (review −2.900), frei {round(29000 - st_neu, 2)}")
r = pump(st_neu)
check(r["aktion"] == "planen" and r.get("pump"), f"Vorfall: mit Stand 12.625,10 wird der Pump gerechnet ({r.get('aktion')})")
check("fdp_id_deckel_offen(_p)" in app, "fdp_planen: idd_offen kommt aus fdp_id_deckel_offen")

# 1c) 10.12.2026: Auslass-Gründe ohne geplante Zeile — nur bei geändertem Grund, Zahlen zählen nicht, Deckel je Konto und Tag
A = lambda kid, grund: {"konto_id": kid, "grund": grund, "anzeige": {"x": 1}}   # noqa: E731
mk = {}
n1 = ruf("fdp_gruende_neu", mk, "2026-12-10", [A("a", "Balance nicht live — ↻ Balance lesen"), A("b", "heute schon getradet"), {"grund": "ohne Konto"}, "kaputt"])
check([x[0] for x in n1] == ["a", "b"] and "anzeige" not in n1[0][2] and mk == {}, "Gründe: erster Lauf = alle Konten neu, ohne „anzeige“, Merker bleibt unberührt")
ruf("fdp_gruende_merken", mk, "2026-12-10", n1)
check(ruf("fdp_gruende_neu", mk, "2026-12-10", [A("a", "Balance nicht live — ↻ Balance lesen"), A("b", "heute schon getradet")]) == [], "Gründe: gleicher Grund → nichts (nicht jede Runde eine Zeile)")
n2 = ruf("fdp_gruende_neu", mk, "2026-12-10", [A("a", "Deckel je ID 29.000 $: die anderen Konten der ID stehen bei 29.157 $, frei 0 $"), A("b", "heute schon getradet")])
check([x[0] for x in n2] == ["a"], "Gründe: Wechsel „Balance nicht live“ → „Deckel je ID“ wird protokolliert, das unveränderte Konto nicht")
ruf("fdp_gruende_merken", mk, "2026-12-10", n2)
check(ruf("fdp_gruende_neu", mk, "2026-12-10", [A("a", "Deckel je ID 29.000 $: die anderen Konten der ID stehen bei 28.901 $, frei 99 $")]) == [], "Gründe: nur andere Zahlen = kein Wechsel")
n3 = ruf("fdp_gruende_neu", mk, "2026-12-10", [A("a", "Balance nicht live — ↻ Balance lesen")])
check(len(n3) == 1, "Gründe: Rückkehr zum früheren Grund (A → B → A) steht wieder drin")
for i in range(20):   # Flattern PC an/aus
    nx = ruf("fdp_gruende_neu", mk, "2026-12-10", [A("c", "PC aus" if i % 2 else "PC an")])
    ruf("fdp_gruende_merken", mk, "2026-12-10", nx)
check(mk["c"][2] == 6, f"Gründe: Flattern → höchstens 6 Wechsel je Konto und Tag (gezählt {mk['c'][2]})")
nt = ruf("fdp_gruende_neu", mk, "2026-12-11", [A("c", "PC an")])
ruf("fdp_gruende_merken", mk, "2026-12-11", nt)
check(len(nt) == 1 and mk == {"c": ("2026-12-11", "PC an", 1)}, "Gründe: neuer Tag → wieder neu, alte Tage fallen aus dem Merker")
check(app.count('"nur_gruende": True') == 2 and '_fcp_info.setdefault("aus_letzter", {})' in app and '_fdp_info.setdefault("aus_letzter", {})' in app,
      "fdp_planen + fcp_planen: Gründe-Zeile mit eigenem Merker je Planer")

# 1d) 10.12.2026: abgelaufenes Pump-Fenster hat einen eigenen Grund, der alte Text bleibt für den echten Slot-Fall
check("Pump-Fenster heute vorbei (bis {fb} Dubai" in app and 'ohne_grund.get(aid) or "kein freier Slot mehr im Fenster heute (Firmen-Abstand / Big Trade der ID)"' in app,
      "fdp_planen: „Pump-Fenster heute vorbei“ zusätzlich, „kein freier Slot“ unverändert")

# 2) Finns Beispiele
r = pump(20000)
check(r["aktion"] == "aus" and "Deckel je ID" in r["grund"], f"ID bei 20.000 → kein Big Trade ({r.get('grund')})")
r = pump(16000)
check(r["aktion"] == "planen" and r["pump"]["ziel_gewinn"] == 13000.0 and abs(r["tp"] - 13000.0) < 0.01,
      f"ID bei 16.000 → Big Trade genau +13.000, TP {r.get('tp')} (Puffer am Deckel gekappt) → ID bei 29.000")
r = pump(16500)
check(r["aktion"] == "aus", "ID bei 16.500 → frei 12.500 < 13.000 → kein Big Trade")
r = pump(15000)
check(r["aktion"] == "planen" and 13000.0 <= r["pump"]["ziel_gewinn"] <= 14000.0 and r["tp"] <= 14000.0 + 0.01, f"ID bei 15.000 → Niveau ≤ 14.000, TP {r.get('tp')} ≤ 14.000")
check(r["pump"]["id_deckel"] == {"deckel": 29000, "stand": 15000, "frei": 14000.0}, "Plan trägt pump.id_deckel (Deckel, Stand, frei)")

# 3) viel Platz: Würfel 13–18k unverändert, TP nie über den Deckel; ohne Deckel bitgleich wie vorher
for s in range(1, 40):
    a, b = pump(2000, konto_id=f"k{s}", seed=s), pump(2000, konto_id=f"k{s}", seed=s, mit=False)
    if not (a["aktion"] == b["aktion"] == "planen" and a["pump"]["ziel_gewinn"] == b["pump"]["ziel_gewinn"] and a["tp"] == b["tp"] and a["sl"] == b["sl"]
            and 13000 <= a["pump"]["ziel_gewinn"] <= 18000 and a["pump"]["weg"] == "ein" and a["kette"] is None):
        check(False, f"viel Platz, Konto k{s}: mit/ohne Deckel verschieden oder nicht ein Trade")
        break
else:
    check(True, "ID bei 2.000: Würfel 13–18k, immer EIN Trade, Werte wie ohne Deckel")
for s in range(1, 60):
    st = 9000 + s * 100
    a = pump(st, konto_id=f"k{s}", seed=s)
    if a["aktion"] != "planen" or st + a["tp"] > 29000 + 0.01 or a["tp"] < a["ziel"] - a["balance"] - 0.01:
        check(False, f"Stand {st}: {a.get('aktion')} TP {a.get('tp')} → über dem Deckel bzw. unter dem Rest")
        break
else:
    check(True, "Stand 9.100–14.900: Stand + TP nie über 29.000, TP nie unter dem Rest zum Niveau")

# 4) Konto mitten im Pump / schon am Ziel
r = pump(16000, balance=G - 2700)
check(r["aktion"] == "planen" and abs(r["tp"] - 15700.0) < 0.01, f"nach Verlusttag (−2.700): TP = zurück aufs Niveau +13.000 = {r.get('tp')}, nicht höher")
r = pump(25000, balance=G + 13050)
check(r["aktion"] == "ziel", "Konto hat sein Niveau schon → „ziel“ (Winning Days), auch wenn die ID inzwischen voll ist")

# 5) Würfel-Funktion: ohne ziel_max wie bisher, Untergrenze
check(ruf("fdp_pump_tag_wurf", JG, "k1", 1, "2026-12-02")["weg"] == "ein", "pump2_pct 0 → Weg „ein“")
check(ruf("fdp_pump_ziel_min", JG) == 13000.0 and ruf("fdp_pump_ziel_min", {"ziel_gewinn": 9000}) == 9000.0 and ruf("fdp_pump_ziel_min", {}) == 0.0, "Untergrenze des Ziel-Gewinns")

# 6) Einbau-Anker
check('"id_deckel_usd": (1, 500000)' in app, "Einstellung id_deckel_usd in den Grenzen (_FDP_GR_FELDER)")
check("id_deckel=_idd" in app and "Deckel je ID nicht prüfbar" in app, "fdp_planen: Deckel an fdp_pump_konto, Lesefehler → kein Pump")

try:   # ganze Datei übersetzbar (der Einbau in fdp_planen läuft in keinem der Rechen-Tests oben)
    compile(app, "app.py", "exec")
    check(True, "app.py übersetzt ohne Syntaxfehler")
except SyntaxError as e:
    check(False, f"app.py Syntaxfehler Zeile {e.lineno}: {e.msg}")

print("\n" + ("ALLE GRÜN" if not fehler else f"{len(fehler)} FEHLER"))
sys.exit(1 if fehler else 0)
