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

# ══ (5) PA3 STUFE 2 (Finn 02.12.2026): dieselbe Prüfung in den übrigen Planern ══════════════════════════════════════════════════════════════════════════
import contextlib  # noqa: E402
import io  # noqa: E402
import random  # noqa: E402

exec("\n\n".join(block(n) for n in ("ap_pc_aus_lauf",)), a)
# (5a) Panel-Herzschlag: mt5_live schreibt der Tab nur mit Copier-Instanzen — ein frisches Panel desselben PCs hält die ID „an“
f = a["ap_pc_aus_aus_zeilen"]
check(f([Z("u1", 36000, "pc-a")], J, {"pc-a": J.timestamp() - 30}) == set(), "(5a) mt5_live alt, Panel des PCs vor 30 s → nicht aus (reine Puls-ID)")
check(f([Z("u1", 36000, "pc-a")], J, {"pc-a": J.timestamp() - 900}) == {"u1"} and f([Z("u1", 36000, "pc-a")], J, {"pc-b": J.timestamp()}) == {"u1"},
      "(5a) Panel selbst alt bzw. nur ein fremder PC frisch → aus wie bisher")
check(f([Z("u1", 36000, "pc-a")], J, None) == {"u1"} and f([Z("u1", 36000, "pc-a")], J, {}) == {"u1"}, "(5a) kein Panel-Stand (z. B. nach Neustart) → nur mt5_live wie Stufe 1")
# (5b) gemeinsamer Lauf-Helfer
a.pop("ap_pc_aus_ids", None)
check(a["ap_pc_aus_lauf"]() is None, "(5b) ap_pc_aus_lauf: Helfer fehlt (Abschnitts-Lader) → None = kein Filter")
a["ap_pc_aus_ids"] = lambda *x: (_ for _ in ()).throw(RuntimeError("weg"))
check(a["ap_pc_aus_lauf"]() is None, "(5b) … Helfer wirft → None = kein Filter")
a["ap_pc_aus_ids"] = lambda *x: {"u9"}
check(a["ap_pc_aus_lauf"](J) == {"u9"}, "(5b) … sonst das Set der IDs mit PC aus")
GRUND = a["AP_GRUND_PC_AUS"]


def prefix_ns(datei, bis):
    """Aufbau (Attrappen-DB) eines vorhandenen Selbsttests bis vor die Zeile `bis` in einen eigenen Namensraum — danach laufen die echten Planer darauf."""
    s = open(os.path.join(HIER, datei), encoding="utf-8").read()
    ns_ = {"__name__": "pa3_prefix", "__file__": os.path.join(HIER, datei)}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(s[:s.index(bis)], datei, "exec"), ns_)
    return ns_


def drei_laeufe(app_m, lauf, nm):
    """lauf() → Ergebnis; je einmal ohne Filter (None), mit der ersten geplanten ID „aus“, mit leerem Set. Prüft aus → ausgelassen, None/leer → bitgleich."""
    alt = getattr(app_m, "ap_pc_aus_ids", None)
    try:
        app_m.ap_pc_aus_ids = lambda *x: None
        with contextlib.redirect_stdout(io.StringIO()):
            e0 = lauf()
        geplant = [g for g in (e0.get("geplant") or []) if g.get("user_id")]
        check(bool(geplant), f"(5) {nm}: Ausgangslauf plant ({len(geplant)} Zeilen)")
        if not geplant:
            return
        uid = str(geplant[0]["user_id"])
        kz = lambda e: sorted((str(g.get("konto_id") or g.get("master_account_id")), str(g.get("start") or g.get("start_um")), str(g.get("tp"))) for g in (e.get("geplant") or []))   # noqa: E731
        app_m.ap_pc_aus_ids = lambda *x: {uid}
        with contextlib.redirect_stdout(io.StringIO()):
            e1 = lauf()
        aus_u = [z for z in (e1.get("ausgelassen") or []) if str(z.get("user_id")) == uid and z.get("grund") == GRUND]
        check(not any(str(g.get("user_id")) == uid for g in e1.get("geplant") or []) and aus_u,
              f"(5) {nm}: PC der ID aus → nichts geplant, {len(aus_u)} Konto/Konten ausgelassen mit Grund „{GRUND}“")
        app_m.ap_pc_aus_ids = lambda *x: set()
        with contextlib.redirect_stdout(io.StringIO()):
            e2 = lauf()
        check(kz(e2) == kz(e0), f"(5) {nm}: PC wieder da (leeres Set) → derselbe Plan wie ohne Riegel (bitgleich, kein Merker)")
    finally:
        if alt is not None:
            app_m.ap_pc_aus_ids = alt


# (5c) Funded CFD (fcp_planen) auf der Attrappen-DB aus selftest_funded_cfd_planer
try:
    F = prefix_ns("selftest_funded_cfd_planer.py", "erg = app.fcp_planen(trocken=True, jetzt=JETZT, seed=42)")
    drei_laeufe(F["app"], lambda: F["app"].fcp_planen(trocken=True, jetzt=F["JETZT"], seed=42), "fcp_planen (Funded CFD)")
except Exception as e:
    check(False, f"(5c) fcp_planen nicht lauffähig: {type(e).__name__}: {e}")
# (5d) Funded Futures (fdp_planen) auf der Attrappen-DB aus selftest_funded_je_gruppe
try:
    D = prefix_ns("selftest_funded_je_gruppe.py", "e = app.fdp_planen(trocken=True, jetzt=jetzt, seed=3)")
    drei_laeufe(D["app"], lambda: D["app"].fdp_planen(trocken=True, jetzt=D["jetzt"], seed=3), "fdp_planen (Funded Futures)")
except Exception as e:
    check(False, f"(5d) fdp_planen nicht lauffähig: {type(e).__name__}: {e}")

# (5e) Fehlstart-Doktor fd_nachplanen mit Attrappen-DB
GESCHR = []
ns_fd = dict(a, fd_nachplan_urteil=lambda p, j: (True, ""), fd_nachplan_riegel=lambda p, j: "", SUPABASE_URL="x", _sb_headers=lambda: {},
             _sb_anfrage=lambda *x, **k: None, _ap_ts=lambda r: datetime.fromisoformat(str(r).replace("Z", "+00:00")) if r else None,
             sb_update=lambda tab, f_, w: GESCHR.append(w) or [{"id": "p-1"}])
exec("\n".join(konst(k_) for k_ in ("MP1_TZ", "MP1_VOR_SCHLUSS_MIN", "MP1_NACH_OEFFNUNG_MIN")), ns_fd)
for k_ in ("mp1_marktpause", "mp1_frei_ab", "mp2_hinter_pause", "_ap_tz", "_cme_handelstag"):
    exec(block(k_), ns_fd)
ns_fd["sb_select"] = lambda tab, q: ([{"id": "p-1", "user_id": "u1", "status": "planned", "updated_at": "z", "start_um_gestartet_at": None,
                                      "start_um": "2026-12-02T09:00:00+00:00"}] if q.get("id") == "eq.p-1" else [])
exec(block("fd_nachplanen"), ns_fd)
JF = datetime(2026, 12, 2, 9, 30, tzinfo=timezone.utc)
for nm, wert, soll in (("PC aus", {"u1"}, False), ("Stand nicht lesbar (None)", None, True), ("PC wieder da", set(), True)):
    GESCHR.clear()
    ns_fd["ap_pc_aus_lauf"] = lambda *x, _w=wert: _w
    t = ns_fd["fd_nachplanen"]("p-1", JF, random.Random(1))
    check(bool(GESCHR) is soll and ((GRUND in str(t)) is (not soll)), f"(5e) fd_nachplanen, {nm}: {'nachgeplant' if soll else 'nicht nachgeplant, nichts geschrieben'} ({t})")

# (5f) Takt-Planer: Lage des Riegels (einmal je Takt gelesen, vor dem Anlegen; nie ein Tagesende/Grund am Plan schreiben)
gp = block("gp_planen")
check(gp.index("pc_aus = ") < gp.index("for a in konten:") < gp.index("aus(AP_GRUND_PC_AUS)") and gp.index("aus(AP_GRUND_PC_AUS)") < gp.index("ap_firma_gesperrt(a, sperren)"),
      "(5f) gp_planen (Gruppen-Planer): einmal je Lauf gelesen, Konto vor Sperre/Paaren ausgelassen")
kt = block("ap_kette_tick")
i_k = kt.index("gruende[pid] = AP_GRUND_PC_AUS")
check(kt.index("pc_aus = ") < kt.index("for t1 in offen_t1:") < i_k < kt.index('sb_insert("trade_plans", zeile)') and "_ap_kette_grund" not in kt[i_k:kt.index("continue", i_k)],
      "(5f) ap_kette_tick (Topstep-Kette Trade 2): kein Trade 2 bei PC aus, kein Grund am Plan, nächster Takt legt an")
tt = block("tt_tick")
i_t = tt.index("if pc_aus and str(p.get(\"user_id\")) in pc_aus:")
check(tt.index("pc_aus = ") < tt.index("for p in rows:", tt.index("pc_aus = ")) < tt.index("abgehakt.append(pid)") < i_t < tt.index('sb_insert("trade_plans", zeile)')
      and "ende" not in tt[i_t:tt.index("continue", i_t)].replace("Tagesende", ""), "(5f) tt_tick (Tagesteilung): Abhaken läuft weiter, kein Folge-Trade und kein Tagesende bei PC aus")
pt = block("fdp_pump_tick")
i_p = pt.index("if pc_aus and str(a.get(\"user_id\")) in pc_aus:")
check(pt.index("pc_aus = ") < pt.index("for p in rows:") < i_p < pt.index('sb_insert("trade_plans", zeile)') and "ende(" not in pt[i_p:pt.index("continue", i_p)],
      "(5f) fdp_pump_tick (Pump Trade 2): bei PC aus warten, den Tag nicht schließen")
check("AP_GRUND_PC_AUS" not in re.search(r"^AP_NACHPLAN_FEST_GRUENDE = \(.*?\)\n", SRC, re.S | re.M).group(0), "(5f) kein fester Grund — jeder nächste Lauf rechnet das Konto wieder")

print()
if FEHLER:
    print(f"✗ {len(FEHLER)} Fehler")
    sys.exit(1)
print("✓ alle Prüfungen bestanden")
