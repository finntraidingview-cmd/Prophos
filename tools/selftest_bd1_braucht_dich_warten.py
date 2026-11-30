#!/usr/bin/env python3
"""Selbsttest BD1 „Braucht dich nur technische Fehler“ (Finn 30.11.2026: „Accounts, die auf eine Lesung warten oder aufs Abhaken warten, sollen nicht unter
‚Braucht dich‘ kommen. Hier nur Accounts, die einen technischen Error haben“).

Aufruf:  python3 tools/selftest_bd1_braucht_dich_warten.py
Echte Funktionen aus prophos.html in JavaScriptCore (ohne Netz, ohne Login). Prüft:
 1 WD-Übersicht (wdUebersichtDaten): review mit/ohne Endlesung → wartet (nicht braucht), Endlesung aufgegeben → braucht, überfällig → braucht, Hinweis am Konto
   ohne Plan → braucht, open/planned unverändert. Fall Simon (review, Lesung da) und Mike (review) aus dem Screenshot .2384.
 2 tplBalBotLiest: nur „Der Bot liest von selbst“ (Kandidat/heute gelesen, Deckel frei) → true; übersprungen/ausgeschlossen/Deckel voll/aus/unbekannt → false.
 3 tplBrauchtHtml: wartet-Zeilen nicht im Zähler, eingeklappt in „Wartet auf Lesung“, nur Wartende → keine „Braucht dich 0“-Karte; Fälle wie bisher.
 4 Quelltext: tplBraucht markiert nur Balance-Zeilen (nie „nach dem Echo-Trade“), Admin-Zähler nimmt tplBdZaehlt, WD-Render zeigt den ruhigen Block,
   kein Selbstheiler/Alarm liest die Listen."""
import json
import os
import re
import subprocess
import sys
import tempfile

HTML = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prophos.html"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


def stueck(start, ende):
    i = HTML.index(start)
    return HTML[i:HTML.index(ende, i + len(start))]


def jsc(code):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(code)
        pfad = f.name
    try:
        r = subprocess.run([JSC, pfad], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(pfad)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        print(r.stdout[-800:], r.stderr[-800:])
        return None


# ── 1 WD-Übersicht ──
wd = stueck("  const wdEndlesungDa = ", "  window._wdUebersichtDaten = ")
js1 = ("const WD_UE_UEBERFAELLIG_MS = 10 * 60000; const WD_UE_LESUNG_MAX_MS = 6 * 3600e3, WD_UE_LESUNG_MAX_START_MS = 10 * 3600e3; const wdSichtOk = () => true; const wdAktiv = k => !k.aus; const wdHhmm = s => String(s).slice(11, 16);\n"
       "const wdPlanLive = k => k.p || null;\n" + wd + """
const jetzt = Date.now(), iso = ms => new Date(ms).toISOString()
const P = (id, d) => Object.assign({ id, status: 'review', start_um: iso(jetzt - 3600e3) }, d)
const rows = [{ user_id: 'u1', name: 'Simon', konten: [
  { id: 'k1', name: '…6316', p: P('p1', { anz_final: { quelle: 'puls', balance_end: 10124.9 } }) },
  { id: 'k2', name: '…2392', p: P('p2', { anz_final: { quelle: 'puls', balance_end: 6871.48 } }) } ] },
 { user_id: 'u2', name: 'Mike', konten: [
  { id: 'k3', name: '…1691', p: P('p3', { anz_final: null }) },
  { id: 'k4', name: '…5297', p: P('p4', { anz_final: { puls_aufgegeben: true, puls_fehler: 'Login weg' } }) },
  { id: 'k5', name: 'lauf', p: P('p5', { status: 'open', started_at: iso(jetzt - 600e3) }) },
  { id: 'k6', name: 'spaet', p: P('p6', { status: 'planned', start_um: iso(jetzt - 30 * 60e3) }) },
  { id: 'k7', name: 'bald', p: P('p7', { status: 'planned', start_um: iso(jetzt + 30 * 60e3) }) },
  { id: 'k8', name: 'hinweis', hinweis: 'External ID fehlt' },
  { id: 'k9', name: 'aus', aus: true, hinweis: 'egal' },
  { id: 'k10', name: 'alt', p: P('p10', { anz_final: null, ended_at: iso(jetzt - 7 * 3600e3) }) },
  { id: 'k11', name: 'altStart', p: P('p11', { anz_final: null, started_at: iso(jetzt - 11 * 3600e3) }) },
  { id: 'k12', name: 'altGelesen', p: P('p12', { anz_final: { quelle: 'puls', balance_end: 1 }, ended_at: iso(jetzt - 20 * 3600e3) }) },
  { id: 'k13', name: 'frisch', p: P('p13', { anz_final: null, ended_at: iso(jetzt - 2 * 3600e3) }) } ] }]
const d = wdUebersichtDaten(rows), ids = l => l.map(e => e.k.id), gr = l => l.map(e => e.grund)
print(JSON.stringify({ braucht: ids(d.braucht), brauchtG: gr(d.braucht), wartet: ids(d.wartet), wartetG: gr(d.wartet), laeuft: ids(d.laeuft), warten: ids(d.warten) }))
""")
o = jsc(js1)
check(o is not None, "wdUebersichtDaten läuft in JavaScriptCore")
if o:
    check("k1" in o["wartet"] and "k2" in o["wartet"] and "k1" not in o["braucht"] and "k2" not in o["braucht"],
          "Simon …6316/…2392 (review, Lesung da) → Wartet auf Lesung, nicht Braucht dich")
    check(o["wartetG"][o["wartet"].index("k1")] == "zu Ende — wartet aufs Abhaken", "Grund sichtbar: „wartet aufs Abhaken“ (vorher leer)")
    check("k3" in o["wartet"] and o["wartetG"][o["wartet"].index("k3")] == "zu Ende — wartet auf Nachlesung", "Mike …1691 (review, Lesung fehlt) → Wartet auf Lesung")
    check("k4" in o["braucht"] and o["brauchtG"][o["braucht"].index("k4")].startswith("Endlesung aufgegeben — Login weg"), "Endlesung aufgegeben → bleibt Braucht dich")
    check("k6" in o["braucht"] and "überfällig" in o["brauchtG"][o["braucht"].index("k6")], "Start überfällig → Braucht dich (unverändert)")
    check("k8" in o["braucht"] and "k9" not in o["braucht"], "Hinweis am aktiven Konto → Braucht dich, inaktives nicht (unverändert)")
    check(o["laeuft"] == ["k5"] and o["warten"] == ["k7"], "Läuft / Wartet auf Start unverändert")
    check("k10" in o["braucht"] and "6 h" in o["brauchtG"][o["braucht"].index("k10")] and "k11" in o["braucht"],
          "Endlesung fehlt > 6 h nach Ende (ohne Endzeit > 10 h nach Start) → Braucht dich (Prüfer b)")
    check("k12" in o["wartet"] and "k13" in o["wartet"], "gelesen (auch alt) bzw. frisch ohne Lesung → wartet")
    check(sorted(o["braucht"]) == ["k10", "k11", "k4", "k6", "k8"], f"Braucht dich nur technische Fälle ({o['braucht']})")

# ── 2 tplBalBotLiest ──
bl = stueck("  function tplBalBotLiest(kid){", "  function tplBalTun(")
js2 = "let _ap = { info: null };\n" + bl + """
const ba = (x) => { _ap.info = { balance_auto: Object.assign({ max_tag: 3, kandidaten: {}, versuche: {}, uebersprungen: [], nicht: {} }, x) } }
const r = []
ba({ kandidaten: { a: 1 } }); r.push(tplBalBotLiest('a'))
ba({ versuche: { a: [1, 2] } }); r.push(tplBalBotLiest('a'))
ba({ versuche: { a: [1, 2, 3] }, kandidaten: { a: 1 } }); r.push(tplBalBotLiest('a'))
ba({ kandidaten: { a: 1 }, uebersprungen: [{ konto_id: 'a', warum: 'PC aus' }] }); r.push(tplBalBotLiest('a'))
ba({ kandidaten: { a: 1 }, nicht: { a: 'Kontoart' } }); r.push(tplBalBotLiest('a'))
ba({ kandidaten: { a: 1 }, aktiv: false }); r.push(tplBalBotLiest('a'))
ba({}); r.push(tplBalBotLiest('a'))
r.push(tplBalBotLiest(''))
_ap.info = null; r.push(tplBalBotLiest('a'))
print(JSON.stringify(r))
"""
o = jsc(js2)
check(o == [True, False, False, False, False, False, False, False, False],
      f"tplBalBotLiest: nur Kandidat im Takt → wartet (heute versucht ohne Lesegrund = Fall, Prüfer a); Deckel voll, übersprungen, ausgeschlossen, Planer aus, unbekannt → Fall ({o})")

# ── 3 tplBrauchtHtml ──
bh = stueck("  const TPL_BD_LEISE = ", "  function tplBdLabel(z){") + stueck("  function tplBrauchtHtml(liste){", "  /* LISTE „GEPLANT“") if "  /* LISTE „GEPLANT“" in HTML else None
if bh is None:
    bh = stueck("  const TPL_BD_LEISE = ", "  function tplBdLabel(z){") + stueck("  function tplBrauchtHtml(liste){", "  /* LISTE")
js3 = ("const escapeHtml = s => String(s); const idFarbe = () => '#000'; const apBlowText = t => t; const tplCdText = () => ''; const _ap = { admin: false, info: null };\n"
       "const _tpl = {}; const document = { querySelector: () => null };\n"
       "const tplBdLabel = z => ({ w: z.art, ton: 'rot', r: 1 }); const tplBdGrau = z => z.text; const tplBdKonto = z => '[' + z.konto + ']'; const tplBdAktion = () => '';\n"
       + bh + """
const L = (zeilen) => { const l = [{ uid: 'u1', name: 'Finn', zeilen }]; l.gelesen = 0; return l }
const bal = { art: 'balance', konto: 'A', text: 'Balance nicht live' }, w = Object.assign({}, bal, { konto: 'W', wartet: true }), sf = { art: 'plan', konto: 'S', text: 'nicht gestartet — x' }
const h1 = tplBrauchtHtml(L([sf, w])), h2 = tplBrauchtHtml(L([w])), h3 = tplBrauchtHtml(L([sf, bal]))
const zahl = h => (/Braucht dich <b>(\\d+)<\\/b>/.exec(h) || [])[1]
print(JSON.stringify({ n1: zahl(h1), ruhig1: /<details class="tpl-bd-ruhig">.*Wartet auf Lesung · 1.*\\[W\\]/s.test(h1), wImFall: /tpl-bd"[^]*\\[W\\][^]*<details/.test(h1),
  n2: zahl(h2) || null, karte2: h2.includes('tpl-karte tpl-bd"'), ruhig2: h2.includes('tpl-bd-ruhig'), n3: zahl(h3), ruhig3: h3.includes('tpl-bd-ruhig'),
  faelle: tplBdFaelle([sf, w]), zaehlt: [tplBdZaehlt(sf), tplBdZaehlt(w), tplBdZaehlt({ art: 'retry' })] }))
""")
o = jsc(js3)
check(o is not None, "tplBrauchtHtml läuft in JavaScriptCore")
if o:
    check(o["n1"] == "1" and o["ruhig1"] and not o["wImFall"], "Fall + Wartende: Zähler 1, wartende Zeile nur im eingeklappten „Wartet auf Lesung · 1“")
    check(o["n2"] is None and not o["karte2"] and o["ruhig2"], "nur Wartende: keine „Braucht dich 0“-Karte, nur der ruhige Block")
    check(o["n3"] == "2" and not o["ruhig3"], "ohne Wartende: Braucht dich wie bisher (2 Fälle, kein ruhiger Block)")
    check(o["faelle"] == "1 Fall" and o["zaehlt"] == [True, False, False], "je ID „n Fälle“ ohne wartet/leise")

# ── 4 Quelltext ──
tb = stueck("  function tplBraucht(D, ids){", "  // FK1: Fälle laden")
check("if(z.art === 'balance' && !/nach dem Echo-Trade/.test(String(z.text || '')) && tplBalBotLiest(z.bal || z.balf)) z.wartet = true" in tb,
      "tplBraucht markiert nur Balance-Zeilen, die der Bot selbst liest (nie „nach dem Echo-Trade“)")
check(".filter(tplBdZaehlt).length, 0) } }catch(e){ console.warn('[ap-ids] Braucht dich', e) }" in HTML, "Admin-Reiter zählt mit tplBdZaehlt (wartet nicht)")
wu = stueck("  function wdUebersicht(){", "  window._wdStub = ")
check("d.wartet = d.wartet.filter(" in wu and "+ wartetHtml" in wu and "details class=\"wd-ue-ruhig\"" in wu and "WD_UE_BRAUCHT_UNTER" in wu,
      "WD-Render: ruhiger eingeklappter Block „Wartet auf Lesung · Abhaken“ hinter den anderen")
aufrufe = [z for z in HTML.splitlines() if re.search(r"(?:wdUebersichtDaten|tplBraucht)\(", z)
           and not re.search(r"function (?:wdUebersichtDaten|tplBraucht)\(", z) and not re.match(r"\s*(\*|//)", z)]
leser = sorted({("wdUebersicht" if "wdUebersichtDaten(_wd.rows)" in a else "test" if "window._" in a else "planer" if "tplBrauchtHtml(tplBraucht" in a
                 else "admin" if "const bl = tplBraucht(D, u" in a else a) for a in aufrufe})
check(leser == ["admin", "planer", "test", "wdUebersicht"], f"nur Anzeige liest die Listen (Selbstheiler/Alarme unberührt) {leser}")
check(".wd-ue-ruhig" in HTML and "details.tpl-bd-ruhig{" in HTML, "CSS der ruhigen Blöcke da")

print(f"\n{'ALLES GRÜN' if not FEHLER else f'{len(FEHLER)} FEHLER'}")
sys.exit(1 if FEHLER else 0)
