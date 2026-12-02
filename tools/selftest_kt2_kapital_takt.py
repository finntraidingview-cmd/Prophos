#!/usr/bin/env python3
"""Selbsttest KT2 „Hermann Technologies im Kapital-Takt" (Finn 02.12.2026: Kapital-Reiter = die eine Quelle für „wo liegt Geld“).
KT1-Befund: _takt_gruppen nahm nur Gruppen mit Verwalter (Emin) — HT bekam Tageswerte nur beim Öffnen des Reiters.
Prüft (ohne Netz, mit Attrappen): (1) _takt_gruppen liefert ALLE Gruppen, HT ohne Verwalter-Marke; (2) Fehler in Gruppe A → Gruppe B rechnet
trotzdem; (3) für HT (ohne Verwalter) kein Sheet-Lesen/-Abgleich, nur Rechnen; Emin wie bisher mit Sheet, wenn fällig; (4) Rückgabe der
Fehlertexte; (5) GET /admin/kapital ohne ?gruppe wählt weiter die erste Gruppe MIT Verwalter; Takt-Schleife nutzt takt_lauf."""
import os
import sys
import types

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, WURZEL)

# flask/requests sind auf Railway da; hier genügen Attrappen, falls sie lokal fehlen (der Test ruft keine Route auf)
for name in ("flask", "requests"):
    try:
        __import__(name)
    except ImportError:
        m = types.ModuleType(name)
        if name == "flask":
            m.request = m.jsonify = m.g = None
        sys.modules[name] = m

import kapital_app as K  # noqa: E402

fehl = 0


def check(ok, text):
    global fehl
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        fehl += 1


HT, EMIN = "7ad374a1-c470-4b13-bf6b-24722f82739a", "90c616f3-3ec1-49cb-b3ba-8a267d0a43df"

# (1) alle Gruppen, HT ohne Verwalter
aufrufe = []


def sb_attrappe(methode, tabelle, params=None, **kw):
    aufrufe.append((methode, tabelle, dict(params or {})))
    return [{"id": HT, "verwalter_user_id": None}, {"id": EMIN, "verwalter_user_id": "6cceb3f3-dc78-48ee-8668-26081da3e70f"}]


alt_sb = K._sb
K._sb = sb_attrappe
try:
    gr = K._takt_gruppen()
finally:
    K._sb = alt_sb
check({g["id"] for g in gr} == {HT, EMIN}, "(1) _takt_gruppen: HT und Emin in der Taktliste")
check(next(g for g in gr if g["id"] == HT)["verwalter"] is False and next(g for g in gr if g["id"] == EMIN)["verwalter"] is True,
      "(1) HT ohne, Emin mit Verwalter-Marke")
check(aufrufe and "verwalter_user_id" not in {k for k in aufrufe[0][2] if k != "select"},
      "(1) kein Filter auf verwalter_user_id mehr in der Abfrage")
check("HT seit 02.12.2026 im Takt" in (K._takt_gruppen.__doc__ or ""), "(1) Docstring nennt den Grund (Finn 02.12.2026)")

# (2)+(3)+(4) takt_lauf
log = []


def quelle(gid):
    log.append(("quelle", gid))
    return {"sheet_id": "x"}


def faellig(q):
    log.append(("faellig", None))
    return True


def abgleich(gid, q):
    log.append(("sheet", gid))


def rechnen_fehler_ht(gid):
    log.append(("rechnen", gid))
    if gid == HT:
        raise RuntimeError("kaputt")


f = K.takt_lauf([{"id": HT, "verwalter": False}, {"id": EMIN, "verwalter": True}], quelle, faellig, abgleich, rechnen_fehler_ht)
check(("rechnen", EMIN) in log, "(2) Fehler bei HT → Emin rechnet trotzdem")
check(len(f) == 1 and f[0].startswith(HT[:8]) and "RuntimeError: kaputt" in f[0], f"(4) Fehlertext je Gruppe: {f}")
check(("quelle", HT) not in log and ("sheet", HT) not in log, "(3) HT: kein Sheet-Lesen, kein Sheet-Abgleich")
check(("sheet", EMIN) in log and log.index(("sheet", EMIN)) < log.index(("rechnen", EMIN)), "(3) Emin: Sheet wie bisher vor dem Rechnen")

log.clear()


def rechnen_fehler_emin(gid):
    log.append(("rechnen", gid))
    if gid == EMIN:
        raise ValueError("weg")


f2 = K.takt_lauf([{"id": EMIN, "verwalter": True}, {"id": HT, "verwalter": False}], quelle, faellig, abgleich, rechnen_fehler_emin)
check(("rechnen", HT) in log and len(f2) == 1, "(2) Fehler bei Emin → HT rechnet trotzdem")

log.clear()


def abgleich_fehler(gid, q):
    raise OSError("sheet down")


f3 = K.takt_lauf([{"id": EMIN, "verwalter": True}, {"id": HT, "verwalter": False}], quelle, faellig, abgleich_fehler, lambda g: log.append(("rechnen", g)))
check(("rechnen", HT) in log and ("rechnen", EMIN) not in log and len(f3) == 1, "(2) Sheet-Fehler bei Emin → HT rechnet trotzdem")
check(K.takt_lauf([], quelle, faellig, abgleich, rechnen_fehler_ht) == [] and K.takt_lauf(None, quelle, faellig, abgleich, rechnen_fehler_ht) == [],
      "(4) leere Liste / None → keine Fehler")

# (5) Quelltext: Schleife nutzt takt_lauf, GET-Standard unverändert
src = open(os.path.join(WURZEL, "kapital_app.py"), encoding="utf-8").read()
schleife = src[src.index("def _takt_schleife"):src.index("def _admin_uid")]
check("takt_lauf(_takt_gruppen()" in schleife and "kapital_fuer(gid, schreiben=True)" in schleife, "(5) _takt_schleife ruft takt_lauf mit kapital_fuer(schreiben=True)")
check('gid = next((x["id"] for x in gruppen if not x["ht"]), gruppen[0]["id"] if gruppen else "")' in src,
      "(5) GET /admin/kapital ohne ?gruppe: Standard weiter die erste Gruppe mit Verwalter")

print("\nALLES GRÜN" if not fehl else f"\n{fehl} FEHLER")
sys.exit(1 if fehl else 0)
