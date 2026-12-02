#!/usr/bin/env python3
"""Selbsttest AU2 (02.12.2026, Vorfall Plan a6f659c5 · Carsten · Topstep 150k Express …4138 · HT, pc-8uf5j1): Das TopstepX-Auge meldet während
Neuladen/Login/Puls-Lesung nie „Master weg". 05:25:04 UTC End-Lesung „von admin" lud den TopstepX-Tab neu (abgemeldet, Login per Google), die leere
Tabelle galt als flach → 05:25:44 Fusion zu (−958,71 €), 05:25:53 „Order läuft laut TopstepX noch", ~31 min ohne Hedge.
Geprüft echt (nicht nachgebaut):
  Panel (mt5-copier/panel.py, Python): tsx_ruhe_schritt, tsx_stand_merken/-ausgabe (ruhe_ab je Tab, sperre), tsx_auge_sperre, scharf_entscheid_tsx.
  Tab (prophos.html, JavaScriptCore): hedgeTsxSchnellTick mit tsxRuheSchritt/tsxAugeWegFrei/tsxAugeSperreLage auf Zeitlinien (Vorfall nachgestellt),
  mtcApi setzt die Auge-Sperre je tsx-Lauf, tvV2BeendetPruefen fährt bei sichtbarem Master mit offenem Hedge keine Puls-Lesung.
Aufruf:  python3 tools/selftest_au2_auge_ruhe.py"""
import ast
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
import types

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PANEL = open(os.path.join(W, "mt5-copier", "panel.py"), encoding="utf-8").read()
HTML = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


# ══ Panel ══
uhr = [100000.0]
ns = {"os": os, "re": re, "json": json, "random": random, "threading": threading, "time": types.SimpleNamespace(time=lambda: uhr[0]),
      "print": lambda *a, **k: None, "urlparse": None}
NAMEN = {"_tsx_stand", "_tsx_stand_lock", "TSX_STAND_ALT_S", "TSX_STAND_TABS", "_tsx_jemals", "_TSX_PANEL_START", "AUGE_KARENZ_S", "AUGE_KARENZ_ORDER_S", "_tsx_ruhe",
         "_TSX_AUGE_SPERRE", "tsx_ruhe_schritt", "tsx_auge_sperre", "tsx_stand_merken", "tsx_lader_kurz", "tsx_stand_ausgabe", "SCHARF_TSX_STAND_MAX_S",
         "SCHARF_TSX_MESSUNG_MAX_S", "SCHARF_TSX_FLACH_S", "SCHARF_TSX_FLACH_FOLGE", "SCHARF_TSX_LESUNGEN", "SCHARF_TSX_MIN_SCRIPT", "SCHARF_TSX_SICHT_NEU_S",
         "SCHARF_OFFEN_MIN_S", "_tsx_norm", "scharf_tsx_konto_passt", "_tsx_wurzel", "_tsx_position_da", "_tsx_script_ok", "tsx_kopf_bezug", "TSX_SPRUNG_MIN_USD", "tsx_flach_bestaetigt", "scharf_entscheid_tsx"}
teile = [ast.get_source_segment(PANEL, n) for n in ast.parse(PANEL).body
         if (isinstance(n, ast.FunctionDef) and n.name in NAMEN) or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in NAMEN for t in n.targets))]
exec("\n\n".join(teile), ns)
check(all(x in ns for x in NAMEN), "Panel: AU2-Bausteine gefunden")
R = ns["tsx_ruhe_schritt"]
K = "EXPRESS-V2-DLL-696284-33124138"
KO = {"kontonr": K, "abgekuerzt": False, "liste_offen": False}
r1 = R(None, {"konto": KO}, 10.0)
check(r1 == {"konto": K, "ab": 10.0} and R(r1, {"konto": KO}, 50.0) is r1, "Ruhe: erste Meldung = Beginn, gleiches Konto bleibt")
check(R(r1, {"konto": KO, "ausgeloggt": True}, 20.0) == {"konto": None, "ab": 20.0}, "ausgeloggt → Ruhe neu")
check(R(r1, {"konto": {"kontonr": "X-1"}}, 21.0)["ab"] == 21.0 and R(r1, {"konto": dict(KO, liste_offen=True)}, 22.0)["ab"] == 22.0 and R(r1, {"konto": {}}, 23.0)["ab"] == 23.0,
      "anderes Konto / Kontoliste offen / ohne Konto → Ruhe neu")
merk, aus = ns["tsx_stand_merken"], ns["tsx_stand_ausgabe"]
uhr[0] = 1000.0
merk({"tab": "tsx-alt", "stand": {"konto": KO}}, 1000.0)
merk({"tab": "tsx-alt", "stand": {"konto": KO}}, 1060.0)
check(aus(1060.0)["ruhe_ab"] == 1000.0, "Ausgabe: ruhe_ab = Beginn der Ruhe des gemeldeten Tabs")
merk({"tab": "tsx-neu", "stand": {"konto": KO}}, 1061.0)   # Neuladen: neue Seite, neue Tab-Kennung
check(aus(1061.0)["ruhe_ab"] == 1061.0, "Neuladen (neue Tab-Kennung) → Ruhe ab der ersten Meldung der neuen Seite")
check(aus(1061.0)["sperre"]["laeuft"] is False and aus(1061.0)["karenz_s"] == ns["AUGE_KARENZ_S"] == 60.0 and ns["AUGE_KARENZ_ORDER_S"] == 10.0,
      "Ausgabe: Sperre aus, Karenz 60 s (Puls-Order 10 s)")
uhr[0] = 1070.0
ns["tsx_auge_sperre"](True, "tsxlesen")
check(aus(1070.5)["sperre"]["laeuft"] is True and aus(1070.5)["sperre"]["art"] == "tsxlesen", "Sperre an während tsx-lesen")
uhr[0] = 1110.0
ns["tsx_auge_sperre"](False, "tsxlesen")
sp = aus(1110.0)["sperre"]
check(sp["laeuft"] is False and sp["ende"] == 1110.0 and sp["karenz_s"] == 60.0, "Sperre aus nach Lesung: Ende gemerkt, Karenz 60 s")
ns["tsx_auge_sperre"](True, "tsxorder"); ns["tsx_auge_sperre"](False, "tsxorder")
check(aus(1110.0)["sperre"]["karenz_s"] == 10.0, "Sperre aus nach Puls-Order: Karenz 10 s")
PS = re.search(r"if u\.path in \(\"/api/tsx-lesen\", \"/api/tsx-inventar\"\):.*?return self\._send\(200, json\.dumps\(res", PANEL, re.S).group(0)
PK = re.search(r"if u\.path == \"/api/tsx-konto\":.*?return self\._send\(200, json\.dumps\(res", PANEL, re.S).group(0)
check(all('tsx_auge_sperre(True' in x and 'tsx_auge_sperre(False' in x and x.index("TV_ORDER_LOCK.acquire") < x.index("tsx_auge_sperre(True")
          and x.index("finally:") < x.index("tsx_auge_sperre(False") < x.rindex("TV_ORDER_LOCK.release()") for x in (PS, PK)),
      "Panel: tsx-lesen/-inventar und tsx-konto setzen die Sperre nach dem Lock und lösen sie im finally vor dem Lock-Release")

B = ns["tsx_flach_bestaetigt"]
check(B({"karte_contract": "NQZ26"}, "NQ")[0] and B({"karte_contract": "NQH27"}, "NQ")[0] and not B({"karte_contract": "MNQZ26"}, "NQ")[0]
      and B({"karte_contract": "MNQZ26"}, "MNQ")[0], "Beleg A: Kontrakt der Karte = Plan-Wurzel (Verfallsmonat egal, NQ ≠ MNQ)")
check(B({"karte_contract": "MNQZ26", "grid": {"da": True, "zeilen": 0}}, "NQ")[0] and not B({"karte_contract": "MNQZ26", "grid": {"da": True, "zeilen": None}}, "NQ")[0]
      and not B({"karte_contract": "MNQZ26", "grid": {"da": False, "zeilen": 0}}, "NQ")[0], "Beleg B: Positions-Grid da mit 0 Zeilen")
# AU2b (Prüfer-Stopp 02.12.2026 zu a8f0ed76): UP&L 0,00 allein zeigt auch eine OFFENE Position mit Kurs = Einstieg — C nur mit RP&L-/Balance-Sprung
BZ = {"rpl": 100.0, "balance": 150000.0}
check(not B({"karte_contract": "MNQZ26", "kopf": {"upl": 0}}, "NQ")[0] and not B({"karte_contract": "MNQZ26", "kopf": {"upl": 0, "rpl": 100.0, "balance": 150000.0}}, "NQ", BZ)[0],
      "Beleg C: Unrealized P&L 0 OHNE Ergebnis-Sprung (offene Position, Kurs = Einstieg) bzw. ohne Bezug → nie")
check(B({"karte_contract": "MNQZ26", "kopf": {"upl": 0, "rpl": 612.5, "balance": 150000.0}}, "NQ", BZ)[0]
      and B({"kopf": {"upl": 0, "rpl": None, "balance": 150512.5}}, "NQ", BZ)[0] and not B({"kopf": {"upl": 0, "rpl": 100.4}}, "NQ", BZ)[0]
      and not B({"karte_contract": "MNQZ26", "kopf": {"upl": -412.5, "rpl": 612.5}}, "NQ", BZ)[0] and not B({"kopf": {"upl": False, "rpl": 612.5}}, "NQ", BZ)[0],
      "Beleg C: Unrealized P&L genau 0 UND RP&L oder Balance ≥ 1 $ gesprungen (Master hat realisiert)")
check("flach unbestätigt" in B({"karte_contract": "MNQZ26", "kopf": {"upl": -412.5}}, "NQ")[1], "ohne Beleg: „flach unbestätigt“")

E = ns["scharf_entscheid_tsx"]
jetzt = 5000.0
basis = {"at": jetzt - 600, "ext_id": K, "wurzel": "NQ", "richtung": "sell", "nachbarn": [K], "gesehen": True, "gesehen_ts": (jetzt - 120) * 1000, "flach_ts": [],
         "kopf_sicht": {"rpl": 100.0, "balance": 150000.0}}   # AU2b: Kopf bei der letzten Sichtung


def auge(fs_alter=6.0, ruhe_ab=None, sperre=None, ts_alter=0.1, karte="NQZ26", upl=None, rpl=100.0):
    a = {"ok": True, "tabs": 1, "alter_s": 0.1, "script": "0.3.5", "karenz_s": 60.0,
         "stand": {"ts": (jetzt - ts_alter) * 1000, "konto": KO, "ausgeloggt": False, "positionen": [], "flach": True, "flach_folge": 30,
                   "flach_seit": (jetzt - fs_alter) * 1000, "karte_contract": karte, "kopf": {"upl": upl, "rpl": rpl, "balance": 150000.0}}}
    if ruhe_ab is not None:
        a["ruhe_ab"] = ruhe_ab
    if sperre is not None:
        a["sperre"] = sperre
    return a


def lauf(a, e=None, n=4):
    e = dict(e or basis)
    z = None
    for i in range(n):
        a2 = json.loads(json.dumps(a))
        j_i = jetzt - (n - 1 - i) * 1.0   # je 1 s eine Messung (frisch zum jeweiligen Zeitpunkt) — auch der Beleg braucht zwei Lesungen ≥ 2–3 s
        a2["stand"]["ts"] = a["stand"]["ts"] - (n - 1 - i) * 1000
        z, e, g = E(e, a2, j_i)
    return z, g


check(lauf(auge(ruhe_ab=jetzt - 600))[0] is True, "Panel: ruhige Seite, Karte NQ, flach seit 6 s, Messungen danach → zu")
z, g = lauf(auge(ruhe_ab=jetzt - 600, karte="MNQZ26", upl=-412.5))
check(z is False and "unbestätigt" in g, f"Panel: VORFALL-Karte MNQZ26 bei Master NQ, Unrealized P&L ≠ 0 → nie zu ({g})")
z, g = lauf(auge(ruhe_ab=jetzt - 600, karte="MNQZ26", upl=0.0), n=6)
check(z is False and "unbestätigt" in g, f"Panel: Karte MNQ, Master OFFEN, UP&L 0,00 über 5 s (Kurs = Einstieg, RP&L unverändert) → nie zu ({g})")
check(lauf(auge(ruhe_ab=jetzt - 600, karte="MNQZ26", upl=0.0, rpl=612.5))[0] is True, "Panel: Karte MNQ, Master real zu (RP&L 100 → 612,5, UP&L 0) → zu (Beleg C)")
e_s = ns["scharf_entscheid_tsx"](dict(basis, kopf_sicht=None, gesehen_ts=(jetzt - 200) * 1000),
                                  dict(auge(ruhe_ab=jetzt - 600), stand=dict(auge()["stand"], positionen=[{"symbol": "NQZ6", "menge": 3, "seite": "sell"}],
                                                                                    flach=False, kopf={"upl": -50.0, "rpl": 321.0, "balance": 150000.0})), jetzt)[1]
check(e_s.get("kopf_sicht") == {"rpl": 321.0, "balance": 150000.0}, "Panel: Sichtung des Masters merkt den Kopf-Bezug (RP&L/Balance)")
z, g = lauf(auge(ruhe_ab=jetzt - 30))
check(z is False and "Karenz" in g, f"Panel: Seite erst 30 s ruhig (Neuladen/Login) → nie zu ({g})")
z, g = lauf(auge(ruhe_ab=jetzt - 61.0))
check(z is False, f"Panel: 61 s nach dem Neuladen, flach erst 1 s nach der Karenz → noch nicht ({g})")
z, g = lauf(auge(ruhe_ab=jetzt - 600, sperre={"laeuft": True, "ende": None}))
check(z is False and "gesperrt" in g, "Panel: Puls-Lauf im TopstepX-Tab → nie zu")
z, g = lauf(auge(ruhe_ab=jetzt - 600, sperre={"laeuft": False, "ende": jetzt - 30, "karenz_s": 60.0}))
check(z is False, f"Panel: 30 s nach einer Puls-Lesung (Karenz 60 s) → nie zu ({g})")
check(lauf(auge(ruhe_ab=jetzt - 600, sperre={"laeuft": False, "ende": jetzt - 30, "karenz_s": 10.0}))[0] is True, "Panel: 30 s nach einer Puls-Order (Karenz 10 s) → zu")
check(lauf(auge(ruhe_ab=jetzt - 600, sperre={"laeuft": False, "ende": jetzt - 90, "karenz_s": 60.0}))[0] is True, "Panel: 90 s nach der Lesung → zu")
check(lauf(auge(ruhe_ab=jetzt - 600), dict(basis, zweit_s=2.9), n=4)[0] is True and lauf(auge(fs_alter=2.5, ruhe_ab=jetzt - 600), dict(basis, zweit_s=2.9))[0] is False,
      "Panel: gestreuter Abstand zweit_s (2–3 s) gilt")
SET = re.search(r"def scharf_setzen\(.*?\n    return True", PANEL, re.S).group(0)
check('e["zweit_s"] = round(SCHARF_TSX_FLACH_S + random.uniform(0.0, 1.0), 2)' in SET, "Panel: zweit_s je Topstep-Eintrag 2–3 s gewürfelt (Jitter-Regel)")
US = open(os.path.join(W, "tv-reader", "tsx-auge.user.js"), encoding="utf-8").read()
check("karte_contract: (s.ticket && s.ticket.contract && s.ticket.contract.wert)" in US and "grid: (s.ticket && s.ticket.gitter)" in US
      and "var SCRIPT = '0.3.5'" in US and "@version      0.3.5" in US, "Auge 0.3.5 meldet Kontrakt der Karte und Positions-Grid")

# ══ Tab (JavaScriptCore) ══


def fn(kopf):
    i = HTML.index(kopf)
    return HTML[i:HTML.index("\n  }\n", i) + 4]


def zeile(anfang):
    i = HTML.index(anfang)
    return HTML[i:HTML.index("\n", i)]


UMGEBUNG = r"""
var uhr = 0; const DateEcht = Date; Date.now = () => uhr
const warnungen = []
globalThis.console = { warn: (...a) => { warnungen.push(a.map(String).join(' ')) }, info: () => {}, log: () => {} }
const window = { mtcApi: async () => antwort }, MT5_LOCAL = true
let antwort = null, tradePlans = [], accounts = []
const spur = { zu: [] }
const _tsxSchnellKonto = new Map(), _tsxSchnellLeer = new Map(), _tsxGesehenAt = new Map(), _hedgeMasterGesehen = new Set(), _hedgeWegLaeuft = new Set()
let _tsxSchnellBusy = false, _tsxStandFehler = 0, _tsxBlindSeit = 0, _tsxBlindN = 0, _tsxTraege = { ab: 0, max: 0 }
const hedgePcId = () => 'pc-8uf5j1', hedgePulsUnterwegs = () => '', tsxTraegeMerken = () => {}, tsxAugeGesehenMerken = () => {}, tpIstNova = () => false, tsxLs = { get: () => null }
const tsxBlindZurueck = () => {}, tsxBlindReparaturErlaubt = () => false, tsxBlindUrteil = () => ({ seit: 1, n: 1, faellig: false }), tsxReloginAnstossen = () => false
const tsxKontoGleich = (a, b) => a === b, tsxStandListe = st => st.positionen, hedgeKontoPasst = (a, b) => a === b
function tvSymbolWurzel(s){ return /^MNQ/.test(String(s)) ? 'MNQ' : /^NQ/.test(String(s)) ? 'NQ' : '' }
const unbestaetigt = []; const hedgeReaderWartetMelden = (p, g) => { unbestaetigt.push(g) }
const hedgeMasterWegStempeln = () => {}, hedgeMasterWegAusfuehren = async (p) => { spur.zu.push(uhr); p.mt5Baseline.hedge.status = 'geschlossen' }
"""
AU2 = [zeile("  const TSX_AUGE_KARENZ_MS"), zeile("  let _tsxAugeRuhe"), zeile("  const _tsxAugeZweit "), fn("  function tsxRuheSchritt("), fn("  function tsxAugeWegFrei("),
       fn("  function tsxAugeZweitMs("), fn("  function tsxAugeSperreLage("), fn("  function tsxKopfBezug("), zeile("  const TSX_SPRUNG_MIN_USD"), fn("  function tsxFlachBestaetigt("), zeile("  let _tsxAugeSperreSpur"), zeile("  const _tsxAugeWartetSpur"), zeile("  const _tsxAugeBelegSeit")]
code = "\n".join([UMGEBUNG, zeile("  const TSX_FLACH_FOLGE ="), zeile("  const TSX_MESSUNG_MAX_MS"), zeile("  const TSX_STAND_MAX_S"), zeile("  function tsxMessungJung("),
                  fn("  function tsxFlachSchnell("), fn("  function hedgeMasterTeilweise("), fn("  function tsxKontoEndung("), fn("  function tsxKontoAusEndung("),
                  fn("  function tsxKontoPasst("), "const tsxKontoExtIdsJetzt = () => []", fn("  function tsxFillBeleg("), zeile("  const _tsxSichtung"), fn("  function tsxSichtungGilt(")]
                 + AU2 + [fn("  async function tsxAugeZeigtMaster("), fn("  async function hedgeTsxSchnellTick(")])
lauf_js = r"""
const K = 'EXPRESS-V2-DLL-696284-33124138'
// Zeitlinie je 250 ms ein Tab-Tick; Auge-Stand je Tick. o.seiten = [[ab, tabId]] (neue Seite = neue Tab-Kennung), o.aus = [[von, bis]] abgemeldet,
// o.pos = [[von, bis]] Master steht (Zeile im Grid UND Karte zeigt ihn, wenn sie im Plan-Kontrakt steht), o.karte(t) = Kontrakt der Order-Karte,
// o.leer(t) = Karte zeigt „No Active Position" + Close gesperrt (bei Master offen nur, wenn die Karte auf einem ANDEREN Kontrakt steht), o.upl(t),
// o.grid(t) = {da, zeilen}, o.sperre = [[von, bis, art]]; o.panel !== false: ruhe_ab wie das Panel (neue Seite/abgemeldet → neu, vorher seit 10 min ruhig)
async function fall(o){
  uhr = o.start; _tsxSchnellKonto.clear(); _tsxGesehenAt.clear(); _hedgeMasterGesehen.clear(); _tsxSichtung.clear(); _tsxAugeZweit.clear(); _tsxAugeBelegSeit.clear(); _tsxAugeWartetSpur.clear(); spur.zu = []; unbestaetigt.length = 0
  _tsxAugeRuhe = { tab: null, konto: null, ab: 0 }; window._tsxAugeLokal = { n: 0, ende: 0, art: '', ende_art: '' }
  accounts = [{ id: 'a', externalId: K }]
  const plan = { id: 'a6f659c5', route: 'tsv2', status: 'open', richtung: 'sell', masterAccountId: 'a', masterName: 'Carsten Topstep 150k …4138',
                 mt5Baseline: { hedge: { status: 'offen', pc: 'pc-8uf5j1', opened_at: new DateEcht(o.start - 600000).toISOString(), symbol_nq: 'NQZ6', ticket: 4711 } } }
  tradePlans = [plan]
  let flachSeit = 0, folge = 0, tabAlt = null, panelRuhe = o.start - 600000
  const drin = (l, t) => (l || []).some(([a, b]) => t >= a && t < b)
  const karte = o.karte || (() => 'NQZ26')
  for(; uhr <= o.ende; uhr += 250){
    const tab = (o.seiten.filter(([a]) => uhr >= a).pop() || [0, 'tsx-1'])[1]
    const abgemeldet = drin(o.aus, uhr), offen = drin(o.pos, uhr), k = karte(uhr)
    if(tab !== tabAlt){ flachSeit = 0; folge = 0; if(tabAlt !== null) panelRuhe = uhr; tabAlt = tab }   // neue Seite: neuer Kern, Panel-Ruhe neu
    if(abgemeldet) panelRuhe = uhr
    const sp = (o.sperre || []).find(([a, b]) => uhr >= a && uhr < b)
    window._tsxAugeLokal.n = sp ? 1 : 0
    if(!sp){ const e = (o.sperre || []).filter(([a, b]) => uhr >= b).pop(); if(e){ window._tsxAugeLokal.ende = e[1]; window._tsxAugeLokal.ende_art = e[2] || 'tsx-lesen' } }
    const g = o.grid ? o.grid(uhr, offen) : null, gridZeilen = !!(g && g.da && g.zeilen > 0)
    // Karte zeigt nur IHREN Kontrakt; sichtbare Grid-Zeile → nie flach (augen_tsx flachBeweis); Zeilen liest das Auge nur, wenn die Karte die Position zeigt
    const karteFlach = !abgemeldet && (!offen || (tvSymbolWurzel(k) !== 'NQ' && !gridZeilen))
    if(o.panelSperre){ window._tsxAugeLokal.n = 0; window._tsxAugeLokal.ende = 0 }
    if(karteFlach){ if(!flachSeit) flachSeit = uhr; folge += 2 } else { flachSeit = 0; folge = 0 }
    antwort = { ok: true, tab, tabs: 1, script: '0.3.5', alter_s: 0.05,
      stand: { ts: uhr - 50, konto: abgemeldet ? {} : { kontonr: K, abgekuerzt: false, liste_offen: false }, ausgeloggt: abgemeldet, karte_contract: abgemeldet ? null : k,
               positionen: (offen && tvSymbolWurzel(k) === 'NQ') ? [{ symbol: 'NQZ6', wurzel: 'NQ', richtung: 'sell', menge_zahl: 3 }] : [],
               grid: g, kopf: { upl: o.upl ? o.upl(uhr, offen) : null, rpl: o.rpl ? o.rpl(uhr, offen) : 100, balance: 150000 },
               flach: karteFlach, flach_folge: karteFlach ? folge : 0, flach_seit: karteFlach ? flachSeit : null } }
    if(o.panel !== false) antwort.ruhe_ab = panelRuhe / 1000
    if(o.panelSperre){ const e = (o.sperre || []).filter(([a, b]) => uhr >= b).pop()   // Sperre nur aus dem Panel (r.sperre, Sekunden)
      antwort.sperre = { laeuft: !!sp, ende: e ? e[1] / 1000 : null, karenz_s: e && e[2] === 'tsx-konto' ? 10 : 60, art: sp ? 'tsxlesen' : '' }; antwort.karenz_s = 60 }
    if(plan.mt5Baseline.hedge.status === 'offen') await hedgeTsxSchnellTick()
  }
  return { zu: spur.zu.length ? spur.zu[0] : null, unbestaetigt: unbestaetigt.length }
}
;(async () => { const out = {}, s = 1000000
  // VORFALL a6f659c5 (Nachlese TS1): Master Short 3 NQ läuft durch; t+0 Lesung (Sperre bis t+49) lädt neu, 35 s abgemeldet (Google-Login),
  // danach steht die Karte auf MNQZ26 → „No Active Position" + Close gesperrt = flach, Grid unten leer/nicht geladen (null), UP&L der Kopfzeile ≠ 0
  const vorfall = { start: s, ende: s + 300000, seiten: [[0, 'tsx-alt'], [s + 1000, 'tsx-neu']], aus: [[s + 1000, s + 35000]], pos: [[0, s + 900000]],
                    karte: t => t < s + 1000 ? 'NQZ26' : 'MNQZ26', upl: (t, offen) => t > s + 40000 ? -412.5 : null, sperre: [[s, s + 49000, 'tsx-lesen']] }
  out.vorfall = await fall(vorfall)
  out.vorfall_altes_panel = await fall(Object.assign({}, vorfall, { panel: false }))
  // GEGENPROBE: dieselbe Zeitlinie ohne AU2 (Karenz/Sperre UND Beleg aus) → muss „Master weg" melden, sonst beweist der Fall nichts
  { const f1 = tsxAugeWegFrei, f2 = tsxFlachBestaetigt
    tsxAugeWegFrei = () => ({ ok: true, grund: '', ab: 0 }); tsxFlachBestaetigt = () => ({ ok: true, beleg: '' })
    out.vorfall_ohne_au2 = await fall(vorfall)
    tsxAugeWegFrei = f1; out.vorfall_nur_karenz = await fall(vorfall)              // nur die Karenz-Regel aus AU2: verschiebt den falschen Schluss nur
    tsxAugeWegFrei = () => ({ ok: true, grund: '', ab: 0 }); tsxFlachBestaetigt = f2; out.vorfall_nur_beleg = await fall(vorfall)   // nur der Beleg: hält
    tsxAugeWegFrei = f1 }
  // Neuladen + Login, Karte danach im Plan-Kontrakt, Positionen kommen erst nach 9 s zurück (leere Karte im Aufbau) → Karenz hält
  out.reload_karte_nq = await fall({ start: s, ende: s + 120000, seiten: [[0, 'tsx-alt'], [s + 1000, 'tsx-neu']], aus: [[s + 1000, s + 21000]],
                                     pos: [[0, s + 1000], [s + 37000, s + 900000]] })   // wie am 02.12.: 16 s leere Karte nach dem Login, ohne Puls-Sperre
  // abgemeldete Seite über lange Zeit (Login hängt) → nie
  out.abgemeldet = await fall({ start: s, ende: s + 120000, seiten: [[0, 'tsx-1']], aus: [[s + 5000, s + 200000]], pos: [[0, s + 5000]] })
  // echtes Ende auf ruhiger Seite, Karte NQ: Master weg bei t+30 → zu nach 2–3 s (+ ein Tick)
  out.echt = await fall({ start: s, ende: s + 60000, seiten: [[0, 'tsx-1']], pos: [[0, s + 30000]] })
  // echtes Ende, Karte steht (seit einem früheren Neuladen) auf MNQ, aber Unrealized P&L 0 → zu (Beleg C); dasselbe mit leerem Grid (Beleg B)
  const mnq = t => t < s + 10000 ? 'NQZ26' : 'MNQZ26'   // Master im NQ gesehen, danach steht die Karte auf MNQ
  out.echt_mnq_upl0 = await fall({ start: s, ende: s + 60000, seiten: [[0, 'tsx-1']], pos: [[0, s + 30000]], karte: mnq, upl: (t, offen) => offen ? -80 : 0,
                                   rpl: (t, offen) => offen ? 100 : 612.5 })   // Master real zu: RP&L springt
  // AU2b: Karte MNQ, Master OFFEN, Kurs = Einstieg → UP&L 0,00 für 5 s (t+20…t+25), RP&L unverändert → Hedge bleibt offen
  out.offen_upl0 = await fall({ start: s, ende: s + 60000, seiten: [[0, 'tsx-1']], pos: [[0, s + 900000]], karte: mnq,
                                upl: (t, offen) => (t >= s + 20000 && t < s + 25000) ? 0 : -80 })
  // dasselbe mit altem Auge (ohne karte_contract) → nur über C, und C braucht den Sprung → bleibt offen
  out.offen_upl0_alt = await fall({ start: s, ende: s + 60000, seiten: [[0, 'tsx-1']], pos: [[0, s + 900000]], karte: t => t < s + 10000 ? 'NQZ26' : '',
                                    upl: (t, offen) => (t >= s + 20000 && t < s + 25000) ? 0 : -80 })
  out.echt_mnq_grid = await fall({ start: s, ende: s + 60000, seiten: [[0, 'tsx-1']], pos: [[0, s + 30000]], karte: mnq, grid: (t, offen) => ({ da: true, zeilen: offen ? 1 : 0 }) })
  // echtes Ende, Karte MNQ, kein Grid, UP&L nicht lesbar → nie über das Auge (nur Spur „flach unbestätigt"; Radar/Level/Notfall bleiben)
  out.echt_mnq_ohne_beleg = await fall({ start: s, ende: s + 60000, seiten: [[0, 'tsx-1']], pos: [[0, s + 30000]], karte: mnq })
  // Prüfer: Sperre NUR aus dem Panel (r.sperre in Sekunden, ×1000) — Vorfall mit Karte NQ (nur Sperre/Karenz greifen) und Ende nach einer Lesung
  out.panel_sperre_vorfall = await fall({ start: s, ende: s + 105000, seiten: [[0, 'tsx-alt'], [s + 1000, 'tsx-neu']], aus: [[s + 1000, s + 35000]],
    pos: [[0, s + 1000], [s + 51000, s + 900000]], sperre: [[s, s + 49000, 'tsx-lesen']], panelSperre: true, panel: false })
  out.panel_sperre_ende = await fall({ start: s, ende: s + 130000, seiten: [[0, 'tsx-1']], pos: [[0, s + 15000]], sperre: [[s + 10000, s + 40000, 'tsx-lesen']], panelSperre: true })
  // echtes Ende während des Neuladens: Master weg t+19, Seite neu t+20 (5 s abgemeldet) → zu frühestens Ruhe + 60 s + 2–3 s
  out.ende_im_reload = await fall({ start: s, ende: s + 120000, seiten: [[0, 'tsx-1'], [s + 20000, 'tsx-2']], aus: [[s + 20000, s + 25000]], pos: [[0, s + 19000]] })
  // echtes Ende während einer Puls-Lesung (t+10…t+40) → nie in der Sperre; danach Karenz 60 s + 2–3 s
  out.ende_in_sperre = await fall({ start: s, ende: s + 130000, seiten: [[0, 'tsx-1']], pos: [[0, s + 15000]], sperre: [[s + 10000, s + 40000, 'tsx-lesen']] })
  // echtes Ende kurz nach einer Puls-ORDER (t+0…t+20) → Karenz 10 s + 2–3 s
  out.ende_nach_order = await fall({ start: s, ende: s + 60000, seiten: [[0, 'tsx-1']], pos: [[0, s + 25000]], sperre: [[s, s + 20000, 'tsx-konto']] })
  const F = tsxAugeWegFrei
  out.rein = { sperre: F({ jetzt: 100000, flachSeit: 1, sperreLaeuft: true }).ok, karenz: F({ jetzt: 100000, flachSeit: 50000, ruheAb: 95000, karenzMs: 60000, zweitMs: 2000 }).ok,
               ok: F({ jetzt: 100000, flachSeit: 50000, ruheAb: 30000, karenzMs: 60000, zweitMs: 2000 }).ok, kurz: F({ jetzt: 100000, flachSeit: 98500, ruheAb: 1, karenzMs: 60000, zweitMs: 2000 }).ok,
               ohne_fs: F({ jetzt: 100000, flachSeit: 0 }).ok, order: F({ jetzt: 100000, flachSeit: 50000, ruheAb: 1, sperreEnde: 85000, sperreKarenzMs: 10000, karenzMs: 60000, zweitMs: 2000 }).ok }
  uhr = s; accounts = [{ id: 'a', externalId: K }]
  const pz = { id: 'x', route: 'tsv2', richtung: 'sell', masterAccountId: 'a', mt5Baseline: { hedge: { status: 'offen', symbol_nq: 'NQZ6' } } }
  const st = (pos) => ({ ok: true, tabs: 1, alter_s: 0.1, stand: { ts: uhr - 50, konto: { kontonr: K, abgekuerzt: false, liste_offen: false }, ausgeloggt: false,
                                                                    positionen: pos ? [{ symbol: 'NQZ6', wurzel: 'NQ', richtung: 'sell', menge_zahl: 3 }] : [], flach: !pos } })
  antwort = st(true); out.zeigt_offen = await tsxAugeZeigtMaster(pz)
  antwort = st(false); out.zeigt_flach = await tsxAugeZeigtMaster(pz)
  antwort = st(true); out.zeigt_ohne_hedge = await tsxAugeZeigtMaster(Object.assign({}, pz, { mt5Baseline: { hedge: { status: 'geschlossen', symbol_nq: 'NQZ6' } } }))
  out.warnungen = warnungen.slice(0, 5)
  print(JSON.stringify(out))
})().catch(e => print('FEHLER ' + e + ' ' + (e && e.stack)))
"""


def js(src):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(src)
        p = f.name
    r = subprocess.run([JSC, p], capture_output=True, text=True, timeout=120)
    os.unlink(p)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        print(r.stdout[-2000:], r.stderr[-2000:])
        return {}


e = js(code + "\n" + lauf_js)
S = 1000000
nach = lambda k, ab: None if (e.get(k) or {}).get("zu") is None else round(((e.get(k) or {})["zu"] - ab) / 1000, 2)
check((e.get("vorfall") or {}).get("zu") is None and (e.get("vorfall") or {}).get("unbestaetigt", 0) >= 1,
      f"VORFALL a6f659c5 nachgestellt (Lesung lädt neu, Login, Karte MNQZ26, Master Short 3 NQ, 5 min): kein „Master weg“, nur Spur „flach unbestätigt“ → {e.get('vorfall')}")
check((e.get("vorfall_altes_panel") or {}).get("zu") is None, "Vorfall mit altem Panel (ohne ruhe_ab/sperre): eigene Ruhe/Sperre/Beleg im Tab halten")
zv = nach("vorfall_ohne_au2", S + 35000)
check(zv is not None and 0 <= zv <= 6.0, f"Gegenprobe ohne AU2: derselbe Ablauf schließt Fusion {zv} s nach dem Login (am 02.12.: ~5–6 s)")
zk = nach("vorfall_nur_karenz", S + 49000)
check(zk is not None and 60 <= zk <= 64, f"Gegenprobe nur Karenz: der falsche Schluss käme nur {zk} s nach der Lesung — darum der Kontrakt-Beleg")
check((e.get("vorfall_nur_beleg") or {}).get("zu") is None, "nur der Kontrakt-/Grid-/UP&L-Beleg hält den Vorfall allein")
check((e.get("reload_karte_nq") or {}).get("zu") is None, "Neuladen + Login, Karte NQ, 16 s leere Karte im Aufbau, ohne Puls-Sperre: Ruhe-Karenz allein hält, kein „weg“")
check((e.get("panel_sperre_vorfall") or {}).get("zu") is None, "Sperre nur aus dem Panel (r.sperre, Sekunden → ms), Karte NQ, leere Karte bis t+51: kein „weg“")
zp = nach("panel_sperre_ende", S + 40000)
check(zp is not None and 62.0 <= zp <= 63.5, f"Panel-Sperre: echtes Ende in der Lesung → zu {zp} s nach deren Ende (Panel-Karenz 60 s)")
check((e.get("abgemeldet") or {}).get("zu") is None, "abgemeldete Seite → nie „weg“")
ze = nach("echt", S + 30000)
check(ze is not None and 2.0 <= ze <= 3.5, f"echtes Ende auf ruhiger Seite (Karte NQ): zu nach {ze} s (Soll 2–3,5 s, vorher ~0,2 s)")
check((e.get("offen_upl0") or {}).get("zu") is None, "AU2b: Karte MNQ, Master offen, UP&L 0,00 für 5 s (RP&L unverändert) → Hedge bleibt offen")
check((e.get("offen_upl0_alt") or {}).get("zu") is None, "AU2b: altes Auge ohne Karten-Kontrakt, Master offen, UP&L 0,00 für 5 s → Hedge bleibt offen")
z1, z2 = nach("echt_mnq_upl0", S + 30000), nach("echt_mnq_grid", S + 30000)
check(z1 is not None and 2.0 <= z1 <= 3.5 and z2 is not None and 2.0 <= z2 <= 3.5, f"echtes Ende, Karte MNQ: Unrealized P&L 0 + RP&L-Sprung ({z1} s) bzw. leeres Grid ({z2} s) → zu")
check((e.get("echt_mnq_ohne_beleg") or {}).get("zu") is None and (e.get("echt_mnq_ohne_beleg") or {}).get("unbestaetigt", 0) >= 1,
      "echtes Ende, Karte MNQ, kein Beleg → Auge schließt nicht (Spur „flach unbestätigt“; Radar/Level/Notfall bleiben)")
zr = nach("ende_im_reload", S + 25000)
check(zr is not None and 62.0 <= zr <= 63.5, f"echtes Ende im Neuladen: zu {zr} s nach der Anmeldung (Soll Karenz 60 s + 2–3,5 s)")
zs = nach("ende_in_sperre", S + 40000)
check(zs is not None and 62.0 <= zs <= 63.5, f"echtes Ende während einer Puls-Lesung: nie in der Sperre, zu {zs} s nach deren Ende (Soll 62–63,5 s)")
zo = nach("ende_nach_order", S + 20000)
check(zo is not None and 12.0 <= zo <= 13.5, f"echtes Ende kurz nach einer Puls-Order: zu {zo} s nach der Order (Soll Karenz 10 s + 2–3,5 s)")
rn = e.get("rein", {})
check(rn == {"sperre": False, "karenz": False, "ok": True, "kurz": False, "ohne_fs": False, "order": True}, f"tsxAugeWegFrei rein: {rn}")
check(e.get("zeigt_offen") is True and e.get("zeigt_flach") is False and e.get("zeigt_ohne_hedge") is False, "tsxAugeZeigtMaster: nur offener Hedge + Master im Auge")
check(not e.get("warnungen"), f"keine abgefangene Ausnahme im Tick: {e.get('warnungen')}")

# mtcApi: Sperre je tsx-Lauf (nicht tsx-stand), Ende gemerkt
mtc = fn("  async function mtcApi(")
m = js(r"""
var uhr = 5000; Date.now = () => uhr
globalThis.console = { warn: () => {}, info: () => {}, log: () => {} }
const window = {}, MTC_BASE = 'http://x'; const pulsKontoBelegToast = () => {}
let waehrend = null, schnell = false
globalThis.fetch = async (u) => { waehrend = window._tsxAugeLokal ? window._tsxAugeLokal.n : 0; uhr += schnell ? 200 : 3000; return { ok: true, status: 200, text: async () => '{"ok":true}' } }
globalThis.AbortController = class { constructor(){ this.signal = {} } abort(){} }
globalThis.setTimeout = () => 1; globalThis.clearTimeout = () => {}
""" + mtc + r"""
;(async () => { const o = {}
  await mtcApi('tsx-stand'); o.stand = { waehrend, lok: window._tsxAugeLokal || null }
  await mtcApi('tsx-lesen', { method: 'POST' }); o.lesen = { waehrend, n: window._tsxAugeLokal.n, ende_ist_jetzt: window._tsxAugeLokal.ende === uhr }
  await mtcApi('tv-lesen', { method: 'POST' }); o.tv = { waehrend, ende_gleich: window._tsxAugeLokal.ende === uhr - 3000 }
  const e0 = window._tsxAugeLokal.ende; schnell = true; await mtcApi('tsx-lesen', { method: 'POST' }); o.schnell_409 = window._tsxAugeLokal.ende === e0 && window._tsxAugeLokal.n === 0
  print(JSON.stringify(o)) })().catch(e => print('FEHLER ' + e))
""")
check(m.get("stand", {}).get("waehrend") == 0 and m.get("stand", {}).get("lok") is None, "mtcApi: tsx-stand setzt keine Sperre")
check(m.get("lesen") == {"waehrend": 1, "n": 0, "ende_ist_jetzt": True}, f"mtcApi: tsx-lesen sperrt während des Laufs, danach Ende gemerkt → {m.get('lesen')}")
check(m.get("schnell_409") is True, "mtcApi: sofort zurück (409 „Puls beschäftigt“, < 1,5 s) → keine neue Karenz")
check(m.get("tv", {}).get("ende_gleich") is True and m.get("tv", {}).get("waehrend") == 0, "mtcApi: TradingView-Läufe sperren das TopstepX-Auge nicht")

# Punkt 3: „Beendet" bei laufendem Topstep-Trade mit offenem Hedge und sichtbarem Master → keine Puls-Lesung
bp = fn("  async function tvV2BeendetPruefen(")
b = js(r"""
globalThis.console = { warn: () => {}, info: () => {}, log: () => {} }
let gelesen = 0, zeigt = true
const window = { _tsxAugeZeigtMaster: async () => zeigt }
const tvV2EndlesungPcPasst = () => true, tvV2EndlesungPc = () => 'pc', tvV2Konto = () => 'K', tpOrbitWerte = () => ({ symbol: 'NQZ6', dir: 'sell' }), atToast = () => {}
let _tpOrbitLaeuft = false; const tvV2Poll = { busy: false }
const tvV2Lesen = async () => { gelesen++; return { ok: false, code: 'x', msg: 'x' } }
const tvV2EndlesungAuswerten = () => ({ ok: false, fehler: 'x' }), pulsPlattform = () => 'TopstepX'
""" + bp + r"""
;(async () => { const p = { id: 'a6f659c5', route: 'tsv2', status: 'open', masterName: 'Carsten', mt5Baseline: { hedge: { status: 'offen' } } }
  const r1 = await tvV2BeendetPruefen(p); const g1 = gelesen
  zeigt = false; const r2 = await tvV2BeendetPruefen(p)
  print(JSON.stringify({ r1, g1, g2: gelesen, r2 })) })().catch(e => print('FEHLER ' + e))
""")
check(b.get("g1") == 0 and (b.get("r1") or {}).get("offen") is True and "Trade läuft — Lesung nach dem Ende" in str((b.get("r1") or {}).get("msg")),
      f"Hand-End-Lesung bei laufendem Trade + offenem Hedge, Auge zeigt Master: KEIN Puls-Lauf, „Trade läuft — Lesung nach dem Ende“ → {b.get('r1')}")
check(b.get("g2") == 1, "Auge sieht den Master nicht: Lesung fährt (dann mit Auge-Sperre über mtcApi/Panel)")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
