#!/usr/bin/env python3
"""CV1 Challenge-Kachel „14 Tage | Alle“ (Finn 02.12.2026: „Stell mir mal bitte einen Graphen, wo dieses heute / 7 Tage / 14 Tage auf All Time ist,
mit einem einfachen Graphen, wie er sich entwickelt.“).

Prüft prophos.html mit dem echten Code über jsc:
 (1) apgCvDaten bei „14 Tage“ bitgleich mit dem Stand vor CV1 (origin/main-Fassung aus git, gleiche Zeilen)
 (2) „Alle“: Tage ab 07.10.2026 bis heute (höchstens 120), dieselbe Rechnung je Tag, Zeilen vor dem 07.10. fallen weg
 (3) apgCvReihe: summe = laufende Summe der Tageswerte (auf Cent), wert = Tageswert
 (4) Quelltext: Abfrage tage=120 bei „Alle“, vierte Karte, Umschalter mit Auswahl lokal gemerkt, neue Beschriftung, Kopf-Kachel „P&L hypothetisch“ unberührt
"""
import json
import os
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
html = open(os.path.join(WURZEL, "prophos.html"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
FEHLER = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        FEHLER.append(text)


def stueck(quelle, a, b):
    i = quelle.index(a)
    return quelle[i:quelle.index(b, i)]


# Fassung vor CV1 (Commit 50a13fd0 = Basis); fehlt der Commit, nur den neuen Teil prüfen
try:
    alt_html = subprocess.run(["git", "-C", WURZEL, "show", "50a13fd0:prophos.html"], capture_output=True, text=True, check=True).stdout
    alt = stueck(alt_html, "  function apgCvDaten(o){", "  /* NUR EINE LINIE")
except Exception:
    alt = ""
neu = stueck(html, "  const APG_CV_AB = ", "  /* NUR EINE LINIE")
cent = stueck(html, "  const apgCvCent = ", "\n") + "\n"

ZEILEN = [
    {"tag": "2026-10-03", "user_id": "u1", "firma": "Topstep", "eur": -999, "usd": -1, "art": "geblowt"},          # vor dem 07.10. → nie
    {"tag": "2026-10-07", "user_id": "u1", "firma": "Topstep", "eur": -400, "usd": -900, "art": "geblowt"},
    {"tag": "2026-10-20", "user_id": "u2", "firma": "Apex Trader", "eur": 120.5, "usd": 300, "art": "gewonnen"},
    {"tag": "2026-11-15", "user_id": "u1", "firma": "Tradeify", "eur": 80.25, "usd": 200, "art": "bestanden"},
    {"tag": "2026-11-20", "user_id": "u1", "firma": "Topstep", "eur": None, "usd": 50, "art": "gewonnen"},
    {"tag": "2026-11-25", "user_id": "u2", "firma": "Topstep", "eur": 33.1, "usd": 10, "art": "gewonnen", "fusion": 12},
    {"tag": "2026-11-26", "user_id": "u1", "firma": "Lucid Trading", "eur": -210.4, "usd": -500, "art": "geblowt"},
    {"tag": "2026-11-28", "user_id": "u1", "firma": "Topstep", "eur": 0.1, "usd": 1, "art": "offen"},
    {"tag": "2026-12-01", "user_id": "u2", "firma": "Apex Trader", "eur": 0.1, "usd": 3, "art": "gewonnen"},
    {"tag": "2026-12-01", "user_id": "u2", "firma": "Apex Trader", "eur": 0.2, "usd": 4, "art": "gewonnen"},
    {"tag": "2026-12-02", "user_id": "u1", "firma": "Topstep", "eur": -874, "usd": -2000, "art": "geblowt", "ende": "2026-12-02T05:00:00Z"},
]
vor = ("let localStorage; const window = {}; const apArtPasst = () => true;\n"
       "const D = { heute: '2026-12-02', zeilen: %s };\n" % json.dumps(ZEILEN))
js_neu = (vor + "let _apgCv = { d: D, q: '', laeuft: true, at: 0 };\n" + neu + "\n" + cent +
          "const run = sp => { apgCvSpanne = sp; _apgCv.q = apgCvQuery(); return apgCvDaten({ uid: '' }) };\n"
          "const v14 = run('14'), vAlle = run('alle'), vU1 = (() => { apgCvSpanne = 'alle'; _apgCv.q = apgCvQuery(); return apgCvDaten({ uid: 'u1' }) })();\n"
          "print(JSON.stringify({ t14: v14.tage, sp14: v14.spanne, q14: (apgCvSpanne = '14', apgCvQuery()), qAlle: (apgCvSpanne = 'alle', apgCvQuery()),\n"
          "  alle: vAlle.tage, spAlle: vAlle.spanne, u1: vU1.tage.reduce((a, t) => a + t.fh, 0), reihe: apgCvReihe(vAlle.tage) }));\n")
js_alt = (vor + "const apgCvLaden = () => {}; const _apgCv = { d: D, q: '?sicht=admin&tage=14' };\nconst apgCvQuery = () => '?sicht=admin&tage=14';\n" + alt + "\n"
          "print(JSON.stringify(apgCvDaten({ uid: '' }).tage));\n")


def lauf(js):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as d:
        d.write(js)
    p = subprocess.run([JSC, d.name], capture_output=True, text=True)
    os.unlink(d.name)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        print(p.stdout, p.stderr)
        return None


e = lauf(js_neu) or {}
a = lauf(js_alt) if alt else None
check(a is not None and e.get("t14") == a, "„14 Tage“ bitgleich mit der Fassung vor CV1 (gleiche Tage, gleiche Werte je Feld)")
check(e.get("sp14") == "14" and e.get("spAlle") == "alle", "Spanne steht im Ergebnis (für Karten/Umschalter)")
check("&tage=14" in e.get("q14", "") and "&tage=120" in e.get("qAlle", ""), f"Abfrage: 14 bzw. 120 Tage → {e.get('q14')} / {e.get('qAlle')}")
al = e.get("alle", [])
check(len(al) == 57 and al[0]["tag"] == "2026-10-07" and al[-1]["tag"] == "2026-12-02", f"„Alle“: 07.10.2026 bis heute ({len(al)} Tage)")
check(all(t["tag"] != "2026-10-03" for t in al) and round(sum(t["fh"] for t in al), 2) == round(-400 + 120.5 + 80.25 - 210.4 + 0.1 + 0.2 - 874, 2),
      "„Alle“: Zeilen vor dem 07.10. fallen weg; ohne Hypo-Wert, mit Hedge und offen zählen nicht (dieselbe Rechnung)")
j = {t["tag"]: t for t in al}
check(j["2026-10-07"]["blow"] == 1 and j["2026-11-15"]["best"] == 1 and j["2026-11-20"]["ohne"] == 1 and j["2026-11-25"]["gehedgt"] == 1 and j["2026-11-28"]["offen"] == 1,
      "Zähler je Tag (geblowt, bestanden, ohne Hypo-Wert, mit Hedge, offen) wie bisher")
check(round(e.get("u1", 0), 2) == round(-400 + 80.25 - 210.4 - 874, 2), "ID-Filter der Sicht gilt auch bei „Alle“")
r = e.get("reihe", [])
lauf_s, ok = 0, True
for t, x in zip(al, r):
    lauf_s += t["fh"]
    ok = ok and x["tag"] == t["tag"] and x["wert"] == round(t["fh"], 2) and abs(x["summe"] - round(lauf_s, 2)) < 0.005
check(ok and len(r) == len(al) and r[-1]["summe"] == round(sum(t["fh"] for t in al), 2), "Graph: summe = laufende Summe der Tageswerte, letzter Punkt = Karte „Alle“")
check(r and r[-1]["n"] == 1 and r[-1]["blow"] == 1, "Graph-Punkt trägt beendet/bestanden/geblowt für den Tooltip")

# ── Quelltext ──
k = stueck(html, "  function apgCvKacheln(c){", "  function apgCvMalen(root, c, ablage){")
m = stueck(html, "  function apgCvMalen(root, c, ablage){", "  // Weg je Plan (route + Hedge)")
check("['Alle (seit 07.10.)', c.tage.length]" in k and "c.spanne === 'alle'" in k and "apg-cv-kz${karten.length === 4 ? ' vier' : ''}" in k, "vierte Karte „Alle (seit 07.10.)“ nur bei „Alle“")
check("data-apg-cv-spanne" in k and "[['14', '14 Tage'], ['alle', 'Alle']]" in k and "localStorage.setItem(APG_CV_KEY, v)" in m and "apIdsRender()" in m,
      "Umschalter „14 Tage | Alle“, eigene Verdrahtung, Auswahl lokal gemerkt")
check("Rechnerische Kontowert-Bilanz in € · geblowt = −Kaufwert, Gewinn = Wertzuwachs · kein Geldfluss · ohne Trades mit echtem Hedge" in k
      and "Fusion hypothetisch in € · Futures" not in k and '<div class="apg-titel">Challenges</div>' in k and "Das ist kein Geld, das geflossen ist" in k,
      "Unterzeile + (i) klargestellt, Titel „Challenges“ bleibt")
check("apgCvReihe(c.tage)" in m and "type: 'line', label: 'Summe'" in m and "type: 'bar', label: 'Tag'" in m and "footer:" in m and "beendet · ${r.best} bestanden · ${r.blow} geblowt" in m,
      "Graph: Linie aufgelaufen + Tagesbalken, Tooltip mit Tag, Summe, beendet/bestanden/geblowt")
check(stueck(html, "  function apgPlKarteHtml(", "\n  }\n") == stueck(alt_html, "  function apgPlKarteHtml(", "\n  }\n") if alt else True, "Kopf-Kachel „P&L hypothetisch“ unverändert")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
