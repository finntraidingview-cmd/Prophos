#!/usr/bin/env python3
"""Selbsttest NOVA-SCHLIESS-PUNKT (30.10.2026, Prüfer S2 zu Auge 0.3.2): führt den echten hedgeTsxSchnellTick über JavaScriptCore aus und prüft die Wirkung auf die Uhren. Langsamer Takt (Messung 1,2–2 s
alt) schließt; Nachzügler (3,2 s alt, frisch angekommen) schließt nicht, lässt Konto-Uhr und Sichtung stehen und meldet nicht blind; danach schließt der echte Stand; Stand 1–3 s ab Ankunft
(träge, NV3 10.11.2026): Messung ≤ 2,5 s schließt, älter nie; erst Stand > 3 s meldet blind. Seit NV3 entscheidet der Tab ohne Konto-Uhr (s. selftest_nova_kontinuitaet.py).
Aufruf:  python3 tools/selftest_tsx_messung_jung.py"""
import json
import os
import subprocess
import sys
import tempfile

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"


def fn(kopf):
    i = HTML.index(kopf)
    return HTML[i:HTML.index("\n  }\n", i) + 4]


def zeile(anfang):
    i = HTML.index(anfang)
    return HTML[i:HTML.index("\n", i)]


UMGEBUNG = r"""
var uhr = 1000000; const DateEcht = Date; Date.now = () => uhr
globalThis.console = { warn: (...a) => print('WARN ' + a.join(' ')), info: () => {}, log: () => {} }
const window = { mtcApi: async () => antwort }, MT5_LOCAL = true
let antwort = null, tradePlans = [], accounts = []
const spur = { blind: 0, repar: 0, stempel: [], zu: 0 }
const _tsxSchnellKonto = new Map(), _tsxSchnellLeer = new Map(), _tsxGesehenAt = new Map(), _hedgeMasterGesehen = new Set(), _hedgeWegLaeuft = new Set()
let _tsxSchnellBusy = false, _tsxStandFehler = 0, _tsxBlindSeit = 0, _tsxBlindN = 0, _tsxTraege = { ab: 0, max: 0 }
const hedgePcId = () => 'pc-x', hedgePulsUnterwegs = () => '', tsxTraegeMerken = () => {}, tsxAugeGesehenMerken = () => {}, tpIstNova = () => true, tsxLs = { get: () => null }
const tsxBlindZurueck = () => {}, tsxBlindReparaturErlaubt = () => { spur.blind++; return true }, tsxBlindUrteil = () => ({ seit: 1, n: 1, faellig: false }), tsxReloginAnstossen = () => { spur.repar++; return false }
const tsxKontoGleich = (a, b) => a === b, tsxStandListe = st => st.positionen, hedgeKontoPasst = (a, b) => a === b
function tvSymbolWurzel(s){ return /^MNQ/.test(String(s)) ? 'MNQ' : /^NQ/.test(String(s)) ? 'NQ' : '' }
const hedgeMasterWegStempeln = (p, q) => { spur.stempel.push(q) }, hedgeMasterWegAusfuehren = async () => { spur.zu++ }
"""
code = "\n".join([UMGEBUNG, zeile("  const TSX_FLACH_FOLGE ="), zeile("  const TSX_STAND_MAX_S"), zeile("  const TSX_MESSUNG_MAX_MS"), zeile("  function tsxMessungJung("), fn("  function tsxFlachSchnell("), fn("  function hedgeMasterTeilweise("),
                  fn("  function tsxKontoEndung("), fn("  function tsxKontoAusEndung("), fn("  function tsxKontoPasst("), "const tsxKontoExtIdsJetzt = () => []", fn("  function hedgeMasterWegEntscheid("), fn("  function tsxFillBeleg("), zeile("  const _tsxSichtung"), fn("  function tsxSichtungGilt("), zeile("  const TSX_AUGE_KARENZ_MS"), zeile("  let _tsxAugeRuhe"), zeile("  const _tsxAugeZweit "), fn("  function tsxRuheSchritt("), fn("  function tsxAugeWegFrei("), fn("  function tsxAugeZweitMs("), fn("  function tsxAugeSperreLage("), fn("  function tsxKopfBezug("), zeile("  const TSX_SPRUNG_MIN_USD"), fn("  function tsxFlachBestaetigt("), zeile("  let _tsxAugeSperreSpur"), zeile("  const _tsxAugeWartetSpur"), zeile("  const _tsxAugeBelegSeit"), fn("  async function hedgeTsxSchnellTick(")])   # AU2 (02.12.2026): Ruhe/Sperre/zweite Lesung
lauf = r"""
const K = 'EXPRESS-V2-1', POS = [{ symbol: 'NQZ6', wurzel: 'NQ', richtung: 'buy', menge_zahl: 2 }]
// AU2 (02.12.2026): Seite seit 60 s ruhig im Plan-Konto, Flach-Serie 3,5 s + Messungs-Alter alt (zwei Lesungen ≥ 2–3 s) — geprüft wird hier das Messungs-Alter
const neu = () => { _tsxAugeRuhe = { tab: null, konto: 'EXPRESS-V2-1', ab: uhr - 60000 }; _tsxSchnellKonto.clear(); _tsxSchnellLeer.clear(); _tsxGesehenAt.clear(); _hedgeMasterGesehen.clear(); _tsxSichtung.clear(); spur.blind = 0; spur.stempel = []; spur.zu = 0
  accounts = [{ id: 'a', externalId: K }]; tradePlans = [{ id: 'p', route: 'tsv2', status: 'open', richtung: 'buy', masterAccountId: 'a', mt5Baseline: { hedge: { status: 'offen', pc: 'pc-x', opened_at: new DateEcht(uhr - 600000).toISOString(), symbol_nq: 'NQZ6', ticket: 4711 } } }] }
const stand = (o) => Object.assign({ ts: uhr - 200, konto: { kontonr: K, abgekuerzt: false, liste_offen: false }, positionen: [], flach: false, ausgeloggt: false, karte_contract: 'NQZ6' }, o)   // AU2: Karte im Plan-Kontrakt
const offen = (alterMs) => ({ ok: true, tabs: 1, alter_s: 0.3, stand: stand({ ts: uhr - alterMs, positionen: POS }) })
const flach = (alterMs, alterS) => ({ ok: true, tabs: 1, alter_s: alterS, stand: stand({ ts: uhr - alterMs, flach: true, flach_folge: 4, flach_seit: uhr - alterMs - 3500 }) })
// AU2: der Beleg (Karte NQ) steht bei jeder flachen Messung schon 3,5 s — geprüft wird hier nur das Messungs-Alter
async function t(r, schritt){ antwort = r; if(r && r.stand && r.stand.flach && !_tsxAugeBelegSeit.has('p')) _tsxAugeBelegSeit.set('p', uhr - 3500); await hedgeTsxSchnellTick(); uhr += schritt || 0 }
const ein = async () => { await t(offen(200), 6000); await t(offen(200), 100) }   // Konto-Uhr läuft, Sichtung im Konto-Zeitraum
;(async () => { const out = {}
  // langsamer Takt: Messung 1,2–2 s alt, Ankunft frisch
  for(const ms of [1200, 2000]){ neu(); await ein(); await t(flach(ms, 0.9)); out['langsam_' + ms] = { zu: spur.zu, stempel: spur.stempel.slice() } }
  // Grenze
  neu(); await ein(); await t(flach(2500, 0.1)); out.grenze = spur.zu
  // Nachzügler: frisch angekommen, Messung 3,2 s alt
  neu(); await ein()
  await t(flach(3200, 0.05))
  out.nach = { zu: spur.zu, blind: spur.blind, gesehen: _hedgeMasterGesehen.has('p') && tsxSichtungGilt(tradePlans[0]) }
  uhr += 50; await t(offen(100)); out.nach_offen = { zu: spur.zu }
  uhr += 50; await t(flach(200, 0.1)); out.nach_flach = spur.zu
  // NV3 (10.11.2026): Stand 1–3 s ab Ankunft = träge, keine Aussage — Konto-Uhr bleibt, nicht blind, nie zu; erst > 3 s verwirft + blind
  neu(); await ein(); await t(flach(1500, 1.5)); out.traege_zu = spur.zu   // Messung 1,5 s alt, Ankunft 1,5 s: träges Auge schließt
  neu(); await ein(); await t(flach(2800, 2.8)); out.alt = { zu: spur.zu, blind: spur.blind }
  neu(); await ein(); await t(flach(200, 3.5)); out.sehr_alt = { zu: spur.zu, blind: spur.blind }
  // ohne ts: nie schließen
  neu(); await ein(); { const r = flach(200, 0.1); delete r.stand.ts; await t(r); out.ohne_ts = spur.zu }
  print(JSON.stringify(out))
})().catch(e => print('FEHLER ' + e + ' ' + (e && e.stack)))
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(code + "\n" + lauf)
    pfad = f.name
r = subprocess.run([JSC, pfad], capture_output=True, text=True, timeout=60)
os.unlink(pfad)
try:
    e = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout, r.stderr)
    sys.exit(1)
fehler = 0
for name, ok in (("langsam, Messung 1,2 s alt: schließt", e["langsam_1200"] == {"zu": 1, "stempel": ["auge"]}),
                 ("langsam, Messung 2 s alt: schließt", e["langsam_2000"] == {"zu": 1, "stempel": ["auge"]}),
                 ("Grenze 2,5 s: schließt", e["grenze"] == 1),
                 ("Nachzügler 3,2 s: schließt nicht", e["nach"]["zu"] == 0),
                 ("Nachzügler: Sichtung bleibt, nicht blind", e["nach"]["gesehen"] is True and e["nach"]["blind"] == 0),
                 ("Danach echter Stand „offen“: nichts zu", e["nach_offen"] == {"zu": 0}),
                 ("Danach echter Stand flach: schließt", e["nach_flach"] == 1),
                 ("Träge 1,5 s (Messung + Ankunft): schließt", e["traege_zu"] == 1),
                 ("Träge 2,8 s: nicht blind, nie zu", e["alt"] == {"zu": 0, "blind": 0}),
                 ("Ankunft > 3 s: blind, nie zu", e["sehr_alt"] == {"zu": 0, "blind": 1}),
                 ("Ohne ts: nie zu", e["ohne_ts"] == 0)):
    print(("ok   " if ok else "FEHL ") + name)
    fehler += 0 if ok else 1
print("\nALLES OK" if not fehler else f"\n{fehler} FEHLER {e}")
sys.exit(1 if fehler else 0)
