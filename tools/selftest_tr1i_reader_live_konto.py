#!/usr/bin/env python3
"""Selbsttest TR1i „Reader erkennt Tradovate-Live-Konto“ (30.11.2026, Jacob pc-auzre5, Live-Trade offen: Umschalter „2332403 -609.25 USD“,
Badge „⚠ Reader blind: kein Konto angemeldet — Stand eingefroren, Hedge bleibt stehen“ → Fusion-Hedge schloss nicht mit).

Aufruf: python3 tools/selftest_tr1i_reader_live_konto.py   → „ALLES GRÜN“ oder Exit 1.
Die Konto-Regeln des Userscripts (RX_*, kontoEntdoppeln, kontoIstEcht, kontoNrAus, kontoIstLive, kontoNrLive) laufen echt in JavaScriptCore
(osascript); Demo-Texte müssen bitgleich bleiben. Nur erfundene bzw. aus dem Vorfall-Screenshot übernommene Testtexte."""
import json
import os
import re
import subprocess
import sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
US = open(os.path.join(W, "tv-reader", "tv-reader.user.js"), encoding="utf-8").read()
HTML = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
FEHLER = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        FEHLER.append(name)


start = US.index("  const RX_KONTO_ECHT = ")
ende = US.index("  // Konto im Umschalter angemeldet?")
regeln = US[start:ende]
entd = re.search(r"  function kontoEntdoppeln\(t\) \{.*?\n  \}\n", US, re.S).group(0)
pruef("Regel-Block gefunden", "RX_KONTO_LIVE" in regeln and "function kontoNrLive" in regeln)

UMS = "2332403 -609.25 USD"
FAELLE = {
    "echt": [UMS, "2332403 −609.25 USD", "2332403 150,012.40 USD", "2332404 0.00 USD", "2332403 -1,990.74 USD", "2332403 -609.25 USD2332403 -609.25 USD",
             "  2332403   -609.25  USD "],
    "nie": ["2332403", "21,543.25", "NQZ6", "BUY 1 NQZ6", "-609.25 USD", "Long 1 @ 27079.5", "27079.5", "12345 -609.25 USD", "1234567890 -609.25 USD",
            "2332403 -609.25", "2332403 USD", "Paper Trading", "2332403 -609.25 USD extra", "ID 2332403 -609.25 USD"],
    "demo": ["TDFYSL150300000000 150,012.40 USD", "PAAPEX0000000000008USD", "FTDFYSLX1507984146… 155,365.92 USD", "FNFTFAFINNSAMUELHE0001", "NQZ2026"],
}
js = (regeln + entd + "\nvar F = " + json.dumps(FAELLE) + ";\n"
      "JSON.stringify({ echt: F.echt.map(function(t){ return [kontoIstEcht(t), kontoNrLive(t)] }),"
      " nie: F.nie.map(function(t){ return [kontoIstEcht(t), kontoNrLive(t)] }),"
      " demo: F.demo.map(function(t){ var m = kontoNrAus(t.replace(/\\s/g, '')); return [kontoIstEcht(t), m ? m[0] : null, kontoIstLive(t)] }) });")
try:
    aus = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60)
    R = json.loads(aus.stdout.strip() or "{}")
    if not R:
        print("  JSC:", aus.stderr[:300])
except Exception as e:  # noqa: BLE001
    R = {}
    print("  JSC:", type(e).__name__)

e = R.get("echt") or []
pruef(f"Vorfall „{UMS}“ = Konto, Nummer 2332403 ({e[0] if e else None})", bool(e) and e[0] == [True, "2332403"])
pruef(f"Varianten (−, Komma-Betrag, 0.00, entdoppelt, Leerzeichen) = Konto mit Nummer ({e[1:]})",
      len(e) == 7 and all(x[0] is True for x in e) and [x[1] for x in e] == ["2332403", "2332403", "2332403", "2332404", "2332403", "2332403", "2332403"])
n = R.get("nie") or []
falsch = [FAELLE["nie"][i] for i, x in enumerate(n) if x[0] or x[1]]
pruef(f"nie ein Konto: nackte Nummer, Kurse, Kontrakte, Fill-Text, 5-/10-stellig, ohne Währung/Betrag, Zusatztext ({falsch})",
      len(n) == len(FAELLE["nie"]) and not falsch)
d = R.get("demo") or []
# Vergleich mit der Fassung auf origin/main: kontoIstEcht/kontoNrAus müssen für Demo-Texte UND die „nie“-Texte bitgleich sein
ALT = subprocess.run(["git", "show", "c2ad198b^:tv-reader/tv-reader.user.js"], cwd=W, capture_output=True, text=True).stdout
alt_regeln = ALT[ALT.index("  const RX_KONTO_ECHT = "):ALT.index("  // Konto im Umschalter angemeldet?")]
vgl = FAELLE["demo"] + FAELLE["nie"]
js_alt = (alt_regeln + "\nvar V = " + json.dumps(vgl) + ";\nJSON.stringify(V.map(function(t){ var m = kontoNrAus(t.replace(/\\s/g, '')); return [kontoIstEcht(t), m ? m[0] : null] }));")
js_neu = (regeln + entd + "\nvar V = " + json.dumps(vgl) + ";\nJSON.stringify(V.map(function(t){ var m = kontoNrAus(t.replace(/\\s/g, '')); return [kontoIstEcht(t), m ? m[0] : null] }));")
lauf = lambda j: json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", j], capture_output=True, text=True, timeout=60).stdout.strip() or "null")
A, N = lauf(js_alt), lauf(js_neu)
if A is None or N is None:
    print("  JSC alt/neu:", A is None, N is None)
pruef(f"Demo + Nicht-Konten bitgleich zum Stand vor TR1i ({sum(1 for x, y in zip(A or [], N or []) if x != y)} Abweichungen)", A is not None and A == N)
pruef(f"Demo nie über die Live-Regel ({[x[2] for x in d]})", len(d) == len(FAELLE["demo"]) and not any(x[2] for x in d))

# ── Verdrahtung ──
pruef("Umschalter: alte Regel zuerst, dann Live-Nummer aus dem Text MIT Leerzeichen",
      US.index("const m = kontoNrAus(tc(kand[0]).replace(/\\s/g, ''));") < US.index("const nrLive = kontoNrLive(textKnoten(kand[0]));"))
pruef("Angemeldet: Live nur aus der Umschalter-Form (Text oder kontoNummerAmSchalter mit Live-Merker), nie aus einer beliebigen nackten Nummer",
      "if (nr) { t = nr; live = kontoNrWarLive; }" in US and "kontoMerk.live = live;" in US and "(kontoIstEcht(kontoMerk.text) || kontoMerk.live)" in US
      and "RX_KONTO_LIVE_NR" not in US)
pruef("Umschalter: Live-Form je Textknoten gelesen (textContent klebt Nummer und Betrag)", "const nrLive = kontoNrLive(textKnoten(kand[0]));" in US
      and "!kontoIstLive(textKnoten(e))" in US and "document.createTreeWalker(el, NodeFilter.SHOW_TEXT)" in US)
# Textknoten wie TradingView sie rendert (getrennte spans) → join mit Leerzeichen wie textKnoten; geklebter textContent allein greift nie
KN = [["2332403", "-609.25", "USD"], ["2332403", "-", "609.25", "USD"], ["2332403", "150,012.40", "USD"], ["2332403", "\u2212609.25", "USD"],
      ["2332403 -609.25 USD", "2332403 -609.25 USD"]]
js_kn = (regeln + entd + "\nvar K = " + json.dumps(KN) + ";\nJSON.stringify({ knoten: K.map(function(k){ return kontoNrLive(k.join(' ')) }),"
         " klebt: [kontoIstLive('2332403-609.25USD'), kontoIstLive('2332403150,012.40USD'), kontoNrLive('2332403-609.25USD')] });")
RK = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js_kn], capture_output=True, text=True, timeout=60).stdout.strip() or "{}")
pruef(f"je Textknoten: Nummer | Betrag | USD, Vorzeichen als eigener Knoten, positiv, U+2212, entdoppelt → 2332403 ({RK.get('knoten')})",
      RK.get("knoten") == ["2332403"] * 5)
pruef(f"geklebter textContent greift allein nie (Grenze Nummer/Betrag nicht eindeutig) ({RK.get('klebt')})", RK.get("klebt") == [False, False, ""])
pruef("Version 0.10.11 an allen drei Stellen + Rollout-Soll in Prophos", "// @version      0.10.11" in US and "const VERSION    = '0.10.11';" in US
      and "const EINGEBAUT = '0.10.11';" in US and "const TVTM_VERSION_SOLL = '0.10.11'" in HTML)
pruef("dieselbe Ziffern-Länge wie order_bot/augen.js (6–9)", "^(\\d{6,9}) " in US)

print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} FEHLER: {FEHLER}")
sys.exit(1 if FEHLER else 0)
