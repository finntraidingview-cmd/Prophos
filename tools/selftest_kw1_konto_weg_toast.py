#!/usr/bin/env python3
"""KW1 „Konto weg“ direkt nach dem Master-TP (Vorfall 02.12.2026, Mike · Tradeify 150k …8511 Challenge, Plan 3bbf1ae5): Master am TP zu 07:13:23 laut
TradingView-Toast (hedge.master_exit art 'tp'), End-Lesung 07:15:06 „Konto weg“, hedge.grund kam erst 07:25 mit dem Hedge-Close, master_pl leer → bisher „prüfen“.

Prüft prophos.html (echter Code in jsc, Stubs für DB/Archiv wie selftest_konto_weg_letzter_trade):
 (a) der Fall 3bbf1ae5 → bestanden (ziel_erreicht_bal = Start-Lesung 157.021,30 + TP 2.019 = 159.040,30), nicht archiviert, Auto-Planer bleibt
 (b) SL-Toast, Start − SL am Boden → geblowt · (c) TP-Toast ohne Zielerreichung → prüfen · (d) kein Toast → wie vorher (prüfen, unsicherer Stand)
 (e) Neu-Bewertung: „prüfen“ ohne Toast, danach kommt hedge.grund tp_feed + master_pl → genau einmal neu → bestanden, Auto-Planer wieder an
 (f) Toast mit sonst erkanntem Ende (hedge.grund) → der bisherige Weg entscheidet (bitgleich)
"""
import json
import os
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
html = open(os.path.join(os.path.dirname(HIER), "prophos.html"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
fehler = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        fehler.append(text)


def block(anfang, ende):
    i = html.index(anfang)
    return html[i:html.index(ende, i)]


code = (block("  const KONTO_WEG_LIQ_NAH_ANTEIL", "  window._kontoWegUrteil")
        + block("  const KW_ENDE_TP", "  window._kontoWegLetztesEnde")
        + block("  function kontoWegStand(acc){", "  const _kontoWegErledigt")
        + block("  const _kontoWegErledigt", "  window._kontoWegFolge"))
STUBS = """
const window = {}; let log = [];
function kontoGroesseAnzeige(){ return 150000 }
function isAccountArchived(){ return false }
function archiveAccount(id, g){ log.push('archiv:' + g) }
async function archivPlaeneEntfernen(){ log.push('plaene_weg') }
async function baselinePatchIn(id, k, p){ log.push('plan:' + (p.konto_weg_urteil || '')) }
function renderTradePlans(){} function renderAccounts(){} function atToast(){}
async function liqRegelnLaden(){ return [] } function firmNormRichtung(f){ return String(f || '').toLowerCase() }
async function _pushTok(){ return '' }
const WATCHER_HOME = ''; async function fetch(){ return {} }
const supabase = { from: () => { const q = { _u: null, update(u){ q._u = u; return q }, eq(){ return q }, is(){ return q },
  select: async () => { log.push('konto:' + JSON.stringify(q._u)); return { data: [{ id: 'k' }], error: null } } }; return q } };
let accounts = [], tradePlans = [];
"""
# Mike …8511 wie in der DB (02.12.2026)
ACC = {"id": "m1", "firm": "Tradeify", "externalId": "TDFYSL150472548511", "name": "150k TDFYSL150472548511 → Challenge", "type": "challenge",
       "maxDrawdown": 4500, "tvBalance": 157021.3, "tvBalanceAt": "2026-12-02T06:11:27.401Z", "zielUsd": None, "autoPlaner": True}
PLAN = {"id": "3bbf1ae5", "masterAccountId": "m1", "status": "completed", "startedAt": "2026-12-02T06:11:16.587Z", "endedAt": "2026-12-02T07:13:29.025Z",
        "masterTp": 2019, "masterSl": None, "masterPl": None,
        "mt5Baseline": {"tv": {"balance_start": 157021.3, "lesen_at": "2026-12-02T06:11:27.401Z"},
                        "hedge": {"master_exit": {"at": "2026-12-02T07:13:23.073Z", "art": "tp", "quelle": "toast"}},
                        "final": {"at": "2026-12-02T07:13:28.575Z", "konto_weg": True}}}


def kopie(**k):
    x = json.loads(json.dumps(PLAN))
    for a, b in k.items():
        x[a] = b
    return x


def ohne_toast():
    x = kopie(); del x["mt5Baseline"]["hedge"]["master_exit"]; return x


sl = kopie(masterTp=1500, masterSl=4300)
sl["mt5Baseline"]["hedge"]["master_exit"]["art"] = "sl"
sl["mt5Baseline"]["tv"]["balance_start"] = 150000
tp_klein = kopie(masterTp=300)
tp_klein["mt5Baseline"]["tv"]["balance_start"] = 150500
mit_grund = kopie()
mit_grund["mt5Baseline"]["hedge"]["grund"] = "level_sl"
mit_grund["mt5Baseline"]["hedge"]["sl_art"] = "liquidation"

FAELLE = [("fall", ACC, [kopie()]), ("sl", dict(ACC, tvBalance=150000), [sl]), ("tp_klein", dict(ACC, tvBalance=150500), [tp_klein]),
          ("ohne", ACC, [ohne_toast()]), ("grund", ACC, [mit_grund])]


def lauf(i, name, acc, plaene):
    kid = f"k{i}"
    a = dict(acc, id=kid); pl = [dict(x, masterAccountId=kid) for x in plaene]
    return (f"accounts = [{json.dumps(a)}]; tradePlans = {json.dumps(pl)}; log = [];"
            f"await kontoWegFolge({json.dumps(kid)}, {{}}, 'endlesung'); erg[{json.dumps(name)}] = log;")


# (e) Nachbewertung: erst ohne Toast/Ende → prüfen; dann kommt das Ende (hedge.grund tp_feed + master_pl) im Plan-Abruf → genau einmal neu
spaet = ohne_toast(); spaet["mt5Baseline"]["hedge"]["grund"] = "tp_feed"; spaet["masterPl"] = 2019
nb = (f"accounts = [{json.dumps(dict(ACC, id='n1'))}]; tradePlans = {json.dumps([dict(ohne_toast(), masterAccountId='n1')])}; log = [];"
      "await kontoWegFolge('n1', {}, 'endlesung'); erg.nb1 = log; erg.nbOffen1 = _kontoWegOffen.has('n1');"
      "log = []; kontoWegNachbewerten(); await new Promise(r => setTimeout(r, 0)); erg.nbGleich = log.slice();"   # nichts Neues → kein Lauf
      f"tradePlans = {json.dumps([dict(spaet, masterAccountId='n1')])}; log = []; kontoWegNachbewerten();"
      "for(let i = 0; i < 20 && !log.some(x => x.startsWith('konto:') && x.includes('auto_planer\":true')); i++) await new Promise(r => setTimeout(r, 0));"
      "erg.nb2 = log.slice(); erg.nbOffen2 = _kontoWegOffen.has('n1');"
      "log = []; kontoWegNachbewerten(); await new Promise(r => setTimeout(r, 0)); erg.nb3 = log.slice();")   # schon nachbewertet → nie wieder
js = (STUBS + code + "\n(async () => { const erg = {};\n" + "".join(lauf(i, *f) for i, f in enumerate(FAELLE)) + nb
      + "print(JSON.stringify(erg)); })().catch(e => print('FEHLER ' + e + ' ' + (e.stack || '')));")
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as d:
    d.write(js)
r = subprocess.run([JSC, d.name], capture_output=True, text=True, timeout=60)
os.unlink(d.name)
try:
    e = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-800:], r.stderr[-500:]); e = {}
for k, v in e.items():
    print("   ", k, v)
L = lambda k: e.get(k) or []
ziel = lambda k: any(x.startswith("konto:") and '"ziel_erreicht_at"' in x for x in L(k))
archiv = lambda k: any(x.startswith("archiv") for x in L(k))
aus = lambda k: any('"auto_planer":false' in x for x in L(k))
check(ziel("fall") and any('"ziel_erreicht_bal":159040.3' in x for x in L("fall")) and not archiv("fall") and not aus("fall"),
      "Fall 3bbf1ae5: TP-Toast + Start-Lesung 157.021,30 + TP 2.019 → bestanden (ziel_erreicht_bal 159.040,30), nicht archiviert, Auto-Planer bleibt")
check("archiv:blown" in L("sl"), "SL-Toast, Start 150.000 − SL 4.300 = 145.700 am Boden (145.500) → geblowt")
check(not ziel("tp_klein") and not archiv("tp_klein") and aus("tp_klein"), "TP-Toast ohne Zielerreichung (150.800 < Start + 3 %) → prüfen")
check(not ziel("ohne") and not archiv("ohne") and aus("ohne"), "kein Toast, Ende unbekannt → wie vorher prüfen (unsicherer Stand)")
check("archiv:blown" in L("grund"), "Toast UND hedge.grund (level_sl, Liq) → der bisherige Weg entscheidet (geblowt), Toast greift nur ohne erkanntes Ende")
check(aus("nb1") and e.get("nbOffen1") is True and L("nbGleich") == [], "Nachbewertung: „prüfen“ gemerkt; ohne neues Ende kein zweiter Lauf")
check(any('"ziel_erreicht_at"' in x for x in L("nb2")) and any('"auto_planer":true' in x for x in L("nb2")) and e.get("nbOffen2") is False and L("nb3") == [],
      "Ende kommt nach (Hedge-Close tp_feed + master_pl) → genau einmal neu: bestanden, Auto-Planer wieder an, danach nie wieder")

f = block("  async function kontoWegFolge(", "  window._kontoWegFolge")
check("const toast = frisch && !ende ? kontoWegToastEnde(letzt) : null" in f and "kontoWegUrteil(toast.stand, start, boden, acc.zielUsd)" in f,
      "Toast nur ohne sonst erkanntes Ende, Urteil über dieselbe Ziel-/Boden-Rechnung")
check(html.count("try{ kontoWegNachbewerten() }catch(_){}") == 2, "Nachbewertung im Plan-Abruf (beide Zweige), keine eigenen Lesungen")
check("const KW_ENDE_TP = new Set(['demo_tp', 'level_tp', 'tp_feed']), KW_ENDE_SL = new Set(['demo_sl', 'level_sl', 'sl_feed'])" in html, "Schlüssel-Texte unverändert")

print(f"\n{'ALLES GRÜN' if not fehler else str(len(fehler)) + ' FEHLER'}")
sys.exit(1 if fehler else 0)
