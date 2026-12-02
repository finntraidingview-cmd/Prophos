#!/usr/bin/env python3
"""WS1 (02.12.2026, Befund S3): „Winning Day ohne SL startet nicht“ blockte Emins Tradeify-Challenge …1041 (Plan edc5ef52, Orbit Prio 2:
mt5_baseline.apex_hedge 'mit', orbit_v3 false, hedge_eur > 0). tpIstWdPlan zählt solche Pläne bewusst als WD-Weg (Start, Priorität, Fusion-Hedge),
die SL-Pflicht (wdSlFestPflicht) gilt aber nur echten Winning Days → tpWdZaehlt. Der gleichartige Plan 3bbf1ae5 lief, weil orbit_v3 = true
(tpIstWdPlan → false).

Prüft den echten Code aus prophos.html in jsc:
 WD ohne SL blockt · WD mit SL startet · Prio-2-Challenge (Tradeify/MFFU) ohne SL startet · Funded-Pump (orbit_v3) ohne SL startet ·
 Echtgeld (Tradeify Live, WD) ohne SL blockt · Railway-Entscheid „ohne SL (Liq-Schutz)“ startet · fester SL je Firma (FTMO) blockt WD weiter
"""
import json
import os
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
html = open(os.path.join(os.path.dirname(HIER), "prophos.html"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
FEHLER = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        FEHLER.append(text)


def schnitt(anfang, ende):
    i = html.index(anfang)
    return html[i:html.index(ende, i) + len(ende)]


js = "\n".join([
    "var window = {}; const tradePlans = [];",
    "const supabase = { from(){ return { select(){ return { eq(){ return { maybeSingle: async () => ({ data: { sl_wuerfel: REGELN }, error: null }) } } } } } } };",
    "const REGELN = { firmen: { ftmofutures: { usd: [750, 850] } }, liq_schutz: { tradeify: { vor_liq: [200, 500] } } };",
    "let _wd = { regeln: { sl_wuerfel: REGELN } };",
    "const tpVorplanFirmaKey = f => /ftmo/i.test(f) ? 'ftmofutures' : /tradeify/i.test(f) ? 'tradeify' : /myfunded|mffu/i.test(f) ? 'mffu' : /lucid/i.test(f) ? 'lucid' : 'sonst';",
    "const wdBasisKey = k => k; const wdPlanIstRecovery = () => false; const wdRcSchutz = () => null; const wdRcOhneGilt = () => true;",
    "let accounts = [{ id: 'kwd', type: 'winning_days' }, { id: 'klive', type: 'winning_days', echtgeld: true }, { id: 'kch', type: 'challenge' }, { id: 'kfu', type: 'funded' }];",
    schnitt("  const tpIstApexHedge = p =>", "\n"),
    schnitt("  const tpWdZaehlt = p =>", "\n"),
    schnitt("  function tpIstWdPlan(p){", "\n  }"),
    schnitt("  async function wdSlFestPflicht(plan, sl){", "  window._wdSlFestPflicht = wdSlFestPflicht"),
    "const P = (o) => Object.assign({ id: 'x', route: 'tvv2', masterFirm: 'Tradeify', masterName: '150k', masterContracts: 2, masterSymbol: 'NQ' }, o);",
    "const faelle = {",
    # echter WD (Farmer, Kontoart winning_days) bei Liq-Schutz-Firma, ohne Railway-Entscheid
    " wd_ohne: P({ masterAccountId: 'kwd', hedgeEur: 120, winningDay: true, notes: 'Winning-Day-Farmer' }),",
    " wd_mit: [P({ masterAccountId: 'kwd', hedgeEur: 120, winningDay: true, notes: 'Winning-Day-Farmer' }), 350],",
    " wd_railway_ohne: P({ masterAccountId: 'kwd', hedgeEur: 120, winningDay: true, mt5Baseline: { wd_sl: { regel: 'liq_schutz', ohne: true } } }),",
    # Orbit Prio 2 auf Tradeify (Fall edc5ef52) und MFFU
    " prio2_tradeify: P({ masterAccountId: 'kch', hedgeEur: 212.85, orbitV3: false, winningDay: false, mt5Baseline: { apex_hedge: { status: 'mit' } } }),",
    " prio2_mffu: P({ masterFirm: 'MyFundedFutures', masterAccountId: 'kch', hedgeEur: 90, orbitV3: false, mt5Baseline: { apex_hedge: { status: 'mit' } } }),",
    # Funded-Pump (Fall f8e1087c) und finaler Tradeify (Fall 3bbf1ae5): orbit_v3
    " pump: P({ masterAccountId: 'kfu', hedgeEur: 1593.79, orbitV3: true }),",
    " final: P({ masterAccountId: 'kch', hedgeEur: 302.85, orbitV3: true }),",
    # Echtgeld: Tradeify Live auf Winning Days ohne SL
    " live_ohne: P({ masterAccountId: 'klive', hedgeEur: 80, winningDay: true }),",
    # FTMO Futures WD (fester SL je Firma)
    " ftmo_wd: P({ masterFirm: 'FTMO Futures', masterAccountId: 'kwd', hedgeEur: 60, winningDay: true }),",
    "};",
    "(async () => { const aus = {}; for(const [k, v] of Object.entries(faelle)){ const [p, sl] = Array.isArray(v) ? v : [v, 0]; const r = await wdSlFestPflicht(p, sl);",
    "  aus[k] = { ok: r.ok, grund: r.grund || '', wd: tpIstWdPlan(p), zaehlt: tpWdZaehlt(p) } } print(JSON.stringify(aus)) })();",
])
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as d:
    d.write(js)
p = subprocess.run([JSC, d.name], capture_output=True, text=True)
os.unlink(d.name)
try:
    e = json.loads(p.stdout.strip().splitlines()[-1])
except Exception:
    e = {}
    print(p.stdout, p.stderr)
ok = lambda k: e.get(k, {}).get("ok")
check(ok("wd_ohne") is False and "Winning Day ohne SL startet nicht" in e.get("wd_ohne", {}).get("grund", ""), "echter WD ohne SL (Liq-Schutz-Firma, kein Railway-Entscheid) blockt")
check(ok("wd_mit") is True, "echter WD mit SL startet")
check(ok("wd_railway_ohne") is True, "WD mit Railway-Entscheid „ohne SL (Liq-Schutz)“ startet wie bisher")
check(ok("prio2_tradeify") is True and e.get("prio2_tradeify", {}).get("wd") is True and e.get("prio2_tradeify", {}).get("zaehlt") is False,
      "Orbit-Prio-2-Challenge Tradeify ohne SL startet (bleibt WD-Weg für Start/Prio, zählt nicht als Winning Day) — Fall edc5ef52")
check(ok("prio2_mffu") is True, "Orbit-Prio-2-Challenge MFFU ohne SL startet")
check(ok("pump") is True and e.get("pump", {}).get("wd") is False, "Funded-Pump (orbit_v3) ohne SL startet — Fall f8e1087c")
check(ok("final") is True and e.get("final", {}).get("wd") is False, "finaler Tradeify (orbit_v3) ohne SL startet — Fall 3bbf1ae5, deshalb lief er")
check(ok("live_ohne") is False, "Echtgeld (Tradeify Live auf Winning Days) ohne SL blockt — „Echtgeld nie ohne SL“")
check(ok("ftmo_wd") is False and "fester SL" in e.get("ftmo_wd", {}).get("grund", ""), "FTMO Futures WD ohne SL blockt weiter (fester SL je Firma)")

f = schnitt("  async function wdSlFestPflicht(plan, sl){", "  window._wdSlFestPflicht = wdSlFestPflicht")
check("if(!plan || !(typeof tpWdZaehlt === 'function' && tpWdZaehlt(plan)) || Number(sl) > 0) return { ok: true }" in f, "Guard fragt tpWdZaehlt (WD-Weg ohne Prio 2)")
check("  function tpIstWdPlan(p){\n    if(!p || (p.route !== 'tvv2' && p.route !== 'tsv2')) return false\n    if(p.orbitV3) return false\n    if(Number(p.hedgeEur) > 0) return true" in html,
      "tpIstWdPlan selbst unverändert (Start/Priorität/Hedge der Prio-2-Pläne bleiben wie sie sind)")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
