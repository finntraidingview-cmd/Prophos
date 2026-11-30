#!/usr/bin/env python3
"""Selbsttest TR1h „Tradeify-Live-Balance ab 0“ (30.11.2026, Finns Screenshot .2394, Jacobs Live-Konten: „Balance 23,62 $ gelesen, aber nicht
gespeichert — unplausibel oder DB-Fehler“, „Balance -1.990,74 $ …“). Entscheidung Master/Prüfer: NICHT umrechnen — die Live-Balance bleibt
überall 0-basiert (wie TL1, tl_netto, WD-Hedge-Staffel); nur die Unplausibel-Schwelle fällt für Tradeify Live wie bei Topstep Express (F27).

Aufruf: python3 tools/selftest_tr1h_live_balance.py   → „ALLES GRÜN“ oder Exit 1.
Ohne Netz. kontoBalanceAbNull (+ kontoIstTopstepExpress, kontoIstTradeifyLive, istTradeifyCfd) und das Speicher-Tor laufen echt in
JavaScriptCore; tl_netto echt in Python; dazu Quelltext-Prüfungen der Anzeigen. Nur erfundene Kontonummern."""
import json
import os
import re
import subprocess
import sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, W)
H = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
FEHLER = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        FEHLER.append(name)


def fn(name):
    m = re.search(r"\n  function " + name + r"\(.*?\n  \}\n", H, re.S)
    return m.group(0) if m else ""


teile = [fn("istTradeifyCfd"), fn("kontoIstTopstepExpress"), fn("kontoIstTradeifyLive"),
         re.search(r"  function kontoBalanceAbNull\(k, relativ\)\{.*?\}\n", H).group(0)]
pruef("Helfer gefunden", all(teile))
# Speicher-Tor: der Prüf-Ausdruck aus tvKontoBalanceSchreiben, echt ausgeführt
tor = H.split("async function tvKontoBalanceSchreiben(accountId, b, at, kontoText){")[1].split("if(!tvBalanceKontoBelegt(")[0]
pruef("Speicher-Tor gefunden", "|| (typeof kontoIstTradeifyLive === 'function' && kontoIstTradeifyLive(_acc))" in tor)
LIVE = {"id": "a1", "name": "150k 1234503 → Funded", "firm": "Tradeify", "type": "funded", "echtgeld": True, "externalId": "1234503"}
DEMO = {"id": "a2", "name": "150k TDFYDEMO150000000001 → Funded", "firm": "Tradeify", "type": "funded", "echtgeld": False, "externalId": "TDFYDEMO150000000001"}
CFD = {"id": "a3", "name": "100k 1234505", "firm": "Tradeify CFD", "type": "funded_cfd", "echtgeld": True, "externalId": "1234505"}
TOR = [["a1", {"balance": 23.62, "equity": 23.62}], ["a1", {"balance": -1990.74, "equity": -1990.74}], ["a1", {"balance": -1990.74, "relativ": False}],
       ["a1", {"balance": 0}], ["a2", {"balance": 23.62}], ["a2", {"balance": -1990.74}], ["a2", {"balance": 151200.5}], ["a3", {"balance": 23.62}],
       ["a1", {"balance": float("nan")}], ["a1", {"balance": None}]]
if all(teile):
    js = ("function tvKontoGroesse(){return 0}\n" + "\n".join(teile) + "\nvar accounts = " + json.dumps([LIVE, DEMO, CFD]) + ";\n"
          "function tor(accountId, b){" + tor.replace("const _acc", "var _acc").replace("return false", "return false") + " return true }\n"
          "var T = " + json.dumps(TOR).replace("NaN", "NaN") + ";\n"
          "JSON.stringify({ tor: T.map(function(t){ return tor(t[0], t[1]) }), abNull: [kontoBalanceAbNull(accounts[0]), kontoBalanceAbNull(accounts[1]), kontoBalanceAbNull(accounts[2]),"
          " kontoBalanceAbNull({ firm:'Topstep', name:'150K EXPRESS', ext:'EXPRESS1', type:'funded' }), kontoBalanceAbNull(null)] });")
    try:
        aus = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60)
        R = json.loads(aus.stdout.strip() or "{}")
        if not R:
            print("  JSC:", aus.stderr[:300])
    except Exception as e:  # noqa: BLE001
        R = {}
        print("  JSC:", type(e).__name__)
    t = R.get("tor") or []
    namen = ["Live: 23,62 gespeichert (Vorfall …2403)", "Live: −1.990,74 gespeichert (Vorfall …2404)",
             "Live über den Reader-/Endlesungs-Weg (relativ:false): −1.990,74 gespeichert", "Live: 0 gespeichert",
             "Demo: 23,62 weiter verworfen (Schwelle bleibt)", "Demo: −1.990,74 weiter verworfen", "Demo: absolute Balance gespeichert wie bisher",
             "Tradeify CFD mit echtgeld: Schwelle bleibt", "keine Zahl (NaN) nie", "keine Zahl (null) nie"]
    erw = [True, True, True, True, False, False, True, False, False, False]
    for i, (n, e) in enumerate(zip(namen, erw)):
        pruef(f"{n} ({t[i] if i < len(t) else 'fehlt'})", (t[i] if i < len(t) else None) is e)
    pruef(f"kontoBalanceAbNull: Live ja, Demo nein, CFD nein, Express ja, null nein ({R.get('abNull')})", R.get("abNull") == [True, False, False, True, False])

# ── keine Umrechnung, alles 0-basiert ──
pruef("keine Umrechnung (Größe + Lesung) im Code", "liveBalanceAbsolut" not in H and "liveLesungAbsolut" not in H)
import tradeify_live as TL  # noqa: E402
pruef("tradeify_live.py unverändert", subprocess.run(["git", "diff", "--quiet", "origin/main", "--", "tradeify_live.py"], cwd=W).returncode == 0)
pruef("tl_netto rechnet die 0-basierte Lesung als Profit (23,62 / −1.990,74 bei 150k)",
      TL.tl_netto(23.62, 0, 150000) == 23.62 and TL.tl_netto(-1990.74, 0, 150000) == -1990.74)

# ── Anzeigen: Basis 0 wie Express ──
pruef("Lese-Meldung sagt „(Live ab 0)“", "${_live ? ' (Live ab 0)' : _express ? ' (Express ab 0)' : ''}" in H)
pruef("Accounts-Delta (tpFormatDelta) Basis 0", "const express = kontoBalanceAbNull(a)   // F27: Basis 0; TR1h" in H)
pruef("Admin-Payout + Archiv-Tooltip Basis 0", "const size = kontoBalanceAbNull(r) ? 0 : admAccGroesse(" in H and "const start = kontoBalanceAbNull(r) ? 0 :" in H
      and "(start || kontoBalanceAbNull(r))" in H)
pruef("WD-Tabelle, WD-Übersicht, Markt-WD-Balance Basis 0 (mit echtgeld aus kd)", H.count("echtgeld: kd.echtgeld === true })") == 3)
pruef("WD-Tabelle sagt „über 0 (Live)“", "kd.echtgeld === true ? '0 (Live)' : '0 (Express)'" in H)
pruef("Planer (tpVorplanLive, Staffel) kannte Live schon als 0-basiert (TL1, unverändert)",
      "kontoIstTopstepExpress(acc) || kontoIstTradeifyLive(acc))) return acc.tvBalance" in H and "const express = kontoIstTopstepExpress(acc) || kontoIstTradeifyLive(acc)" in H)

print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} FEHLER: {FEHLER}")
sys.exit(1 if FEHLER else 0)
