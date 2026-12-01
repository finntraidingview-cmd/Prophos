#!/usr/bin/env python3
"""Selbsttest KW2 KONTO WEG + RADAR-AUSGANG = VON SELBST ABHAKEN (Finn 01.12.2026, Radar „Geblowt · archivieren“: FundedNext Futures …9233/…0130
blieben mit „P&L nur geschätzt (≈) — einzeln prüfen“ stehen: „Wenn der im Radar geblowt wird und nicht mehr im Dropdown angezeigt wird, heißt das:
Er wurde liquidiert. Da muss ich nicht mehr manuell abhaken, und es soll auch, wenn ich ‚Alle archivieren‘ drücke, dann abgehakt werden.“).
wdlKwAusgang läuft echt (JavaScriptCore), Takt und Sammel-Lauf am Quelltext. Alle Kennungen erfunden.
Aufruf:  python3 tools/selftest_kw2_konto_weg_auto_abhaken.py"""
import json
import os
import subprocess
import sys
import tempfile

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
fehler = 0


def soll(name, ok):
    global fehler
    print(("ok   " if ok else "FEHL ") + name)
    fehler += 0 if ok else 1


def block(anfang, ende):
    i = HTML.index(anfang)
    return HTML[i:HTML.index(ende, i)]


code = (block("  function firmNormRichtung(f){", "  window._firmNormRichtung")
        + block("  function kontoWegGeblowtFirma(regeln, firma){", "  window._kontoWegGeblowtFirma")
        + block("  function wdlTpUndWeg(t){", "  window._wdlTpUndWeg")
        + block("  const WDL_KW_SL", "  window._wdlKwAusgang"))
STUBS = """
const TV_LIQ_WEG_MIN = 3;
function istTradeifyCfd(l){ return /tradeify/.test(l) && /cfd/.test(l) }
function wdlIstPolar(t){ return !!t && t.route === 'polar' }
const wdlZielMarkiert = t => !!(t && t._ziel_markiert);
"""
REGELN = [{"firma": "FundedNext Futures", "konto_weg_geblowt": True}, {"firma": "Tradeify", "konto_weg_geblowt": None},
          {"firma": "FundedNext", "konto_weg_geblowt": None}]
# Zeile wie im Radar (Vorfall …0130, erfundene Kennung): 50k-Challenge, BUY 1×NQ, Demo an der Liquidation, Konto danach nicht mehr im Dropdown
Z = {"status": "review", "blown": False, "route": "tvv2", "konto": {"firma": "FundedNext Futures", "kontonr_ende": "0130"}, "konto_typ": "challenge",
     "balance_start": 50000, "ziel_usd": 53000, "master_tp": 1500, "pl_balance": None, "demo": {"status": "liquidiert"}, "hedge": None,
     "endlesung": {"grund": "demo_liq", "konto_weg": True, "puls_aufgegeben": True, "puls_fehler": "konto_weg: nicht in der Liste"}}


def z(**k):
    x = json.loads(json.dumps(Z))
    for key, v in k.items():
        if key == "endlesung":
            x["endlesung"].update(v)
        else:
            x[key] = v
    return x


faelle = [   # (Name, Zeile, Regeln, erwartet)
    ("FNF, Demo liquidiert + Konto weg → blown", z(), REGELN, "blown"),
    ("FNF, Hedge am SL-Level (level_sl), final.grund vom Konto-weg-Vermerk überschrieben → blown",
     z(demo=None, hedge={"grund": "level_sl", "status": "geschlossen", "pl": 310.5}, endlesung={"grund": "konto_weg"}), REGELN, "blown"),
    ("FNF, sl_feed → blown", z(demo=None, hedge={"grund": "sl_feed"}, endlesung={"grund": "sl_feed"}), REGELN, "blown"),
    ("FNF, Ausgang unklar (master_ende_reader) → von Hand", z(demo=None, hedge={"grund": "master_ende_reader"}, endlesung={"grund": "konto_weg"}), REGELN, None),
    ("FNF, nur „vermutet“ (kein Bot-Beleg, z. B. Login-Fehler) → von Hand", z(endlesung={"konto_weg": None, "konto_weg_vermutet": True}), REGELN, None),
    ("FNF, Konto NICHT weg (nur Liquidation) → von Hand", z(endlesung={"konto_weg": False}), REGELN, None),
    ("FNF, Balance doch gelesen → von Hand (echte Lesung entscheidet)", z(endlesung={"balance_end": 48500}), REGELN, None),
    ("FNF, pl_balance an der Zeile → von Hand", z(pl_balance=-1500), REGELN, None),
    ("FNF, TP und SL zugleich (Demo tp, Hedge level_sl) → von Hand", z(demo={"status": "tp"}, hedge={"grund": "level_sl"}, endlesung={"grund": "konto_weg"}), REGELN, None),
    ("FNF, TP + Konto weg, Start + TP ≥ Ziel → passed", z(balance_start=51600, demo={"status": "tp"}, endlesung={"grund": "demo_tp"}), REGELN, "passed"),
    ("FNF, TP + Konto weg, Ziel NICHT erreicht → von Hand", z(demo={"status": "tp"}, endlesung={"grund": "demo_tp"}), REGELN, None),
    # TP nur am Hedge-Level, final.grund überschrieben: die bestehende Regel wdlTpUndWeg (Demo tp / final.grund …tp) erkennt das nicht → streng von Hand
    ("FNF, TP nur am Hedge-Level (level_tp), ohne Demo/final-TP → von Hand", z(balance_start=51600, demo=None, hedge={"grund": "level_tp"}, endlesung={"grund": "konto_weg"}), REGELN, None),
    ("FNF, SL-Ausgang, aber Ziel am Konto schon markiert → von Hand", dict(z(), _ziel_markiert=True), REGELN, None),
    ("Tradeify gleich gelagert → von Hand (kein Schalter)", z(konto={"firma": "Tradeify"}), REGELN, None),
    ("FundedNext CFD gleich gelagert → von Hand", z(konto={"firma": "FundedNext"}), REGELN, None),
    ("FNF, Regeln nicht geladen → von Hand", z(), None, None),
    ("FNF, schon geblowt abgehakt / nicht in Überprüfen / Polar → nichts", None, REGELN, None),
]
teile = []
for name, zeile, regeln, _erw in faelle:
    if zeile is None:
        teile.append("[wdlKwAusgang(%s, R), wdlKwAusgang(%s, R), wdlKwAusgang(%s, R), wdlKwAusgang(null, R)].every(x => x === null) ? null : 'FEHLER'"
                     % (json.dumps(z(blown=True)), json.dumps(z(status="completed")), json.dumps(z(route="polar"))))
    else:
        teile.append("wdlKwAusgang(%s, %s)" % (json.dumps(zeile), json.dumps(regeln)))
js = STUBS + code + "\nconst R = " + json.dumps(REGELN) + ";\ntry{ print(JSON.stringify([" + ",\n".join(teile) + "])) }catch(e){ print('FEHLER ' + e) }"
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as d:
    d.write(js)
r = subprocess.run([JSC, d.name], capture_output=True, text=True, timeout=60)
os.unlink(d.name)
try:
    erg = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-600:], r.stderr[-600:])
    erg = ["?"] * len(faelle)
for (name, _z, _r, erw), ist in zip(faelle, erg):
    soll(f"JS: {name}", ist == erw)

# Takt am Quelltext
t = block("  async function wdlKwAutoTick(){", "  window._wdlKwAutoTick")
soll("Takt: nie neben Sammel-Lauf oder offenem Abhak-Popup (vor und nach den awaits)",
     "const belegt = () => !!_wdlSammel || !!document.getElementById('mwdErledigtModal')?.classList.contains('open')" in t
     and t.index("if(belegt()) return") < t.index("await liqRegelnLaden()") and "if(!liste.length || belegt()) return" in t)
soll("Takt: Regeln nicht lesbar → nichts", "if(!lr) return" in t)
soll("Takt: nur 'blown' von selbst (nie 'passed'), nie gesperrt/manuell, je Plan ein Versuch",
     "wdlKwAusgang(x, lr) === 'blown'" in t and "'passed'" not in t and "!wdlAbhakenSperre(x) && !wdlManuell(x)" in t
     and "!_wdlKwVersuch.has(wdlTid(x))" in t and t.index("_wdlKwVersuch.add(") < t.index("await wdlSammelLauf("))
soll("Takt: fremde Pläne nur mit Schreibrecht", "window._planerSchreiben()" in t and "kand.filter(x => wdlUid(x) === ich || darf)" in t)
soll("Takt: bucht über den Sammel-Lauf der Gruppe „Geblowt · archivieren“ (kein eigener Schreibweg)",
     "await wdlSammelLauf('Geblowt · archivieren', { liste })" in t and "fetch(" not in t and "supabase" not in t)
soll("Takt hängt am Radar-Abruf", "try{ wdlKwAutoTick() }catch(_){} }, 0)" in HTML)

# Sammel-Lauf am Quelltext
s = block("  async function wdlSammelLauf(titel, auto){", "  function wdlAbhakenSperre(t){")
soll("Sammel: Rückfrage nur beim Klick, Liste vom Takt nur mit auto", "if(!auto && !confirm(frage)) return" in s
     and "((auto && Array.isArray(auto.liste)) ? auto.liste : (_wdlSammelListen.get(titel) || [])).slice()" in s)
soll("Sammel: ≈-Ausschluss bleibt, fällt nur für KW2-Fälle", "if(o.schaetzung && !wdlKwAusgang(t, kwRegeln)){" in s
     and "'P&L nur geschätzt (≈) — einzeln prüfen'" in s)
soll("Sammel: Regeln erst NACH dem Setzen der Sperre geladen, Fehler → null (Ausschluss gilt)",
     s.index("_wdlSammel = { titel, i: 0, n: liste.length }") < s.index("kwRegeln = await liqRegelnLaden()") and "let kwRegeln = null" in s)
soll("Sammel: alle übrigen Riegel unverändert dahinter (P&L fehlt, Fusion-P&L fehlt, Vorbelegung muss „geblowt“ sein, nur_review)",
     s.index("wdlKwAusgang(t, kwRegeln)") < s.index("'P&L fehlt'") < s.index("mklWdErledigtSpeichern()")
     and "const passt = blow ? st === 'blown'" in s and "_mwdErlEinKlick = true; _mwdErlStill = true" in s)
soll("Einzel-Klick unverändert: Liq-Verdacht ohne Konto-weg-Beleg bleibt eigener Grund", "return 'vermutlich liquidiert — bitte prüfen'" in HTML)
print("ALLE OK" if not fehler else f"{fehler} FEHLER")
sys.exit(1 if fehler else 0)
