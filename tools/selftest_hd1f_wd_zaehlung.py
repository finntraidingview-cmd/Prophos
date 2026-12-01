#!/usr/bin/env python3
"""HD1-F Selbsttest (Finn 02.12.2026, Apex-Support: Do 26.11.2026 + Fr 27.11.2026 = EIN Handelstag, Thanksgiving).

Prüft den Frontend-Spiegel von app.py HD_SITZUNGEN_ZUSAMMEN / hd_zaehl_tag in prophos.html (hdZaehlTag, zielWdAuto) mit dem echten Code über jsc:
 (1) Modul-Syntax (jsc checkModuleSyntax)
 (2) hdZaehlTag: Apex 26.11. → 27.11.; Tradeify/leere Firma/anderer Tag unverändert; eigene Liste, [] = keine, Kette, firmen fehlt = nur apex
 (3) zielWdAuto: Apex-Konto mit Trades am 26. + 27.11. = 1 Tag (Summe), Tradeify-Konto = 2 Tage; Hand-Haken am 26. und 27.11. = 1 Tag (Apex)
 (4) Jacob · Apex 100k …0003 (Trade-Ende von Plan 14ea7e24 auf 26.11. 23:00 UTC verschoben, Korrektur 0): weiter 4/5
 (5) Gleichstand mit app.py hd_zaehl_tag (Fälle aus (2)), falls der Backend-Stand HD1 im selben Baum liegt
"""
import json
import os
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
html = open(os.path.join(WURZEL, "prophos.html"), encoding="utf-8").read()
fehler = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        fehler.append(text)


def fn(name):
    i = html.index(f"  function {name}(")
    return html[i:html.index("\n  }\n", i) + 4]


FAELLE = [("2026-11-26", "Apex Trader", None), ("2026-11-27", "Apex Trader", None), ("2026-11-26", "Tradeify", None), ("2026-11-26", "", None),
          ("2026-11-25", "Apex Trader", None), ("2026-11-26", "APEX", None), (None, "Apex Trader", None),
          ("2026-11-26", "Tradeify", [{"tag": "2026-11-26", "zaehlt_als": "2026-11-27", "firmen": ["tradeify"]}]),
          ("2026-11-26", "Apex Trader", []),
          ("2026-11-25", "Apex Trader", [{"tag": "2026-11-25", "zaehlt_als": "2026-11-26"}, {"tag": "2026-11-26", "zaehlt_als": "2026-11-27"}]),
          ("2026-11-26", "Lucid Trading", [{"tag": "2026-11-26", "zaehlt_als": "2026-11-27"}])]
SOLL = ["2026-11-27", "2026-11-27", "2026-11-26", "2026-11-26", "2026-11-25", "2026-11-27", None, "2026-11-27", "2026-11-26", "2026-11-27", "2026-11-26"]

check("function hdZaehlTag(tag, firma, liste){" in html and "window._hdZaehlTag = hdZaehlTag" in html, "(0) hdZaehlTag ist eingebaut (gehoben, Test-Haken)")
check("const tag = hdZaehlTag(tvV2Handelstag(ende), fi); je[tag]" in fn("zielWdAuto"), "(0) zielWdAuto zählt je Zähl-Tag der Firma")

if not os.path.exists(JSC):
    check(False, "(1) jsc fehlt — Frontend-Teil nicht geprüft")
else:
    modul = html[html.index('<script type="module">') + len('<script type="module">'):]
    modul = modul[:modul.index("</script>")]
    js = "\n".join([
        "var window = {};",
        "let tradePlans = [];",
        fn("tvV2Handelstag"), fn("zielWdMin"), fn("hdZaehlTag"), fn("zielWdAuto"),
        "const aus = {};",
        "aus.faelle = " + json.dumps([[t, f, l] for t, f, l in FAELLE]) + ".map(([t, f, l]) => { const r = hdZaehlTag(t, f, l); return r === undefined ? null : r });",
        "const P = (id, ende, pl) => ({ masterAccountId: id, status: 'completed', masterPl: pl, endedAt: ende });",
        # Apex-Konto A1 und Tradeify-Konto T1 mit denselben Trades: 26.11. 06:41 CT und 27.11. 08:26 CT (Jacobs echte Endzeiten in UTC)
        "tradePlans = [P('A1', '2026-11-26T12:41:50.514Z', 1946.72), P('A1', '2026-11-27T14:26:58.428Z', 1840.22),",
        "              P('T1', '2026-11-26T12:41:50.514Z', 290), P('T1', '2026-11-27T14:26:58.428Z', 285)];",
        "const A1 = { id: 'A1', name: '100k PAAPEX1 → Winning Days', firm: 'Apex Trader', goalWdSeit: '2026-11-19T22:54:01Z', goalWdHandTage: [], goalWdKorrektur: 0 };",
        "const T1 = { id: 'T1', name: '150k FTDFY1 → Winning Days', firm: 'Tradeify', goalWdSeit: '2026-11-19T22:54:01Z', goalWdHandTage: [], goalWdKorrektur: 0 };",
        "const W = a => { const r = zielWdAuto(a); return [r.count, r.tage] };",
        "aus.apex = W(A1); aus.tradeify = W(T1);",
        "aus.apex_hand = W(Object.assign({}, A1, { id: 'leer', goalWdHandTage: ['2026-11-26', '2026-11-27'] }));",
        "aus.tradeify_hand = W(Object.assign({}, T1, { id: 'leer', goalWdHandTage: ['2026-11-26', '2026-11-27'] }));",
        # Jacob …0003 nach JA1: Plan 14ea7e24 Ende 26.11. 23:00:00.514 UTC (= 17:00 CT → CME-Tag 27.11.), Hand-Tage 23/24/25/27, Korrektur 0
        "tradePlans = [P('J3', '2026-11-23T02:20:52.370Z', 406.88), P('J3', '2026-11-24T07:32:52.636Z', 386.38), P('J3', '2026-11-25T13:29:07.520Z', 392.38),",
        "              P('J3', '2026-11-26T23:00:00.514Z', 1946.72), P('J3', '2026-11-27T14:26:58.428Z', 1840.22)];",
        "aus.jacob = W({ id: 'J3', name: '100k PAAPEX6708050000003 → Winning Days', firm: 'Apex Trader', goalWdSeit: '2026-11-19T22:54:01.979Z',",
        "               goalWdHandTage: ['2026-11-23', '2026-11-24', '2026-11-25', '2026-11-27'], goalWdKorrektur: 0 });",
        # derselbe Jacob mit dem ALTEN Trade-Ende 26.11. 12:41 UTC: HD1-F legt ihn trotzdem auf den 27.11. → ebenfalls 4/5
        "tradePlans[3] = P('J3', '2026-11-26T12:41:50.514Z', 1946.72);",
        "aus.jacob_alt = W({ id: 'J3', name: '100k PAAPEX6708050000003 → Winning Days', firm: 'Apex Trader', goalWdSeit: '2026-11-19T22:54:01.979Z',",
        "                   goalWdHandTage: ['2026-11-23', '2026-11-24', '2026-11-25', '2026-11-27'], goalWdKorrektur: 0 });",
        "print(JSON.stringify(aus));"])
    mod_test = "let ok = true, fehler = ''; try{ checkModuleSyntax(read(arguments[0])) }catch(e){ ok = false; fehler = String(e) } print(JSON.stringify({ ok, fehler }));"
    with tempfile.TemporaryDirectory() as tmp:
        p_mod, p_chk, p_js = (os.path.join(tmp, n) for n in ("modul.js", "check.js", "test.js"))
        open(p_mod, "w", encoding="utf-8").write(modul)
        open(p_chk, "w", encoding="utf-8").write(mod_test)
        open(p_js, "w", encoding="utf-8").write(js)
        r1 = subprocess.run([JSC, p_chk, "--", p_mod], capture_output=True, text=True, timeout=180)
        r2 = subprocess.run([JSC, p_js], capture_output=True, text=True, timeout=60)
    try:
        s1 = json.loads(r1.stdout.strip().splitlines()[-1])
    except Exception:
        s1 = {"ok": False, "fehler": (r1.stdout + r1.stderr)[-300:]}
    check(s1.get("ok") is True, "(1) prophos.html: Modul-Script besteht die Syntaxprüfung" + ("" if s1.get("ok") else f" — {s1.get('fehler')}"))
    try:
        aus = json.loads(r2.stdout.strip().splitlines()[-1])
    except Exception:
        aus = None
        check(False, "(2) jsc-Lauf: " + (r2.stdout + r2.stderr)[-600:])
    if aus:
        check(aus["faelle"] == SOLL, f"(2) hdZaehlTag: Apex 26.11.→27.11., sonst unverändert, Liste/Kette/Firmen-Regel → {aus['faelle']}")
        check(aus["apex"] == [1, ["2026-11-27"]], f"(3) Apex-Konto mit Trades am 26. + 27.11. = 1 Tag (3.786,94 am 27.11.) → {aus['apex']}")
        check(aus["tradeify"] == [2, ["2026-11-26", "2026-11-27"]], f"(3) Tradeify-Konto mit denselben Tagen = 2 Tage (bitgleich wie vor HD1-F) → {aus['tradeify']}")
        check(aus["apex_hand"] == [1, ["2026-11-27"]] and aus["tradeify_hand"] == [2, ["2026-11-26", "2026-11-27"]],
              f"(3) Hand-Haken am 26. + 27.11.: Apex 1 Tag, Tradeify 2 Tage → {aus['apex_hand']} / {aus['tradeify_hand']}")
        check(aus["jacob"] == [4, ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27"]], f"(4) Jacob · Apex …0003 (Ende verschoben, Korrektur 0) bleibt 4/5 → {aus['jacob']}")
        check(aus["jacob_alt"] == aus["jacob"], f"(4) … mit altem Trade-Ende ebenfalls 4/5 (HD1-F legt 26.11. auf 27.11.) → {aus['jacob_alt']}")

    # (5) Gleichstand mit dem Backend, falls hd_zaehl_tag im selben Baum steht (HD1 von S1)
    app = open(os.path.join(WURZEL, "app.py"), encoding="utf-8").read()
    if "def hd_zaehl_tag(" not in app:
        print("ℹ (5) app.py ohne hd_zaehl_tag (HD1-Backend noch nicht in diesem Baum) — Gleichstand nicht geprüft")
    elif aus:
        i = app.index("HD_SITZUNGEN_ZUSAMMEN = (")
        j = app.index("\ndef _zaehl_handelstag(", i)
        ns = {}
        exec(app[i:j], ns)
        py = [ns["hd_zaehl_tag"](t, f, l) for t, f, l in FAELLE]
        check(py == aus["faelle"], f"(5) hdZaehlTag (Tab) = hd_zaehl_tag (Railway) in {len(py)} Fällen {[(a, b) for a, b in zip(aus['faelle'], py) if a != b]}")

print()
print("ALLE GRÜN" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
