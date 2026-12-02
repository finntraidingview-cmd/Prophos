#!/usr/bin/env python3
"""Selbsttest AK1 „Zu kündigen" (Finn 01.12.2026: geblowte Topstep- und FTMO-Futures-Konten bleiben nach dem Abhaken/Archivieren im Radar und unter
Accounts stehen, bis „✓ gekündigt"; Timer „immer 25 Tage nach dem Accountkauf". Demo demo/abo-kuendigen.html, freigegeben 02.12.2026).
Backend echt per AST aus app.py: ak1_firmen (Abo-Firmen aus liq_regeln.abo_kuendigen_tage), fk1_faelle mit firmen (frist_am = Kauf + Frist, rest_tage,
abgelaufen, hinweis nur FTMO Futures). Frontend echt in JavaScriptCore: ak1Timer / ak1TimerHtml / ak1Konto / ak1RadarHtml; dazu Quelltext-Checks
(Radar-Einbau, Accounts-Zustand 'kuend', eigener Klick je Ansicht, Braucht dich bleibt FK1) und die SQL-Datei.
Nachbarn: tools/selftest_fk1_ftmo_kuendigen.py (Backend FK1), tools/selftest_fk1_braucht_dich.py (Braucht dich).
Aufruf:  python3 tools/selftest_ak1_zu_kuendigen.py"""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HIER, "..", "app.py"), encoding="utf-8").read()
HTML = open(os.path.join(HIER, "..", "prophos.html"), encoding="utf-8").read()
SQL = open(os.path.join(HIER, "..", "sql", "2026-12-02_ak1_abo_kuendigen_je_firma.sql"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


def stueck(start, ende):
    i = HTML.index(start)
    return HTML[i:HTML.index(ende, i + len(start))]


# ── Backend ──
NAMEN = {"pa1_iso", "FK1_FIRMA", "FK1_ZYKLUS_T", "FK1_ROT_T", "AK1_FRIST_T", "fk1_verlaengerung", "fk1_faelle", "ak1_firmen"}
teile = []
for n in ast.parse(SRC).body:
    if isinstance(n, ast.FunctionDef) and n.name in NAMEN:
        teile.append(ast.get_source_segment(SRC, n))
    elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in NAMEN for t in n.targets):
        teile.append(ast.get_source_segment(SRC, n))
ns = {"re": re, "datetime": datetime, "timedelta": timedelta, "timezone": timezone, "ZoneInfo": ZoneInfo}
exec("\n\n".join(teile), ns)
check(all(x in ns for x in NAMEN), "AK1-Bausteine in app.py gefunden")
firmen_fn, faelle = ns["ak1_firmen"], ns["fk1_faelle"]

check(ns["AK1_FRIST_T"] == 25, "Standard-Frist 25 Tage")
regeln = [{"firma": "Topstep", "kontotyp": "challenge", "abo_kuendigen_tage": 25}, {"firma": "Topstep", "kontotyp": "funded", "abo_kuendigen_tage": 25},
          {"firma": "FTMO Futures", "abo_kuendigen_tage": 25}, {"firma": "Tradeify", "abo_kuendigen_tage": None}, {"firma": "Apex", "abo_kuendigen_tage": 0},
          {"firma": "Lucid", "abo_kuendigen_tage": "x"}, {"firma": "", "abo_kuendigen_tage": 25}, {"firma": "Alpha", "abo_kuendigen_tage": True}, "kaputt", None]
check(firmen_fn(regeln) == {"Topstep": 25, "FTMO Futures": 25}, f"Abo-Firmen aus liq_regeln: eine Zeile je Firma genügt, null/0/kaputt zählt nicht → {firmen_fn(regeln)}")
check(firmen_fn([{"firma": "Topstep", "abo_kuendigen_tage": 30}, {"firma": "Topstep", "abo_kuendigen_tage": 25}]) == {"Topstep": 25}, "mehrere Zeilen: kürzeste Frist")
check(firmen_fn(None) == {} and firmen_fn([]) == {}, "ohne Regeln keine Abo-Firma")

H = date(2026, 12, 1)
U1, U2 = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
K = lambda i, **kw: dict({"id": f"k{i}", "user_id": U1, "name": f"50k 77{i}1 → Phase 1", "firm": "Topstep", "account_type": "challenge",   # noqa: E731
                          "external_id": f"TS-77{i}1", "created_at": "2026-11-10T10:00:00+00:00", "abo_gekuendigt_at": None}, **kw)
konten = [K(1), K(2, firm="FTMO Futures", user_id=U2), K(3, firm="Tradeify"), K(4, account_type="funded"), K(5, abo_gekuendigt_at="2026-11-30T00:00:00Z"), K(6), K(7)]
archiv = {f"k{i}": {"archived": True, "reason": "blown"} for i in (1, 2, 3, 4, 5, 7)}
archiv["k6"] = {"archived": True, "reason": "passed"}
kauf = {"k1": date(2026, 11, 4), "k2": date(2026, 11, 9), "k7": date(2026, 9, 21)}
F = {"Topstep": 25, "FTMO Futures": 25}
z = faelle(konten, archiv, kauf, H, {U1: "Mike", U2: "Julian"}, F)
je = {x["konto_id"]: x for x in z}
check(set(je) == {"k1", "k2", "k7"}, f"nur geblowte Challenges der Abo-Firmen ohne Marke (nie andere Firma/Funded/gekündigt/bestanden) → {sorted(je)}")
check(je["k1"]["firma"] == "Topstep" and je["k2"]["firma"] == "FTMO Futures", "Firma je Zeile aus dem Konto (nicht mehr fest FTMO Futures)")
check(je["k1"]["kauf"] == "2026-11-04" and je["k1"]["frist_am"] == "2026-11-29" and je["k1"]["rest_tage"] == -2 and je["k1"]["abgelaufen"] is True,
      "Kauf 04.11. → Frist 29.11. (Kauf + 25 Tage), am 01.12. seit 2 Tagen abgelaufen")
check(je["k2"]["frist_am"] == "2026-12-04" and je["k2"]["rest_tage"] == 3 and je["k2"]["abgelaufen"] is False, "Kauf 09.11. → Frist 04.12., noch 3 Tage")
check(je["k7"]["frist_am"] == "2026-10-16" and je["k7"]["rest_tage"] == -46, "alter Kauf 21.09.: Frist bleibt Kauf + 25 Tage (kein 30-Tage-Zyklus) → seit 46 Tagen")
check(faelle([K(8)], {"k8": {"archived": True, "reason": "blown"}}, {"k8": H - timedelta(days=25)}, H, {}, F)[0]["rest_tage"] == 0
      and faelle([K(8)], {"k8": {"archived": True, "reason": "blown"}}, {"k8": H - timedelta(days=25)}, H, {}, F)[0]["abgelaufen"] is True, "am Frist-Tag selbst: abgelaufen (heute)")
check(je["k1"]["hinweis"] is False and je["k2"]["hinweis"] is True, "hinweis (Zeile in „Braucht dich“) nur FTMO Futures — FK1 bleibt, wie er war")
check(je["k2"]["verlaengert_am"] == "2026-12-09" and "tage" in je["k2"] and "rot" in je["k2"], "FK1-Felder (verlaengert_am/tage/rot) unverändert dabei")
ohne = faelle(konten, archiv, kauf, H, {})
check([x["konto_id"] for x in ohne] == ["k2"] and ohne[0]["frist_t"] == 25, "ohne Einstellung (SQL fehlt): wie bisher nur FTMO Futures, Frist 25")
ohne_kb = faelle([K(9, created_at="2026-11-20T22:30:00+00:00")], {"k9": {"archived": True, "reason": "blown"}}, {}, H, {}, F)[0]
check(ohne_kb["kauf"] == "2026-11-21" and ohne_kb["frist_am"] == "2026-12-16", "ohne Kaufbuchung: Anlegetag (Dubai-Tag) + 25 Tage")

r = SRC[SRC.index('@app.route("/konto/abo-kuendigen"'):SRC.index("# ══ PA1", SRC.index('@app.route("/konto/abo-kuendigen"'))]
check("firmen = ak1_firmen_laden()" in r and 'f"in.({firm_in})"' in r and "fk1_faelle(konten, archiv, kauf, heute, namen, firmen)" in r,
      "GET: Firmen aus der Einstellung, Konten per in.(…), Frist je Firma an fk1_faelle")
check('acc.get("firm") not in ak1_firmen_laden()' in r and "_konto_ziel_uid(" in r, "POST: nur Konten einer Abo-Firma, Gate eigene ID/Admin bleibt")
ld = SRC[SRC.index("def ak1_firmen_laden():"):SRC.index("def fk1_verlaengerung(")]
check('"abo_kuendigen_tage": "not.is.null"' in ld and "return {FK1_FIRMA: AK1_FRIST_T}" in ld, "Laden: eigene kleine Abfrage; Spalte fehlt → nur FTMO Futures (nichts bricht ohne SQL)")
check("add column if not exists abo_kuendigen_tage integer" in SQL and "create table" not in SQL.lower()
      and "where firma in ('Topstep', 'FTMO Futures')" in SQL and "abo_kuendigen_tage = 25" in SQL, "SQL: eine Spalte an liq_regeln, Topstep + FTMO Futures = 25")

# ── Frontend (echt in JavaScriptCore) ──
kern = stueck("  const ak1Faelle = () =>", "  // ✓ gekündigt → dieselbe Marke wie FK1")
radar = stueck("  function ak1RadarZeilen(){", "  // VM1: EINE ruhige Zeile unten")
js = ("const escapeHtml = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/\"/g,'&quot;');\n"
      "const idFarbe = u => '#abc'; const wdl = { person: null }; const window = {};\n"
      "const _fk1 = { faelle: [\n"
      " { konto_id: 'k1', user_id: 'u1', person: 'Mike', firma: 'Topstep', konto: '50k 7731 → Phase 1', ende4: '7731', kauf: '2026-11-04', frist_t: 25, frist_am: '2026-11-29', rest_tage: -2 },\n"
      " { konto_id: 'k2', user_id: 'u2', person: 'Julian', firma: 'FTMO Futures', konto: '100k FTMO2264 → Challenge', ende4: '2264', kauf: '2026-11-09', frist_t: 25, frist_am: '2026-12-04', rest_tage: 3 },\n"
      " { konto_id: 'k3', user_id: 'u2', person: 'Julian', firma: 'Topstep', konto: '50k 3306 → Phase 1', ende4: '3306', kauf: '2026-11-25', frist_t: 25, frist_am: '2026-12-20', rest_tage: 19 },\n"
      " { konto_id: 'alt', user_id: 'u3', person: 'Alt', firma: 'FTMO Futures', konto: 'x', verlaengert_am: '2026-12-09', tage: 8 } ] };\n"   # Antwort eines alten Backends ohne frist_am
      + kern + "\nwindow._ak1 = { faelle: ak1Faelle, fall: ak1Fall, timer: ak1Timer, timerHtml: ak1TimerHtml, konto: ak1Konto, datum: ak1Datum, zaehler: ak1Zaehler, titel: 'Abo kündigen', erkl: 'ERKL' };\n" + radar +
      "\nconst T = n => ak1Timer({ rest_tage: n, frist_t: 25, frist_am: '2026-12-20' });\n"
      "const alle = ak1RadarHtml(); wdl.person = 'u2'; const nurJ = ak1RadarHtml(); wdl.person = 'u9'; const leer = ak1RadarHtml();\n"
      "print(JSON.stringify({ n: ak1Faelle().length, fall: !!ak1Fall('k2'), kein: ak1Fall('alt'), t19: T(19), t5: T(5), t1: T(1), t0: T(0), tm: T(-46), tx: ak1Timer(null),\n"
      " h3: ak1TimerHtml(_fk1.faelle[1], true), hm: ak1TimerHtml(_fk1.faelle[0], true), ho: ak1TimerHtml(_fk1.faelle[2], false),\n"
      " k1: ak1Konto(_fk1.faelle[0]), k2: ak1Konto(_fk1.faelle[1]), dAlt: ak1Datum('2025-12-31'), z: ak1Zaehler(_fk1.faelle.slice(0, 3)), alle, nurJ, leer }));\n")
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as d:
    d.write(js)
p = subprocess.run([JSC, d.name], capture_output=True, text=True)
os.unlink(d.name)
try:
    e = json.loads(p.stdout.strip().splitlines()[-1])
except Exception:
    e = {}
    print(p.stdout, p.stderr)
check(e.get("n") == 3 and e.get("fall") is True and e.get("kein") is None, "Fälle nur mit Frist (Antwort eines alten Backends ohne frist_am zählt nicht)")
# AK2 (Finn 02.12.2026: „Eine Spalte … gekauft … eine Spalte … gekündigt werden. Was heißt dieses ‚seit‘?“ + „voll schlecht beschriftet … cleaner“):
# zwei Daten „Gekauft am“ / „Kündigen bis“, Frist nur als Farbe + ein Wort („überfällig“ / „bald“), kein „seit“/„abgelaufen“/Tage-Zähler
check(e.get("t19") == {"text": "20.12.", "ton": "", "marke": ""}, f"19 Tage vor der Frist: nur das Datum, ruhig → {e.get('t19')}")
check(e.get("t5") == {"text": "20.12.", "ton": "knapp", "marke": "bald"} and e.get("t0") == {"text": "20.12.", "ton": "knapp", "marke": "bald"}, "heute bis in 5 Tagen: amber „bald“")
check(e.get("tm") == {"text": "20.12.", "ton": "rot", "marke": "überfällig"}, "Datum vorbei: rot „überfällig“")
check(e.get("tx", {}).get("text") == "?", "ohne Fall kein Absturz")
for k in ("h3", "hm", "ho"):
    check(all(w not in e.get(k, "") for w in ("seit", "abgelaufen", "Tagen", "noch ")), f"kein „seit“/„abgelaufen“/Tage-Zähler ({k})")
check('class="ak1-t is-knapp"' in e.get("h3", "") and "<b>04.12.</b>" in e.get("h3", "") and ">bald<" in e.get("h3", ""), f"Radar-Zelle „Kündigen bis“ 04.12. bald → {e.get('h3')}")
check('is-rot' in e.get("hm", "") and "<b>29.11.</b>" in e.get("hm", "") and ">überfällig<" in e.get("hm", ""), "Radar-Zelle 29.11. überfällig")
check(">gekauft am<" in e.get("ho", "") and ">25.11.<" in e.get("ho", "") and ">kündigen bis<" in e.get("ho", "") and "<b>20.12.</b>" in e.get("ho", ""), f"Accounts: beide Daten beschriftet → {e.get('ho')}")
check(e.get("dAlt") == "31.12.2025", f"Datum aus einem anderen Jahr mit Jahr → {e.get('dAlt')}")
check(e.get("z") == "1 überfällig · 2 offen", f"Zähler → {e.get('z')}")
check(e.get("k1") == "Topstep 50k …7731" and e.get("k2") == "FTMO Futures 100k …2264", f"Konto kurz „Firma Größe …4“ → {e.get('k1')} / {e.get('k2')}")
a = e.get("alle", "")
check("Abo kündigen · 3" in a and "wdl-tab-ak1 wdl-tab-sek-kuendigen" in a and a.count('data-wdl-abo-gekuendigt="') == 3 and a.count("✓ gekündigt") == 3,
      "Radar-Kasten „Zu kündigen · 3“, je Zeile ein Knopf „✓ gekündigt“")
check(a.index("Mike") < a.index("…2264") < a.index("…3306") and a.count("is-ak1-rot") == 1, "nach „Kündigen bis“, ältestes oben (29.11. → 04.12. → 20.12.), nur Vorbei rot markiert")
check(">Konto<" in a and ">Gekauft am<" in a and ">Kündigen bis<" in a and ">04.11.<" in a and "Kauf · Frist" not in a and "ERKL" in a and "1 überfällig · 2 offen" in a
      and a.index("Abo kündigen · 3") < a.index("ERKL") < a.index(">Konto<"), "Titel + Zähler, darunter der Satz, dann Spaltenköpfe Konto · Gekauft am · Kündigen bis")
check("Abo kündigen · 2" in e.get("nurJ", "") and "Mike" not in e.get("nurJ", "") and e.get("leer") == "", "folgt dem Personen-Filter; ohne Fälle kein Kasten")

# ── Quelltext ──
gr = stueck("      const erledigt = gruppe('Zu laut Kurs-Feed'", "      const best = bestanden(")
check(gr.index("gruppe('Geblowt · archivieren'") < gr.index("+ ak1RadarHtml()") < gr.index("+ manuell(g, a)"), "Radar: Kasten direkt unter „Geblowt · archivieren“ in „Erledigt“")
check("+ ak1RadarZeilen().length" in stueck("      const erledigtN = ", "\n") and "|| ak1RadarZeilen().length) ? gruppen(" in HTML, "zählt in „Erledigt“ mit, erscheint auch ohne Trades im Zeitraum")
kl = stueck("    const akn = ev.target.closest('[data-wdl-abo-gekuendigt]')", "    // Personen-Chip im Gruppen-Kopf")
check("window._ak1.gekuendigt(" in kl and "akn.disabled = false" in kl and "atToast(" in kl and "openModal" not in kl, "Radar-Klick: eigener Zweig, Fehler → Knopf zurück + Toast, kein Modal")
gk = stueck("  async function ak1Gekuendigt(kid){", "  window._ak1 = ")
check("method: 'POST'" in gk and "/konto/abo-kuendigen" in gk and "konto_id: kid" in gk and "_fk1.weg.add(String(kid))" in gk and "ak1Neu()" in gk,
      "✓ gekündigt → POST /konto/abo-kuendigen (dieselbe Marke wie FK1), Zeile überall weg, beide Ansichten zeichnen neu")
check("document.addEventListener('ak1-faelle', () => { try{ if(wdlAktiv()) wdlRender() }" in HTML and "document.addEventListener('ak1-faelle', () => { try{ if(afData && afAktiv()) afRender() }" in HTML,
      "je Ansicht ein eigener Lauscher auf 'ak1-faelle' (kein Sammel-Handler)")
zs = stueck("    function afZustand(r){", "    async function afLaden(){")
check("if(r.archived) return (window._ak1 && window._ak1.fall(r.id)) ? 'kuend' : (afArch ? 'arch' : '')" in zs, "Accounts: archiviert + Abo offen → 'kuend', auch ohne Archiv-Schalter sichtbar")
ko = stueck("    function afKonten(g){", "    // Eine Konto-Zeile im gemeinsamen Raster")
check(ko.index("if(g.kuend.length){") < ko.index("for(const r of g.arch.sort(nach))") and "`${A.titel || 'Abo kündigen'} · ${g.kuend.length}`" in ko and "af-ak1-zaehler" in ko, "Accounts: Abschnitt „Abo kündigen · n“ mit Zähler über dem Archiv")
az = stueck("      else if(z === 'kuend'){", "      // Tooltip: alles, was die Zeile weglässt")
check("b.addEventListener('click'" in az and "window._ak1.gekuendigt(String(r.id))" in az and "geblowt · Abo läuft" in az and "timerHtml(f, false)" in az and "af-ak1-erkl" in ko and "kauf(a).localeCompare(kauf(b))" in ko and ".frist_am ||" in ko,
      "Accounts-Zeile: Marke, Timer, eigener Knopf-Klick")
check("kuend:[]" in HTML and "kuend:'is-arch is-kuend'" in HTML, "Gruppe und Zeilen-Klasse kennen 'kuend'")
br = stueck("  function tplBraucht(D, ids){", "  // FK1: Fälle laden")
check("if(f.hinweis === false) continue" in br, "„Braucht dich“ zeigt weiter nur die FK1-Zeilen (FTMO Futures), Topstep nur in „Zu kündigen“")
check("#dashboard-view .wdl-tab-sek-kuendigen{--wdl-sek:#B45309}" in HTML and ".ak1-t.is-rot b{" in HTML, "CSS: Kasten amber wie Rest von Hand, Timer-Töne")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
