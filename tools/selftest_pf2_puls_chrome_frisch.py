#!/usr/bin/env python3
"""Selbsttest PF2 PULS-CHROME FRISCH (Finn 30.11.2026: „Einfach schließen und neu starten. Das löst fast alle Prozent der Fehler.“).

Aufruf:  python3 tools/selftest_pf2_puls_chrome_frisch.py
Nur Attrappen (kein Chrome, kein Netz, keine Order). Prüft:
 1 order_bot: chromefrisch_entscheid (nur frischer Merker, nie mit kein_neustart, URL nach Weg); modus_chromefrisch löscht den Merker NUR nach
   Erfolg, ruft den harten Neustart (auch bei lebendem Prophos-Tab), ohne Merker nichts; _puls_chrome_neustart nutzt denselben harten Zweig (PN1 bleibt).
 2 panel (AST + Attrappen): puls_merker_lage; _puls_chrome_frisch — Riegel-Reihenfolge (Merker → offener TV-Trade → Lock → MT5/Polar), Lock immer frei,
   Prophos-Tab nur wieder öffnen, wenn er im Puls-Chrome lag; Routen GET /api/puls-merker, POST /api/puls-chrome-frisch.
 3 prophos.html (JavaScriptCore): pcfTick löst nur bei frischem Merker + Ruhe + DB-Freigabe aus, höchstens 1× je 30 min, belegt → Abstand zurück."""
import ast
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

HIER = os.path.dirname(os.path.abspath(__file__))
MT5 = os.path.join(os.path.dirname(HIER), "mt5-copier")
sys.path.insert(0, MT5)
import order_bot as ob  # noqa: E402

PANEL = open(os.path.join(MT5, "panel.py"), encoding="utf-8").read()
HTML = open(os.path.join(os.path.dirname(HIER), "prophos.html"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


# ── 1 order_bot ──
E, jetzt = ob.chromefrisch_entscheid, time.time()
u, g = E({"weg": "tsv2", "at": jetzt - 60, "grund": "TimeoutError"}, jetzt, {})
check(u == ob.TSX_URL and "tsv2" in g, "frischer TopstepX-Merker → TopstepX-URL")
check(E({"weg": "tvv2", "at": jetzt - 60}, jetzt, {})[0] == ob.AUGEN_TV_URL, "Orbit-Merker → TradingView-URL")
check(E(None, jetzt, {})[0] is None and E({"weg": "tsv2", "at": jetzt - 46 * 60}, jetzt, {})[0] is None and E({"weg": "tsv2"}, jetzt, {})[0] is None,
      "kein/alter/kaputter Merker → nichts")
check(E({"weg": "tsv2", "at": jetzt}, jetzt, {"kein_neustart": True})[0] is None, "kein_neustart (offener TV-Trade mit Hedge) → nie")

with tempfile.TemporaryDirectory() as td:
    alt_pfad, alt_hart = ob.PULS_NEUSTART_MERKER_DATEI, ob._puls_chrome_hart_neu
    ob.PULS_NEUSTART_MERKER_DATEI = os.path.join(td, "m.json")
    rufe = []

    def lauf(ergebnis):
        import io
        ob._puls_chrome_hart_neu = lambda trail, url: (rufe.append(url), trail.append("Attrappe hart"), ergebnis)[2]
        buf, echt = io.StringIO(), sys.stdout
        sys.stdout = buf
        try:
            ob.modus_chromefrisch({})
        finally:
            sys.stdout = echt
        return json.loads(buf.getvalue().strip().splitlines()[-1])
    try:
        r0 = lauf(True)
        check(r0["ok"] is False and r0["code"] == "kein_merker" and rufe == [], "ohne Merker: kein Neustart")
        json.dump({"weg": "tsv2", "at": time.time(), "grund": "x"}, open(ob.PULS_NEUSTART_MERKER_DATEI, "w"))
        r1 = lauf(False)
        check(r1["ok"] is False and r1["code"] == "neustart_fehlgeschlagen" and os.path.exists(ob.PULS_NEUSTART_MERKER_DATEI), "Neustart scheitert → Merker bleibt")
        r2 = lauf(True)
        check(r2["ok"] is True and rufe[-1] == ob.TSX_URL and not os.path.exists(ob.PULS_NEUSTART_MERKER_DATEI), "Erfolg → harter Neustart mit TopstepX-URL, Merker weg")
    finally:
        ob.PULS_NEUSTART_MERKER_DATEI, ob._puls_chrome_hart_neu = alt_pfad, alt_hart
src_bot = open(os.path.join(MT5, "order_bot.py"), encoding="utf-8").read()
neu = src_bot[src_bot.index("def _puls_chrome_neustart(trail, url):"):src_bot.index("def _puls_chrome_hart_neu(trail, url):")]
check("return _puls_chrome_sanft_neu(trail, url, alte)" in neu and "return _puls_chrome_hart_neu(trail, url)" in neu,
      "_puls_chrome_neustart: PN1 (sanft bei Prophos-Tab) bleibt, harter Zweig = dieselbe Funktion")
check('sys.argv[1] == "chromefrisch"' in src_bot and "modus_chromefrisch(cmd" in src_bot, "Bot-Modus chromefrisch verdrahtet")

# ── 2 panel ──
baum = ast.parse(PANEL)
fn = {n.name: ast.get_source_segment(PANEL, n) for n in baum.body if isinstance(n, ast.FunctionDef)}
ns = {"PULS_MERKER_MAX_S": 45 * 60}
exec(fn["puls_merker_lage"], ns)
L = ns["puls_merker_lage"]
check(L(None, 100) == {"ok": True, "da": False, "frisch": False}, "kein Merker → da false")
x = L({"weg": "tsv2", "at": 100, "grund": "g"}, 160)
check(x["da"] and x["frisch"] and x["alter_s"] == 60 and x["weg"] == "tsv2", "frischer Merker")
check(not L({"weg": "tsv2", "at": 0}, 46 * 60)["frisch"] and not L({"at": "x"}, 5)["frisch"] and not L({"at": 200}, 100)["frisch"], "alt/kaputt/Zukunft → nicht frisch")


class Lock:
    def __init__(self, frei=True):
        self.frei, self.gehalten = frei, False

    def acquire(self, blocking=True):
        if not self.frei or self.gehalten:
            return False
        self.gehalten = True
        return True

    def release(self):
        self.gehalten = False


def panel_lauf(merker, scharf=False, lock_frei=True, mt5_frei=True, liste=None, bot_res=None, tsx_scharf=False):
    calls = {"bot": 0, "tab": []}
    lock = Lock(lock_frei)

    class P:
        def __init__(self):
            self.stdout, self.stderr = json.dumps(bot_res or {"ok": True}) + "\n", ""

    def run(argv, **k):
        calls["bot"] += 1
        calls["argv"] = argv
        return P()
    g = {"read_json": lambda p, d=None: merker, "time": time, "puls_merker_lage": L, "PULS_MERKER_PFAD": "x", "scharf_konto_fest": lambda: scharf,
         "TV_ORDER_LOCK": lock, "scharf_laden": lambda: ([{"quelle": "tsx", "ext_id": "X"}] if tsx_scharf else []), "scharf_lebt": lambda x, j: True, "_browser_und_mt5_frei": lambda tv_eigen=False: mt5_frei, "_cdp_get": lambda p: liste or [],
         "cdp_prophos_ziele": lambda l, u="": ((l[0] if l else None), None), "_TAB_OEFFNEN": {"url": "", "geoeffnet": []}, "os": os, "HERE": MT5,
         "ensure_bot_source": lambda: None, "subprocess": type("S", (), {"run": staticmethod(run), "TimeoutExpired": TimeoutError}), "bot_argv": lambda b: ["py", b],
         "BOT_STAND": {}, "json": json, "_tab_oeffnen": lambda url, lock_gehalten=False: (calls["tab"].append((url, lock_gehalten, lock.gehalten)), (True, "ok"))[1],
         "datetime": __import__("datetime").datetime, "TAB_URL": "http://localhost:5000/", "print": lambda *a, **k: None}
    exec(fn["_puls_chrome_frisch"], g)
    st, res = g["_puls_chrome_frisch"]()
    return st, res, calls, lock


frisch = {"weg": "tsv2", "at": time.time() - 60, "grund": "TimeoutError"}
st, res, c, lk = panel_lauf(None)
check(res["code"] == "kein_merker" and c["bot"] == 0, "Panel: ohne Merker nichts")
st, res, c, lk = panel_lauf(frisch, scharf=True)
check(st == 409 and res["code"] == "kein_neustart" and c["bot"] == 0 and not lk.gehalten, "Panel: offener TV-Trade mit Hedge → 409, kein Neustart")
st, res, c, lk = panel_lauf(frisch, tsx_scharf=True)
check(st == 409 and res["code"] == "kein_neustart" and c["bot"] == 0, "Panel: offener Topstep-Trade mit Hedge (quelle tsx) → 409 (Prüfer-Hinweis a)")
st, res, c, lk = panel_lauf(frisch, lock_frei=False)
check(st == 409 and res["code"] == "puls_beschaeftigt" and c["bot"] == 0, "Panel: Puls-Lauf aktiv → 409")
st, res, c, lk = panel_lauf(frisch, mt5_frei=False)
check(st == 409 and c["bot"] == 0 and not lk.gehalten, "Panel: MT5-Order/Polar → 409, Lock wieder frei")
st, res, c, lk = panel_lauf(frisch, liste=[{"type": "page", "id": "p1", "url": "http://localhost:5000/?v=1#accounts"}])
check(st == 200 and res["ok"] and c["bot"] == 1 and c["argv"][-2] == "chromefrisch" and c["tab"] == [("http://localhost:5000/?v=1#accounts", True, True)]
      and "wieder geöffnet" in res.get("prophos_tab", "") and not lk.gehalten, "Panel: Erfolg → Prophos-Tab mit seiner Adresse unter dem Lock wieder geöffnet")
st, res, c, lk = panel_lauf(frisch, liste=[])
check(res["ok"] and c["tab"] == [], "Panel: kein Prophos-Tab im Puls-Chrome → keiner geöffnet (nie zwei Tabs)")
st, res, c, lk = panel_lauf(frisch, liste=[{"type": "page", "id": "p1", "url": "http://localhost:5000/"}], bot_res={"ok": False, "code": "neustart_fehlgeschlagen"})
check(not res["ok"] and c["tab"] == [], "Panel: Neustart gescheitert → kein Tab-Öffnen")
check('if path == "/api/puls-merker":' in PANEL and 'if u.path == "/api/puls-chrome-frisch":' in PANEL, "Panel-Routen verdrahtet")
i = PANEL.index("def _do_post_innen(self):")
check(PANEL.index('if u.path == "/api/puls-chrome-frisch":') > i, "POST-Route im normalen Weg (Update-Schutz zählt mit)")

# ── 3 prophos.html ──
a = HTML.index("  async function pcfTick(){")
tick = HTML[a:HTML.index("  ;(function pcfLoop(){", a)]
js = """const MT5_LOCAL = true; let RUHE = ''; let DB = ''; let MERKER = null; let ANTWORT = { ok: true }; const rufe = [];
const store = {}; const localStorage = { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v) }, removeItem: k => { delete store[k] } };
const window = { _tvNeuLaeuft: false, mtcApi: async (pfad, o) => { rufe.push(pfad); return pfad === 'puls-merker' ? MERKER : ANTWORT } };
const console = { info(){}, warn(){} }; const PCF_KEY = 'k', PCF_ABSTAND_MS = 30 * 60000; let _pcfLetzter = null;
const pcfRuhe = () => RUHE; const tvnDbFrei = async () => DB;
""" + tick + """
(async () => {
  const erg = {}
  MERKER = { ok: true, da: false }; await pcfTick(); erg.ohne = rufe.slice()
  rufe.length = 0; MERKER = { ok: true, da: true, frisch: true, weg: 'tsv2', alter_s: 300 }; RUHE = 'offener Plan'; await pcfTick(); erg.ruhe = rufe.slice()
  rufe.length = 0; RUHE = ''; DB = 'Start in < 5 min'; await pcfTick(); erg.db = rufe.slice()
  rufe.length = 0; DB = ''; ANTWORT = { ok: false, code: 'puls_beschaeftigt' }; await pcfTick(); erg.belegt = rufe.slice(); erg.keyNachBelegt = store.k ?? null
  rufe.length = 0; ANTWORT = { ok: true, prophos_tab: 'wieder geöffnet' }; await pcfTick(); erg.ok = rufe.slice(); erg.key = !!store.k
  rufe.length = 0; await pcfTick(); erg.abstand = rufe.slice()
  print(JSON.stringify(erg))
})()
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js)
    pfad = f.name
try:
    r = subprocess.run([JSC, pfad], capture_output=True, text=True, timeout=30)
finally:
    os.unlink(pfad)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    o = None
    print(r.stdout[-500:], r.stderr[-500:])
check(o is not None, "pcfTick läuft in JavaScriptCore")
if o:
    check(o["ohne"] == ["puls-merker"], "kein Merker → nur nachgefragt")
    check(o["ruhe"] == ["puls-merker"] and o["db"] == ["puls-merker"], "nicht ruhig bzw. DB nicht frei → kein Neustart")
    check(o["belegt"] == ["puls-merker", "puls-chrome-frisch"] and o["keyNachBelegt"] is None, "belegt → Abstand zurückgenommen (gleich wieder)")
    check(o["ok"] == ["puls-merker", "puls-chrome-frisch"] and o["key"] and o["abstand"] == ["puls-merker"], "Erfolg → Abstand 30 min (kein Hämmern)")
check("ps = tvnPlanSperre(tradePlans || [], jetzt, false); if(ps) return ps" in HTML[HTML.index("function pcfRuhe(){"):HTML.index("async function pcfTick(){")] and "window._pulsChromeFrisch" in HTML, "pcfRuhe mit Plan-Sperre, Test-Haken")

print(f"\n{'ALLES GRÜN' if not FEHLER else f'{len(FEHLER)} FEHLER'}")
sys.exit(1 if FEHLER else 0)
