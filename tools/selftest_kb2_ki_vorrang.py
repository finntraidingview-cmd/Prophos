#!/usr/bin/env python3
"""Selbsttest KB2 (02.12.2026): gegenseitiger Ausschluss Puls/Echo ↔ KI-Helfer („Panel-Mutex“).
Puls-Seite echt aus mt5-copier/panel.py (Block „KB2 KI-VORRANG“ + KiVorrangLock) mit nachgebautem kernel32:
  · ohne Helfer (kein Mutex): kein Ereignis, kein Warten, kein weiterer Systemaufruf — bitgleich zu vorher
  · Helfer frei: „ich komme“ gesetzt, Mutex sofort bekommen und zurückgegeben, am Ende Ereignis zurückgenommen
  · Helfer hält fest: genau KI_VORRANG_WARTE_MS (1500) gewartet, dann trotzdem los (kein Deadlock); verwaister Mutex (WAIT_ABANDONED) = frei
  · verschachtelte Läufe: Ereignis erst beim letzten Ende zurück; Fehler im Systemaufruf → nie eine Ausnahme, Lauf geht los
  · KiVorrangLock verhält sich wie threading.Lock (acquire ohne Warten, locked, release, with)
  · order_bot.py trägt dieselbe Kopie, Echo-Tipp-Sperre ruft beginnen/ende; alle Sperrstellen in panel.py umgestellt
Helfer-Seite: tools/selftest_ka3_pc_helfer.py (Abbruch bei „ich komme“ mitten in der Bewegung, Nachlauf, Vordergrund-Wechsel).
Aufruf:  python3 tools/selftest_kb2_ki_vorrang.py"""
import os
import re
import sys
import threading
import time

HIER = os.path.dirname(os.path.abspath(__file__))
PANEL = open(os.path.join(HIER, "..", "mt5-copier", "panel.py"), encoding="utf-8").read()
BOT = open(os.path.join(HIER, "..", "mt5-copier", "order_bot.py"), encoding="utf-8").read()
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


def kern(src):
    i = src.index("KI_VORRANG_AN = True")
    j = src.index("\n\n\n", src.index("def ki_vorrang_ende("))
    return src[i:j]


def laden(src, mit_lock=True, datei="panel.py", an=True):
    """an=True: Kern lokal freigeschaltet (wie ki_vorrang.json {"vorrang": true}, nie neu gelesen); an=False: Stand ohne Datei."""
    ns = {"threading": threading, "sys": sys, "time": time, "os": os, "__file__": os.path.join("C:/mt5-copier", datei)}
    code = kern(src)
    if mit_lock:
        i = src.index("class KiVorrangLock:")
        code += "\n\n\n" + src[i:src.index("\n\n\n", i)]
    exec(code, ns)
    if an:
        ns["_KI_VORRANG"]["schalter"] = True
    return ns


def t_kb2d_stumm():
    """KB2d (Master 02.12.2026): ohne ki_vorrang.json {"vorrang": true} kein einziger Windows-Aufruf, KiVorrangLock = threading.Lock."""
    import json as _j
    import tempfile
    for quelle, name in ((PANEL, "panel.py"), (BOT, "order_bot.py")):
        ns = laden(quelle, mit_lock=(name == "panel.py"), datei=name, an=False)
        k = FakeK32(mutex_da=True)
        geladen = []
        ns["_ki_k32"] = lambda: (geladen.append(1), k)[1]
        g = [ns["ki_vorrang_beginnen"]() for _ in range(5)] + [ns["ki_vorrang_beginnen"](k) for _ in range(5)]
        for x in g:
            ns["ki_vorrang_ende"](x)
        check(not any(g) and k.aufrufe == [] and geladen == [] and ns["_KI_VORRANG"]["ev"] is None,
              f"{name}: ohne ki_vorrang.json 0 Windows-Aufrufe (auch mit laufendem Helfer), kein Ereignis, kein ctypes")
        if name == "panel.py":
            L = ns["KiVorrangLock"]()
            t0 = time.monotonic()
            ok1 = L.acquire()
            lk = L.locked()
            ok2 = L.acquire(blocking=False)
            L.release()
            with L:
                pass
            check(ok1 and lk and ok2 is False and not L.locked() and k.aufrufe == [] and geladen == [] and time.monotonic() - t0 < 0.2,
                  "panel.py: KiVorrangLock ohne Datei = threading.Lock (kein Warten, 0 Aufrufe)")
        d = tempfile.mkdtemp(prefix="kb2d-")
        pf = os.path.join(d, "ki_vorrang.json")

        def lesen(inhalt):
            if inhalt is None:
                if os.path.exists(pf):
                    os.remove(pf)
            else:
                with open(pf, "w") as f:
                    f.write(inhalt)
            return ns["ki_vorrang_lesen"](pf)
        check(lesen(None) is False and lesen("{kaputt") is False and lesen(_j.dumps({"vorrang": "true"})) is False
              and lesen(_j.dumps({"vorrang": False, "puls_fenster_nur_puls_chrome": True})) is False and lesen("[true]") is False,
              f"{name}: fehlt/kaputt/kein echtes true/nur KB2b-Schalter = aus")
        check(lesen(_j.dumps({"vorrang": True})) is True, f"{name}: {{\"vorrang\": true}} = an")
        os.remove(pf)
        os.mkdir(pf)                                                       # Lesefehler (Ordner statt Datei)
        check(ns["ki_vorrang_lesen"](pf) is False, f"{name}: Lesefehler = aus")
        __import__("shutil").rmtree(d, ignore_errors=True)
        check(ns["ki_vorrang_lesen"]() is False, f"{name}: Standard-Pfad neben der Datei (hier ohne Datei) = aus")
        # nie im Lock-Pfad: beginnen/ende/aktiv öffnen keine Datei (an und aus)
        import builtins
        echt_open, geoeffnet = builtins.open, []
        builtins.open = lambda *a, **kw: (geoeffnet.append(a[0] if a else ""), echt_open(*a, **kw))[1]
        try:
            for an in (False, True):
                ns["_KI_VORRANG"]["schalter"] = an
                kx = FakeK32(mutex_da=False)
                for _ in range(20):
                    ns["ki_vorrang_ende"](ns["ki_vorrang_beginnen"](kx), kx)
                    ns["ki_vorrang_aktiv"]()
        finally:
            builtins.open = echt_open
        check(geoeffnet == [], f"{name}: Schalter-Datei nie im Lock-Pfad gelesen (0 Datei-Zugriffe in 40 Läufen)")
        q = quelle[quelle.index("def ki_vorrang_lesen("):quelle.index("def ki_vorrang_beginnen(")]
        check('_KI_VORRANG["schalter"] = ki_vorrang_lesen()' in q and 'target=_ki_vorrang_takt' in q and 'if sys.platform == "win32":' in q
              and "sleep(KI_VORRANG_PRUEF_S)" in q, f"{name}: gelesen beim Laden + eigener Faden je {int(ns['KI_VORRANG_PRUEF_S'])} s (nur Windows)")
        # mit Datei: wie bisher (OpenMutexW, Ereignis)
        ns["_KI_VORRANG"]["schalter"] = True
        k2 = FakeK32(mutex_da=True)
        g2 = ns["ki_vorrang_beginnen"](k2)
        ns["ki_vorrang_ende"](g2, k2)
        check(g2 is True and k2.aufrufe and k2.aufrufe[0][0] == "OpenMutexW", f"{name}: mit Datei wie bisher (Mutex geprüft, „ich komme“)")
    src = PANEL[PANEL.index("def ki_vorrang_beginnen("):PANEL.index("def ki_vorrang_ende(")]
    check(src.index("ki_vorrang_aktiv()") < src.index("_ki_k32()"), "Riegel steht vor jedem ctypes-/kernel32-Zugriff")
    check(BOT.count('KI_VORRANG_DATEI = "ki_vorrang.json"') == 1 and 'os.path.dirname(os.path.abspath(__file__)), KI_VORRANG_DATEI)' in BOT,
          "order_bot: eine Definition der Schalter-Datei, KB2b liest dieselbe")


class FakeK32:
    """kernel32 nachgebaut: mutex_da (Helfer läuft), rc = Rückgabe von WaitForSingleObject, wirft = Fehler in Systemaufrufen."""

    def __init__(self, mutex_da=True, rc=0, wirft=False):
        self.mutex_da, self.rc, self.wirft = mutex_da, rc, wirft
        self.aufrufe, self.ev_gesetzt = [], False

    def _a(self, n, *x):
        self.aufrufe.append((n,) + x)
        if self.wirft and n != "OpenMutexW":
            raise OSError("kaputt")

    def OpenMutexW(self, acc, inh, name):
        self._a("OpenMutexW", name)
        return 11 if self.mutex_da else 0

    def CreateEventW(self, sa, manuell, start, name):
        self._a("CreateEventW", name, manuell)
        return 22

    def SetEvent(self, h):
        self._a("SetEvent", h)
        self.ev_gesetzt = True
        return 1

    def ResetEvent(self, h):
        self._a("ResetEvent", h)
        self.ev_gesetzt = False
        return 1

    def WaitForSingleObject(self, h, ms):
        self._a("WaitForSingleObject", h, ms)
        return self.rc

    def ReleaseMutex(self, h):
        self._a("ReleaseMutex", h)
        return 1

    def CloseHandle(self, h):
        self._a("CloseHandle", h)
        return 1


def namen(k):
    return [a[0] for a in k.aufrufe]


def t_puls_seite():
    ns = laden(PANEL)
    beg, ende = ns["ki_vorrang_beginnen"], ns["ki_vorrang_ende"]
    nb = laden(BOT, mit_lock=False, datei="order_bot.py")
    check(ns["KI_VORRANG_WARTE_MS"] == 1500 and ns["KI_EINGABE_MUTEX"] == "Local\\ProphosKiEingabe"
          and ns["KI_PULS_KOMMT"] == "Local\\ProphosPulsKommt-panel.py" and nb["KI_PULS_KOMMT"] == "Local\\ProphosPulsKommt-order_bot.py",
          "Konstanten: 1500 ms, Mutex Local\\ProphosKiEingabe; W2: je Prozess ein eigenes Ereignis (panel.py / order_bot.py)")
    # (a) ohne Helfer
    k = FakeK32(mutex_da=False)
    g = beg(k)
    ende(g, k)
    check(g is False and namen(k) == ["OpenMutexW"], "ohne Helfer: nur OpenMutexW, kein Ereignis, kein Warten (bitgleich)")
    # (b) Helfer frei
    ns = laden(PANEL)
    k = FakeK32(rc=0)
    t0 = time.time()
    g = ns["ki_vorrang_beginnen"](k)
    check(g is True and k.ev_gesetzt and "ReleaseMutex" in namen(k) and namen(k)[-1] == "CloseHandle" and time.time() - t0 < 0.05,
          "Helfer frei: „ich komme“ gesetzt, Mutex sofort zurückgegeben, Handle zu")
    w = [a for a in k.aufrufe if a[0] == "WaitForSingleObject"]
    check(w and w[0][2] == 1500, "Wartezeit höchstens 1500 ms (fester Wert, kein Endlos-Warten)")
    ns["ki_vorrang_ende"](g, k)
    check(not k.ev_gesetzt and ns["_KI_VORRANG"]["n"] == 0, "nach dem Lauf: „ich komme“ zurückgenommen")
    # (c) Helfer hält fest → Zeitlimit, trotzdem los
    ns = laden(PANEL)
    k = FakeK32(rc=0x102)
    g = ns["ki_vorrang_beginnen"](k)
    check(g is True and "ReleaseMutex" not in namen(k) and ns["_KI_VORRANG"]["letzt"] == "zeitlimit",
          "Helfer lässt nicht los: nach 1500 ms trotzdem los, kein fremdes ReleaseMutex")
    ns["ki_vorrang_ende"](g, k)
    # (d) verwaister Mutex
    ns = laden(PANEL)
    k = FakeK32(rc=0x80)
    g = ns["ki_vorrang_beginnen"](k)
    check(g is True and "ReleaseMutex" in namen(k) and ns["_KI_VORRANG"]["letzt"] == "frei", "verwaister Mutex (Helfer abgestürzt) = frei, sofort los")
    ns["ki_vorrang_ende"](g, k)
    # (e) verschachtelt
    ns = laden(PANEL)
    k = FakeK32(rc=0)
    g1, g2 = ns["ki_vorrang_beginnen"](k), ns["ki_vorrang_beginnen"](k)
    ns["ki_vorrang_ende"](g1, k)
    zwischen = k.ev_gesetzt
    ns["ki_vorrang_ende"](g2, k)
    check(zwischen and not k.ev_gesetzt and namen(k).count("CreateEventW") == 1, "zwei Läufe: Ereignis erst beim letzten Ende zurück, nur einmal angelegt")
    # (f) Fehler
    ns = laden(PANEL)
    k = FakeK32(wirft=True)
    try:
        g = ns["ki_vorrang_beginnen"](k)
        ns["ki_vorrang_ende"](True, k)
        check(g is False, "Fehler im Systemaufruf: keine Ausnahme, Lauf geht los")
    except Exception as e:
        check(False, f"Fehler im Systemaufruf: keine Ausnahme ({e})")
    # (g) Schalter aus / kein Windows
    ns = laden(PANEL)
    check(ns["_ki_k32"]() is None if sys.platform != "win32" else True, "nicht Windows: kein kernel32 → nichts")
    ns["KI_VORRANG_AN"] = False
    check(ns["_ki_k32"]() is None and ns["ki_vorrang_beginnen"]() is False, "Schalter KI_VORRANG_AN = False → nichts")
    # (h) KiVorrangLock wie threading.Lock
    ns = laden(PANEL)
    L = ns["KiVorrangLock"]()
    a1 = L.acquire(blocking=False)
    a2 = L.acquire(blocking=False)
    gesperrt = L.locked()
    L.release()
    with L:
        im_with = L.locked()
    check(a1 and not a2 and gesperrt and im_with and not L.locked(), "KiVorrangLock: acquire ohne Warten, locked, release, with — wie threading.Lock")
    t0 = time.time()
    ok = L.acquire(True, 0.05)
    L.release()
    check(ok and time.time() - t0 < 0.05, "KiVorrangLock ohne Helfer: keine Zeitkosten")
    # (h2) W1: acquire(vorrang=False) — Lesung/Terminal-Kill: kein „ich komme“, kein Warten, release ohne Ende-Aufruf
    ns = laden(PANEL)
    k = FakeK32(rc=0x102)
    ns["_ki_k32"] = lambda: k
    L = ns["KiVorrangLock"]()
    t0 = time.time()
    ok = L.acquire(blocking=False, vorrang=False)
    L.release()
    check(ok and k.aufrufe == [] and time.time() - t0 < 0.05, "W1: acquire(vorrang=False) ohne Handshake (Lesung/Terminal-Kill, auch mit Helfer)")
    check(PANEL.count("lock.acquire(blocking=False, vorrang=False)") == 3
          and "lock.acquire(blocking=False, vorrang=False):   # KB2 W1: Prozess-Ende" in PANEL
          and "and lock.acquire(blocking=False, vorrang=False)   # KB2 W1: Lesung" in PANEL,
          "W1: Terminal-Kill, Deal-Lesung, Vorflug ohne Vorrang; Order/Close/EA-Heilung behalten ihn (außerhalb des Guards)")
    # (i) Deadlock-Probe: Lock aus einem anderen Faden freigeben (wie threading.Lock erlaubt) + Helfer hält fest
    ns = laden(PANEL)
    k = FakeK32(rc=0x102)
    ns["_ki_k32"] = lambda: k
    L = ns["KiVorrangLock"]()
    L.acquire()
    t = threading.Thread(target=L.release)
    t.start()
    t.join(1)
    check(not t.is_alive() and not L.locked() and not k.ev_gesetzt, "Freigabe aus einem anderen Faden, Helfer hielt fest: kein Hängen, Ereignis zurück")


def t_stellen():
    check(kern(PANEL) == kern(BOT), "order_bot.py trägt dieselbe Kopie des Vorrang-Kerns wie panel.py")
    check("TV_ORDER_LOCK = KiVorrangLock()" in PANEL and "TV_ORDER_LOCK = threading.Lock()" not in PANEL, "TV_ORDER_LOCK mit KI-Vorrang")
    check(not re.search(r"MASTER_ORDER_LOCKS\.setdefault\([^)]*threading\.Lock\(\)\)", PANEL)
          and len(re.findall(r"MASTER_ORDER_LOCKS\.setdefault\([^,]+, KiVorrangLock\(\)\)", PANEL)) == 6, "alle 6 MASTER_ORDER_LOCKS mit KI-Vorrang")
    check('ki_vorrang_beginnen() if u.path in ("/api/polar-start", "/api/polar-test-x")' in PANEL and "ki_vorrang_ende(_kiv)" in PANEL,
          "Polar-Start: KI-Vorrang vor dem Start, im finally zurück")
    check('_ECHO_TIPP["ki"] = ki_vorrang_beginnen()' in BOT and 'ki_vorrang_ende(_ECHO_TIPP.pop("ki", False))' in BOT,
          "order_bot Echo-Tipp-Sperre: beginnen nach dem Holen, ende bei der Freigabe")
    i = BOT.index("_ECHO_TIPP = {")
    check(BOT.index("KI_VORRANG_AN = True") < BOT.index("def _echo_tipp_sperre_holen(") and i > 0, "order_bot: Kern steht vor der Echo-Tipp-Sperre")
    # Import ohne Windows: order_bot lädt (threading wird im Kern selbst importiert)
    ns = {"__name__": "kb2"}
    try:
        exec(compile(kern(BOT), "order_bot-kern", "exec"), {"sys": sys, "os": os, "__file__": "C:/mt5-copier/order_bot.py"})
        check(True, "order_bot-Kern lädt ohne „import threading“ auf Modulebene")
    except NameError as e:
        check(False, f"order_bot-Kern lädt ohne „import threading“ ({e})")


def t_puls_fenster():
    """KB2b: Puls-Fenster nur im Puls-Chrome (Prüfer KA5c)."""
    ns = {"PULS_CHROME_ORDNER": "puls-chrome", "PULS_CDP_PORT": 9333, "re": re}
    for n in ("def puls_chrome_befehlszeile(", "def puls_chrome_fenster_filter("):
        i = BOT.index(n)
        exec(BOT[i:BOT.index("\n\n\n", i)], ns)
    ist, filt = ns["puls_chrome_befehlszeile"], ns["puls_chrome_fenster_filter"]
    puls = r'"C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir=C:\Users\guest\AppData\Local\Prophos\puls-chrome --remote-debugging-port=9333'
    finn = r'"C:\Program Files\Google\Chrome\Application\chrome.exe" --profile-directory=Default'
    check(ist(puls) and ist("chrome.exe --remote-debugging-port=9333") and not ist(finn) and not ist(None) and not ist("--remote-debugging-port=93331"),
          "KB2b: Puls-Chrome an Profilordner oder Port 9333 erkannt, Finns Chrome nicht")
    check(filt([(1, puls), (2, finn), (3, None)]) == {1}, "KB2b: Puls-Chrome-Fenster gelesen → nur sein Fenster ist Kandidat")
    check(filt([(2, finn)], port_offen=True) == set(), "KB2b: Port offen, ALLE gelesen, keins ist Puls → keins (nie ein fremdes Chrome)")
    check(filt([(2, finn), (3, None)], port_offen=True) is None and filt([(3, None), (4, None)], port_offen=True) is None,
          "S1: Port offen, aber eine Befehlszeile nicht lesbar → None = altes Verhalten (kein Fehlstart durch einen Lesefehler)")
    check(filt([(2, finn), (3, None)], port_offen=False) is None, "KB2b: ohne Puls-Chrome → None = alles wie bisher (bitgleich)")
    i = BOT.index("def puls_fenster_nur_puls_chrome(")
    ns3 = {"os": os, "json": __import__("json"), "KI_VORRANG_DATEI": "ki_vorrang.json", "__file__": "/x/order_bot.py"}
    exec(BOT[i:BOT.index("\n\n\n", i)], ns3)
    an = ns3["puls_fenster_nur_puls_chrome"]
    check(an() is False and an({}) is False and an({"puls_fenster_nur_puls_chrome": "ja"}) is False and an({"puls_fenster_nur_puls_chrome": True}) is True,
          "S1 b: Schalter ki_vorrang.json, Standard AUS (keine Datei / kein echtes true = aus)")
    i = BOT.index("def _puls_fenster(trail):")
    f = BOT[i:BOT.index("\n\n\ndef ", i)]
    check("nur_puls = puls_chrome_fenster_filter(" in f and 'aus = "nicht das Puls-Chrome (normales Chrome des Benutzers)"' in f
          and "_puls_cdp_port_offen()" in f and 'info = {"da": False}' in f,
          "KB2b: _puls_fenster filtert neue Kandidaten und verwirft ein gemerktes Fenster außerhalb des Puls-Chrome")
    check(f.count("puls_fenster_nur_puls_chrome()") == 2 and "nur_puls = None\n" in f and "if _bz is None:" in f
          and "elif not puls_chrome_befehlszeile(_bz) and _puls_cdp_port_offen():" in f,
          "S1: beide KB2b-Stellen nur mit Schalter; gemerktes Fenster nur verworfen, wenn die Befehlszeile GELESEN wurde und nicht passt")
    # puls_fenster_wahl bekommt den Ausschluss über „aus“ — das vordere Fenster (Finns Chrome) kann so nicht mehr gewählt werden
    ns2 = {}
    i = BOT.index("def puls_fenster_wahl(")
    exec(BOT[i:BOT.index("\n\n\n", i)], ns2)
    h, code, _ = ns2["puls_fenster_wahl"]([{"handle": 1, "aus": "", "tv": True}, {"handle": 2, "aus": "nicht das Puls-Chrome (normales Chrome des Benutzers)", "tv": False}], vorn=2)
    check(h == 1 and code == "neu", "KB2b: vorn liegt Finns Chrome → trotzdem das Puls-Chrome gewählt")
    h, code, _ = ns2["puls_fenster_wahl"]([{"handle": 2, "aus": "nicht das Puls-Chrome (normales Chrome des Benutzers)", "tv": False}], vorn=2)
    check(h is None and code == "unklar", "KB2b: nur Finns Chrome da → nichts gewählt (unklar), nie dort TradingView")


if __name__ == "__main__":
    t_kb2d_stumm()
    t_puls_seite()
    t_stellen()
    t_puls_fenster()
    print()
    print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} ROT: " + " | ".join(FEHLER))
    sys.exit(1 if FEHLER else 0)
