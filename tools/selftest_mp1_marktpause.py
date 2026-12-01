#!/usr/bin/env python3
"""Selbsttest MP1 MARKTPAUSE — KEIN GEPLANTER START, KEIN START MIT HEDGE (Finn 01.12.2026).
Vorfall 30.11.2026: Marco Apex …6850100000005 → Funded, Funded-Planer-Lauf 20:00:37 UTC würfelte den Start auf 22:56:49 UTC (02:56 Dubai) in die
tägliche Marktpause, Fusion-Gegenhedge „retcode 10018 Market closed“, Trade 3 h 45 min ohne Hedge, −1.601,20 $.

Aufruf:  python3 tools/selftest_mp1_marktpause.py
Ohne Netz. Geprüft: (0) app.py kompiliert; (1) mp1_marktpause Winter/Sommer mit beiden Puffern, exakte Vorfall-Zeit, Wochenende, fail-closed;
(2) mp1_frei_ab / mp1_minute_gesperrt; (3) fdp_zeiten mit dem Prädikat aus fdp_planen — der Vorfall-Lauf bekommt keinen Slot mehr, der Lauf
für den neuen Tag startet frühestens 03:05 Dubai; (4) fdp_start_verteilen (Bestätigen) rückt „jetzt + Vorlauf“ hinter die Pause; (5) Trade 2
des Pumps nie in der Pause; (6) Challenge-Planer: Verteilen und Nachholen meiden 00:00–00:05 dt; (7) PC-Tab (prophos.html, über macOS-jsc):
Modul-Syntax, marktPauseHedge = dieselbe Regel wie app.py, cfdIndexPauseZiel schiebt hinter die Spanne, Riegel stehen im Start-Takt."""
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
APP = os.path.join(os.path.dirname(HIER), "app.py")
HTML = os.path.join(os.path.dirname(HIER), "prophos.html")
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
SRC = open(APP, encoding="utf-8").read()
FEHLER = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        FEHLER.append(text)


def block(name):
    i = SRC.index(f"\ndef {name}(") + 1
    return SRC[i:SRC.find("\n\n\n", i)]


def konst(name):
    return re.search(rf"^{name} = .*$", SRC, re.M).group(0)


u = lambda s: datetime.fromisoformat(s).replace(tzinfo=timezone.utc)   # noqa: E731

# (0) Syntax von app.py (py_compile direkt verweigert der Hook)
try:
    compile(SRC, "app.py", "exec")
    check(True, "(0) app.py kompiliert")
except SyntaxError as e:
    check(False, f"(0) app.py kompiliert — {e}")

ns = {"re": re, "random": random, "datetime": datetime, "timezone": timezone, "timedelta": timedelta}
exec("\n".join(konst(k) for k in ("AP_TZ_TAG", "MP1_TZ", "MP1_VOR_SCHLUSS_MIN", "MP1_NACH_OEFFNUNG_MIN", "FDP_BESTAETIGEN_VORLAUF_S", "FDP_BESTAETIGEN_STREU_S",
                                  "FDP_BESTAETIGEN_SCHRITT_S", "FDP_PUMP_TZ", "FDP_PUMP_TAG_AB_H")) + "\n"
     + "\n\n".join(block(n) for n in ("_ap_tz", "_cme_handelstag", "mp1_marktpause", "mp1_frei_ab", "mp1_minute_gesperrt", "fdp_zeiten", "fdp_start_verteilen",
                                      "_wd_num", "_fdp_pump_spanne", "fdp_pump_t2_start", "fdp_pump_t2_platz")), ns)
P, FREI, MIN = ns["mp1_marktpause"], ns["mp1_frei_ab"], ns["mp1_minute_gesperrt"]

# (1) Prädikat
check(ns["MP1_VOR_SCHLUSS_MIN"] == 5 and ns["MP1_NACH_OEFFNUNG_MIN"] == 5 and ns["MP1_TZ"] == "America/New_York", "(1) Puffer 5/5 min, Zone America/New_York")
check(P(u("2026-11-30T22:56:49")), "(1) Vorfall 30.11.2026 22:56:49 UTC (02:56 Dubai) ist gesperrt")
check(P(u("2026-11-30T22:12:52")) and P(u("2026-11-10T22:44:27")), "(1) die beiden anderen Fälle (30.11. 22:12 UTC, 10.11. 22:44 UTC) sind gesperrt")
# Winter (EST = UTC−5): Pause 22:00–23:00 UTC, gesperrt 21:55–23:05 UTC
check(not P(u("2026-12-01T21:54:59")) and P(u("2026-12-01T21:55:00")), "(1) Winter: bis 21:54:59 UTC frei, ab 21:55:00 UTC (16:55 New York) gesperrt")
check(P(u("2026-12-01T22:00:00")) and P(u("2026-12-01T22:59:59")) and P(u("2026-12-01T23:04:59")), "(1) Winter: Pause und die 5 min nach der Öffnung gesperrt")
check(not P(u("2026-12-01T23:05:00")) and not P(u("2026-12-01T12:00:00")), "(1) Winter: ab 23:05:00 UTC (18:05 New York) wieder frei, mittags frei")
# Sommer (EDT = UTC−4): Pause 21:00–22:00 UTC, gesperrt 20:55–22:05 UTC
check(not P(u("2026-07-01T20:54:59")) and P(u("2026-07-01T20:55:00")) and P(u("2026-07-01T21:30:00")) and P(u("2026-07-01T22:04:59")), "(1) Sommer: 20:55–22:05 UTC gesperrt")
check(not P(u("2026-07-01T22:05:00")) and not P(u("2026-07-01T22:56:49")), "(1) Sommer: ab 22:05 UTC frei — die Winter-Stunde ist dann offen")
check(P(u("2026-10-28T20:56:00")) and not P(u("2026-10-28T22:10:00")), "(1) Woche vor der US-Umstellung (28.10., Berlin schon Winter): New York zählt — 20:56 UTC gesperrt")
# Wochenende: Fr 16:55 New York bis So 18:05 New York
check(not P(u("2026-12-04T21:54:00")) and P(u("2026-12-04T21:55:00")) and P(u("2026-12-04T23:30:00")), "(1) Freitag ab 16:55 New York gesperrt, auch nach 18:05")
check(P(u("2026-12-05T12:00:00")) and P(u("2026-12-06T12:00:00")) and P(u("2026-12-06T23:04:59")), "(1) Samstag und Sonntag bis 18:05 New York gesperrt")
check(not P(u("2026-12-06T23:05:00")), "(1) Sonntag ab 18:05 New York (23:05 UTC) frei")
check(P(u("2026-12-01T22:30:00").timestamp()) and not P(u("2026-12-01T12:00:00").timestamp()), "(1) Unix-Sekunden wie aware datetime")
check(P("kaputt") is True and P(None) is True, "(1) nicht rechenbar → gesperrt (fail-closed)")
check(P(u("2026-12-01T22:30:00"), vor_min=0, nach_min=0) and not P(u("2026-12-01T23:00:00"), vor_min=0, nach_min=0) and not P(u("2026-12-01T21:59:59"), vor_min=0, nach_min=0),
      "(1) ohne Puffer: genau 17:00–18:00 New York")

# (2) frei ab / Minute des Tages
check(FREI(u("2026-12-01T12:00:00")) == u("2026-12-01T12:00:00"), "(2) frei ab: offener Markt → unverändert")
check(FREI(u("2026-11-30T22:56:49")) == u("2026-11-30T23:05:00"), "(2) frei ab: Vorfall-Zeit → 23:05 UTC (03:05 Dubai)")
check(FREI(u("2026-12-04T22:10:00")) == u("2026-12-06T23:05:00"), "(2) frei ab: Freitagabend → Sonntag 18:05 New York")
ber, dub = ns["_ap_tz"]("Europe/Berlin"), ns["_ap_tz"]("Asia/Dubai")
d = datetime(2026, 12, 1).date()
zu, ab = MIN(d, 2.0)
check(zu and abs(ab - 5.0) < 1e-6, f"(2) Minute 00:02 dt am 01.12. gesperrt, frei ab Minute 5 ({ab})")
check(MIN(d, 5.0) == (False, None) and MIN(d, 600.0) == (False, None), "(2) Minute 00:05 dt und 10:00 dt frei")
check(MIN(d, 176.8, dub)[0] and abs(MIN(d, 176.8, dub)[1] - 185.0) < 1e-6, "(2) Dubai-Minute 02:56 gesperrt, frei ab 03:05 Dubai")
check(MIN(datetime(2026, 7, 1).date(), 2.0)[0] and not MIN(datetime(2026, 7, 1).date(), 6.0)[0], "(2) Sommer: 00:00–00:05 dt gesperrt (Öffnung 18:00 New York = 00:00 dt)")

# (3) Funded-Planer: dasselbe Prädikat wie fdp_planen (im_tag) — erst prüfen, dass es dort wirklich so steht
i_fp = SRC.index("\ndef fdp_planen(")
fp_src = SRC[i_fp:SRC.index("\ndef fdp_pump_t2_platz(")]
m_tag = re.search(r"im_tag = lambda m: \((.*?)\)   # noqa: E731\n", fp_src, re.S)
check(bool(m_tag) and "not mp1_marktpause(" in m_tag.group(1) and "_cme_handelstag(" in m_tag.group(1), "(3) fdp_planen: im_tag = CME-Tag UND nicht mp1_marktpause")
check(fp_src.count("erlaubt=im_tag") == 2, "(3) fdp_planen: beide fdp_zeiten-Aufrufe (Pump Trade 1, übrige) nehmen im_tag")
mitternacht = datetime(2026, 12, 1, tzinfo=dub)      # Lauf 30.11. 20:00:37 UTC = 01.12. 00:00 Dubai, Fenster 02:00–20:00 Dubai
bauen = lambda cme, ns_=ns: eval("lambda m: (" + m_tag.group(1) + ")", dict(ns_, mitternacht=mitternacht, cme_heute=cme))   # noqa: E731
alt = lambda cme: (lambda m: ns["_cme_handelstag"]((mitternacht + timedelta(minutes=m)).astimezone(timezone.utc).isoformat()) == cme)   # noqa: E731
Z = ns["fdp_zeiten"]
kand = [("u1", "k1", "ht|apex"), ("u2", "k2", "ht|apex")]
vor, _r = Z(kand, {}, {}, 120.0, 1200.0, 5, 15, random.Random(1), erlaubt=alt("2026-11-30"))
check(len(vor) == 2 and all(120 <= m < 180 for m in vor.values()), f"(3) VORHER (nur CME-Tag): Plan-Tag 30.11. → beide Starts 02:00–03:00 Dubai, mitten in der Pause {sorted(vor.values())}")
nach, rest = Z(kand, {}, {}, 120.0, 1200.0, 5, 15, random.Random(1), erlaubt=bauen("2026-11-30"))
check(nach == {} and sorted(rest) == ["k1", "k2"], "(3) JETZT: Plan-Tag 30.11. → kein Slot (Grund „kein freier Slot“), nichts in der Pause")
ok_alle = True
for seed in range(300):
    m_, r_ = Z(kand, {}, {}, 120.0, 1200.0, 5, 15, random.Random(seed), erlaubt=bauen("2026-12-01"))
    ok_alle = ok_alle and not r_ and all(185.0 <= x <= 1200.0 for x in m_.values()) and abs(m_["k1"] - m_["k2"]) >= 15
check(ok_alle, "(3) Plan-Tag 01.12. (nach dem Nachtlauf), 300 Seeds: alle Starts ab 03:05 Dubai, Firmen-Abstand 15 min gehalten")
ok_eng = True
for seed in range(200):   # enges Fenster 02:30–03:20 Dubai: der Start rückt hinter die Pause statt wegzufallen
    m_, r_ = Z([("u1", "k1", "ht|apex")], {}, {}, 150.0, 200.0, 5, 15, random.Random(seed), erlaubt=bauen("2026-12-01"))
    ok_eng = ok_eng and not r_ and 185.0 <= m_["k1"] <= 200.0
check(ok_eng, "(3) Fenster 02:30–03:20 Dubai, 200 Seeds: Start liegt immer in 03:05–03:20 (hinter der Pause, nicht verworfen)")

# (4) Bestätigen: jetzt + Vorlauf in der Pause → dahinter; Abstände bleiben
i_e = SRC.index("\ndef _fdp_eingriff(")
e_src = SRC[i_e:SRC.find("\n\n\n", i_e)]
check("erlaubt=lambda x: not mp1_marktpause(x))" in e_src and "kein Start außerhalb der Marktpause gefunden" in e_src, "(4) _fdp_eingriff übergibt das Prädikat und lässt None als Vorschlag stehen")
V = ns["fdp_start_verteilen"]
erl = lambda x: not P(x)   # noqa: E731
ok_v = True
for seed in range(200):
    jetzt = u("2026-11-30T22:10:00")
    st = V([{"id": "a", "fp_start": "2026-11-30T22:56:49+00:00", "firma": "ht|apex", "user_id": "u1"},
            {"id": "b", "fp_start": None, "firma": "ht|apex", "user_id": "u2"}], [], jetzt, 900, 300, rnd=random.Random(seed), erlaubt=erl)
    ta, tb = (datetime.fromisoformat(st[k]) for k in ("a", "b"))
    ok_v = ok_v and ta >= u("2026-11-30T23:05:00") and tb >= u("2026-11-30T23:05:00") and abs((ta - tb).total_seconds()) >= 900 and ta < u("2026-12-01T03:00:00")
check(ok_v, "(4) Bestätigen 22:10 UTC, 200 Seeds: Vorschlag 22:56 und „jetzt + 2 min“ landen ≥ 23:05 UTC, 15 min Firmen-Abstand")
st = V([{"id": "a", "fp_start": "2026-12-01T10:00:00+00:00", "firma": "f", "user_id": "u1"}], [], u("2026-12-01T08:00:00"), 900, 300, rnd=random.Random(1), erlaubt=erl)
check(st["a"] == "2026-12-01T10:00:00+00:00", "(4) Vorschlag bei offenem Markt bleibt unverändert")

# (5) Pump Trade 2: t2_bis liegt am selben Dubai-Tag (spätestens 23:59 Dubai = 19:59 UTC) — die Pause (frühestens 20:55 UTC) ist so nie erreichbar;
# der Riegel in fdp_pump_t2_platz ist das Netz, falls die Fenster-Logik sich ändert: gesperrte Würfe werden verworfen
T2 = ns["fdp_pump_t2_platz"]
jg = {"t2_abstand_min": [2, 5], "t2_bis": "23:59", "t2_min_fenster_min": 10}
ok_t2 = all((lambda s_: s_ is not None and not P(s_))(T2(jg, u("2026-07-01T16:30:00"), [], random.Random(seed))) for seed in range(300))
check(ok_t2, "(5) Trade 2 bis 23:59 Dubai, 300 Seeds: immer ein Start, nie in der gesperrten Spanne")
check(T2(jg, u("2026-07-01T20:30:00"), [], random.Random(1)) is None, "(5) Ende vor 03:00 Dubai: weiter „Tag zu“ (kein Trade 2)")
ns_zu = dict(ns, mp1_marktpause=lambda s_: True)
exec(block("fdp_pump_t2_start") + "\n\n" + block("fdp_pump_t2_platz"), ns_zu)
check(ns_zu["fdp_pump_t2_platz"](jg, u("2026-07-01T16:30:00"), [], random.Random(1)) is None, "(5) fdp_pump_t2_platz verwirft jeden Wurf, den mp1_marktpause sperrt")
ns_ohne = {k: v for k, v in ns.items() if k != "mp1_marktpause"}
exec(block("fdp_pump_t2_start") + "\n\n" + block("fdp_pump_t2_platz"), ns_ohne)
check(ns_ohne["fdp_pump_t2_platz"](jg, u("2026-07-01T16:30:00"), [], random.Random(1)) is not None, "(5) Einzel-Lader ohne mp1_marktpause (andere Selbsttests) laufen weiter")

# (6) Challenge-Planer: Verteilen und Nachholen
import selftest_auto_delta as sd  # noqa: E402
a = sd.lade()
teile = []
for k in ("AP_START_HAND_VORLAUF_MIN", "AP_VERTEIL_GEGEN_MIN", "AP_GEGEN_FIRMA_MIN", "AP_NACHHOL_VORLAUF_MIN", "AP_ABSTAND_ID_MIN", "AP_ABSTAND_ID_FIRMA_MIN",
          "AP_FIRMA_ABSTAND_MIN", "AP_START_BIS_STANDARD", "MP1_TZ", "MP1_VOR_SCHLUSS_MIN", "MP1_NACH_OEFFNUNG_MIN"):
    if k not in a:
        teile.append(konst(k))
for fn in ("_ap_tz", "ap_zeiten_heute", "ap_start_bis", "ap_start_hand_pruefen", "_ap_gegen_firma", "ap_nachhol_minute", "_ap_zeiten_verteilen_einmal",
           "mp1_marktpause", "mp1_frei_ab", "mp1_minute_gesperrt"):
    if fn not in a or fn.startswith("mp1_"):
        teile.append(block(fn))
exec("\n".join(teile), a)
E = a["_ap_zeiten_verteilen_einmal"]
zeiten = {"fenster": [["00:00", "00:20", 100]], "start_bis": "16:30", "_tag": "2026-12-01", "abstand_id_min": 3}
tr = [{"key": f"t{i}", "user": f"u{i}", "firma": "x", "dauer_min": 2} for i in range(3)]
ok_e, n_e = True, 0
for seed in range(300):
    m_ = E(tr, zeiten, random.Random(seed))
    n_e += len(m_)
    ok_e = ok_e and len(m_) == 3 and all(5 <= x <= 19 for x in m_.values())
check(ok_e and n_e == 900, "(6) Verteilen, Fenster 00:00–00:20 dt, 300 Seeds: alle 3 Tranchen platziert, keine vor 00:05 dt")
a_alt = dict(a)
a_alt.pop("mp1_minute_gesperrt")
exec(block("_ap_zeiten_verteilen_einmal"), a_alt)
frueh = sum(1 for seed in range(300) for x in a_alt["_ap_zeiten_verteilen_einmal"](tr, zeiten, random.Random(seed)).values() if x < 5)
check(frueh > 0, f"(6) Gegenprobe ohne die Sperre: dieselben Würfe legen Starts vor 00:05 dt ({frueh}×) — die Sperre ist der Unterschied")
N = a["ap_nachhol_minute"]
ok_n = True
for seed in range(200):
    m_, f_ = N({"plan_id": "p", "user_id": "u1", "firma": "tradeify", "richtung": "buy"}, [], [], {}, -4.0, {"start_bis": "16:30", "_tag": "2026-12-01"},
               rnd=random.Random(seed))
    ok_n = ok_n and f_ is None and 5.0 <= m_ < 8.0
check(ok_n, "(6) Nachholen kurz vor 00:00 dt (jetzt + 2–4 min fiele in 23:58–00:00): Start rückt auf 00:05–00:07 dt, 200 Seeds")
m_, f_ = N({"plan_id": "p", "user_id": "u1", "firma": "tradeify", "richtung": "buy"}, [], [], {}, 300.0, {"start_bis": "16:30", "_tag": "2026-12-01"}, rnd=random.Random(1))
check(f_ is None and 302.0 <= m_ <= 304.5, "(6) Nachholen tagsüber unverändert: jetzt + 2–4 min")
m_, f_ = N({"plan_id": "p", "user_id": "u1", "firma": "tradeify", "richtung": "buy"}, [], [], {}, 0.0, {"start_bis": "00:04", "_tag": "2026-12-01"}, rnd=random.Random(1))
check(m_ is None and "kein regelkonformer Start mehr bis" in str(f_), "(6) reicht das Fenster nicht hinter die Pause: Klartext „kein regelkonformer Start mehr bis …“")

# (7) PC-Tab
html = open(HTML, encoding="utf-8").read()
i_t = html.index("async function tpStartUmTick(){")
tick = html[i_t:html.index("\n  }\n", html.index("const { data, error: eClaim } = await suClaimSetzen(", i_t))]
i_mp, i_claim, i_vor = tick.find("mpHedgePlan(plan) && verspaetet <= fenster && await cfdIndexPauseVerschieben(plan, true)"), tick.find("const { data, error: eClaim }"), tick.find("if(vorcheckNoetig(plan)){")
check(0 < i_mp < i_vor < i_claim, "(7) tpStartUmTick: Marktpause-Riegel für Hedge-Pläne steht vor Slave-Vorprüfung und Claim")
check("if(cfdIndexRoute(plan)){" in tick and "if(verspaetet <= fenster && await cfdIndexPauseVerschieben(plan)) return" in tick, "(7) der CFD-Riegel R4b steht unverändert daneben")
i_fa = html.index("async function faVorStart(plan){")
fa = html[i_fa:html.index("window._faVorStart", i_fa)]
check("if(!plan.startUmGestartetAt && mpHedgePlan(plan) && marktPauseHedge()){" in fa and fa.index("cmeWochenende()") < fa.index("marktPauseHedge()"), "(7) faVorStart: Hand-/Fern-Start mit Hedge in der Marktpause abgelehnt, Wochenend-Riegel bleibt davor")
if not os.path.exists(JSC):
    check(False, "(7) jsc fehlt — Frontend-Teil nicht geprüft")
else:
    def schnitt(anfang, ende):
        i = html.index(anfang)
        return html[i:html.index(ende, i) + len(ende)]
    modul = html[html.index('<script type="module">') + len('<script type="module">'):]
    modul = modul[:modul.index("</script>")]
    js = "\n".join([
        "var window = {};",
        schnitt("  function cmeMarktOffen(ms){", "  window._cmeMarktOffen = cmeMarktOffen"),
        schnitt("  const MP1_VOR_SCHLUSS_MIN = 5", "  window._marktPauseHedge = marktPauseHedge"),
        schnitt("  const CFD_PAUSE_PUFFER_MS = 15 * 60000", "  window._cfdIndexPauseZiel = cfdIndexPauseZiel"),
        "const T = s => Date.parse(s + 'Z'); const aus = {};",
        "aus.zeiten = " + json.dumps(["2026-11-30T22:56:49", "2026-12-01T21:54:59", "2026-12-01T21:55:00", "2026-12-01T22:30:00", "2026-12-01T23:04:59", "2026-12-01T23:05:00",
                                      "2026-07-01T20:54:59", "2026-07-01T20:55:00", "2026-07-01T22:04:59", "2026-07-01T22:05:00", "2026-12-04T21:54:00", "2026-12-04T21:55:00",
                                      "2026-12-05T12:00:00", "2026-12-06T23:04:59", "2026-12-06T23:05:00", "2026-10-28T20:56:00"]) + ".map(s => [s, marktPauseHedge(T(s))]);",
        "const offen = ms => !marktPauseHedge(ms);",
        "aus.ziel0 = cfdIndexPauseZiel(T('2026-11-30T22:56:49'), null, 0, offen);",
        "aus.ziel1 = cfdIndexPauseZiel(T('2026-11-30T22:56:49'), null, 0.999, offen);",
        "aus.frei = cfdIndexPauseZiel(T('2026-12-01T12:00:00'), null, 0, offen);",
        "aus.ende = cfdIndexPauseZiel(T('2026-11-30T22:56:49'), T('2026-11-30T23:00:00'), 0, offen);",
        "aus.cfd = cfdIndexPauseZiel(T('2026-11-30T22:56:49'), null, 0);",
        "aus.hedge = [mpHedgePlan({route:'tvv2', orbitV3:true}), mpHedgePlan({route:'tsv2', hedgeEur:27.6}), mpHedgePlan({route:'tvv2', hedgeEur:0}), mpHedgePlan({route:'mt5', hedgeEur:500}), mpHedgePlan(null)];",
        "print(JSON.stringify(aus));"])
    mod_test = "let ok = true, fehler = ''; try{ checkModuleSyntax(read(arguments[0])) }catch(e){ ok = false; fehler = String(e) } print(JSON.stringify({ ok, fehler }));"
    with tempfile.TemporaryDirectory() as tmp:
        p_mod, p_chk, p_js = (os.path.join(tmp, n) for n in ("modul.js", "check.js", "test.js"))
        open(p_mod, "w", encoding="utf-8").write(modul)
        open(p_chk, "w", encoding="utf-8").write(mod_test)
        open(p_js, "w", encoding="utf-8").write(js)
        r1 = subprocess.run([JSC, p_chk, "--", p_mod], capture_output=True, text=True, timeout=120)
        r2 = subprocess.run([JSC, p_js], capture_output=True, text=True, timeout=60)
    try:
        s1 = json.loads(r1.stdout.strip().splitlines()[-1])
    except Exception:
        s1 = {"ok": False, "fehler": (r1.stdout + r1.stderr)[-300:]}
    check(s1.get("ok") is True, "(7) prophos.html: das Modul-Script besteht die Syntaxprüfung (jsc checkModuleSyntax)" + ("" if s1.get("ok") else f" — {s1.get('fehler')}"))
    try:
        aus = json.loads(r2.stdout.strip().splitlines()[-1])
    except Exception:
        aus = None
        check(False, "(7) jsc-Lauf: " + (r2.stdout + r2.stderr)[-400:])
    if aus:
        gleich = [(s, js_, P(u(s))) for s, js_ in aus["zeiten"] if js_ != P(u(s))]
        check(not gleich and len(aus["zeiten"]) == 16, f"(7) marktPauseHedge = mp1_marktpause an 16 Grenzzeiten (Winter, Sommer, Wochenende, Vorfall) {gleich}")
        z0, z1 = aus["ziel0"], aus["ziel1"]
        t0 = u("2026-11-30T23:05:00").timestamp() * 1000
        check(z0 and z0.get("ziel") == t0 and z0.get("frei") == t0, "(7) Start 22:56:49 UTC mit Hedge → verschoben auf 23:05 UTC (03:05 Dubai)")
        check(z1 and t0 < z1.get("ziel") < t0 + 3 * 60000, "(7) … plus 0–3 min Zufall (Jitter-Regel)")
        check(aus["frei"] is None, "(7) offener Markt → keine Verschiebung")
        check(aus["ende"] and aus["ende"].get("aufgeben") is True, "(7) Startfenster endet vor der Öffnung → aufgeben mit Grund (wie R4b)")
        check(aus["cfd"] and aus["cfd"].get("ziel") == u("2026-11-30T23:15:00").timestamp() * 1000, "(7) CFD-Weg ohne eigene Regel unverändert: Pause-Ende + 15 min")
        check(aus["hedge"] == [True, True, False, False, False], "(7) mpHedgePlan: Orbit/Nova bzw. Puls-V2 mit Hedge-Betrag; ohne Hedge und Echo (eigener Riegel R4b) nicht")

# (8) MP2 (Finn 02.12.2026): die drei Nebenwege, die start_um ohne die Regel schrieben — Fehlstart-Doktor (fd_nachplanen), „Neu starten“
# (_ap_neu_starten) und Hedge-Freigabe (hedge_freigabe_start, auch im Lots-OK-Weg) — legen einen Start in der Spanne dahinter, mit Streuung.
exec("\n".join(konst(k) for k in ("HEDGE_FREIGABE_START_S", "HEDGE_FREIGABE_MAX_H")) + "\n\n" + "\n\n".join(block(n) for n in ("mp2_hinter_pause", "hedge_freigabe_start")), ns)
H = ns["mp2_hinter_pause"]
check(H(u("2026-12-01T12:00:00"), 99) == u("2026-12-01T12:00:00"), "(8) mp2_hinter_pause: freie Zeit bleibt (keine Streuung dazu)")
check(H(u("2026-11-30T22:56:49"), 42) == u("2026-11-30T23:05:42"), "(8) mp2_hinter_pause: Vorfall-Zeit → 23:05 UTC + Streuung 42 s")
check(H("kaputt") is None, "(8) mp2_hinter_pause: nicht rechenbar → None (fail-closed)")
# Hedge-Freigabe: Mo 30.11. 16:57 New York (21:57 UTC), Start 21:50 UTC überfällig, gleicher CME-Tag → früher jetzt + 3–6 min = mitten in der Spanne
HF = ns["hedge_freigabe_start"]
# MP2b (Prüfer-Stopp zu d26e4227): hinter 18:00 New York beginnt der nächste CME-Handelstag → dann NICHT verschieben, sondern stehen lassen
ok_mp2 = True
for s in range(40):
    st, g = HF("2026-11-30T21:50:00+00:00", u("2026-11-30T21:57:00"), random.Random(s), {"auto_bestaetigt_at": "x"})
    ok_mp2 &= st is None and "anderer Handelstag" in str(g)
check(ok_mp2, "(8) hedge_freigabe_start: Freigabe 16:57 New York → 18:05 läge am nächsten CME-Tag → kein Neustart, Grund „anderer Handelstag“ (nie in der Pause)")
# Freigabe 18:01 New York (Mo 23:01 UTC, CME-Tag 01.12.), Start 18:00:30 überfällig → jetzt + 3–6 min trifft teils 18:04 → hinter 18:05, gleicher Tag
ok_mp2, n_mp2 = True, 0
for s in range(40):
    st, g = HF("2026-11-30T23:00:30+00:00", u("2026-11-30T23:01:00"), random.Random(s), {"auto_bestaetigt_at": "x"})
    t = datetime.fromisoformat(st) if st else None
    ok_mp2 &= bool(t) and not P(t) and u("2026-11-30T23:05:00") <= t <= u("2026-11-30T23:08:00") and g is None and ns["_cme_handelstag"](st) == "2026-12-01"
    n_mp2 += bool(t) and t < u("2026-11-30T23:06:00")
check(ok_mp2 and n_mp2 > 0, "(8) hedge_freigabe_start: Freigabe 18:01 New York → Start 18:05–18:08 (gleicher CME-Tag), nie in der Spanne")
st, g = HF("2026-12-01T12:00:00+00:00", u("2026-12-01T12:05:00"), random.Random(1), {"auto_bestaetigt_at": "x"})
check(st and u("2026-12-01T12:08:00") <= datetime.fromisoformat(st) <= u("2026-12-01T12:11:00"), "(8) hedge_freigabe_start: offener Markt unverändert jetzt + 3–6 min")
st, g = HF("2026-12-04T21:50:00+00:00", u("2026-12-04T21:57:00"), random.Random(1), {"auto_bestaetigt_at": "x"})
check(st is None and g and "Wochenende" in g, "(8) hedge_freigabe_start: Freitag 16:57 New York → kein Start am Sonntagabend, Grund genannt")

# Fehlstart-Doktor: echter fd_nachplanen-Block mit Stub-DB
class _FakeDt(datetime):
    JETZT = None

    @classmethod
    def now(cls, tz=None):
        return cls.JETZT


GESCHRIEBEN = []
ns_fd = dict(ns, fd_nachplan_urteil=lambda p, j: (True, ""), fd_nachplan_riegel=lambda p, j: "", SUPABASE_URL="x", _sb_headers=lambda: {},
             _sb_anfrage=lambda *a, **k: None, _ap_ts=lambda r: datetime.fromisoformat(str(r).replace("Z", "+00:00")) if r else None,
             sb_update=lambda tab, f, w: GESCHRIEBEN.append(w) or [{"id": "p-1"}])
ANDERE = []
ALT_START = [None]   # start_um des Plans, den der Doktor nachplant
ns_fd["sb_select"] = lambda tab, q: ([{"id": "p-1", "user_id": "u-1", "status": "planned", "updated_at": "z", "start_um_gestartet_at": None, "start_um": ALT_START[0]}]
                                     if q.get("id") == "eq.p-1" else ANDERE)
exec(block("fd_nachplanen"), ns_fd)
ok_fd = True
for s in range(40):
    GESCHRIEBEN.clear()
    ALT_START[0] = "2026-11-30T21:20:00+00:00"   # Plan vom CME-Tag 30.11.
    txt = ns_fd["fd_nachplanen"]("p-1", u("2026-11-30T21:45:00"), random.Random(s))   # 16:45 New York + 15–30 min = 17:00–17:15 → Pause → läge am 01.12.
    ok_fd &= not GESCHRIEBEN and "anderer Handelstag" in str(txt)
check(ok_fd, "(8) fd_nachplanen: Doktor 16:45 New York → 18:05+ läge am nächsten CME-Tag → nicht nachgeplant, nichts geschrieben, Grund genannt")
ok_fd, n_fd = True, 0
for s in range(40):
    GESCHRIEBEN.clear()
    ALT_START[0] = "2026-11-30T23:00:00+00:00"   # Plan vom CME-Tag 01.12. (18:00 New York)
    txt = ns_fd["fd_nachplanen"]("p-1", u("2026-11-30T22:46:00"), random.Random(s))   # + 15–30 min = 18:01–18:16 New York → teils in 18:00–18:05
    t = datetime.fromisoformat(GESCHRIEBEN[-1]["start_um"]) if GESCHRIEBEN else None
    ok_fd &= bool(t) and not P(t) and u("2026-11-30T23:05:00") <= t <= u("2026-11-30T23:20:00") and str(txt).startswith("nachgeplant auf 03:")
    n_fd += bool(t) and t > u("2026-11-30T23:06:00")
check(ok_fd and n_fd > 20, "(8) fd_nachplanen: Doktor 17:46 New York, Plan vom selben CME-Tag → Start 18:05–18:20 New York statt in der Spanne, gestreut")
# MP2c (Prüfer-Stopp zu 9738bab6): Tageswechsel auch OHNE Verschieben → abgelehnt
ok_fd = True
for s in range(40):
    GESCHRIEBEN.clear()
    ALT_START[0] = "2026-11-30T22:57:00+00:00"   # Plan 17:57 New York = CME-Tag 30.11.
    txt = ns_fd["fd_nachplanen"]("p-1", u("2026-11-30T23:00:30"), random.Random(s))   # Doktor 18:00:30 New York → 18:15+ = CME-Tag 01.12., nicht in der Pause
    ok_fd &= not GESCHRIEBEN and "anderer Handelstag" in str(txt)
check(ok_fd, "(8) fd_nachplanen: Doktor 18:00+ New York auf Plan vom Tag D → 18:15+ läge am Tag D+1 (ohne Verschieben) → abgelehnt")
ok_fd = True
for s in range(40):
    GESCHRIEBEN.clear()
    ALT_START[0] = "2026-11-30T22:30:00+00:00"   # Plan 17:30 New York = CME-Tag 30.11.
    txt = ns_fd["fd_nachplanen"]("p-1", u("2026-11-30T22:40:00"), random.Random(s))   # Doktor 17:40 → 17:55–18:10 (verschoben oder nicht) → Tag D+1
    ok_fd &= not GESCHRIEBEN and "anderer Handelstag" in str(txt)
check(ok_fd, "(8) fd_nachplanen: Doktor 17:40 New York → 17:55–18:10 läge immer am Tag D+1 → abgelehnt, nichts geschrieben")
GESCHRIEBEN.clear()
ALT_START[0] = "2026-11-30T23:00:00+00:00"
ANDERE[:] = [{"start_um": "2026-11-30T23:03:00+00:00"}]   # anderer Start der ID: Schritt +5–8 min, Ergebnis nie in der Spanne
txt = ns_fd["fd_nachplanen"]("p-1", u("2026-11-30T22:46:00"), random.Random(7))
t = datetime.fromisoformat(GESCHRIEBEN[-1]["start_um"]) if GESCHRIEBEN else None
check(t is not None and not P(t), f"(8) fd_nachplanen: auch nach dem 5-min-Abstandsschritt nie in der Spanne ({t})")
ANDERE[:] = []
ALT_START[0] = None
GESCHRIEBEN.clear()
txt = ns_fd["fd_nachplanen"]("p-1", u("2026-12-04T21:45:00"), random.Random(1))
check(not GESCHRIEBEN and "Wochenende" in str(txt), "(8) fd_nachplanen: Freitag 16:45 New York → nicht nachgeplant (Markt-Wochenende), nichts geschrieben")
GESCHRIEBEN.clear()
txt = ns_fd["fd_nachplanen"]("p-1", u("2026-12-01T12:00:00"), random.Random(1))
t = datetime.fromisoformat(GESCHRIEBEN[-1]["start_um"]) if GESCHRIEBEN else None
check(t and u("2026-12-01T12:15:00") <= t <= u("2026-12-01T12:30:00"), "(8) fd_nachplanen: offener Markt unverändert jetzt + 15–30 min")

# „Neu starten“: echter _ap_neu_starten-Block mit Stub-DB und fester Uhr
ns_ap = dict(ns_fd, datetime=_FakeDt, jsonify=lambda d: d, _ap_pc_aus_text=lambda u_: "", ap_plan_verfallen=lambda p, m: False,
             _ap_plan_nicht_geplant_msg=lambda pid: "weg", _sb_pruefen=lambda r: None)
ns_ap["sb_select"] = lambda tab, q: [{"id": "p-1", "user_id": "u-1", "status": "planned", "auto_plan": True}]
ns_ap["sb_update"] = lambda tab, f, w: GESCHRIEBEN.append(w) or [{"id": "p-1", "mt5_baseline": {}}]
exec(block("_ap_neu_starten"), ns_ap)
ok_ap = True
for s in range(40):
    GESCHRIEBEN.clear()
    ns_ap["random"] = random.Random(s)
    _FakeDt.JETZT = u("2026-11-30T21:54:00")   # 22:54 Berlin + 1–3 min → Spanne; dahinter (00:05 Berlin) wäre morgen
    out = ns_ap["_ap_neu_starten"]("p-1")
    ok_ap &= not GESCHRIEBEN and isinstance(out, tuple) and out[1] == 409 and "Mitternacht" in out[0]["msg"]
check(ok_ap, "(8) _ap_neu_starten: „Neu starten“ 22:54 Berlin → 00:05+ wäre morgen → 409, nichts geschrieben (nie in der Pause)")
ok_ap, n_ap = True, 0
for s in range(40):
    GESCHRIEBEN.clear()
    ns_ap["random"] = random.Random(s)
    _FakeDt.JETZT = u("2026-11-30T23:00:00")   # 00:00 Berlin (18:00 New York) + 1–3 min → 00:01–00:03 → Spanne bis 00:05, gleicher Tag
    out = ns_ap["_ap_neu_starten"]("p-1")
    t = datetime.fromisoformat(GESCHRIEBEN[-1]["start_um"]) if GESCHRIEBEN else None
    ok_ap &= bool(t) and isinstance(out, dict) and out.get("ok") is True and not P(t) and u("2026-11-30T23:05:00") <= t <= u("2026-11-30T23:07:00")
    n_ap += bool(t) and t > u("2026-11-30T23:05:30")
check(ok_ap and n_ap > 10, "(8) _ap_neu_starten: „Neu starten“ 00:00 Berlin → Start 00:05–00:07 Berlin (gleicher Tag) statt in der Spanne, gestreut")
GESCHRIEBEN.clear()
_FakeDt.JETZT = u("2026-12-04T22:30:00")
out = ns_ap["_ap_neu_starten"]("p-1")
check(not GESCHRIEBEN and isinstance(out, tuple) and out[1] == 409 and "Wochenende" in out[0]["msg"], "(8) _ap_neu_starten: Freitagabend → 409 Markt-Wochenende, nichts geschrieben")
GESCHRIEBEN.clear()
_FakeDt.JETZT = u("2026-12-01T12:00:00")
out = ns_ap["_ap_neu_starten"]("p-1")
t = datetime.fromisoformat(GESCHRIEBEN[-1]["start_um"]) if GESCHRIEBEN else None
check(t and u("2026-12-01T12:01:00") <= t <= u("2026-12-01T12:03:00"), "(8) _ap_neu_starten: offener Markt unverändert jetzt + 1–3 min")

print()
if FEHLER:
    print(f"✗ {len(FEHLER)} Fehler")
    for f in FEHLER:
        print("   - " + f)
    sys.exit(1)
print("✓ alle Prüfungen bestanden")
