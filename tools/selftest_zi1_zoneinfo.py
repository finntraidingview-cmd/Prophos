#!/usr/bin/env python3
"""Selbsttest ZI1 (30.11.2026): app.py importiert ZoneInfo nirgends auf Modulebene („Import hier wie überall“). Fehlt der Import in einer Funktion,
wirft sie erst beim Aufruf NameError (GET /konto/abo-kuendigen: 500 seit FK1). Prüft per AST für ALLE Funktionen in app.py, dass jeder benutzte
Name aus PRUEF (ZoneInfo, timedelta, date) gebunden ist — Modulebene oder in der Funktion bzw. einer umschließenden Funktion importiert/zugewiesen.
Dazu FK1 echt aufgerufen (ohne ZoneInfo/timedelta im Namensraum): fk1_faelle mit Konto ohne Kauf-Buchung.
Aufruf:  python3 tools/selftest_zi1_zoneinfo.py [pfad/zu/app.py]"""
import ast
import os
import re
import sys
from datetime import date, datetime, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
APP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HIER, "..", "app.py")
SRC = open(APP, encoding="utf-8").read()
BAUM = ast.parse(SRC)
PRUEF = ("ZoneInfo", "timedelta", "date")
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


def gebunden(knoten):
    """Namen, die ein Knoten (Modul oder Funktion) direkt bindet: Importe, Zuweisungen, defs, Parameter, global — ohne verschachtelte defs."""
    out = set()
    if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
        a = knoten.args
        for x in a.args + a.kwonlyargs + getattr(a, "posonlyargs", []) + [a.vararg, a.kwarg]:
            if x is not None:
                out.add(x.arg)
    stapel = list(ast.iter_child_nodes(knoten))
    while stapel:
        n = stapel.pop()
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            out |= {(al.asname or al.name).split(".")[0] for al in n.names}
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
            continue                              # Inneres gehört der verschachtelten Funktion
        elif isinstance(n, ast.Lambda):
            continue
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.add(n.id)
        elif isinstance(n, ast.Global):
            out |= set(n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        stapel.extend(ast.iter_child_nodes(n))
    return out


MODUL = gebunden(BAUM)
lecks = []


def pruefe(knoten, aussen):
    for n in ast.iter_child_nodes(knoten):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            hier = aussen | gebunden(n)
            for m in ast.walk(n):
                if isinstance(m, ast.Name) and isinstance(m.ctx, ast.Load) and m.id in PRUEF and m.id not in hier and m.id not in MODUL:
                    lecks.append((m.lineno, n.name, m.id))
            pruefe(n, hier)
        elif isinstance(n, ast.ClassDef):
            pruefe(n, aussen)
        else:
            pruefe(n, aussen)


pruefe(BAUM, set())
lecks = sorted(set(lecks))
for z, fn, name in lecks:
    print(f"   Zeile {z}: {name} in {fn}() ohne Import")
check(not lecks, f"app.py: jede Nutzung von {', '.join(PRUEF)} hat einen Import im Gültigkeitsbereich ({len(lecks)} Lücken)")

# FK1 echt aufrufen — NUR mit dem, was app.py selbst bereitstellt (kein ZoneInfo/timedelta von außen)
NAMEN = {"pa1_iso", "FK1_FIRMA", "FK1_ZYKLUS_T", "FK1_ROT_T", "AK1_FRIST_T", "fk1_verlaengerung", "fk1_faelle"}   # AK1_FRIST_T (02.12.2026): Standard-Frist in fk1_faelle
teile = [ast.get_source_segment(SRC, n) for n in BAUM.body
         if (isinstance(n, ast.FunctionDef) and n.name in NAMEN)
         or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in NAMEN for t in n.targets))]
ns = {"re": re, "datetime": datetime, "timezone": timezone}
if "timedelta" in MODUL:
    from datetime import timedelta
    ns["timedelta"] = timedelta
exec("\n\n".join(teile), ns)
konto = {"id": "k1", "user_id": "u1", "firm": "FTMO Futures", "account_type": "challenge", "name": "50k", "external_id": "FTMO123456",
         "created_at": "2026-11-01T22:30:00Z"}   # 02:30 Dubai am 02.11. → Kauf 02.11.
try:
    r = ns["fk1_faelle"]([konto], {"k1": {"archived": True, "reason": "blown"}}, {}, date(2026, 11, 30), {})
    check(len(r) == 1 and r[0]["kauf"] == "2026-11-02" and r[0]["verlaengert_am"] == "2026-12-02" and r[0]["rot"], "fk1_faelle ohne Kauf-Buchung: Dubai-Tag, 02.12. rot")
except NameError as e:
    check(False, f"fk1_faelle wirft NameError ({e})")
quelle = ast.get_source_segment(SRC, next(n for n in BAUM.body if isinstance(n, ast.FunctionDef) and n.name == "konto_abo_kuendigen"))
check(re.search(r"from zoneinfo import ZoneInfo[\s\S]*ZoneInfo\(\"Asia/Dubai\"\)", quelle) is not None, "konto_abo_kuendigen: Import vor ZoneInfo(\"Asia/Dubai\")")

print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} FEHLER: {FEHLER}")
sys.exit(1 if FEHLER else 0)
