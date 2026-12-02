#!/usr/bin/env python3
"""Selbsttest PA3d „PC aus im WD-Farmer: warten, PC zurück → über den Server-Weg anlegen“ (Finn 02.12.2026: „PC aus → einfach keine Trades planen; wenn der PC
wieder erreichbar ist, wieder weitermachen“; Prüfer-Stopp zu d6bbcefc: der Tab-Rückfall ist nicht gleichwertig zum POST).

Ohne Netz: echte Route POST /admin/wd-plaene und echter Takt wd_pc_wartet_tick (interner POST) über import app, DB-Attrappen, Platzhalter-IDs. Geprüft:
(1) PC aus → kein Plan, uebersprungen mit AP_GRUND_PC_AUS (Mac setzt die Zeile inaktiv), Eingangszeile gemerkt; (2) Gates zuerst: Firma gesperrt / Payout offen →
weiterhin ihr eigener Grund, nichts gemerkt; (3) None → wie ohne Riegel; (4) Frontend-Anker: Tab und Mac reaktivieren den Hinweis „PC aus“ nie (kein Tab-Rückfall);
(5) Takt, PC weiter aus → nichts, kein Alarm; (6) Takt, PC zurück → Plan über den POST-Weg (Würfel = TP/Kontrakte der gemerkten Zeile, Start ab jetzt), Zeile wie
beim Mac, Eintrag weg; (7) Takt, PC zurück, aber jetzt Payout offen → Grund in die Zeile, kein Plan; (8) Startzeit rein: Fensterende, Marktpause, Abstand.
Aufruf:  python3 tools/selftest_pa3d_wd_pc_aus.py"""
import contextlib
import io
import os
import random
import sys
from datetime import datetime, timedelta, timezone

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, W)
FEHLER = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        FEHLER.append(text)


SRC = open(os.path.join(W, "app.py"), encoding="utf-8").read()
HTML = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
try:
    compile(SRC, "app.py", "exec")
    check(True, "(0) app.py übersetzt")
except SyntaxError as e:
    check(False, f"(0) app.py übersetzt nicht: {e}")

import app  # noqa: E402

UID = "00000000-0000-0000-0000-0000000000b1"
MID = "00000000-0000-0000-0000-0000000000c1"
HEUTE = app._wd_dubai_heute()
LAGE = {"payout": set(), "gesperrt": False, "pc_aus": {UID}}
INSERTS, ALARME, SETTINGS, GELOESCHT, ZEILEN_UPD = [], [], {}, [], []
ZEILE = {"tag": HEUTE, "user_id": UID, "status": "geplant", "start_um": "2026-12-02T03:00:00+00:00", "updated_at": "u1",
         "konten": [{"id": MID, "aktiv": False, "hinweis": None, "plan_id": None}, {"id": "andere", "aktiv": True, "start_um": None}]}


class R:
    status_code = 201

    def raise_for_status(self):
        return None


def sb_select(tab, params):
    if tab == "accounts":
        return [{"id": MID, "user_id": UID, "name": "150k TDFY0001 → Winning Days", "firm": "Tradeify", "waiting_payout_since": None,
                 "account_type": "winning_days", "echtgeld": False, "deaktiviert_at": None}]
    if tab == "wd_tagesplan":
        return [dict(ZEILE, konten=[dict(k) for k in ZEILE["konten"]])]
    if tab == "wd_farmer_regeln":
        return [{"tz": "Asia/Dubai", "start_hhmm": "00:00", "bis_hhmm": "23:58"}]
    return []


USER_SETTINGS = []   # PA3e: was ein Login selbst schreiben kann — der Takt darf das nie lesen


def sb_all(tab, params):
    if tab == "wd_pc_wartet":
        return [dict(v) for v in SETTINGS.values()]
    if tab == "user_settings":
        return list(USER_SETTINGS)
    return []


def sb_anfrage(meth, url, **k):
    if url.endswith("/wd_pc_wartet") and meth == "POST":
        for z in k.get("json") or []:
            SETTINGS[f"{z['tag']}:{z['konto_id']}"] = dict(z)
    elif url.endswith("/wd_pc_wartet") and meth == "DELETE":
        p = k.get("params") or {}
        kk = f"{str(p.get('tag', '')).replace('eq.', '')}:{str(p.get('konto_id', '')).replace('eq.', '')}"
        SETTINGS.pop(kk, None)
        GELOESCHT.append(kk)
    elif "/user_settings" in url:
        raise AssertionError("PA3e: user_settings darf der WD-Farmer nicht mehr benutzen")
    return R()


def sb_update(tab, filt, upd):
    if tab == "wd_tagesplan":
        ZEILEN_UPD.append(upd)
        ZEILE.update(upd)
        return [dict(ZEILE)]
    return []


app._planer_schreib_gate = lambda: None
app._wd_login = lambda: (UID, None)
app._admin_nur_uid = lambda: None
app._admin_darf_uid = lambda u: True
app._ap_sperren = lambda: ({"x": 1} if LAGE["gesperrt"] else {})
app.ap_firma_gesperrt = lambda a, s: bool(s)
app._payout_offen_ids = lambda mids: set(LAGE["payout"])
app._wd_sl_fest_lesen = lambda: {}
app._wd_sl_schutz_lesen = lambda: {}
app._wd_sl_kontext = lambda *a, **k: (None, {}, [], [])
app.sb_select = sb_select
app._sb_all = sb_all
app._sb_anfrage = sb_anfrage
app._sb_pruefen = lambda r: None
app.sb_update = sb_update
app.sb_insert = lambda tab, body: INSERTS.append(dict(body)) or dict(body, id="plan-neu")
app.alarm_senden = lambda *a, **k: ALARME.append(a)
app.ap_pc_aus_ids = lambda *x: LAGE["pc_aus"]
cl = app.app.test_client()
ROW = {"master_account_id": MID, "user_id": UID, "planned_for": HEUTE, "master_symbol": "MNQZ6", "master_tp": 287, "master_contracts": 2,
       "start_um": "2026-12-02T03:00:00+00:00", "richtung": "buy"}


def post():
    INSERTS.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        r = cl.post("/admin/wd-plaene", json={"plaene": [dict(ROW)]}, headers={"sb-token": "x"})
    return r.get_json(silent=True) or {}


def grund(d):
    return next((u.get("grund") for u in d.get("uebersprungen") or [] if u.get("master_account_id") == MID), None)


# (1) PC aus
d = post()
check(not d.get("angelegt") and not INSERTS and grund(d) == app.AP_GRUND_PC_AUS, f"(1) PC aus → kein Plan, uebersprungen mit Grund „{grund(d)}“")
k_merk = f"{HEUTE}:{MID}"
check(k_merk in SETTINGS and SETTINGS[k_merk]["zeile"]["master_tp"] == 287 and SETTINGS[k_merk]["zeile"]["master_contracts"] == 2
      and SETTINGS[k_merk]["user_id"] == UID, "(1) Eingangszeile gemerkt (Tabelle wd_pc_wartet, nur Service-Key) — mit gewürfeltem TP/Kontrakten")
check(not ALARME, "(1) kein Alarm")
# (2) Gates zuerst
SETTINGS.clear()
LAGE["gesperrt"] = True
d = post()
check(grund(d) == app.AP_GRUND_GESPERRT and not SETTINGS, f"(2) Firma gesperrt + PC aus → Grund der Sperre, nichts gemerkt ({grund(d)})")
LAGE["gesperrt"] = False
LAGE["payout"] = {MID}
d = post()
check(grund(d) == app.WD_HINWEIS_PAYOUT and not SETTINGS, f"(2) Payout offen + PC aus → Payout-Grund (W1 holt es zurück), nichts gemerkt ({grund(d)})")
LAGE["payout"] = set()
# (3) None / leer
LAGE["pc_aus"] = None
d = post()
check(d.get("angelegt") and INSERTS and grund(d) is None and not SETTINGS, "(3) PC-Stand nicht lesbar (None) → angelegt wie ohne Riegel")
LAGE["pc_aus"] = set()
d = post()
check(d.get("angelegt") and INSERTS and not SETTINGS, "(3) PC an (leeres Set) → angelegt")
# (4) Frontend-Anker: niemand im Tab reaktiviert „PC aus“
i = HTML.index("const WD_AUTO_HINWEISE = [")
auto = HTML[i:HTML.index("\n", HTML.index("]", i))]
j = HTML.index("// Automatik-Hinweis weg = Konto wieder AKTIV")
reakt = HTML[j:HTML.index("\n", HTML.index("set(k, 'aktiv', true)", j))]
check(app.AP_GRUND_PC_AUS not in HTML and "PC aus" not in auto and "PC aus" not in reakt and "k.aktiv = false; k.hinweis = u.grund" in HTML,
      "(4) Mac setzt uebersprungen inaktiv; weder WD_AUTO_HINWEISE noch die Reaktivier-Liste des Tabs kennen „PC aus“ → kein Tab-Rückfall")

# (5)–(7) Takt
JETZT = datetime.now(timezone.utc).replace(microsecond=0)


def merken_und_zeile(wuerfel=None):
    SETTINGS.clear()
    # gemerkte Startzeit liegt zurück (PC war beim Start aus) → neuer Start ab jetzt
    SETTINGS[k_merk] = {"konto_id": MID, "tag": HEUTE, "user_id": UID, "zeile": dict(ROW, start_um=(JETZT - timedelta(hours=2)).isoformat()), "angelegt_at": "x"}
    ZEILE.update(updated_at="u1", status="geplant", konten=[{"id": MID, "aktiv": False, "hinweis": app.AP_GRUND_PC_AUS, "plan_id": None,
                                                             "wuerfel": wuerfel or {"tp": 287, "kt": 2}},
                                                            {"id": "andere", "aktiv": True, "start_um": None}])
    ZEILEN_UPD.clear()
    INSERTS.clear()
    ALARME.clear()


def takt():
    with contextlib.redirect_stdout(io.StringIO()):
        return app.wd_pc_wartet_tick(JETZT, random.Random(5).random, force=True)


merken_und_zeile()
LAGE["pc_aus"] = {UID}
o = takt()
check(o and o["wartet"] == 1 and not INSERTS and not ZEILEN_UPD and k_merk in SETTINGS and not ALARME, "(5) Takt, PC weiter aus → nichts angelegt, nichts geschrieben, kein Alarm")
LAGE["pc_aus"] = None
o = takt()
check(o.get("pc_stand") == "unbekannt" and not INSERTS and k_merk in SETTINGS, "(5) Takt, PC-Stand nicht lesbar → nichts (nächster Takt)")
LAGE["pc_aus"] = set()
o = takt()
kz = next((k for k in ZEILE["konten"] if k["id"] == MID), {})
st = datetime.fromisoformat(str(kz.get("start_um")).replace("Z", "+00:00")) if kz.get("start_um") else None
check(o["angelegt"] == [MID] and len(INSERTS) == 1 and INSERTS[0].get("master_tp") == 287 and INSERTS[0].get("master_contracts") == 2,
      "(6) PC zurück → Plan über den POST-Weg, Würfel der gemerkten Zeile (TP 287, 2 Kontrakte)")
check(kz.get("plan_id") == "plan-neu" and kz.get("aktiv") is True and kz.get("hinweis") == "" and k_merk not in SETTINGS
      and st and JETZT + timedelta(minutes=3) <= st <= JETZT + timedelta(minutes=8),
      f"(6) Zeile wie beim Mac (plan_id, aktiv, Hinweis leer), Start ab jetzt + 3–6 min ({kz.get('start_um')}), Eintrag weg")
merken_und_zeile()
LAGE["payout"] = {MID}
o = takt()
kz = next((k for k in ZEILE["konten"] if k["id"] == MID), {})
check(o["raus"] == [MID] and not INSERTS and kz.get("aktiv") is False and kz.get("hinweis") == app.WD_HINWEIS_PAYOUT and k_merk not in SETTINGS,
      "(7) PC zurück, aber Payout offen → kein Plan, Payout-Grund in der Zeile, Eintrag weg")
LAGE["payout"] = set()
merken_und_zeile()
ZEILE["konten"][0]["hinweis"] = "von Hand raus"
o = takt()
check(o["weg"] == 1 and not INSERTS and k_merk not in SETTINGS, "(7) Zeile inzwischen anders entschieden → nicht anfassen, Eintrag weg")

# (9) PA3e: Manipulation — erfundene Merker in user_settings, geänderter Würfel in der (selbst schreibbaren) Tageszeile, fremdes Konto
merken_und_zeile()
SETTINGS.clear()
USER_SETTINGS[:] = [{"id": "x", "user_id": UID, "key": f"wd_pc_wartet:{HEUTE}:{MID}",
                     "value": {"row": dict(ROW, master_contracts=20), "tag": HEUTE, "konto_id": MID}}]
o = takt()
check(not INSERTS and o == {"angelegt": [], "wartet": 0, "raus": [], "weg": 0}, "(9) erfundene Merker-Zeile in user_settings (vom Login selbst geschrieben) → ignoriert, kein Plan")
USER_SETTINGS[:] = []
merken_und_zeile(wuerfel={"tp": 287, "kt": 20})
o = takt()
check(not INSERTS and k_merk not in SETTINGS and o["weg"] == 1, "(9) Kontrakte ×10 im Würfel der Tageszeile → weicht von der gemerkten Zeile ab → verworfen, kein Plan")
merken_und_zeile()
SETTINGS[k_merk]["zeile"] = dict(SETTINGS[k_merk]["zeile"], master_account_id="fremd-konto-0000000000")
o = takt()
check(not INSERTS and k_merk not in SETTINGS, "(9) gemerkte Zeile für ein anderes Konto → verworfen")
merken_und_zeile()
SETTINGS[k_merk]["user_id"] = "00000000-0000-0000-0000-0000000000ff"
o = takt()
check(not INSERTS and k_merk not in SETTINGS, "(9) Besitzer laut accounts ≠ ID des Merkers → verworfen")
merken_und_zeile()
ZEILE["konten"][0]["wuerfel"] = {"tp": 287, "kt": 2}
ZEILE["konten"][0]["kt"] = 20   # sonstige Felder der Tageszeile werden nie übernommen
o = takt()
check(o["angelegt"] == [MID] and INSERTS and INSERTS[0].get("master_contracts") == 2, "(9) Felder der Tageszeile werden nie übernommen — Plan mit den gemerkten 2 Kontrakten")
P = app.wd_pc_eintrag_pruefen
e0 = {"konto_id": MID, "tag": HEUTE, "user_id": UID, "zeile": dict(ROW)}
check(P(e0, {"id": MID, "user_id": UID}, {"hinweis": app.AP_GRUND_PC_AUS})[0] == dict(ROW) and P(e0, None, {"hinweis": app.AP_GRUND_PC_AUS})[0] is None
      and P(dict(e0, zeile=None), {"id": MID, "user_id": UID}, {"hinweis": app.AP_GRUND_PC_AUS})[0] is None,
      "(9) wd_pc_eintrag_pruefen: Konto nicht lesbar / Merker ohne Zeile → verworfen")
_tk = SRC[SRC.index("def wd_pc_wartet_tick("):].split("\n\n\n")[0] + SRC[SRC.index("def _wd_pc_wartet_merken("):].split("\n\n\n")[0]
check('"user_settings"' not in _tk and "/user_settings" not in _tk, "(9) Takt und Merken benutzen user_settings nicht (nur die Tabelle wd_pc_wartet)")
sql = open(os.path.join(W, "sql", "2026-12-02_pa3e_wd_pc_wartet.sql"), encoding="utf-8").read()
check("enable row level security" in sql and "revoke all on table public.wd_pc_wartet from anon, authenticated" in sql and "create policy" not in sql.lower(),
      "(9) SQL: RLS an, keine Policy, Rechte für anon/authenticated entzogen")

# (8) Startzeit rein
S = app.wd_pc_rueckkehr_start
REG = {"tz": "Asia/Dubai", "start_hhmm": "05:00", "bis_hhmm": "18:00"}
j0 = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)   # 12:00 Dubai
s, g = S({"konten": []}, MID, "2026-12-01T03:00:00+00:00", j0, REG, random.Random(1).random)
check(s and j0 + timedelta(minutes=3) <= datetime.fromisoformat(s) <= j0 + timedelta(minutes=8), f"(8) verpasster Start → jetzt + 3–6 min ({s})")
s, g = S({"konten": []}, MID, "2026-12-01T10:00:00+00:00", j0, REG, random.Random(1).random)
check(s == "2026-12-01T10:00:00+00:00", "(8) Start liegt noch vor uns → bleibt")
s, g = S({"konten": []}, MID, None, datetime(2026, 12, 1, 13, 58, tzinfo=timezone.utc), REG, random.Random(1).random)
check(s is None and "Fenster" in str(g), f"(8) nach dem Fensterende (18:00 Dubai) → heute nicht mehr ({g})")
s, g = S({"konten": []}, MID, None, datetime(2026, 11, 30, 21, 55, tzinfo=timezone.utc), dict(REG, start_hhmm="00:00", bis_hhmm="23:59"), random.Random(1).random)
check(s is None and "Handelstag" in str(g), f"(8) in die Marktpause → dahinter läge der nächste CME-Tag → nicht ({g})")
bel = {"konten": [{"id": "x", "aktiv": True, "start_um": "2026-12-01T08:04:00+00:00"}]}
s, g = S(bel, MID, None, j0, REG, lambda: 0.0)
check(s and abs((datetime.fromisoformat(s) - datetime(2026, 12, 1, 8, 4, tzinfo=timezone.utc)).total_seconds()) >= 80, f"(8) 80 s Abstand zu den anderen Konten der Zeile ({s})")

print()
if FEHLER:
    print(f"✗ {len(FEHLER)} Fehler")
    sys.exit(1)
print("✓ alle Prüfungen bestanden")
