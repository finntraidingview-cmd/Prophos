#!/usr/bin/env python3
"""Selbsttest PF1 NEUSTART VORMERKEN (mt5-copier/order_bot.py, Master 30.11.2026: pc-7ftp5l 9× „TopstepX-Lesen abgebrochen: TimeoutError",
jedes Mal „chrome_neustart: nein — zu wenig Zeit (84 s übrig, nötig 100 s)" — der hängende Puls-Chrome wurde nie neu gestartet).

Aufruf:  python3 tools/selftest_pf1_neustart_vormerken.py
Nur Attrappen (kein Chrome, kein Netz, keine Order), Merker in einem Temp-Ordner. Prüft:
 1 neustart_vormerken: nur 'nein' wegen Zeit UND mit voller Zeit 'direkt' (vor dem Klick, nichts gesendet); nie nach Klick, nie bei
   Nie-Codes (konto_offen, Tagesstopp, Ticket/Konto …), nie bei ok, nie aus anderem Grund.
 2 neustart_vorab_faellig: ≤ 45 min, kein Datum aus der Zukunft, kaputte Merker → False.
 3 Wrapper: Lauf 1 (Zeit knapp) schreibt den Merker, Ausgabe nennt ihn; Lauf 2 startet ZUERST neu, löscht den Merker, zählt als der eine
   Neustart (kein zweiter danach), merkt nach erneutem Zeit-Fehler NICHT wieder vor; verfallen/verboten/Tab-Deckel → kein Vorab-Neustart,
   Merker trotzdem weg; ohne merker-Parameter (alle alten Aufrufer/Tests) nie eine Datei.
 4 Quelltext: nur die beiden echten Aufrufer (Orbit tvv2, Topstep tsv2) geben merker=PULS_NEUSTART_MERKER_DATEI."""
import json
import os
import sys
import tempfile
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "mt5-copier"))
import order_bot as ob  # noqa: E402

FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


def erg(**k):
    r = {"ok": False, "gesendet": False, "retry_ok": True, "code": "cdp_fehler", "schritt": "absturz",
         "msg": "TopstepX-Lesen abgebrochen: TimeoutError: timed out", "trail": "Seite nach 25 s nicht fertig geladen — weiter"}
    r.update(k)
    return r


ZEIT = "zu wenig Zeit (84 s übrig, nötig 100 s)"

# ── 1 neustart_vormerken ──
V = ob.neustart_vormerken
m = V(erg(), "tsv2", "nein", ZEIT)
check(isinstance(m, dict) and m["weg"] == "tsv2" and m["code"] == "cdp_fehler" and "TimeoutError" in m["grund"] and abs(m["at"] - time.time()) < 5,
      f"Timeout vor dem Klick + nur Zeit fehlte → vormerken ({m})")
check(V(erg(gesendet=True), "tsv2", "nein", ZEIT) is None and V(erg(geklickt=True), "tvv2", "nein", ZEIT) is None
      and V(erg(retry_ok=False), "tvv2", "nein", ZEIT) is None, "nach einem Klick (gesendet/geklickt/retry_ok False) → nie vormerken")
check(all(V(erg(code=c), "tsv2", "nein", ZEIT) is None for c in ("konto_offen", "konto_tagesstopp", "konto_geblowt", "ticket", "konto", "contract", "zeit")),
      "Nie-Codes und Ticket/Konto/Contract → nie vormerken")
check(V(erg(ok=True), "tsv2", "nein", ZEIT) is None and V(erg(einstieg=27000), "tsv2", "nein", ZEIT) is None, "ok bzw. Fill bewiesen → nie")
check(V(erg(), "tsv2", "nein", "schon ein Neustart in diesem Lauf (nie zwei)") is None and V(erg(), "tsv2", "direkt", "x") is None
      and V(erg(), "tsv2", "nein", "kein Neustart: offener TradingView-Trade mit Fusion-Hedge auf diesem PC (Panel)") is None,
      "anderer Grund als Zeit (schon neu gestartet, verboten) bzw. art ≠ nein → nie")
check(V(None, "tsv2", "nein", ZEIT) is None and V({}, "tsv2", "nein", ZEIT) is None, "keine lesbare Antwort → nie")

# ── 2 neustart_vorab_faellig ──
F, jetzt = ob.neustart_vorab_faellig, 1_000_000.0
check(F({"at": jetzt - 60}, jetzt) and F({"at": jetzt - 45 * 60}, jetzt), "≤ 45 min → fällig")
check(not F({"at": jetzt - 45 * 60 - 1}, jetzt) and not F({"at": jetzt + 30}, jetzt) and not F({"at": "x"}, jetzt) and not F({}, jetzt)
      and not F(None, jetzt) and not F([], jetzt), "älter, Zukunft, kaputt → nicht fällig")


# ── 3 Wrapper mit Attrappen ──
class Lauf:
    def __init__(self, r1, r2=None, sprung=60.0):
        self.r1, self.r2, self.t, self.sprung = r1, r2, [0.0], sprung
        self.neustarts, self.zweite, self.aus, self.diag, self.ruf = 0, [], [], [], []

    def erster(self):
        self.ruf.append("erster")
        self.t[0] += self.sprung            # Lauf frisst Zeit (44 s Seite + Prozessstart)
        return json.dumps(self.r1), dict(self.r1)

    def zweiter(self, frist):
        self.ruf.append("zweiter")
        self.zweite.append(frist)
        return (json.dumps(self.r2), dict(self.r2)) if self.r2 else ("", {})

    def neustart(self, spur, url):
        self.neustarts += 1
        self.ruf.append("neustart")
        spur.append("Attrappe: Neustart")
        return True

    def los(self, merker, weg="tsv2", verboten=None):
        return ob._puls_mit_neustart(weg, self.erster, self.zweiter, None, "https://x/", neustart=self.neustart, jetzt=lambda: self.t[0],
                                     t0=0.0, ausgeben=self.aus.append, diagnose=lambda spur=None, schritt="": self.diag.append(schritt),
                                     verboten=verboten, merker=merker)


with tempfile.TemporaryDirectory() as td:
    pfad = os.path.join(td, "puls_neustart_merker.json")
    # Lauf 1: Zeit knapp (verstrichen 60 → rest 160-60-20 = 80 < 100) → kein Neustart, Merker geschrieben
    a = Lauf(erg(), sprung=60.0)
    r = a.los(pfad)
    check(a.neustarts == 0 and a.ruf == ["erster"] and os.path.exists(pfad), "Lauf 1: kein Neustart (Zeit), Merker liegt")
    check("vorgemerkt" in str(a.aus[-1].get("trail")) and "zu wenig Zeit" in str(a.aus[-1].get("trail")), "Ausgabe nennt Zeit-Grund + Vormerkung")
    mk = json.load(open(pfad, encoding="utf-8"))
    check(mk.get("weg") == "tsv2" and ob.neustart_vorab_faellig(mk, time.time()), "Merker frisch und lesbar")
    # Lauf 2: startet zuerst neu, Merker weg, wieder Zeit knapp → KEIN zweiter Neustart, KEIN neuer Merker
    b = Lauf(erg(), sprung=60.0)
    r = b.los(pfad)
    check(b.ruf[:2] == ["neustart", "erster"] and b.neustarts == 1, f"Lauf 2: vorgemerkter Neustart VOR dem ersten Versuch ({b.ruf})")
    check(not os.path.exists(pfad), "Lauf 2: Merker gelöscht (gilt genau einmal)")
    t2 = str(b.aus[-1].get("trail"))
    check(t2.startswith("VORAB vorgemerkter Neustart (tsv2") and "Puls-Chrome frisch" in t2, "Spur beginnt mit dem Vorab-Neustart")
    check("schon ein Neustart in diesem Lauf" in t2 and "zweiter" not in b.ruf, "Vorab zählt als der eine Neustart — kein zweiter danach")
    # Lauf 2b: nach Vorab-Neustart wieder an der Zeit gescheitert → kein neuer Merker (keine Schleife)
    c = Lauf(erg(), sprung=60.0)
    json.dump({"weg": "tsv2", "at": time.time(), "grund": "x"}, open(pfad, "w"))
    c.los(pfad)
    # Zeitbudget nach Vorab: entscheid sagt „schon“, art nein mit anderem Grund → nicht vormerken
    check(not os.path.exists(pfad), "nach Vorab-Neustart nie erneut vorgemerkt (keine Neustart-Schleife)")
    # Lauf 2 erfolgreich: Neustart vorab, erster ok → kein Merker
    d = Lauf({"ok": True, "trail": "x"}, sprung=50.0)
    json.dump({"weg": "tvv2", "at": time.time(), "grund": "x"}, open(pfad, "w"))
    d.los(pfad, weg="tvv2")
    check(d.ruf == ["neustart", "erster"] and not os.path.exists(pfad) and json.loads(d.aus[-1]).get("ok") is True
      and json.loads(d.aus[-1]).get("trail", "").startswith("VORAB "), "Orbit-Merker → Orbit-Lauf startet vorab neu; Erfolg trägt den Vermerk")
    # PF1b: fremder Weg verbraucht nie (Orbit-Lauf + Topstep-Merker → kein Neustart, Merker bleibt für den nächsten Topstep-Lauf)
    d2 = Lauf({"ok": True, "trail": "x"}, sprung=50.0)
    json.dump({"weg": "tsv2", "at": time.time(), "grund": "x"}, open(pfad, "w"))
    d2.los(pfad, weg="tvv2")
    check(d2.ruf == ["erster"] and d2.neustarts == 0 and os.path.exists(pfad) and "gilt für tsv2, nicht tvv2" in json.loads(d2.aus[-1]).get("trail", ""),
          "Topstep-Merker wird von Orbit NIE verbraucht (PN1 erneuert nur die eigenen Tabs) — bleibt liegen")
    d3 = Lauf({"ok": True, "trail": "x"}, sprung=50.0)
    d3.los(pfad, weg="tsv2")
    check(d3.ruf == ["neustart", "erster"] and not os.path.exists(pfad), "… und der nächste Topstep-Lauf heilt damit")
    # verfallen
    e = Lauf(erg(), sprung=60.0)
    json.dump({"weg": "tsv2", "at": time.time() - 46 * 60, "grund": "x"}, open(pfad, "w"))
    e.los(pfad)
    neu = json.load(open(pfad, encoding="utf-8")) if os.path.exists(pfad) else {}
    check(e.ruf == ["erster"] and e.neustarts == 0 and "verfallen" in str(e.aus[-1].get("trail")) and ob.neustart_vorab_faellig(neu, time.time()),
          "verfallener Merker → kein Vorab-Neustart; scheitert der Lauf wieder an der Zeit, frischer Merker")
    os.remove(pfad)
    # verboten (offener TV-Trade mit Hedge)
    f = Lauf(erg(), sprung=10.0)
    json.dump({"weg": "tsv2", "at": time.time(), "grund": "x"}, open(pfad, "w"))
    f.los(pfad, verboten="kein Neustart: offener TradingView-Trade mit Fusion-Hedge auf diesem PC (Panel)")
    check(f.ruf[0] == "erster" and f.neustarts == 0 and "aufgeschoben" in str(f.aus[-1].get("trail")) and os.path.exists(pfad),
          "offener TV-Trade mit Hedge → kein Vorab-Neustart, Merker bleibt (aufgeschoben, PF1b)")
    os.remove(pfad)
    # Tab-Deckel
    ob._TAB_DECKEL_ZU[0] = True
    try:
        g = Lauf(erg(), sprung=10.0)
        json.dump({"weg": "tsv2", "at": time.time(), "grund": "x"}, open(pfad, "w"))
        g.los(pfad)
        check(g.neustarts == 0 and "Tab-Deckel" in str(g.aus[-1].get("trail")) and os.path.exists(pfad), "Tab-Deckel → kein Vorab-Neustart, Merker bleibt")
    finally:
        ob._TAB_DECKEL_ZU[0] = False
    # nach dem Klick: nie vormerken
    _ = os.path.exists(pfad) and os.remove(pfad)
    # kaputter Merker (keine Zeit / kein dict) → gelöscht, kein Neustart
    for kaputt in ('[1, 2]', '{"weg": "tsv2"}', 'kein json'):
        open(pfad, "w").write(kaputt)
        k = Lauf({"ok": True, "trail": "x"}, sprung=10.0)
        k.los(pfad)
        check(k.neustarts == 0 and (kaputt == 'kein json' or not os.path.exists(pfad)), f"kaputter Merker {kaputt!r} → kein Neustart")
        _ = os.path.exists(pfad) and os.remove(pfad)
    h = Lauf(erg(gesendet=True), sprung=60.0)
    h.los(pfad)
    check(not os.path.exists(pfad), "Fehler nach dem Klick → kein Merker")
    # genug Zeit: normaler Neustart nach dem Fehler wie bisher, kein Merker
    i = Lauf(erg(), r2={"ok": True, "trail": "2"}, sprung=10.0)
    i.los(pfad)
    check(i.ruf == ["erster", "neustart", "zweiter"] and not os.path.exists(pfad), "genug Zeit → Neustart + 2. Versuch wie bisher, kein Merker")
    # ohne merker-Parameter (alte Aufrufer): nie eine Datei
    alt = os.listdir(td)
    j = Lauf(erg(), sprung=60.0)
    ob._puls_mit_neustart("tsv2", j.erster, j.zweiter, None, "https://x/", neustart=j.neustart, jetzt=lambda: j.t[0], t0=0.0,
                          ausgeben=j.aus.append, diagnose=lambda spur=None, schritt="": None)
    check(os.listdir(td) == alt and not os.path.exists(ob.PULS_NEUSTART_MERKER_DATEI), "ohne merker-Parameter nie eine Datei (alte Aufrufer/Tests)")

# ── 4 Quelltext ──
src = open(os.path.join(os.path.dirname(HIER), "mt5-copier", "order_bot.py"), encoding="utf-8").read()
check(src.count("merker=PULS_NEUSTART_MERKER_DATEI") == 2 and "_puls_neustart_ablegen(c, r), merker=PULS_NEUSTART_MERKER_DATEI" in src
      and "_puls_neustart_ablegen(cmd, r), merker=PULS_NEUSTART_MERKER_DATEI" in src, "genau die zwei echten Aufrufer (Orbit, Topstep) mit Merker")

print(f"\n{'ALLES GRÜN' if not FEHLER else f'{len(FEHLER)} FEHLER'}")
sys.exit(1 if FEHLER else 0)
