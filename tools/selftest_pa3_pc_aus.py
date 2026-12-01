#!/usr/bin/env python3
"""Selbsttest PA3 Stufe 1 „PC einer ID aus → Challenge-Planer lässt ihre Konten aus, PC wieder da → plant von selbst weiter“ (Finn 02.12.2026, Anlass PC von Ina
(pc-xc5c52) nach Bluescreen aus, der Nachtlauf legte 27 Pläne an: „einfach keine Trades planen, so lange — nur wenn der PC wieder erreichbar ist, einfach wieder
weitermachen.“).

Ohne Netz: Planer-Lauf auf der nachgebauten DB aus selftest_auto_alle_ids (Platzhalter-IDs). Geprüft: (1) ap_pc_aus_aus_zeilen — Schwelle PC_AUS_S (599 s kein
Filter, 600 s aus), jüngster Herzschlag über alle PCs der ID, ID ohne Zeile nie aus; (2) ap_pc_aus_ids liest ohne Zeilen-Limit, ≥ jetzt − 7 Tage, Lesefehler → None;
(3) ap_planen: ID aus → alle ihre Konten ausgelassen mit Grund, nichts geplant; None → bitgleich wie ohne Riegel; Probelauf über alle IDs ohne Riegel;
(4) Nachplan-Takt: Kandidaten der aus-IDs vorab raus, PC zurück → wieder Kandidat; der Grund ist kein fester Nachplan-Grund.
Aufruf:  python3 tools/selftest_pa3_pc_aus.py"""
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import modell_name_test  # noqa: F401,E402 — MODELL_NAME für die exec-Ausschnitte
import selftest_auto_alle_ids as al  # noqa: E402

APP = os.path.join(os.path.dirname(HIER), "app.py")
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


try:
    compile(SRC, "app.py", "exec")
    check(True, "(0) app.py übersetzt")
except SyntaxError as e:
    check(False, f"(0) app.py übersetzt nicht: {e}")

a = al.lade()
exec("\n".join(konst(k) for k in ("AP_GRUND_PC_AUS", "AP_PC_AUS_FENSTER_TAGE", "PC_AUS_S", "PC_STAND_LEBT_S")) + "\n\n"
     + "\n\n".join(block(n) for n in ("pc_stand_zusammenfassen", "ap_pc_aus_aus_zeilen", "ap_pc_aus_ids", "ap_pc_aus_kandidaten")), a)
J = datetime(2026, 12, 2, 1, 0, tzinfo=timezone.utc)
Z = lambda uid, s, pc="pc-1": {"user_id": uid, "pc_name": pc, "updated_at": (J - timedelta(seconds=s)).isoformat()}   # noqa: E731

# (1) rein
f = a["ap_pc_aus_aus_zeilen"]
check(f([Z("u1", 599)], J) == set() and f([Z("u1", 600)], J) == {"u1"}, "(1) Aussetzer 599 s → kein Filter; ab 600 s (PC_AUS_S) aus")
check(f([Z("u1", 36000, "pc-a"), Z("u1", 30, "pc-b")], J) == set(), "(1) zwei PCs einer ID: der jüngste Herzschlag zählt (einer lebt → nicht aus)")
check(f([Z("u1", 36000)], J) == {"u1"} and "u2" not in f([Z("u1", 36000)], J), "(1) ID ohne mt5_live-Zeile ist nie aus")
check(f([], J) == set() and f(None, J) == set(), "(1) keine Zeilen → leeres Set")

# (2) Lesen
gelesen = []
a["_sb_all"] = lambda t, p: gelesen.append((t, dict(p))) or [Z("u1", 36000)]
check(a["ap_pc_aus_ids"](J) == {"u1"} and gelesen and gelesen[0][0] == "mt5_live" and "limit" not in gelesen[0][1]
      and gelesen[0][1].get("updated_at") == "gte." + (J - timedelta(days=7)).isoformat(), "(2) ap_pc_aus_ids: mt5_live ohne Limit, ab jetzt − 7 Tage")


def _kaputt(*x, **k):
    raise RuntimeError("Supabase weg")


a["_sb_all"] = _kaputt
check(a["ap_pc_aus_ids"](J) is None, "(2) Lesefehler → None (kein Filter)")

# (3) ap_planen
jetzt = datetime.now(timezone.utc)
tag = jetzt.astimezone(ZoneInfo("Europe/Berlin")) + timedelta(days=1)
while tag.weekday() >= 5:
    tag += timedelta(days=1)
tag_s = tag.strftime("%Y-%m-%d")


def lauf(pc_aus, **kw):
    reg, _g, _i = al.db_stubs(a, jetzt)
    if pc_aus == "fehlt":
        a.pop("ap_pc_aus_ids", None)
    else:
        a["ap_pc_aus_ids"] = lambda *x: pc_aus
    erg = a["ap_planen"](tag_s, trocken=True, seed=4711, **kw)
    return erg


ohne = lauf("fehlt")
check(ohne.get("ok"), f"(3) Planer-Lauf ohne Riegel läuft ({ohne.get('msg') or 'ok'})")
u_plan = sorted({g["user_id"] for g in ohne.get("geplant", [])})
check(len(u_plan) >= 1, f"(3) Ausgangslage: geplant für {len(u_plan)} ID(s)")
ziel = u_plan[0] if u_plan else al.U1
konten_ziel = sorted({g["konto_id"] for g in ohne.get("geplant", []) if g["user_id"] == ziel})
mit = lauf({ziel})
aus_z = [z for z in mit.get("ausgelassen", []) if z.get("user_id") == ziel]
check(not [g for g in mit.get("geplant", []) if g["user_id"] == ziel] and {z["konto_id"] for z in aus_z} >= set(konten_ziel)
      and all(z.get("grund") == a["AP_GRUND_PC_AUS"] for z in aus_z if z["konto_id"] in konten_ziel),
      f"(3) PC aus → {len(konten_ziel)} Konto/Konten der ID ausgelassen mit Grund „{a['AP_GRUND_PC_AUS']}“, nichts geplant")
none = lauf(None)
schl = lambda e: sorted((g["konto_id"], str(g.get("start_um") or g.get("start")), str(g.get("richtung"))) for g in e.get("geplant", []))   # noqa: E731
check(schl(none) == schl(ohne) and len(none.get("ausgelassen", [])) == len(ohne.get("ausgelassen", [])), "(3) PC-Stand nicht lesbar (None) → bitgleich wie ohne Riegel")
leer = lauf(set())
check(schl(leer) == schl(ohne), "(3) kein PC aus (leeres Set) → bitgleich")
alle = lauf({ziel}, ids="alle")
check(any(g["user_id"] == ziel for g in alle.get("geplant", [])), "(3) Probelauf über alle IDs: ohne PC-Riegel")

# (4) Nachplan-Takt
k = a["ap_pc_aus_kandidaten"]
KON = [{"id": "k1", "user_id": "u1"}, {"id": "k2", "user_id": "u2"}, {"id": "k3", "user_id": "u1"}]
check(k(["k1", "k2", "k3"], KON, {"u1"}) == ["k2"], "(4) Nachplan: Kandidaten der ID mit PC aus vorab raus")
check(k(["k1", "k2", "k3"], KON, set()) == ["k1", "k2", "k3"] and k(["k1", "k2"], KON, None) == ["k1", "k2"], "(4) PC zurück (oder unbekannt) → wieder Kandidat")
fest = re.search(r"^AP_NACHPLAN_FEST_GRUENDE = \(.*?\)\n", SRC, re.S | re.M).group(0)
check(not any(g.strip('" ') and g.strip('" ') in a["AP_GRUND_PC_AUS"] for g in re.findall(r'"([^"]+)"', fest)),
      "(4) „PC aus“ ist kein fester Nachplan-Grund (sonst bliebe das Konto bis morgen draußen)")
nb = block("_ap_nachplan_rechnen")
check(nb.index("ap_pc_aus_kandidaten(") < nb.index("ap_planen(tag, quelle=\"nachplanen\""), "(4) Filter steht im Nachplan-Takt vor dem ap_planen-Lauf")
pb = block("ap_planen")
check(pb.index("AP_GRUND_PC_AUS") < pb.index("AP_GRUND_GESPERRT") and pb.index("pc_aus = ") < pb.index("for a in konten:\n        aid, wer"),
      "(3) Riegel in ap_planen: einmal vor der Konto-Schleife gelesen, nach dem Haken-Check, vor allem anderen")

print()
if FEHLER:
    print(f"✗ {len(FEHLER)} Fehler")
    sys.exit(1)
print("✓ alle Prüfungen bestanden")
