#!/usr/bin/env python3
"""Selbsttest WF2a „POST /admin/wd-plaene überspringt deaktivierte Konten“ (02.12.2026, Befund WF1: EzPoker · Tradeify 150k …0669 · HT, deaktiviert seit 27.11.,
bekam einen WD-Plan — nur der GET filterte accounts.deaktiviert_at).

Ohne Netz: echte Route über den Flask-Test-Client, Anmeldung/Gate und DB nachgebaut (Platzhalter-IDs). Geprüft: (1) deaktiviertes Konto → kein Plan, Grund
„Konto deaktiviert“, kein Insert; (2) Konto nicht lesbar → kein Plan (fail-closed), Grund genannt; (3) aktives Konto läuft am Riegel vorbei; (4) Select liest
deaktiviert_at mit, Prüfung steht nach dem Besitz-Check.
Aufruf:  python3 tools/selftest_wf2a_wd_deaktiviert.py"""
import os
import sys

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, WURZEL)
FEHLER = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        FEHLER.append(text)


SRC = open(os.path.join(WURZEL, "app.py"), encoding="utf-8").read()
try:
    compile(SRC, "app.py", "exec")
    check(True, "(0) app.py übersetzt")
except SyntaxError as e:
    check(False, f"(0) app.py übersetzt nicht: {e}")

import app  # noqa: E402

UID = "00000000-0000-0000-0000-0000000000b1"
MID = "00000000-0000-0000-0000-0000000000c1"
LAGE = {"deaktiviert_at": "2026-11-27T10:00:00+00:00", "kaputt": False}
INSERTS = []


def sb_select(tab, params):
    if tab == "accounts":
        if LAGE["kaputt"]:
            raise RuntimeError("Supabase weg (Test)")
        return [{"id": MID, "user_id": UID, "name": "150k TDFY0669 → Winning Days", "firm": "Tradeify", "waiting_payout_since": None,
                 "account_type": "winning_days", "echtgeld": False, "deaktiviert_at": LAGE["deaktiviert_at"]}]
    return []


app._planer_schreib_gate = lambda: None
app._wd_login = lambda: (UID, None)
app._admin_nur_uid = lambda: None
app._admin_darf_uid = lambda u: True
app._ap_sperren = lambda: {}
app._payout_offen_ids = lambda mids: set()
app._wd_sl_fest_lesen = lambda: {}
app._wd_sl_schutz_lesen = lambda: {}
app._wd_sl_kontext = lambda *a, **k: (None, {}, [], [])
app.sb_select = sb_select
app.sb_insert = lambda tab, body: INSERTS.append((tab, body)) or {"id": "neu"}
cl = app.app.test_client()
BODY = {"plaene": [{"master_account_id": MID, "user_id": UID, "planned_for": "2026-12-03", "symbol": "MNQ"}]}


def post():
    INSERTS.clear()
    r = cl.post("/admin/wd-plaene", json=BODY, headers={"sb-token": "x"})
    return r.status_code, (r.get_json(silent=True) or {})


code, d = post()
ueb = d.get("uebersprungen") or []
check(code == 200 and d.get("angelegt") == [] and not INSERTS and ueb and ueb[0].get("grund") == "Konto deaktiviert" and ueb[0].get("master_account_id") == MID,
      f"(1) deaktiviertes Konto → kein Plan, Grund „Konto deaktiviert“ → {code} {ueb}")

LAGE["kaputt"] = True
code, d = post()
ueb = d.get("uebersprungen") or []
check(d.get("angelegt") == [] and not INSERTS and ueb and "nicht lesbar" in str(ueb[0].get("grund")) and "kein Plan" in str(ueb[0].get("grund")),
      f"(2) Konto nicht lesbar → kein Plan (fail-closed) → {ueb}")
LAGE["kaputt"] = False

LAGE["deaktiviert_at"] = None
code, d = post()
check(not any(z.get("grund") == "Konto deaktiviert" for z in d.get("uebersprungen") or []), f"(3) aktives Konto: kein Deaktiviert-Grund ({code})")

i = SRC.index("\ndef admin_wd_plaene(")
r = SRC[i:SRC.index("\n\n\n", i)]
j = r.index('"Konto gehört nicht zu dieser ID"')
check('"select": "id,user_id,name,firm,waiting_payout_since,account_type,echtgeld,deaktiviert_at"' in r and j < r.index("WD_GRUND_DEAKTIVIERT"),
      "(4) POST liest deaktiviert_at mit, Prüfung nach dem Besitz-Check")

print()
if FEHLER:
    print(f"✗ {len(FEHLER)} Fehler")
    sys.exit(1)
print("✓ alle Prüfungen bestanden")
