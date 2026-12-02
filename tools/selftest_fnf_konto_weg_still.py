#!/usr/bin/env python3
"""Selbsttest FNF KONTO WEG STILL (01.12.2026, Finn: „ich bekomme grad oft meldung ans handy das ein FNF konto weg ist, aber das is einf dann
immer Liquidirt … das konto verschwindet direkt nachdem es liqui wurde bei fnf future“ / „ich muss nicht immer meldung ns handy bekommen“).
Aufruf:  python3 tools/selftest_fnf_konto_weg_still.py   (mit --wo: nur die Zeilen der geprüften Blöcke zeigen)"""
import json
import os
import re
import subprocess
import sys
import tempfile

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = open(os.path.join(W, "app.py"), encoding="utf-8").read()
fehler = 0


def soll(name, ok):
    global fehler
    print(("ok   " if ok else "FEHL ") + name)
    fehler += 0 if ok else 1


def zeile(text):
    i = APP.find(text)
    return APP.count("\n", 0, i) + 1 if i >= 0 else None


def block(name):
    i = APP.index(f"\ndef {name}(") + 1
    return APP[i:APP.find("\n\n\n", i)]


if "--wo" in sys.argv:
    for t in sys.argv[2:] or ("def konto_weg_melden(", "def konto_weg_push_still(", "KONTO_WEG_PUSH_SPERRE_S ="):
        print(t, "→ Zeile", zeile(t))
    sys.exit(0)

HTML = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
SQL = open(os.path.join(W, "sql", "2026-12-01_kw1_konto_weg_geblowt_je_firma.sql"), encoding="utf-8").read()

ns = {"re": re}
_i = APP.index("\n_FIRM_RULES = ") + 1
exec(APP[_i:APP.index("\n\n", _i)], ns)   # echte Nadel-Tabelle aus dem Quelltext
exec(block("_ist_tradeify_cfd") + "\n" + block("_firm_norm") + "\n" + block("konto_weg_geblowt_firma") + "\n" + block("konto_weg_firma_still") + "\n" + block("konto_weg_push_still"), ns)
firma, still, alt_still = ns["konto_weg_geblowt_firma"], ns["konto_weg_firma_still"], ns["konto_weg_push_still"]

# Erfundene Regeln — wie die Tabelle nach der SQL-Datei: nur FundedNext Futures trägt den Schalter
R = [{"firma": "FundedNext Futures", "kontotyp": None, "konto_weg_geblowt": True},
     {"firma": "FundedNext Futures", "kontotyp": "funded", "konto_weg_geblowt": None},
     {"firma": "FundedNext", "kontotyp": None, "konto_weg_geblowt": None},
     {"firma": "Tradeify", "kontotyp": "challenge", "konto_weg_geblowt": False},
     {"firma": None, "konto_weg_geblowt": True}, None]

# 1) Schalter je Firma
soll("FundedNext Futures hat den Schalter (eine Zeile mit true genügt, Schreibweise egal)",
     firma(R, "FundedNext Futures") is True and firma(R, "fundednext futures ") is True)
soll("FundedNext (CFD) nicht — andere Firma", firma(R, "FundedNext") is False)
soll("Tradeify (false), Topstep (keine Zeile), Lucid nicht", not firma(R, "Tradeify") and not firma(R, "Topstep") and not firma(R, "Lucid Trading"))
soll("Zeile ohne Firma schaltet niemanden; leere Firma / keine Regeln → aus", firma(R, "") is False and firma(R, None) is False
     and firma(None, "FundedNext Futures") is False and firma([], "FundedNext Futures") is False)
soll("Schalter muss genau true sein (Text 'true' / 1 zählen nicht)",
     firma([{"firma": "FundedNext Futures", "konto_weg_geblowt": "true"}, {"firma": "FundedNext Futures", "konto_weg_geblowt": 1}], "FundedNext Futures") is False)

# 2) Wann still
soll("Schalter-Firma, geblowt archiviert (kein Urteil) → kein Push", still("", "", True) is True and still(None, None, True) is True)
soll("Schalter-Firma, vermutlich bestanden / bitte prüfen → Push wie bisher", still("bestanden", "", True) is False and still("pruefen", "", True) is False)
soll("TopstepX-Auge (grund tsx) nie still", still("", "tsx", True) is False)
soll("Firma ohne Schalter → nie still (alle anderen Firmen unverändert)", still("", "", False) is False and still("", "", None) is False)
soll("alte Regel „war schon archiviert“ unverändert", alt_still("", False) is True and alt_still("", True) is False)

# 3) Route: Reihenfolge und einmal je Konto
km = block("konto_weg_melden")
soll("Route: Firmen-Schalter aus liq_regeln, vor der Push-Schleife", "konto_weg_geblowt_firma(_liq_regeln_laden(), acc.get(\"firm\"))" in km
     and km.index("konto_weg_firma_still(") < km.index("push_an_user("))
soll("Route: „war schon archiviert“ bleibt davor", km.index("konto_weg_push_still(") < km.index("konto_weg_firma_still("))
soll("Route: Schalter nicht lesbar → wie bisher melden", "firma_schalter = False" in km)
i = km.index("if konto_weg_firma_still(")
zweig = km[i:km.index("zu = 0", i)]
soll("Still-Zweig: kein push_an_user, Rückgabe still", "push_an_user(" not in zweig and '"firma_still": True' in zweig)
soll("Still-Zweig: ⚪ (Stufe 3) einmal je Konto über alarm_log-Schlüssel, 30 Tage, nur HT-IDs",
     'key = f"konto_weg|{aid}"' in zweig and "alarm_im_log([key], ALARM_LOG_TAGE * 86400)" in zweig
     and 'alarm_senden(3, "konto_weg_geblowt"' in zweig and "schluessel=key" in zweig and "_alarm_fremd_verwaltet(uid)" in zweig
     and zweig.index("alarm_im_log(") < zweig.index("alarm_senden("))
ll = block("_liq_regeln_laden")
soll("liq_regeln: konto_weg_geblowt mitgelesen, ohne Spalte Rückfall auf die alte Auswahl",
     "dll_schutz,konto_weg_geblowt" in ll and ll.count('maxdd_usd,dll_schutz"})') == 1)

# 4) PC-Tab — kontoWegFolge läuft echt (JavaScriptCore wie selftest_konto_weg_letzter_trade), Supabase/Archiv/Push als Stubs
def hblock(anfang, ende):
    i = HTML.index(anfang)
    return HTML[i:HTML.index(ende, i)]


JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
code = (hblock("  function firmNormRichtung(f){", "  window._firmNormRichtung")
        + hblock("  const KONTO_WEG_LIQ_NAH_ANTEIL", "  window._kontoWegUrteil")
        + hblock("  const KW_ENDE_TP", "  window._kontoWegLetztesEnde")
        + hblock("  function kontoWegStand(acc){", "  const _kontoWegErledigt")
        + hblock("  const _kontoWegErledigt", "  window._kontoWegFolge"))
STUBS = """
const window = {}; let log = []; const console = { warn(){ log.push('warn:' + Array.from(arguments).join(' ')) } };
function istTradeifyCfd(l){ return /tradeify/.test(l) && /cfd/.test(l) }
function kontoGroesseAnzeige(){ return 50000 }
function isAccountArchived(){ return false }
function archiveAccount(id, g){ log.push('archiv:' + g) }
async function archivPlaeneEntfernen(){ log.push('plaene_weg') }
async function baselinePatchIn(id, k, p){ log.push('plan:' + (p.konto_weg_urteil || '')) }
function renderTradePlans(){} function renderAccounts(){} function atToast(t){ log.push('toast:' + t) }
async function _pushTok(){ return 'tok' }
const WATCHER_HOME = ''; async function fetch(u, o){ log.push('melden:' + o.body); return {} }
const supabase = { from: () => { const q = { _u: null, update(u){ q._u = u; return q }, eq(){ return q }, is(){ return q },
  select: async () => { log.push('konto:' + JSON.stringify(q._u)); return { data: [{ id: 'k' }], error: null } } }; return q } };
let accounts = [], tradePlans = [], REGELN = null, REGELN_WIRFT = false;
async function liqRegelnLaden(){ if(REGELN_WIRFT) throw new Error('aus'); return REGELN }
"""
REGELN = [{"firma": "FundedNext Futures", "kontotyp": None, "konto_weg_geblowt": True},
          {"firma": "Tradeify", "kontotyp": "challenge", "konto_weg_geblowt": None}, {"firma": "FundedNext", "konto_weg_geblowt": None}]
# Vorfall …6828 (erfundene Kennung): 50k-Challenge, Lesung 50.924 vor dem Trade, Trade −1.500 zu ohne klares Ende (master_ende_reader)
FNF = {"id": "k", "firm": "FundedNext Futures", "externalId": "FNFTFA000016828", "name": "50k FNFTFA000016828 → Challenge", "type": "challenge",
       "maxDrawdown": 1500, "tvBalance": 50924.26, "tvBalanceAt": "2026-11-27T13:03:00Z", "zielUsd": 53000, "autoPlaner": True}
PL = {"id": "p", "masterAccountId": "k", "status": "review", "startedAt": "2026-11-27T13:30:00Z", "endedAt": "2026-11-27T14:05:00Z",
      "masterTp": 1500, "masterSl": None, "masterPl": -1500, "mt5Baseline": {"hedge": {"grund": "master_ende_reader"}, "final": {"konto_weg": True}}}


def plan(**k):
    x = json.loads(json.dumps(PL))
    x.update(k)
    return x


faelle = [   # (Name, Konto, Pläne, Regeln, Regeln-Laden wirft)
    ("FNF, Ende unklar, Stand über Liq → geblowt (Schalter)", FNF, [plan()], REGELN, False),
    ("dasselbe bei Tradeify → prüfen (kein Schalter)", dict(FNF, firm="Tradeify"), [plan()], REGELN, False),
    ("dasselbe bei FundedNext (CFD) → prüfen", dict(FNF, firm="FundedNext"), [plan()], REGELN, False),
    ("FNF, Regeln nicht geladen (null) → prüfen wie bisher", FNF, [plan()], None, False),
    ("FNF, Regeln-Laden wirft → prüfen wie bisher", FNF, [plan()], REGELN, True),
    ("FNF, letzter Trade am TP (Challenge) → bestanden, nie archiviert", FNF, [plan(masterPl=1500, mt5Baseline={"hedge": {}, "final": {"grund": "level_tp", "konto_weg": True}})], REGELN, False),
    ("FNF Funded, letzter Trade am TP → prüfen, nie archiviert", dict(FNF, type="funded"), [plan(masterPl=1500, mt5Baseline={"hedge": {}, "final": {"grund": "level_tp", "konto_weg": True}})], REGELN, False),
    ("FNF, Liquidation (demo_liq) → geblowt wie bisher", dict(FNF, tvBalance=50000), [plan(mt5Baseline={"hedge": {}, "final": {"grund": "demo_liq", "konto_weg": True}})], REGELN, False),
    ("FNF, nie gehandelt, Stand = Start → geblowt (Schalter)", dict(FNF, tvBalance=50000), [], REGELN, False),
    ("FNF, Stand am Ziel ohne Trade → bestanden", dict(FNF, tvBalance=53100), [], REGELN, False),
]
teile = []
for n_, (_name, acc, plaene, regeln, wirft) in enumerate(faelle):
    kid = f"k{n_}"
    teile.append("accounts = [" + json.dumps(dict(acc, id=kid)) + "]; tradePlans = " + json.dumps([dict(x, masterAccountId=kid) for x in plaene])
                 + "; REGELN = " + json.dumps(regeln) + "; REGELN_WIRFT = " + json.dumps(wirft) + "; log = [];"
                 + "await kontoWegFolge(" + json.dumps(kid) + ", {}, 'endlesung'); ergebnisse.push(log);")
js = (STUBS + code + "\n(async () => { const ergebnisse = [];\n" + "".join(teile)
      + "ergebnisse.push([kontoWegUrteilFirma('pruefen', null, true), kontoWegUrteilFirma('pruefen', 'tp', true), kontoWegUrteilFirma('pruefen', 'sl', false),"
        " kontoWegUrteilFirma('bestanden', null, true), kontoWegUrteilFirma('blown', null, true),"
        " kontoWegGeblowtFirma(REGELN_T, 'fundednext futures'), kontoWegGeblowtFirma(REGELN_T, 'FundedNext'), kontoWegGeblowtFirma([{firma:'FundedNext Futures', konto_weg_geblowt:'true'}], 'FundedNext Futures'),"
        " kontoWegGeblowtFirma(null, 'FundedNext Futures'), kontoWegGeblowtFirma(REGELN_T, '')]);"
        "print(JSON.stringify(ergebnisse)); })().catch(e => print('FEHLER ' + e));").replace("REGELN_T", json.dumps(REGELN))
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as d:
    d.write(js)
r = subprocess.run([JSC, d.name], capture_output=True, text=True, timeout=60)
os.unlink(d.name)
try:
    erg = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-600:], r.stderr[-600:])
    erg = [[]] * (len(faelle) + 1)
(fnf, tdfy, fn_cfd, ohne, wirft_, tp, tp_fund, liq, nie, ziel), rein = erg[:-1], erg[-1]
arch = lambda l: "archiv:blown" in l
melde = lambda l: next((json.loads(x[7:]) for x in l if x.startswith("melden:")), {})
aus = lambda l: any('"auto_planer":false' in x for x in l)
soll("JS: FNF mit unklarem Ende (Vorfall …6828) → archiviert als geblowt, Plan-Urteil blown, Meldung ohne Urteil (Backend: still)",
     arch(fnf) and "plan:blown" in fnf and melde(fnf).get("urteil") == "" and melde(fnf).get("archiviert") is True and not aus(fnf))
soll("JS: Tradeify / FundedNext CFD gleich gelagert → wie bisher „prüfen“, nicht archiviert, Auto-Planer aus",
     all(not arch(l) and melde(l).get("urteil") == "pruefen" and aus(l) for l in (tdfy, fn_cfd)))
soll("JS: Regeln nicht geladen oder Laden wirft → wie bisher „prüfen“ (nie blind archivieren)",
     all(not arch(l) and melde(l).get("urteil") == "pruefen" for l in (ohne, wirft_)))
soll("JS: FNF-Challenge am TP → bestanden (Ziel markiert), nicht archiviert, Meldung laut",
     not arch(tp) and melde(tp).get("urteil") == "bestanden" and any('"ziel_erreicht_at"' in x for x in tp))
soll("JS: FNF Funded am TP → prüfen, nicht archiviert", not arch(tp_fund) and melde(tp_fund).get("urteil") == "pruefen")
soll("JS: FNF Liquidation → geblowt wie bisher", arch(liq) and melde(liq).get("urteil") == "")
soll("JS: FNF nie gehandelt, Konto fehlt → geblowt", arch(nie) and melde(nie).get("urteil") == "")
soll("JS: FNF Stand am Ziel → bestanden, nicht archiviert", not arch(ziel) and melde(ziel).get("urteil") == "bestanden")
soll("JS: je Lauf genau eine Meldung, keine Warnung", all(sum(x.startswith("melden:") for x in l) == 1 and not any(x.startswith("warn:") for x in l) for l in erg[:-1]))
soll("JS rein rechnend: nur „prüfen“ ohne TP wird geblowt; Firma genau, Schalter genau true",
     rein == ["blown", "pruefen", "pruefen", "bestanden", "blown", True, False, False, False, False])
f = hblock("async function kontoWegFolge(", "window._kontoWegFolge")
soll("PC-Tab: Schalter nach dem Urteil, vor dem Archivieren", f.index("kontoWegUrteilFirma(") < f.index("archiveAccount(id, 'blown')"))
# KW1 (02.12.2026): dazu die Nachbewertung — ruft kontoWegFolge nur für Konten, die schon nach konto_weg mit „prüfen“ beurteilt wurden (_kontoWegOffen)
nb = hblock("function kontoWegNachbewerten(){", "window._kontoWegOffen = _kontoWegOffen")
soll("PC-Tab: kontoWegFolge weiter nur nach Bot-Code konto_weg (drei Aufrufer + Nachbewertung + Definition)",
     HTML.count("kontoWegFolge(") == 5 and "const tvV2KontoWegAntwort = r => !!(r && !r.ok && r.code === 'konto_weg')" in HTML
     and "for(const [id, o] of [..._kontoWegOffen]){" in nb and nb.count("kontoWegFolge(") == 1
     and "if(urteil === 'pruefen' && quelle !== 'nachbewertung') _kontoWegOffen.set(id," in HTML)

# 5) SQL
soll("SQL: Spalte + nur FundedNext Futures an", "add column if not exists konto_weg_geblowt boolean" in SQL
     and "set konto_weg_geblowt = true, updated_at = now() where firma = 'FundedNext Futures'" in SQL and SQL.count("konto_weg_geblowt = true") == 2)
print("ALLE OK" if not fehler else f"{fehler} FEHLER")
sys.exit(1 if fehler else 0)
