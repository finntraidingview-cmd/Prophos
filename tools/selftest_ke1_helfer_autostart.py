#!/usr/bin/env python3
"""Selbsttest KE1 (02.12.2026): KI-Helfer ohne Lotse — Verteilung über den Code-Sync, Start/Überwachung durch das Panel, Stopp, Anzeige.
Panel-Seite echt aus mt5-copier/panel.py (Block „KE1 KI-HELFER OHNE LOTSE“), Helfer-Seite echt aus pc-helfer/ki_helfer.py, Backend aus app.py.
  · Schalter-Kombinationen (lokal × Backend × KB2 × Sitzung × Stopp-Datei × läuft/eigen/von Hand) → genau eine Entscheidung
  · eine Instanz: läuft irgendein Helfer (Mutex), startet das Panel nie einen zweiten
  · kein Neustart-Sturm: stirbt der Helfer immer wieder, wachsen die Abstände und es gibt höchstens 4 Starts je Stunde
  · bitgleich ohne Schalter: kein Feld an /code/tab-stand, kein Download, kein Start, keine Datei
  · Sync: ganzer Satz oder nichts, nur die vier Code-Dateien, config/Befehle/Setups/Log nie angefasst, kaputter Stand nicht wiederholt
  · Helfer: Ende-Datei „stopp“ = sofort aus; „neustart“ nur nach zwei leeren Takten; Status-Datei; Not-Aus legt die Stopp-Datei ab
  · Backend: pc-helfer/ über /code/datei, Feld ki_helfer_pc (unlesbar → None), Herzschlag in /admin/ki/status
Aufruf:  python3 tools/selftest_ke1_helfer_autostart.py"""
import contextlib
import io
import json
import os
import random
import shutil
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, os.path.join(WURZEL, "mt5-copier"))
sys.path.insert(0, os.path.join(WURZEL, "pc-helfer"))
sys.path.insert(0, HIER)
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name, file=sys.__stdout__, flush=True)   # auch innerhalb von redirect_stdout sichtbar
    if not ok:
        FEHLER.append(name)


with contextlib.redirect_stdout(io.StringIO()):
    import panel as P  # noqa: E402
import helfer_kern as K  # noqa: E402
import ki_helfer as KH  # noqa: E402


def ent(**kw):
    a = dict(lokal_an=True, backend=True, backend_alter_s=30, kb2_ok=True, sitzung_ok=True, stopp=False, laeuft=False, status=None,
             datei_version=K.VERSION, jetzt=10_000.0, naechster=0.0, starts=[])
    a.update(kw)
    return P.ki_helfer_entscheiden(**a)


EIGEN = {"autostart": True, "version": K.VERSION}
HAND = {"autostart": False, "version": K.VERSION}


def t_schalter():
    check(ent()[0] == "starten", "alles an, kein Helfer → starten")
    check(ent(lokal_an=False) == ("nichts", "lokal aus"), "lokal aus → nichts")
    check(ent(lokal_an=False, laeuft=True, status=EIGEN)[0] == "stoppen", "lokal aus + eigener Helfer läuft → stoppen")
    check(ent(lokal_an=False, laeuft=True, status=HAND)[0] == "nichts", "lokal aus + von Hand gestarteter Helfer → nicht angefasst")
    check(ent(backend=False)[0] == "nichts", "Backend: PC nicht in der Liste → kein Start")
    check(ent(backend=False, laeuft=True, status=EIGEN)[0] == "stoppen", "Backend nimmt PC raus → eigener Helfer wird gestoppt")
    check(ent(backend=False, laeuft=True, status=HAND)[0] == "nichts", "Backend raus, Hand-Helfer → nicht angefasst")
    check(ent(backend=None)[0] == "nichts" and ent(backend=True, backend_alter_s=P.KI_HELFER_BACKEND_ALT_S + 1)[0] == "nichts",
          "Backend unklar/alt → kein Start")
    check(ent(backend=None, laeuft=True, status=EIGEN)[0] == "nichts", "Backend unklar + Helfer läuft → nichts ändern (kein Flattern)")
    check(ent(kb2_ok=False)[0] == "nichts" and "KB2" in ent(kb2_ok=False)[1], "ohne KB2 im Panel → kein Autostart")
    check(ent(kb2_ok=False, laeuft=True, status=EIGEN)[0] == "stoppen", "KB2 fehlt + eigener Helfer → stoppen")
    check(ent(sitzung_ok=False)[0] == "nichts", "keine Desktop-Sitzung (Sitzung 0) → kein Start")
    check(ent(stopp=True)[0] == "nichts" and ent(stopp=True, laeuft=True, status=EIGEN)[0] == "nichts",
          "Stopp-Datei → kein Start (der Helfer liest sie selbst)")
    check(ent(datei_version=None)[0] == "nichts", "Helfer-Dateien fehlen → kein Start")
    check(ent(laeuft=True, status=EIGEN)[0] == "nichts", "eigener Helfer läuft, gleiche Version → nichts")
    check(ent(laeuft=True, status=None)[0] == "nichts" and ent(laeuft=True, status=HAND)[0] == "nichts",
          "EINE INSTANZ: läuft irgendein Helfer (Mutex) → nie ein zweiter Start")
    n = ent(laeuft=True, status=dict(EIGEN, version="0.0.1"))
    check(n[0] == "neustart" and "Leerlauf" in n[1], "neue Version → nur Neustart-Wunsch (endet im Leerlauf)")
    check(ent(laeuft=True, status=dict(HAND, version="0.0.1"))[0] == "nichts", "neue Version + Hand-Helfer → nicht angefasst")
    check(ent(naechster=10_100.0)[0] == "nichts", "Abstand nach Fehlschlag läuft → kein Start")
    check(ent(starts=[9_000.0, 9_100.0, 9_200.0, 9_300.0])[0] == "nichts" and ent(starts=[5_000.0] * 4)[0] == "starten",
          "höchstens 4 Starts je Stunde (ältere zählen nicht)")
    # alle Kombinationen: nie „starten“, wenn eine Bedingung fehlt oder schon einer läuft
    schlecht = 0
    for lokal in (True, False):
        for be in (True, False, None):
            for kb2 in (True, False):
                for sz in (True, False):
                    for st in (True, False):
                        for la in (True, False):
                            a, _ = ent(lokal_an=lokal, backend=be, kb2_ok=kb2, sitzung_ok=sz, stopp=st, laeuft=la, status=EIGEN if la else None)
                            soll = lokal and be is True and kb2 and sz and not st and not la
                            schlecht += (a == "starten") != soll
    check(schlecht == 0, "Kombinationen (192): starten genau dann, wenn lokal ∧ Backend ∧ KB2 ∧ Sitzung ∧ ¬Stopp ∧ ¬läuft")


def t_abstand():
    r = random.Random(1)
    a = [P.ki_helfer_abstand(n, r) for n in range(8)]
    check(P.KI_HELFER_ABSTAND_S[0] <= a[0] <= P.KI_HELFER_ABSTAND_S[1], f"erster Abstand gestreut 60–150 s ({a[0]:.0f})")
    check(all(x <= P.KI_HELFER_ABSTAND_DECKEL_S for x in a) and a[5] >= 1000, "Abstand wächst je Fehlschlag, gedeckelt bei 30 min")
    check(len({round(P.ki_helfer_abstand(0, random.Random(s))) for s in range(20)}) > 5, "Abstände gestreut (Jitter-Regel)")


class FakeProc:
    def __init__(self):
        self.returncode = None

    def poll(self):
        return self.returncode


def ordner_bauen(autostart=True):
    o = tempfile.mkdtemp(prefix="ke1-")
    h = os.path.join(o, "pc-helfer")
    os.makedirs(h)
    if autostart is not None:
        with open(os.path.join(h, "ki_helfer_config.json"), "w") as f:
            json.dump({"autostart": autostart, "befehle": {"x": {"programm": "C:\\x.exe"}}}, f)
    return o, h


def satz_echt():
    return {f: open(os.path.join(WURZEL, "pc-helfer", f), "rb").read() for f in P.KI_HELFER_DATEIEN}


class Umgebung:
    """panel-Globals für den Takt austauschen (Mutex, Sitzung, KB2, Netz, Start)."""

    def __init__(self, hordner, backend=True, kb2=True, sitzung=True):
        self.h = hordner
        self.laeuft = False
        self.status = None
        self.starts, self.tab_rufe, self.sha_rufe, self.holen_rufe, self.win = [], [], [], [], []
        self.backend, self.kb2, self.sitzung = backend, kb2, sitzung
        self.alt = {}

    def __enter__(self):
        u = self
        neu = {"KI_HELFER_ORDNER": self.h, "_ki_helfer_laeuft": lambda: (u.win.append("OpenMutexW"), u.laeuft)[1],
               "_ki_helfer_sitzung_ok": lambda: (u.win.append("ProcessIdToSessionId"), u.sitzung)[1],
               "ki_helfer_kb2_ok": lambda bot_pfad=None: (u.win.append("kb2"), u.kb2)[1],
               "ki_helfer_status_lesen": lambda jetzt=None, ordner=None, max_alter_s=None: u.status,
               "pc_id_lesen": lambda pfad=None: "pc-test01", "repo_sha": lambda timeout=8: (u.sha_rufe.append(1), "a" * 40)[1],
               "_tab_stand_holen": lambda pc, spur: (u.tab_rufe.append(pc), {"ki_helfer_pc": u.backend} if u.backend is not None else {})[1],
               "repo_datei": lambda pfad, sha=None, timeout=15: (u.holen_rufe.append(pfad), satz_echt()[pfad.split("/")[-1]])[1],
               "_ki_helfer_starten": lambda: (u.starts.append(1), FakeProc())[1],
               "ki_helfer_stopp_da": lambda ordner=None, heim=None: os.path.exists(os.path.join(u.h, P.KI_HELFER_STOP))}
        for k, v in neu.items():
            self.alt[k] = getattr(P, k)
            setattr(P, k, v)
        self.ki_alt = dict(P.KI_HELFER)
        P.KI_HELFER.update(lokal_an=False, backend=None, backend_at=0.0, starts=[], fehl_n=0, naechster=0.0, proc=None, ende="", sync_sha=None,
                           kaputt_sha=None, datei_version=None, zustand="aus", grund="", start_at=0.0)
        return self

    def __exit__(self, *a):
        for k, v in self.alt.items():
            setattr(P, k, v)
        P.KI_HELFER.clear()
        P.KI_HELFER.update(self.ki_alt)


def t_bitgleich():
    o, h = ordner_bauen(autostart=None)                 # keine config = Standard aus
    try:
        with Umgebung(h) as u, contextlib.redirect_stdout(io.StringIO()):
            for i in range(5):
                a, g = P.ki_helfer_takt(jetzt=10_000.0 + 60 * i)
            check(a == "nichts" and not u.starts and not u.tab_rufe and not u.sha_rufe and not u.holen_rufe,
                  "ohne Schalter: kein Start, keine Tab-Stand-Abfrage, kein Download")
            check(u.win == [], f"ohne Schalter: 0 Windows-Aufrufe (kein OpenMutexW/ctypes, keine Sitzungs-/KB2-Prüfung) in 5 Takten ({u.win})")
            check(sorted(os.listdir(h)) == [], "ohne Schalter: keine Datei im Helfer-Ordner angelegt")
            check(P.ki_helfer_herz() is None, "ohne Schalter: kein ki_helfer-Feld am Tab-Stand")
            u.status = dict(EIGEN)                          # Status sagt: ein vom Panel gestarteter Helfer (autostart weggenommen)
            P.ki_helfer_takt(jetzt=11_000.0)
            P.ki_helfer_takt(jetzt=11_060.0)
            check(open(os.path.join(h, P.KI_HELFER_ENDE)).read().strip() == "stopp" and u.win == [] and not u.starts,
                  "autostart weggenommen, eigener Helfer im Status → nur „stopp“-Datei, weiter 0 Windows-Aufrufe")
            os.remove(os.path.join(h, P.KI_HELFER_ENDE))
            u.status = None
        with open(os.path.join(h, "ki_helfer_config.json"), "w") as f:
            json.dump({"autostart": "ja"}, f)               # kein echtes true
        with Umgebung(h) as u, contextlib.redirect_stdout(io.StringIO()):
            check(P.ki_helfer_takt(jetzt=10_000.0)[0] == "nichts" and not u.starts and not u.holen_rufe, "autostart \"ja\" (kein echtes true) = aus")
        # _tab_stand_holen echt: ohne Schalter dieselbe URL wie vorher
        urls = []
        alt_ch = P.code_holen
        P.code_holen = lambda pfad_url, timeout=15: (urls.append(pfad_url), b'{"ok": true, "ki_helfer_pc": true}')[1]
        alt_ki = dict(P.KI_HELFER)
        try:
            P.KI_HELFER["lokal_an"] = False
            st = P._tab_stand_holen("pc-test01", "")
            check(urls[-1] == "/code/tab-stand/pc-test01" and st == {"ok": True, "ki_helfer_pc": True}, "Tab-Stand ohne Schalter: URL unverändert")
            P.KI_HELFER.update(lokal_an=True, zustand="wartet", grund="läuft")
            P._tab_stand_holen("pc-test01", "")
            check("ki_helfer=" in urls[-1], "Tab-Stand mit Schalter: Herzschlag ki_helfer=… dabei")
        finally:
            P.code_holen = alt_ch
            P.KI_HELFER.clear()
            P.KI_HELFER.update(alt_ki)
    finally:
        shutil.rmtree(o, ignore_errors=True)


def t_takt():
    o, h = ordner_bauen()
    try:
        with Umgebung(h) as u, contextlib.redirect_stdout(io.StringIO()):
            a, g = P.ki_helfer_takt(jetzt=10_000.0)
            check(a == "starten" and len(u.starts) == 1, f"lokal + Backend + KB2: Dateien geholt und gestartet ({a}: {g})")
            check(sorted(os.listdir(h)) == sorted(list(P.KI_HELFER_DATEIEN) + ["ki_helfer_config.json", P.KI_HELFER_MARKER]),
                  "nur die vier Code-Dateien + Marker geschrieben (Bereitstellung _neu danach weg)")
            cfg = json.load(open(os.path.join(h, "ki_helfer_config.json")))
            check(cfg.get("befehle") and cfg.get("autostart") is True, "ki_helfer_config.json (mit Befehlsliste) unangetastet")
            # W2: von Hand gestarteter Helfer läuft, neuer Stand kommt → nur bereitgestellt, nichts unter ihm getauscht
            alt_satz = {f: open(os.path.join(h, f), "rb").read() for f in P.KI_HELFER_DATEIEN}
            neu_kern = satz_echt()["helfer_kern.py"].replace(('VERSION = "' + K.VERSION + '"').encode(), b'VERSION = "9.9.9"')
            alt_rd = P.repo_datei
            P.repo_datei = lambda pfad, sha=None, timeout=15: neu_kern if pfad.endswith("helfer_kern.py") else satz_echt()[pfad.split("/")[-1]]
            P.repo_sha = lambda timeout=8: "d" * 40
            u.laeuft, u.status = True, dict(HAND)
            P.KI_HELFER["backend_at"] = 0.0
            a, _ = P.ki_helfer_takt(jetzt=10_030.0)
            check(a == "nichts" and all(open(os.path.join(h, f), "rb").read() == alt_satz[f] for f in P.KI_HELFER_DATEIEN)
                  and P.ki_helfer_satz_lesen(os.path.join(h, P.KI_HELFER_NEU))[0] == "9.9.9" and P.ki_helfer_platte_version(h) == K.VERSION,
                  "Hand-Helfer läuft: neue Version nur in _neu bereitgestellt, nichts unter ihm getauscht, kein Neustart-Wunsch")
            u.laeuft, u.status = False, None
            P.ki_helfer_takt(jetzt=10_045.0)
            check(P.ki_helfer_platte_version(h) == "9.9.9" and not os.path.exists(os.path.join(h, P.KI_HELFER_NEU)) and len(u.starts) == 2,
                  "kein Helfer mehr → eingespielt (Marker passt) und gestartet")
            P.repo_datei = alt_rd
            P.repo_sha = lambda timeout=8: (u.sha_rufe.append(1), "a" * 40)[1]
            P.KI_HELFER["sync_sha"] = None
            P.KI_HELFER["proc"] = None
            u.starts.pop()
            P.ki_helfer_einspielen(h)
            _sz = satz_echt()
            P._ki_helfer_satz_schreiben(h, _sz, "a" * 40)               # zurück auf den echten Satz für die folgenden Fälle
            # ein Helfer läuft jetzt (Mutex) → kein zweiter Start
            u.laeuft, u.status = True, dict(EIGEN)
            for i in range(5):
                P.ki_helfer_takt(jetzt=10_060.0 + 60 * i)
            check(len(u.starts) == 1, "eine Instanz: solange er läuft, kein weiterer Start")
            # Neustart-Sturm: Prozess stirbt sofort nach jedem Start
            u.laeuft, u.status = False, None
            t = 10_400.0
            zeiten, n0 = [], len(u.starts)
            for _ in range(300):                             # 300 Takte à 60 s = 5 h
                p = P.KI_HELFER.get("proc")
                if p is not None:
                    p.returncode = 1
                vor = len(u.starts)
                P.ki_helfer_takt(jetzt=t)
                zeiten += [t] * (len(u.starts) - vor)
                t += 60
            fenster_max = max((sum(1 for y in zeiten if x <= y < x + 3600) for x in zeiten), default=0)
            # Prüfer KE1b: die Bremse ist zufällig gestreut — Grenze = Deckel je Stunde (nicht eine feste Zahl unter ihm)
            check(len(zeiten) <= 1 + 5 * P.KI_HELFER_STARTS_JE_H and fenster_max <= P.KI_HELFER_STARTS_JE_H and len(u.starts) - n0 == len(zeiten),
                  f"kein Neustart-Sturm: {len(zeiten)} Starts in 5 h bei sofortigem Absturz, höchstens {fenster_max} in einem 60-min-Fenster")
            check(P.KI_HELFER["fehl_n"] >= 5, "Fehlschläge gezählt (Abstand wächst)")
            # Backend nimmt PC raus → stopp-Datei, eigener Helfer
            u.laeuft, u.status, u.backend = True, dict(EIGEN), False
            P.KI_HELFER["backend_at"] = 0.0
            a, _ = P.ki_helfer_takt(jetzt=t)
            check(a == "stoppen" and open(os.path.join(h, P.KI_HELFER_ENDE)).read().strip() == "stopp", "Backend raus → ki_helfer_ende.txt „stopp“")
            # neue Version → neustart-Wunsch
            u.backend = True
            P.KI_HELFER["backend_at"] = 0.0
            u.status = dict(EIGEN, version="0.0.1")
            a, _ = P.ki_helfer_takt(jetzt=t + 400)
            check(a == "neustart" and open(os.path.join(h, P.KI_HELFER_ENDE)).read().strip() == "neustart", "neue Version → „neustart“")
            # lokale Stopp-Datei → kein Start mehr
            u.laeuft, u.status = False, None
            open(os.path.join(h, P.KI_HELFER_STOP), "w").close()
            n0 = len(u.starts)
            for i in range(10):
                P.ki_helfer_takt(jetzt=t + 4000 + 600 * i)
            check(len(u.starts) == n0, "lokale Stopp-Datei hält ihn aus")
    finally:
        shutil.rmtree(o, ignore_errors=True)


def t_status_alt():
    o, h = ordner_bauen()
    try:
        json.dump({"version": "0.9.2", "autostart": True, "at": 1000.0, "zustand": "arbeitet"}, open(os.path.join(h, P.KI_HELFER_STATUS), "w"))
        check(P.ki_helfer_status_lesen(jetzt=2000.0, ordner=h) is None and P.ki_helfer_status_lesen(jetzt=1100.0, ordner=h)["version"] == "0.9.2",
              "Herzschlag: Status nur frisch (5 min)")
        check(P.ki_helfer_status_lesen(jetzt=9e9, ordner=h, max_alter_s=None)["autostart"] is True,
              "Wächter: alter Status zählt (Helfer in langem Schritt bleibt „eigen“ und stoppbar)")
        src = open(os.path.join(WURZEL, "mt5-copier", "panel.py"), encoding="utf-8").read()
        i = src.index("def ki_helfer_takt(")
        check("ki_helfer_status_lesen(jetzt, max_alter_s=None)" in src[i:i + 900], "Takt liest den Status ohne Altersgrenze")
    finally:
        shutil.rmtree(o, ignore_errors=True)


def t_sync():
    o, h = ordner_bauen()
    try:
        satz = satz_echt()
        check(P.ki_helfer_satz_pruefen(satz) == "", "echter Satz brauchbar")
        kaputt = dict(satz, **{"windows_io.py": satz["windows_io.py"] + b"\ndef (:\n"})
        check("übersetzt nicht" in P.ki_helfer_satz_pruefen(kaputt), "Syntaxfehler in einer Datei → Satz unbrauchbar")
        check("fehlt" in P.ki_helfer_satz_pruefen({k: v for k, v in satz.items() if k != "schnappschuss.py"}), "Datei fehlt → unbrauchbar")
        alt = dict(satz, **{"ki_helfer.py": satz["ki_helfer.py"].replace(b"--autostart", b"--x")})
        check("autostart" in P.ki_helfer_satz_pruefen(alt), "Helfer ohne --autostart (zu alt) → unbrauchbar")
        check(P.ki_helfer_version_aus(satz["helfer_kern.py"]) == K.VERSION, f"Version aus helfer_kern ({K.VERSION})")
        for f in ("ki_helfer.log", "ki_helfer_status.json"):
            open(os.path.join(h, f), "w").write("bleibt")
        rufe = []
        with Umgebung(h), contextlib.redirect_stdout(io.StringIO()):
            v = P.ki_helfer_sync("b" * 40, holen=lambda p, s=None: (rufe.append(p), kaputt[p.split("/")[-1]])[1], ordner=h)
            check(v is None and not any(f in os.listdir(h) for f in P.KI_HELFER_DATEIEN) and not os.path.exists(os.path.join(h, P.KI_HELFER_NEU)),
                  "kaputter Satz: nichts geschrieben (ganz oder gar nicht)")
            n = len(rufe)
            P.ki_helfer_sync("b" * 40, holen=lambda p, s=None: (rufe.append(p), kaputt[p.split("/")[-1]])[1], ordner=h)
            check(len(rufe) == n, "kaputter Stand wird nicht erneut geladen")
            v = P.ki_helfer_sync("c" * 40, holen=lambda p, s=None: (rufe.append((p, s)), satz[p.split("/")[-1]])[1], ordner=h)
            nd = os.path.join(h, P.KI_HELFER_NEU)
            check(v == K.VERSION and all(open(os.path.join(nd, f), "rb").read() == satz[f] for f in P.KI_HELFER_DATEIEN)
                  and not any(f in os.listdir(h) for f in P.KI_HELFER_DATEIEN), "guter Satz nur bereitgestellt (_neu), nicht eingespielt")
            check(P.ki_helfer_einspielen(h) == K.VERSION and all(open(os.path.join(h, f), "rb").read() == satz[f] for f in P.KI_HELFER_DATEIEN)
                  and not os.path.exists(nd), "eingespielt (nur ohne laufenden Helfer aufgerufen), Bereitstellung weg")
            P.KI_HELFER["sync_sha"] = None
            check(P.ki_helfer_sync("c" * 40, holen=lambda p, s=None: satz[p.split("/")[-1]], ordner=h) is None and not os.path.exists(nd),
                  "gleicher Satz wie eingespielt → nichts bereitgestellt")
            # W1: halb getauschter Satz (Marker fehlt oder passt nicht) startet nie
            m = json.load(open(os.path.join(h, P.KI_HELFER_MARKER)))
            check(m.get("sha") == "c" * 40 and set(m["hash"]) == set(P.KI_HELFER_DATEIEN), "Marker: sha + Hash je Datei")
            open(os.path.join(h, "windows_io.py"), "ab").write(b"\n# halb\n")
            check(P.ki_helfer_platte_version(h) is None, "W1: Datei passt nicht zum Marker → Satz gilt als fehlend (kein Start)")
            P._ki_helfer_satz_schreiben(h, satz, "c" * 40)
            os.remove(os.path.join(h, P.KI_HELFER_MARKER))
            check(P.ki_helfer_platte_version(h) is None, "W1: ohne Marker (Tausch abgebrochen) kein Start")
            P._ki_helfer_satz_schreiben(h, satz, "c" * 40)
            src = open(os.path.join(WURZEL, "mt5-copier", "panel.py"), encoding="utf-8").read()
            q = src[src.index("def _ki_helfer_satz_schreiben("):src.index("def _ki_helfer_satz_gleich(")]
            check(q.index("os.remove(os.path.join(ordner, KI_HELFER_MARKER))") < q.index("for f in KI_HELFER_DATEIEN:") < q.index("ziel = os.path.join(ordner, KI_HELFER_MARKER)"),
                  "Reihenfolge: Marker weg → Dateien → Marker zuletzt")
            check(all(s == "c" * 40 for p, s in rufe[-4:]) and [p for p, s in rufe[-4:]] == ["pc-helfer/" + f for f in P.KI_HELFER_DATEIEN],
                  "Dateien aus genau dem Stand sha geholt")
            check(open(os.path.join(h, "ki_helfer.log")).read() == "bleibt" and json.load(open(os.path.join(h, "ki_helfer_config.json"))).get("befehle"),
                  "Log/config/Befehlsliste unangetastet")
            check(P.ki_helfer_platte_version(h) == K.VERSION, "Version auf der Platte lesbar")
    finally:
        shutil.rmtree(o, ignore_errors=True)


def satz_hash():
    import hashlib
    h = hashlib.sha256()
    for f in P.KI_HELFER_DATEIEN:
        b = open(os.path.join(WURZEL, "pc-helfer", f), "rb").read().replace(b"\r\n", b"\n")
        h.update(f.encode() + b"\0" + hashlib.sha256(b).hexdigest().encode() + b"\n")
    return h.hexdigest()


def t_version_pflicht():
    """Auflage W2 (Prüfer KE1): jede Änderung an pc-helfer erhöht VERSION — sonst erkennt das Panel den neuen Code nicht als neue Version."""
    pf = os.path.join(HIER, "pc_helfer_satz.json")
    d = json.load(open(pf, encoding="utf-8"))
    h = satz_hash()
    if h == d.get("hash"):
        check(d.get("version") == K.VERSION, f"Prüf-Datei: Hash passt und VERSION {K.VERSION} = {d.get('version')}")
    elif K.VERSION == d.get("version"):
        check(False, f"pc-helfer-Code geändert, VERSION ({K.VERSION}) aber nicht erhöht — VERSION in helfer_kern.py erhöhen, dann --satz-nachziehen")
    else:
        check(False, f"VERSION erhöht ({d.get('version')} → {K.VERSION}) — Prüf-Datei nachziehen: python3 tools/selftest_ke1_helfer_autostart.py --satz-nachziehen")
    check(list(d.get("dateien") or []) == list(P.KI_HELFER_DATEIEN), "Prüf-Datei deckt genau die verteilten Dateien ab")


def satz_nachziehen():
    pf = os.path.join(HIER, "pc_helfer_satz.json")
    d = json.load(open(pf, encoding="utf-8"))
    if satz_hash() != d.get("hash") and K.VERSION == d.get("version"):
        print(f"Abgelehnt: Code geändert, VERSION {K.VERSION} nicht erhöht.")
        return 1
    d.update(version=K.VERSION, hash=satz_hash(), dateien=list(P.KI_HELFER_DATEIEN))
    json.dump(d, open(pf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"pc_helfer_satz.json: {K.VERSION} {d['hash'][:12]}")
    return 0


def t_kb2():
    d = tempfile.mkdtemp(prefix="ke1b-")
    try:
        mit = os.path.join(d, "mit.py")
        ohne = os.path.join(d, "ohne.py")
        open(mit, "w").write("x = 1\nKI_VORRANG_AN = True\ndef ki_vorrang_beginnen(k32=None):\n    pass\n")
        open(ohne, "w").write("x = 1\n")
        alt_s = P._KI_VORRANG["schalter"]
        P._KI_VORRANG["schalter"] = False
        check(P.ki_helfer_kb2_ok(mit) is False, "KB2d: ohne ki_vorrang.json {\"vorrang\": true} → kein Autostart")
        P._KI_VORRANG["schalter"] = True
        check(P.ki_helfer_kb2_ok(mit) is True, "KB2: Panel-Kern aktiv + Schalter + order_bot mit Kern → ok")
        check(P.ki_helfer_kb2_ok(ohne) is False and P.ki_helfer_kb2_ok(os.path.join(d, "fehlt.py")) is False, "order_bot ohne KB2/fehlt → kein Autostart")
        alt = P.TV_ORDER_LOCK
        P.TV_ORDER_LOCK = __import__("threading").Lock()
        try:
            check(P.ki_helfer_kb2_ok(mit) is False, "TV_ORDER_LOCK ohne KI-Vorrang → kein Autostart")
        finally:
            P.TV_ORDER_LOCK = alt
        check(P.ki_helfer_kb2_ok(os.path.join(WURZEL, "mt5-copier", "order_bot.py")) is True, "echter order_bot.py dieses Stands trägt KB2")
        P._KI_VORRANG["schalter"] = alt_s
    finally:
        shutil.rmtree(d, ignore_errors=True)
    hw = open(os.path.join(WURZEL, "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    check('"Local\\\\ProphosPulsKommt-panel.py", "Local\\\\ProphosPulsKommt-order_bot.py"' in hw and "for name in KI_PULS_KOMMT:" in hw,
          "KB2 W2 (aus dem kb2-Test hierher): der Helfer prüft beide Ereignisse (windows_io.KI_PULS_KOMMT)")
    check(P.ki_helfer_lokal_an({"autostart": True}) and not P.ki_helfer_lokal_an({"autostart": 1}) and not P.ki_helfer_lokal_an(None),
          "lokaler Schalter nur echtes true")
    check(P.KI_HELFER_STOP == KH.STOP_DATEI and P.KI_HELFER_ENDE == KH.ENDE_DATEI and P.KI_HELFER_STATUS == KH.STATUS_DATEI,
          "Dateinamen Panel = Helfer")
    q = open(os.path.join(WURZEL, "pc-helfer", "ki_helfer.py"), encoding="utf-8").read()
    check('CreateMutexW(None, True, "Local\\\\ProphosKiHelfer")' in q and P.KI_HELFER_MUTEX == "Local\\ProphosKiHelfer", "Mutex-Name Panel = Helfer")
    src = open(os.path.join(WURZEL, "mt5-copier", "panel.py"), encoding="utf-8").read()
    i = src.index("def _ki_helfer_starten(")
    s = src[i:src.index("\n\n\n", i)]
    check("pythonw.exe" in s and "--autostart" in s and "0x08000000" in s and "shell=True" not in s, "Start: pythonw, --autostart, ohne Konsole, ohne Shell")
    check("threading.Thread(target=_ki_helfer_waechter, daemon=True).start()" in src and 'if os.name != "nt":\n        return' in
          src[src.index("def _ki_helfer_waechter("):], "Wächter läuft nur auf Windows")
    check("socket.socket(" not in src[src.index("# ══ KE1"):src.index("def _ki_helfer_waechter(")] and ".bind(" not in
          src[src.index("# ══ KE1"):src.index("def _ki_helfer_waechter(")], "kein neuer Port")


class Netz:
    def __init__(self):
        self.antworten = []

    def post(self, pfad, body):
        return self.antworten.pop(0) if self.antworten else {"frei": True, "schritt": None}


def t_helfer():
    import selftest_ka3_pc_helfer as T3
    d = tempfile.mkdtemp(prefix="ke1h-")
    try:
        uhr = T3.Uhr()
        fio = T3.FakeIO(uhr)
        fio.puls = False
        cfg = KH.cfg_lesen(d)
        n = Netz()
        h = KH.Helfer(fio, n, "pc-test01", cfg, lambda z: None, d, uhr=uhr, schlaf=uhr.schlaf)
        h.autostart = True
        h.takt()
        st = json.load(open(os.path.join(d, KH.STATUS_DATEI)))
        check(st.get("version") == K.VERSION and st.get("autostart") is True and st.get("pid") == os.getpid(), "Status-Datei: Version, autostart, pid")
        # neustart mitten in einer Schrittfolge: nicht enden
        open(os.path.join(d, KH.ENDE_DATEI), "w").write("neustart")
        h._leer_n = 0
        n.antworten = [{"frei": True, "schritt": {"id": 1, "aktion": {"typ": "warten", "sekunden": 1}}}]
        r1 = h.takt()
        r2 = h.takt()
        check(r1 is not None and r2 is not None, "„neustart“ mitten in einer Schrittfolge: Helfer arbeitet weiter")
        r3 = h.takt()                                   # zweiter leerer Takt
        r4 = h.takt()
        check(r3 is not None and r4 is None and "Leerlauf" in str(h.stop_grund), "„neustart“ erst nach zwei leeren Takten: Helfer endet")
        check(json.load(open(os.path.join(d, KH.STATUS_DATEI))).get("leer") is True, "Status beim Ende geschrieben (leer)")
        # stopp: sofort
        h2 = KH.Helfer(fio, Netz(), "pc-test01", cfg, lambda z: None, d, uhr=uhr, schlaf=uhr.schlaf)
        open(os.path.join(d, KH.ENDE_DATEI), "w").write("stopp")
        check(h2.takt() is None and "Panel: Stopp" in str(h2.stop_grund), "„stopp“ → Helfer endet sofort (wie Not-Aus)")
        os.remove(os.path.join(d, KH.ENDE_DATEI))
        # Not-Aus-Taste → Stopp-Datei, Panel startet nicht neu
        h3 = KH.Helfer(fio, Netz(), "pc-test01", cfg, lambda z: None, d, uhr=uhr, schlaf=uhr.schlaf)
        fio._not = True
        check(h3.takt() is None and os.path.exists(os.path.join(d, KH.STOP_DATEI)), "Not-Aus-Taste legt KI-HELFER-STOP.txt ab (Autostart bleibt aus)")
        fio._not = False
        q = open(os.path.join(WURZEL, "pc-helfer", "ki_helfer.py"), encoding="utf-8").read()
        i = q.index("def main(")
        m = q[i:]
        check("if a.autostart and os.path.exists(os.path.join(HIER, STOP_DATEI)):" in m and m.index("STOP_DATEI)):") < m.index("einzeln_sicher()") + 2000,
              "main: Autostart mit liegender Stopp-Datei endet sofort")
        check("((STOP_DATEI,) if not a.autostart else ())" in m, "main: Autostart löscht die Stopp-Datei nie (nur ein Start von Hand)")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_backend():
    os.environ.setdefault("PROPHOS_FRONTEND", "1")
    os.environ["SUPABASE_SERVICE_KEY"] = ""
    sys.path.insert(0, WURZEL)
    with contextlib.redirect_stdout(io.StringIO()):
        import app as A
    check(A.code_pfad_ok("pc-helfer/ki_helfer.py") and A.code_pfad_ok("pc-helfer/helfer_kern.py"), "/code/datei liefert pc-helfer/*.py")
    check(not A.code_pfad_ok("pc-helfer/profile/profil_eng.json") and not A.code_pfad_ok("pc-helfer/../app.py"), "nur oberste Ebene, kein ..")
    A._ki_pcs_cache.update(pcs=None, bis=0.0)
    check(A.ki_helfer_pc_feld("pc-aaa111", laden=lambda: {"pcs": ["pc-aaa111"]}, jetzt=1.0) is True, "ki_helfer_pc: PC in der Liste → true")
    check(A.ki_helfer_pc_feld("pc-bbb222", laden=lambda: {"pcs": ["pc-aaa111"]}, jetzt=2.0) is False, "ki_helfer_pc: nicht in der Liste → false")
    A._ki_pcs_cache.update(pcs=None, bis=0.0)

    def kaputt():
        raise RuntimeError("db")
    check(A.ki_helfer_pc_feld("pc-aaa111", laden=kaputt, jetzt=3.0) is None, "ki_helfer_pc: nicht lesbar → None (Panel ändert nichts)")
    rufe = []

    def zaehlt():
        rufe.append(1)
        raise RuntimeError("db")
    A._ki_pcs_cache.update(pcs=None, bis=0.0)
    for s in range(0, 30):
        A.ki_helfer_pc_feld("pc-aaa111", laden=zaehlt, jetzt=100.0 + s)
    n30 = len(rufe)
    A.ki_helfer_pc_feld("pc-aaa111", laden=zaehlt, jetzt=161.0)
    check(n30 == 1 and len(rufe) == 2, f"H1: Fehlschlag 30–60 s gemerkt (30 Abrufe in 30 s → {n30} DB-Frage, nach 61 s wieder)")
    A._ki_pcs_cache.update(pcs=None, bis=0.0)
    h = A.ki_helfer_herz_lesen("0.9.2|wartet|läuft", jetzt=5.0)
    check(h == {"version": "0.9.2", "zustand": "wartet", "grund": "läuft", "at": 5.0} and A.ki_helfer_herz_lesen("") is None, "Herzschlag gelesen")
    src = open(os.path.join(WURZEL, "app.py"), encoding="utf-8").read()
    ps = open(os.path.join(WURZEL, "mt5-copier", "panel.py"), encoding="utf-8").read()
    tk = ps[ps.index("def ki_helfer_takt("):ps.index("def _ki_helfer_waechter(")]
    check('_tab_stand_holen(pc, TAB_NL.get("grund") or "")' in tk and '_tab_stand_holen(pc, "")' not in tk,
          "H2: Zusatzabruf schickt die Spur des Neulade-Wächters (löscht den Neulade-Grund nicht)")
    check('"ki_helfer_pc": ki_helfer_pc_feld(pc)' in src and '"helfer_panel": _ki_helfer_panel.get(pc)' in src, "Feld am Tab-Stand + Anzeige in /admin/ki/status")


if __name__ == "__main__":
    if "--satz-nachziehen" in sys.argv:
        sys.exit(satz_nachziehen())
    t_version_pflicht()
    t_schalter()
    t_abstand()
    t_bitgleich()
    t_takt()
    t_status_alt()
    t_sync()
    t_kb2()
    t_helfer()
    t_backend()
    print()
    print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} ROT: " + " | ".join(FEHLER))
    sys.exit(1 if FEHLER else 0)
