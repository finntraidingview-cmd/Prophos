#!/usr/bin/env python3
"""Selbsttest AP4 (30.11.2026): Funded-Planer — eine pausierte Firma (an=false) für einzelne IDs freigeben über `an_ids` in der Firmen-Regel.
Prüft fdp_an_ids (rein rechnend) und den Weg durch ap_regel_finden: freigegebene ID findet die Apex-Regel, jede andere nicht; ohne an_ids bitgleich.
Nur erfundene IDs. Aufruf: PROPHOS_FRONTEND=1 python3 tools/selftest_ap4_an_ids.py"""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
os.environ.setdefault("PROPHOS_FRONTEND", "1")
os.environ["SUPABASE_SERVICE_KEY"] = ""
import app  # noqa: E402

FEHLER = []


def check(ok, text):
    print(("  ✓ " if ok else "  ✗ ") + text)
    if not ok:
        FEHLER.append(text)


A, B, C = "aaaaaaaa-0000-4000-8000-000000000001", "bbbbbbbb-0000-4000-8000-000000000002", "cccccccc-0000-4000-8000-000000000003"
APEX = {"name": "Apex Trader", "namen": ["apextrader", "apex"], "an": False, "an_ids": [A, B], "je_groesse": {"100000": {"dd": 3000}}}
TDFY = {"name": "Tradeify", "namen": ["tradeify"], "an": True}
TOPS = {"name": "Topstep", "namen": ["topstep"], "an": False}
firmen = [TDFY, APEX, TOPS]
an = [f for f in firmen if f.get("an")]

print("1) fdp_an_ids")
check(app.fdp_an_ids(an, firmen, A) == [TDFY, APEX], "freigegebene ID A: Tradeify + Apex")
check(app.fdp_an_ids(an, firmen, B) == [TDFY, APEX], "freigegebene ID B: Tradeify + Apex")
check(app.fdp_an_ids(an, firmen, C) is an, "andere ID C: genau die eingeschalteten Firmen (dieselbe Liste)")
check(app.fdp_an_ids(an, firmen, "") is an and app.fdp_an_ids(an, firmen, None) is an, "ohne ID: unverändert")
check(app.fdp_an_ids(an, [TDFY, dict(APEX, an_ids=None), TOPS], A) == an, "an_ids null: unverändert")
check(app.fdp_an_ids(an, [TDFY, dict(APEX, an_ids=A), TOPS], A) == an, "an_ids als Text statt Liste: ignoriert (nur Listen zählen)")
check(app.fdp_an_ids([TDFY, APEX], firmen, A) == [TDFY, APEX], "Firma schon an: nicht doppelt")
check(app.fdp_an_ids([], [dict(APEX, an=True)], A) == [], "an=true ohne Eintrag in an: kommt nicht über an_ids dazu (nur pausierte Firmen)")
check(app.fdp_an_ids(an, firmen, A) is not an and an == [TDFY], "Eingabe-Liste bleibt unverändert")

print("2) Weg durch ap_regel_finden (wie an_von in fdp_planen)")
for uid, soll in ((A, True), (B, True), (C, False)):
    r = app.ap_regel_finden(app.fdp_an_ids(an, firmen, uid), "Apex Trader")
    check(bool(r) is soll, f"Apex für {'freigegebene' if soll else 'gesperrte'} ID {uid[:8]}: {'gefunden' if soll else 'nicht gefunden'}")
check(app.ap_regel_finden(app.fdp_an_ids(an, firmen, A), "Topstep") is None, "Topstep (an=false, ohne an_ids) bleibt auch für A aus")

print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
