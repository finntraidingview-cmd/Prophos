#!/usr/bin/env python3
"""Selbsttest LB1 (02.12.2026, LO2 PC von EzPoker pc-40mali: Leitung ausgelastet, „/" holte bei jedem Aufruf 4,6–8,8 MB → Tab „lädt nicht").
Lokales Backend liefert die Oberfläche sofort aus dem Zwischenspeicher. Echt aus app.py per AST: index, frontend_version und die LB1-Bausteine;
Netz (Railway /code/…, pages.dev), Flask-Antwort und Threads sind Attrappen (Threads laufen sofort, damit der Test fest ist), Platte echt (Temp-Ordner).
Prüft: zweiter Aufruf sofort aus dem Speicher · neue VERSION → neue Seite · Netz weg → letzte gute Fassung (auch nach Neustart von der Platte) ·
abgeschnittene/kaputte Antwort nie gespeichert · ohne PROPHOS_FRONTEND / auf Railway unverändert · nie zwei Abrufe gleichzeitig.
Aufruf:  python3 tools/selftest_lb1_frontend_speicher.py"""
import ast
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time

HIER = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HIER, "..", "app.py"), encoding="utf-8").read()
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


NAMEN = {"LB1_PRUEF_S", "LB1_FEHL_S", "LB1_DATEI", "_LB1_BUILD_RE", "_lb1", "_lb1_lock", "_lb1_abruf", "lb1_seite_ok", "lb1_neuer", "_lb1_dateien",
         "_lb1_platte_laden", "_lb1_speichern", "_lb1_holen", "_lb1_pruefen", "_lb1_hintergrund", "_lb1_ausliefern", "_lb1_kalt", "LB1_WARTE_S", "LB1_STAND_S", "LB1_STAND_TIMEOUT", "_lb1_stand_holen", "_lb1_stand_frisch", "index", "frontend_version",
         "_frontend_ver", "_FRONTEND_VER_RE"}
teile = []
for n in ast.parse(SRC).body:
    if isinstance(n, ast.FunctionDef) and n.name in NAMEN:
        teile.append(ast.get_source_segment(SRC, n))
    elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in NAMEN for t in n.targets):
        teile.append(ast.get_source_segment(SRC, n))

ORDNER = tempfile.mkdtemp(prefix="lb1_")
NETZ = {"stand": None, "sha": "s1", "datei_sha": "s1", "langsam": 0.0, "seite": None, "pages": None, "seiten_abrufe": 0, "stand_abrufe": 0, "pages_abrufe": 0}


class Antw:
    def __init__(s, inhalt=b"", status=200, js=None, headers=None):
        s.headers = headers or {}
        s.content, s.status_code, s.ok, s._js, s.text = inhalt, status, status == 200, js, inhalt.decode("utf-8", "replace") if inhalt else ""

    def json(s):
        return s._js


def code_holen(pfad, timeout=10):
    if pfad == "/code/stand":
        NETZ["stand_abrufe"] += 1
        return Antw(b"{}", js={"version": NETZ["stand"], "sha": NETZ["sha"]}) if NETZ["stand"] else None
    if pfad == "/code/datei/prophos.html":
        NETZ["seiten_abrufe"] += 1
        time.sleep(NETZ["langsam"])
        return Antw(NETZ["seite"], headers={"X-Code-Sha": NETZ["datei_sha"]}) if NETZ["seite"] is not None else None
    return None


class Requests:
    @staticmethod
    def get(url, timeout=10, headers=None):
        NETZ["pages_abrufe"] += 1
        if NETZ["pages"] is None:
            raise ConnectionError("offline")
        return Antw(NETZ["pages"])


class Resp:
    def __init__(s, data, status=200, mimetype=None):
        s.data, s.status, s.headers = data, status, {}


class SofortThread:
    def __init__(s, target, args=(), daemon=None):
        s.t, s.a = target, args

    def start(s):
        s.t(*s.a)

    def join(s, timeout=None):
        pass


class Th:
    Lock = staticmethod(threading.Lock)
    Thread = SofortThread
    get_ident = staticmethod(threading.get_ident)


ns = {"re": re, "os": os, "json": json, "time": time, "threading": Th, "Response": Resp, "requests": Requests, "_code_holen": code_holen,
      "send_from_directory": lambda d, f: ("lokal", f), "__file__": os.path.join(ORDNER, "app.py")}
exec("\n\n".join(teile), ns)
check(all(x in ns for x in NAMEN), "LB1-Bausteine in app.py gefunden")
ok_fn, neuer = ns["lb1_seite_ok"], ns["lb1_neuer"]
L = ns["_lb1"]
CACHE = os.path.join(ORDNER, "prophos.cache.html")


def seite(build, ende=True, zeile=True):
    s = b"<!doctype html><html><head><title>Prophos</title></head><body>" + b"x" * 60000
    if zeile:
        s += f"<script>const OS_TAB_BUILD = '{build}'</script>".encode()
    return s + (b"\n</body>\n</html>\n" if ende else b"<scr")


def aufruf():
    r = ns["index"]()
    if isinstance(r, tuple):
        return r[0]
    m = ns["_LB1_BUILD_RE"].search(r.data)
    return m.group(1).decode() if m else r.data


def neustart():
    L.update(inhalt=None, build=None, fuer=None, platte=False, pruef_at=0.0, fehl_at=0.0, stand_fehl_at=0.0)
    ns["_frontend_ver"].update(at=0.0, wert=None, sha=None)


def zaehler():
    return NETZ["seiten_abrufe"], NETZ["pages_abrufe"]


# ── rein rechnend ──
check(ok_fn(seite("2026-12-02.10")) == "2026-12-02.10", "vollständige Seite → Build")
check(ok_fn(seite("2026-12-02.10", ende=False)) is None, "abgeschnitten (kein </html>) → ungültig")
check(ok_fn(seite("2026-12-02.10", zeile=False)) is None and ok_fn(b"<html>" + b"OS_TAB_BUILD" + b"</html>") is None, "ohne Build-Zeile / zu klein → ungültig")
check(ok_fn(b"<!doctype html>" + b"y" * 60000 + b"const OS_TAB_BUILD = 'abc'</html>") is None and ok_fn(None) is None, "Build-Zeile unlesbar / None → ungültig")
check(neuer("2026-12-02.11", "2026-12-02.10") and not neuer("2026-12-02.10", "2026-12-02.10") and neuer("2026-12-03.1", "2026-12-02.999")
      and not neuer("2026-12-02.9", "2026-12-02.10") and not neuer("", "2026-12-02.1") and neuer("2026-12-02.1", None), "Versionsvergleich Datum + Zahl (numerisch)")

os.environ.pop("RAILWAY_ENVIRONMENT", None)
os.environ.pop("RAILWAY_GIT_COMMIT_SHA", None)

# ── ohne PROPHOS_FRONTEND (Mac): unverändert lokale Datei, kein Netz, nichts gespeichert ──
os.environ.pop("PROPHOS_FRONTEND", None)
NETZ.update(stand="2026-12-02.10", seite=seite("2026-12-02.10"))
check(aufruf() in ("lokal",) and zaehler() == (0, 0) and not os.path.exists(CACHE), "ohne PROPHOS_FRONTEND: lokale Datei, kein Abruf, kein Speicher")
os.environ["RAILWAY_ENVIRONMENT"] = "production"
os.environ["PROPHOS_FRONTEND"] = "https://prophos.pages.dev/prophos"
check("prophos.pages.dev" in str(ns["index"]().data) and zaehler() == (0, 0), "auf Railway: weiter nur der Hinweis, kein Abruf")
os.environ.pop("RAILWAY_ENVIRONMENT")

# ── 1. erster Aufruf ohne Speicher: heutiger Weg, Ergebnis gespeichert ──
check(aufruf() == "2026-12-02.10" and zaehler() == (1, 0) and ok_fn(open(CACHE, "rb").read()) == "2026-12-02.10", "1. Aufruf: von Railway, auf Platte gespeichert")
# ── 2. zweiter Aufruf sofort aus dem Speicher ──
NETZ["seite"] = seite("2026-12-02.99")   # Railway hätte schon Neueres — darf ohne neue VERSION NICHT geholt werden
for i in range(3):
    check(aufruf() == "2026-12-02.10" and zaehler() == (1, 0), f"Aufruf {i + 2}: sofort aus dem Speicher, keine Seite geladen")
check(NETZ["stand_abrufe"] == 1, f"Hintergrund fragt nur die kleine VERSION, höchstens alle LB1_PRUEF_S ({NETZ['stand_abrufe']}×)")

# ── 3. Push: VERSION neuer → „/" holt sofort die neue Seite (Neulade-Wächter ?bwcheck) ──
NETZ["seite"] = seite("2026-12-02.11")
ns["_frontend_ver"].update(at=time.time(), wert="2026-12-02.11")   # wie /mt5-copier/VERSION nach dem Push
check(aufruf() == "2026-12-02.11" and zaehler() == (2, 0), "neue VERSION → neue Seite im selben Aufruf")
check(aufruf() == "2026-12-02.11" and zaehler() == (2, 0), "danach wieder sofort aus dem Speicher")
# über die VERSION-Route: Push erkannt → Seite schon im Hintergrund geholt, „/" danach ohne Wartezeit
NETZ.update(stand="2026-12-02.12", seite=seite("2026-12-02.12"))
ns["_frontend_ver"]["at"] = 0.0
v = ns["frontend_version"]().data
check(v == "2026-12-02.12" and zaehler() == (3, 0) and L["build"] == "2026-12-02.12", "VERSION-Route erkennt Push → Seite im Hintergrund geholt")
check(aufruf() == "2026-12-02.12" and zaehler() == (3, 0), "„/“ danach sofort mit der neuen Seite")
# VERSION hochgezählt ohne neue Seite (nur Backend) → einmal geholt, dann gilt der Speicher für diese VERSION
NETZ["seite"] = seite("2026-12-02.12")
ns["_frontend_ver"].update(at=time.time(), wert="2026-12-02.13", sha="s1")
check(aufruf() == "2026-12-02.12" and zaehler() == (4, 0) and L["fuer"] == "2026-12-02.13", "VERSION ohne neue Seite: einmal geholt, gilt jetzt für .13")
check(aufruf() == "2026-12-02.12" and zaehler() == (4, 0), "… und wird nicht bei jedem Aufruf neu geholt")

# ── 4. abgeschnittene / kaputte Antwort wird nie gespeichert ──
for name, kaputt in (("abgeschnitten", seite("2026-12-02.14", ende=False)), ("ohne Build", seite("2026-12-02.14", zeile=False)), ("Login-Seite", b"<html>login</html>")):
    NETZ["seite"] = kaputt
    L["fehl_at"] = 0.0
    ns["_frontend_ver"].update(at=time.time(), wert="2026-12-02.14")
    r = aufruf()
    check(r == "2026-12-02.12" and L["build"] == "2026-12-02.12" and ok_fn(open(CACHE, "rb").read()) == "2026-12-02.12",
          f"{name}: nicht gespeichert, letzte gute Fassung ausgeliefert, Platte unverändert")

# ── 5. Netz weg → letzte gute Fassung, sofort; kein Dauer-Versuch ──
NETZ.update(seite=None, pages=None, stand=None)
L["fehl_at"] = 0.0
ns["_frontend_ver"].update(at=time.time(), wert="2026-12-02.15")
a0 = zaehler()
check(aufruf() == "2026-12-02.12" and zaehler()[0] == a0[0] + 1, "Netz weg + neue VERSION: ein Versuch, dann letzte gute Fassung")
a1 = zaehler()
check(aufruf() == "2026-12-02.12" and zaehler() == a1, "danach LB1_FEHL_S lang kein Vordergrund-Versuch (sofort aus dem Speicher)")
# Neustart des Backends, Netz weg → Fassung von der Platte (nicht die ältere lokale Datei)
neustart()
check(aufruf() == "2026-12-02.12", "Neustart + Netz weg → letzte gute Fassung von der Platte")
check(L["fuer"] == "2026-12-02.13", "Platte merkt auch die VERSION, für die die Fassung gilt (.13)")
# kaputte Datei auf der Platte zählt nicht
neustart()
open(CACHE, "wb").write(seite("2026-12-02.16", ende=False))
check(aufruf() == "lokal", "abgeschnittene Datei auf der Platte → wird nicht genutzt (heutiger Weg → lokale Datei)")

# ── 6. pages.dev hinkt nach: gilt nur für den eigenen Build, nicht für die neuere VERSION ──
neustart()
NETZ.update(seite=None, pages=seite("2026-12-02.16"))
ns["_frontend_ver"].update(at=time.time(), wert="2026-12-02.17")
check(aufruf() == "2026-12-02.16" and L["fuer"] == "2026-12-02.16", "pages.dev-Fassung .16 gilt nur für .16 (VERSION .17 wird später erneut geholt)")
NETZ.update(seite=seite("2026-12-02.17"))
L["fehl_at"] = 0.0
check(aufruf() == "2026-12-02.17", "sobald Railway .17 liefert → neue Seite")

# ── 7. nie zwei Abrufe gleichzeitig ──
NETZ.update(stand="2026-12-02.18", seite=seite("2026-12-02.18"))
ns["_lb1_abruf"].acquire()
a2 = zaehler()
ns["_lb1_pruefen"]("https://x", None)
check(zaehler() == a2 and NETZ["stand_abrufe"] >= 0, "läuft schon ein Abruf → Hintergrund-Prüfung tut nichts")
ns["_lb1_abruf"].release()

# ── 8. Rolling-Deploy (Prüfer 02.12.): Stand von der neuen Instanz (.20, sha s2), Datei von der alten (.19, sha s1) ──
neustart()
NETZ.update(stand="2026-12-02.19", sha="s1", datei_sha="s1", seite=seite("2026-12-02.19"), pages=None)
ns["_frontend_ver"].update(at=0.0)
ns["frontend_version"]()
check(aufruf() == "2026-12-02.19" and L["fuer"] == "2026-12-02.19", "Ausgang: .19 im Speicher")
NETZ.update(stand="2026-12-02.20", sha="s2")
ns["_frontend_ver"].update(at=0.0)
a3 = zaehler()
ns["frontend_version"]()   # Hook holt im Hintergrund — Datei kommt noch von der alten Instanz
check(zaehler()[0] == a3[0] + 1 and L["fuer"] == "2026-12-02.19", "Datei-Sha ≠ Stand-Sha → alte Seite gilt NICHT für .20 (bleibt veraltet markiert)")
ns["_frontend_ver"].update(at=0.0)
ns["frontend_version"]()
check(zaehler()[0] == a3[0] + 1 and aufruf() == "2026-12-02.19" and zaehler()[0] == a3[0] + 1, "danach LB1_FEHL_S Pause: weder Hook noch „/“ laden erneut 5 MB")
NETZ.update(datei_sha="s2", seite=seite("2026-12-02.20"))
L["fehl_at"] = 0.0
check(aufruf() == "2026-12-02.20" and L["fuer"] == "2026-12-02.20", "nach der Pause: neue Instanz liefert .20 → neue Seite")

# ── 9. echte Threads: Kaltstart nur EIN Abruf; „/“ wartet höchstens LB1_WARTE_S ──
ns["threading"] = threading
neustart()
os.remove(CACHE)
NETZ.update(langsam=0.4, stand=None, seite=seite("2026-12-02.21"))
a4 = zaehler()
erg = []
ts = [threading.Thread(target=lambda: erg.append(aufruf())) for _ in range(4)]
for t in ts:
    t.start()
for t in ts:
    t.join()
check(zaehler()[0] == a4[0] + 1 and erg == ["2026-12-02.21"] * 4, f"Kaltstart mit 4 gleichzeitigen Aufrufen: 1 Abruf, alle bekommen die Seite → {erg}")
ns["LB1_WARTE_S"] = 0.2
NETZ.update(langsam=1.0, seite=seite("2026-12-02.22"))
ns["_frontend_ver"].update(at=time.time(), wert="2026-12-02.22", sha="s2")
t0 = time.time()
r = aufruf()
dauer = time.time() - t0
check(r == "2026-12-02.21" and dauer < 0.6, f"langsame Leitung: „/“ nach höchstens LB1_WARTE_S mit der letzten guten Fassung ({dauer:.2f} s)")
t0 = time.time()
r2 = aufruf()
check(r2 == "2026-12-02.21" and time.time() - t0 < 0.4, "zweiter Aufruf während des Abrufs: startet keinen zweiten, wartet nur die Restzeit")
time.sleep(1.2)
check(aufruf() == "2026-12-02.22" and zaehler()[0] == a4[0] + 2, "Abruf lief weiter und ist fertig → danach die neue Seite (genau 1 weiterer Abruf)")

# ── 10. LB1b (Prüfer-Stopp 02.12.2026): nach Neustart erst die VERSION fragen; Speicher nie rückwärts ──
ns["LB1_WARTE_S"] = 30
NETZ.update(langsam=0.0, stand="2026-12-02.40", sha="s9", datei_sha="s9", seite=seite("2026-12-02.40"), pages=None)
neustart()
check(ok_fn(open(CACHE, "rb").read()) == "2026-12-02.22", "Ausgang: alte Platten-Kopie .22, im Netz schon .40")
s0, a5 = NETZ["stand_abrufe"], zaehler()
check(aufruf() == "2026-12-02.40" and NETZ["stand_abrufe"] == s0 + 1 and zaehler()[0] == a5[0] + 1,
      "Neustart + alte Platten-Kopie + neue VERSION im Netz → erst /code/stand, dann die NEUE Seite (nicht die alte Kopie)")
check(ok_fn(open(CACHE, "rb").read()) == "2026-12-02.40", "… und die Platte trägt jetzt .40")
s1 = NETZ["stand_abrufe"]
check(aufruf() == "2026-12-02.40" and NETZ["stand_abrufe"] == s1, "zweiter Aufruf innerhalb LB1_STAND_S: keine neue Versionsabfrage, sofort aus dem Speicher")
neustart()
NETZ.update(stand=None, seite=None, pages=None)
s2, a6 = NETZ["stand_abrufe"], zaehler()
check(aufruf() == "2026-12-02.40" and NETZ["stand_abrufe"] == s2 + 1 and zaehler() == a6, "Neustart ohne Netz → letzte gute Kopie (einziger Fall ohne Prüfung)")
check(aufruf() == "2026-12-02.40" and NETZ["stand_abrufe"] == s2 + 1, "Netz weg: LB1_STAND_S lang kein neuer Versuch (kein 5-s-Warten je Aufruf)")
check(ns["_lb1_speichern"](seite("2026-12-02.35")) is None and L["build"] == "2026-12-02.40" and ok_fn(open(CACHE, "rb").read()) == "2026-12-02.40",
      "älterer Build (.35, z. B. pages.dev hinkt) überschreibt weder Speicher noch Platte")
check(ns["_lb1_speichern"](seite("2026-12-02.40")) == "2026-12-02.40" and ns["_lb1_speichern"](seite("2026-12-02.41")) == "2026-12-02.41", "gleicher/neuerer Build wird gespeichert")

# ── Quelltext: heutiger Weg bleibt Rückfall ──
ix = SRC[SRC.index("def index():"):SRC.index("# ── Frontend-Version für den Build-Wächter")]
check("_lb1_ausliefern(remote)" in ix and "if remote:" in ix and 'send_from_directory(".", "prophos.html")' in ix and "RAILWAY_ENVIRONMENT" in ix,
      "index: Speicher nur mit PROPHOS_FRONTEND, lokale Datei bleibt letzter Rückfall")

shutil.rmtree(ORDNER, ignore_errors=True)
print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
