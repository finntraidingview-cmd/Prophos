#!/usr/bin/env python3
"""Selbsttest AK1 „Zu kündigen" (Finn 01.12.2026: geblowte Topstep- und FTMO-Futures-Konten bleiben nach dem Abhaken/Archivieren im Radar und unter
Accounts stehen, bis „✓ gekündigt"; Timer „immer 25 Tage nach dem Accountkauf". Demo demo/abo-kuendigen.html, freigegeben 02.12.2026).
Backend echt per AST aus app.py: ak1_firmen (Abo-Firmen aus liq_regeln.abo_kuendigen_tage), fk1_faelle mit firmen (frist_am = Kauf + Frist, rest_tage,
abgelaufen, hinweis nur FTMO Futures). Frontend echt in JavaScriptCore: ak1Timer / ak1TimerHtml / ak1Konto / ak1RadarHtml; dazu Quelltext-Checks
(Radar-Einbau, Accounts-Zustand 'kuend', eigener Klick je Ansicht, Braucht dich bleibt FK1) und die SQL-Datei.
Nachbarn: tools/selftest_fk1_ftmo_kuendigen.py (Backend FK1), tools/selftest_fk1_braucht_dich.py (Braucht dich).
Aufruf:  python3 tools/selftest_ak1_zu_kuendigen.py"""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HIER, "..", "app.py"), encoding="utf-8").read()
HTML = open(os.path.join(HIER, "..", "prophos.html"), encoding="utf-8").read()
SQL = open(os.path.join(HIER, "..", "sql", "2026-12-02_ak1_abo_kuendigen_je_firma.sql"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


def stueck(start, ende):
    i = HTML.index(start)
    return HTML[i:HTML.index(ende, i + len(start))]


# ── Backend ──
NAMEN = {"pa1_iso", "FK1_FIRMA", "FK1_ZYKLUS_T", "FK1_ROT_T", "AK1_FRIST_T", "fk1_verlaengerung", "fk1_faelle", "ak1_firmen"}
teile = []
for n in ast.parse(SRC).body:
    if isinstance(n, ast.FunctionDef) and n.name in NAMEN:
        teile.append(ast.get_source_segment(SRC, n))
    elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in NAMEN for t in n.targets):
        teile.append(ast.get_source_segment(SRC, n))
ns = {"re": re, "datetime": datetime, "timedelta": timedelta, "timezone": timezone, "ZoneInfo": ZoneInfo}
exec("\n\n".join(teile), ns)
check(all(x in ns for x in NAMEN), "AK1-Bausteine in app.py gefunden")
firmen_fn, faelle = ns["ak1_firmen"], ns["fk1_faelle"]

check(ns["AK1_FRIST_T"] == 25, "Standard-Frist 25 Tage")
regeln = [{"firma": "Topstep", "kontotyp": "challenge", "abo_kuendigen_tage": 25}, {"firma": "Topstep", "kontotyp": "funded", "abo_kuendigen_tage": 25},
          {"firma": "FTMO Futures", "abo_kuendigen_tage": 25}, {"firma": "Tradeify", "abo_kuendigen_tage": None}, {"firma": "Apex", "abo_kuendigen_tage": 0},
          {"firma": "Lucid", "abo_kuendigen_tage": "x"}, {"firma": "", "abo_kuendigen_tage": 25}, {"firma": "Alpha", "abo_kuendigen_tage": True}, "kaputt", None]
check(firmen_fn(regeln) == {"Topstep": 25, "FTMO Futures": 25}, f"Abo-Firmen aus liq_regeln: eine Zeile je Firma genügt, null/0/kaputt zählt nicht → {firmen_fn(regeln)}")
check(firmen_fn([{"firma": "Topstep", "abo_kuendigen_tage": 30}, {"firma": "Topstep", "abo_kuendigen_tage": 25}]) == {"Topstep": 25}, "mehrere Zeilen: kürzeste Frist")
check(firmen_fn(None) == {} and firmen_fn([]) == {}, "ohne Regeln keine Abo-Firma")

H = date(2026, 12, 1)
U1, U2 = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
K = lambda i, **kw: dict({"id": f"k{i}", "user_id": U1, "name": f"50k 77{i}1 → Phase 1", "firm": "Topstep", "account_type": "challenge",   # noqa: E731
                          "external_id": f"TS-77{i}1", "created_at": "2026-11-10T10:00:00+00:00", "abo_gekuendigt_at": None}, **kw)
konten = [K(1), K(2, firm="FTMO Futures", user_id=U2), K(3, firm="Tradeify"), K(4, account_type="funded"), K(5, abo_gekuendigt_at="2026-11-30T00:00:00Z"), K(6), K(7)]
archiv = {f"k{i}": {"archived": True, "reason": "blown"} for i in (1, 2, 3, 4, 5, 7)}
archiv["k6"] = {"archived": True, "reason": "passed"}
kauf = {"k1": date(2026, 11, 4), "k2": date(2026, 11, 9), "k7": date(2026, 9, 21)}
F = {"Topstep": 25, "FTMO Futures": 25}
z = faelle(konten, archiv, kauf, H, {U1: "Mike", U2: "Julian"}, F)
je = {x["konto_id"]: x for x in z}
check(set(je) == {"k1", "k2", "k7"}, f"nur geblowte Challenges der Abo-Firmen ohne Marke (nie andere Firma/Funded/gekündigt/bestanden) → {sorted(je)}")
check(je["k1"]["firma"] == "Topstep" and je["k2"]["firma"] == "FTMO Futures", "Firma je Zeile aus dem Konto (nicht mehr fest FTMO Futures)")
check(je["k1"]["kauf"] == "2026-11-04" and je["k1"]["frist_am"] == "2026-11-29" and je["k1"]["rest_tage"] == -2 and je["k1"]["abgelaufen"] is True,
      "Kauf 04.11. → Frist 29.11. (Kauf + 25 Tage), am 01.12. seit 2 Tagen abgelaufen")
check(je["k2"]["frist_am"] == "2026-12-04" and je["k2"]["rest_tage"] == 3 and je["k2"]["abgelaufen"] is False, "Kauf 09.11. → Frist 04.12., noch 3 Tage")
check(je["k7"]["frist_am"] == "2026-10-16" and je["k7"]["rest_tage"] == -46, "alter Kauf 21.09.: Frist bleibt Kauf + 25 Tage (kein 30-Tage-Zyklus) → seit 46 Tagen")
check(faelle([K(8)], {"k8": {"archived": True, "reason": "blown"}}, {"k8": H - timedelta(days=25)}, H, {}, F)[0]["rest_tage"] == 0
      and faelle([K(8)], {"k8": {"archived": True, "reason": "blown"}}, {"k8": H - timedelta(days=25)}, H, {}, F)[0]["abgelaufen"] is True, "am Frist-Tag selbst: abgelaufen (heute)")
check(je["k1"]["hinweis"] is False and je["k2"]["hinweis"] is True, "hinweis (Zeile in „Braucht dich“) nur FTMO Futures — FK1 bleibt, wie er war")
check(je["k2"]["verlaengert_am"] == "2026-12-09" and "tage" in je["k2"] and "rot" in je["k2"], "FK1-Felder (verlaengert_am/tage/rot) unverändert dabei")
ohne = faelle(konten, archiv, kauf, H, {})
check([x["konto_id"] for x in ohne] == ["k2"] and ohne[0]["frist_t"] == 25, "ohne Einstellung (SQL fehlt): wie bisher nur FTMO Futures, Frist 25")
ohne_kb = faelle([K(9, created_at="2026-11-20T22:30:00+00:00")], {"k9": {"archived": True, "reason": "blown"}}, {}, H, {}, F)[0]
check(ohne_kb["kauf"] == "2026-11-21" and ohne_kb["frist_am"] == "2026-12-16", "ohne Kaufbuchung: Anlegetag (Dubai-Tag) + 25 Tage")

r = SRC[SRC.index('@app.route("/konto/abo-kuendigen"'):SRC.index("# ══ PA1", SRC.index('@app.route("/konto/abo-kuendigen"'))]
check("firmen = ak1_firmen_laden()" in r and 'f"in.({firm_in})"' in r and "fk1_faelle(konten, archiv, kauf, heute, namen, firmen, aktiv=aktiv)" in r,
      "GET: Firmen aus der Einstellung, Konten per in.(…), Frist je Firma an fk1_faelle")
check('acc.get("firm") not in ak1_firmen_laden()' in r and "_konto_ziel_uid(" in r, "POST: nur Konten einer Abo-Firma, Gate eigene ID/Admin bleibt (AK3: Finn „Jede ID soll abhaken können“)")

# ── AK3 (Finn 02.12.2026): auch AKTIVE Challenges (zustand), Abhaken jede ID für eigene Konten, gekündigt bleibt weg — fk1_faelle echt ──
ka = [K(21), K(22, firm="FTMO Futures"), K(23, ziel_erreicht_at="2026-11-28T10:00:00Z"), K(24), K(25, abo_gekuendigt_at="2026-11-30T00:00:00Z"),
      K(26, account_type="funded"), K(27, firm="Tradeify"), K(28), K(29)]
aa = {"k24": {"archived": True, "reason": "passed"}, "k28": {"archived": True, "reason": "blown"}, "k29": {"archived": True, "reason": "breached_other"}}
kk = {"k21": date(2026, 11, 20), "k22": date(2026, 11, 30), "k28": date(2026, 11, 4)}
za = {x["konto_id"]: x for x in faelle(ka, aa, kk, H, {}, F, aktiv=True)}
check(set(za) == {"k21", "k22", "k28"}, f"aktiv=1: aktive + geblowte; nie bestanden (ziel_erreicht_at/Archiv passed), gekündigt, Funded, fremde Firma, anders archiviert → {sorted(za)}")
check(za["k21"]["zustand"] == "aktiv" and za["k22"]["zustand"] == "aktiv" and za["k28"]["zustand"] == "geblowt", "zustand je Eintrag: aktiv / geblowt")
check(za["k21"]["kauf"] == "2026-11-20" and za["k21"]["frist_am"] == "2026-12-15" and za["k21"]["rest_tage"] == 14, "aktive: Kauf/frist_am/rest_tage wie bei geblowten")
check(za["k22"]["hinweis"] is False and za["k28"]["hinweis"] is False and faelle([K(30, firm="FTMO Futures")], {"k30": {"archived": True, "reason": "blown"}}, {}, H, {}, F)[0]["hinweis"] is True,
      "hinweis („Braucht dich“) nur für geblowte FTMO Futures, nie für aktive")
check({x["konto_id"] for x in faelle(ka, aa, kk, H, {}, F)} == {"k28"} and all(x["zustand"] == "geblowt" for x in faelle(ka, aa, kk, H, {}, F)),
      "ohne aktiv=1 wie bisher nur geblowte (der heutige Radar-Kasten zeigt jede Zeile)")
spaeter = dict(aa, k25={"archived": True, "reason": "blown"})
check("k25" not in {x["konto_id"] for x in faelle(ka, spaeter, kk, H, {}, F, aktiv=True)}, "aktiv gekündigt markiert, später geblowt → taucht nicht wieder auf")

# Route + _konto_ziel_uid echt ausgeführt mit Attrappen (Flask/Supabase): Recht + Zähler + Marke setzen/zurücknehmen
rf = [n for n in ast.parse(SRC).body if isinstance(n, ast.FunctionDef) and n.name in ("konto_abo_kuendigen", "_konto_ziel_uid")]
U3 = "33333333-aaaa-4aaa-8aaa-333333333333"


class Req:
    def __init__(s, method, body=None, args=None):
        s.method, s._b, s.args = method, body, args or {}

    def get_json(s, silent=False):
        return s._b


DB = {"konten": [], "updates": []}
LOGIN = {"uid": U2}
GATE = {"v": (None, ({"ok": False, "msg": "Kein Zugriff"}, 403))}   # (None, None) = Admin alle · ({…}, None) = Verwalter-Gruppe · (None, 403) = keiner
KID = "33333333-3333-4333-8333-333333333333"


def _sel(tab, q):
    if tab == "accounts" and q.get("id") == f"eq.{KID}":
        return [{"id": KID, "user_id": U1, "firm": "Topstep"}]
    return []


def _upd(tab, q, werte):
    DB["updates"].append((tab, dict(q), dict(werte)))
    for k in DB["konten"]:
        if q.get("id") == f"eq.{k['id']}":
            k.update(werte)


rns = {"request": None, "jsonify": lambda d: d, "datetime": datetime, "timezone": timezone, "ADMIN_MAIL_UID_RE": re.compile(r"[0-9a-f-]{36}"),
       "ak1_firmen_laden": lambda: dict(F), "sb_select": _sel, "sb_update": _upd, "_sb_all": lambda tab, q: [dict(k) for k in DB["konten"] if not (q.get("abo_gekuendigt_at") == "is.null" and k.get("abo_gekuendigt_at"))] if tab == "accounts" else [],
       "fk1_archiv_je_konto": lambda profile, ids: {}, "fk1_faelle": faelle, "_ap_namen": lambda: ({}, None), "FK1_SQL": "x",
       "_login_uid_mail": lambda: (LOGIN["uid"], "x@y", None), "_admin_konto_gate": lambda: GATE["v"]}
for n in rf:
    exec(ast.get_source_segment(SRC, n), rns)
route = rns["konto_abo_kuendigen"]
KEIN, ALLE = GATE["v"], (None, None)


def ruf(method, body=None, args=None):
    rns["request"] = Req(method, body, args)
    out = route()
    return out if isinstance(out, tuple) else (out, 200)


LOGIN["uid"], GATE["v"] = U2, KEIN   # fremde ID ohne Admin-Gate (Konto KID gehört U1)
b, st = ruf("POST", {"konto_id": KID})
check(st == 403 and not DB["updates"], "fremdes Konto ohne Admin-Gate → 403, nichts geschrieben")
check(ruf("POST", {"konto_id": KID, "zurueck": True})[1] == 403 and not DB["updates"], "fremdes Konto: auch Zurücknehmen 403")
GATE["v"] = ({U3}, None)   # Verwalter einer anderen Gruppe
check(ruf("POST", {"konto_id": KID})[1] == 403 and not DB["updates"], "Verwalter: Konto außerhalb seiner Gruppe → 403")
LOGIN["uid"], GATE["v"] = U1, KEIN   # Besitzer, kein Admin
b, st = ruf("POST", {"konto_id": KID})
check(st == 200 and b.get("ok") and DB["updates"][-1][1] == {"id": f"eq.{KID}", "abo_gekuendigt_at": "is.null"} and DB["updates"][-1][2]["abo_gekuendigt_at"],
      "eigene ID (kein Admin) → Marke gesetzt (nur wenn noch leer)")
b, st = ruf("POST", {"konto_id": KID, "zurueck": True})
check(st == 200 and b.get("zurueck") is True and DB["updates"][-1][1]["abo_gekuendigt_at"] == "not.is.null" and DB["updates"][-1][2] == {"abo_gekuendigt_at": None},
      "eigene ID → Rücknahme leert die Marke")
LOGIN["uid"], GATE["v"] = U2, ALLE   # Admin-ID „Finn + Pascal“: fremde Konten auch
DB["updates"].clear()
check(ruf("POST", {"konto_id": KID})[1] == 200 and len(DB["updates"]) == 1, "Admin-Gate → fremdes Konto abhaken ok")
check(ruf("POST", {"konto_id": KID, "zurueck": "ja"})[0].get("zurueck") is False, "zurueck nur bei echtem true")
check(ruf("POST", {"konto_id": "kaputt"})[1] == 400, "ungültige konto_id → 400")

DB["konten"] = [dict(k, id=f"{i:08d}-aaaa-4aaa-8aaa-aaaaaaaaaaaa") for i, k in enumerate([K(41), K(42, user_id=U2), K(43)])]   # U1 · U2 · U1
rns["fk1_archiv_je_konto"] = lambda profile, ids: {DB["konten"][0]["id"]: {"archived": True, "reason": "blown"}}
LOGIN["uid"], GATE["v"] = U2, KEIN   # Attrappe filtert nicht nach user_id — so prüft der Test die darf_abhaken-Regel auch für fremde Zeilen
g, _ = ruf("GET", args={"aktiv": "1", "alle": "1"})
check(g.get("ok") and g.get("zaehler") == {"geblowt": 1, "aktiv": 2} and len(g["faelle"]) == 3 and "darf_abhaken" not in g,
      f"GET aktiv=1: Zähler je zustand → {g.get('zaehler')}")
dj = {f["user_id"]: f["darf_abhaken"] for f in g["faelle"]}
check(dj == {U2: True, U1: False}, f"darf_abhaken je Zeile: eigene true, fremde ohne Admin-Gate false → {dj}")
GATE["v"] = ALLE
g, _ = ruf("GET", args={"aktiv": "1", "alle": "1"})
check(all(f["darf_abhaken"] for f in g["faelle"]), "Admin-ID (alle=1): darf_abhaken überall true")
GATE["v"] = ({U3}, None)
g, _ = ruf("GET", args={"aktiv": "1", "alle": "1"})
check({f["user_id"]: f["darf_abhaken"] for f in g["faelle"]} == {U2: True, U1: False}, "Verwalter: nur eigene + Gruppe true")
GATE["v"] = ALLE
g, _ = ruf("GET", args={"aktiv": "1"})
check({f["user_id"]: f["darf_abhaken"] for f in g["faelle"]} == {U2: True, U1: False}, "ohne alle=1 wird das Admin-Gate nicht gefragt: fremd false")
g, _ = ruf("GET")
check(g.get("zaehler") == {"geblowt": 1, "aktiv": 0} and [f["zustand"] for f in g["faelle"]] == ["geblowt"], "GET ohne aktiv: wie bisher nur geblowte")
DB["konten"][1]["abo_gekuendigt_at"] = "2026-12-02T08:00:00Z"   # aktiv als gekündigt markiert …
rns["fk1_archiv_je_konto"] = lambda profile, ids: {k["id"]: {"archived": True, "reason": "blown"} for k in DB["konten"]}   # … später alle geblowt
g, _ = ruf("GET", args={"aktiv": "1"})
check(DB["konten"][1]["id"] not in {f["konto_id"] for f in g["faelle"]} and g.get("zaehler") == {"geblowt": 2, "aktiv": 0},
      "markiert, später geblowt → erscheint nicht wieder (Abfrage abo_gekuendigt_at is.null)")
check(not any(t != "accounts" or set(w) != {"abo_gekuendigt_at"} for t, _q, w in DB["updates"]), "nur die Marke wird geschrieben — nichts deaktiviert/archiviert/stoppt Pläne")
ld = SRC[SRC.index("def ak1_firmen_laden():"):SRC.index("def fk1_verlaengerung(")]
check('"abo_kuendigen_tage": "not.is.null"' in ld and "return {FK1_FIRMA: AK1_FRIST_T}" in ld, "Laden: eigene kleine Abfrage; Spalte fehlt → nur FTMO Futures (nichts bricht ohne SQL)")
check("add column if not exists abo_kuendigen_tage integer" in SQL and "create table" not in SQL.lower()
      and "where firma in ('Topstep', 'FTMO Futures')" in SQL and "abo_kuendigen_tage = 25" in SQL, "SQL: eine Spalte an liq_regeln, Topstep + FTMO Futures = 25")

# ── Frontend (echt in JavaScriptCore) ──
kern = stueck("  const ak1Faelle = () =>", "  // ✓ gekündigt → dieselbe Marke wie FK1")
js = ("const _fk1 = { faelle: [\n"
      " { konto_id: 'k1', user_id: 'u1', person: 'Mike', firma: 'Topstep', konto: '50k 7731 → Phase 1', ende4: '7731', kauf: '2026-11-04', frist_t: 25, frist_am: '2026-11-29', rest_tage: -2 },\n"
      " { konto_id: 'k2', user_id: 'u2', person: 'Julian', firma: 'FTMO Futures', konto: '100k FTMO2264 → Challenge', ende4: '2264', kauf: '2026-11-09', frist_t: 25, frist_am: '2026-12-04', rest_tage: 3 },\n"
      " { konto_id: 'k3', user_id: 'u2', person: 'Julian', firma: 'Topstep', konto: '50k 3306 → Phase 1', ende4: '3306', kauf: '2026-11-25', frist_t: 25, frist_am: '2026-12-20', rest_tage: 19 },\n"
      " { konto_id: 'alt', user_id: 'u3', person: 'Alt', firma: 'FTMO Futures', konto: 'x', verlaengert_am: '2026-12-09', tage: 8 },\n"   # Antwort eines alten Backends ohne frist_am
      " { konto_id: 'a1', user_id: 'u1', person: 'Mike', firma: 'FTMO Futures', konto: '50k FTMO9001 → Challenge', ende4: '9001', kauf: '2026-11-01', frist_t: 25, frist_am: '2026-11-26', rest_tage: -6, zustand: 'aktiv', darf_abhaken: false },\n"
      " { konto_id: 'a2', user_id: 'u2', person: 'Julian', firma: 'Topstep', konto: '50k 5005 → Phase 1', ende4: '5005', kauf: '2026-11-30', frist_t: 25, frist_am: '2026-12-25', rest_tage: 23, zustand: 'aktiv', darf_abhaken: true } ] };\n"
      + kern +
      "\nconst T = n => ak1Timer({ rest_tage: n, frist_t: 25, frist_am: '2026-12-20' });\n"
      "print(JSON.stringify({ n: ak1Faelle().length, fall: !!ak1Fall('k2'), kein: ak1Fall('alt'), t19: T(19), t5: T(5), t1: T(1), t0: T(0), tm: T(-46), tx: ak1Timer(null),\n"
      " h3: ak1TimerHtml(_fk1.faelle[1], true), hm: ak1TimerHtml(_fk1.faelle[0], true), ho: ak1TimerHtml(_fk1.faelle[2], false),\n"
      " k1: ak1Konto(_fk1.faelle[0]), k2: ak1Konto(_fk1.faelle[1]), dAlt: ak1Datum('2025-12-31'), z: ak1Zaehler(_fk1.faelle.slice(0, 3)),\n"
      " ta: ak1Timer(_fk1.faelle[4]), z3: ak1Zaehler3(ak1Faelle()), zu: ak1Faelle().map(ak1Zustand), darf: ak1Faelle().map(ak1Darf) }));\n")
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as d:
    d.write(js)
p = subprocess.run([JSC, d.name], capture_output=True, text=True)
os.unlink(d.name)
try:
    e = json.loads(p.stdout.strip().splitlines()[-1])
except Exception:
    e = {}
    print(p.stdout, p.stderr)
check(e.get("n") == 5 and e.get("fall") is True and e.get("kein") is None, "Fälle nur mit Frist (Antwort eines alten Backends ohne frist_am zählt nicht)")
# AK2 (Finn 02.12.2026: „Eine Spalte … gekauft … eine Spalte … gekündigt werden. Was heißt dieses ‚seit‘?“ + „voll schlecht beschriftet … cleaner“):
# zwei Daten „Gekauft am“ / „Kündigen bis“, Frist nur als Farbe + ein Wort („überfällig“ / „bald“), kein „seit“/„abgelaufen“/Tage-Zähler
check(e.get("t19") == {"text": "20.12.", "ton": "", "marke": ""}, f"19 Tage vor der Frist: nur das Datum, ruhig → {e.get('t19')}")
check(e.get("t5") == {"text": "20.12.", "ton": "knapp", "marke": "bald"} and e.get("t0") == {"text": "20.12.", "ton": "knapp", "marke": "bald"}, "heute bis in 5 Tagen: amber „bald“")
check(e.get("tm") == {"text": "20.12.", "ton": "rot", "marke": "überfällig"}, "Datum vorbei: rot „überfällig“")
check(e.get("tx", {}).get("text") == "?", "ohne Fall kein Absturz")
for k in ("h3", "hm", "ho"):
    check(all(w not in e.get(k, "") for w in ("seit", "abgelaufen", "Tagen", "noch ")), f"kein „seit“/„abgelaufen“/Tage-Zähler ({k})")
check('class="ak1-t is-knapp"' in e.get("h3", "") and "<b>04.12.</b>" in e.get("h3", "") and ">bald<" in e.get("h3", ""), f"Zelle „Kündigen bis“ 04.12. bald → {e.get('h3')}")
check('is-rot' in e.get("hm", "") and "<b>29.11.</b>" in e.get("hm", "") and ">überfällig<" in e.get("hm", ""), "Zelle 29.11. überfällig")
check(">gekauft am<" in e.get("ho", "") and ">25.11.<" in e.get("ho", "") and ">kündigen bis<" in e.get("ho", "") and "<b>20.12.</b>" in e.get("ho", ""), f"Accounts: beide Daten beschriftet → {e.get('ho')}")
check(e.get("dAlt") == "31.12.2025", f"Datum aus einem anderen Jahr mit Jahr → {e.get('dAlt')}")
check(e.get("z") == "1 überfällig · 2 offen", f"Zähler → {e.get('z')}")
check(e.get("k1") == "Topstep 50k …7731" and e.get("k2") == "FTMO Futures 100k …2264", f"Konto kurz „Firma Größe …4“ → {e.get('k1')} / {e.get('k2')}")
# AK3-F: zwei Gruppen, aktive nie rot, Zähler über beide, darf_abhaken je Fall (ohne Feld wie bisher Knopf)
check(e.get("ta") == {"text": "26.11.", "ton": "", "marke": ""}, f"aktiver Timer neutral, auch mit Datum in der Vergangenheit {e.get('ta')}")
check(e.get("z3") == "1 überfällig · 2 geblowt offen · 2 aktiv", f"Titel-Zähler über beide Gruppen → {e.get('z3')}")
check(e.get("zu") == ["geblowt", "geblowt", "geblowt", "aktiv", "aktiv"], f"zustand fehlt (altes Backend) → geblowt {e.get('zu')}")
check(e.get("darf") == [True, True, True, False, True], f"darf_abhaken je Fall, ohne Feld Knopf wie bisher {e.get('darf')}")
check("/konto/abo-kuendigen?alle=1&aktiv=1" in HTML and "_fk1.darf" not in HTML and "const ak1Darf = f => (f && typeof f.darf_abhaken === 'boolean') ? f.darf_abhaken : true" in HTML,
      "Abfrage mit aktiv=1 (AK3-B); darf nur je Fall")

# ── Quelltext ──
# AK4 (Finn 02.12.2026: „Und das gekündigt bitte aus Radar rausnehmen … Kunden immer an die Accounts, nicht mehr in Radar.“): im Radar nichts mehr davon
gr = stueck("      const erledigt = gruppe('Zu laut Kurs-Feed'", "      const best = bestanden(")
check("ak1Radar" not in HTML and "ak3F" not in HTML and "data-wdl-ak3" not in HTML and "data-wdl-abo-gekuendigt" not in HTML and "wdl-ak3" not in HTML and "wdl-z-ak1" not in HTML,
      "Radar: Kasten, Filter-Chips, Knopf und Klickzweige sind weg")
check("+ manuell(g, a)" in gr and "ak1" not in stueck("      const erledigtN = ", "\n") and "|| ohneLesungLang.length) ? gruppen(" in HTML, "„Erledigt“ zählt und zeigt keine Abo-Fälle mehr")
check(HTML.count("window._ak1 && window._ak1.laden()") == 1 and "document.addEventListener('ak1-faelle', () => { try{ if(wdlAktiv())" not in HTML, "kein Abruf und kein Lauscher mehr im Radar — nur Accounts lädt die Fälle")
gk = stueck("  async function ak1Gekuendigt(kid){", "  window._ak1 = ")
check("method: 'POST'" in gk and "/konto/abo-kuendigen" in gk and "konto_id: kid" in gk and "_fk1.weg.add(String(kid))" in gk and "ak1Neu()" in gk,
      "✓ gekündigt → POST /konto/abo-kuendigen (dieselbe Marke wie FK1), Zeile überall weg, beide Ansichten zeichnen neu")
check("document.addEventListener('ak1-faelle', () => { try{ if(afData && afAktiv()) afRender() }" in HTML, "Accounts: eigener Lauscher auf 'ak1-faelle' (kein Sammel-Handler)")
zs = stueck("    function afZustand(r){", "    async function afLaden(){")
check("if(r.archived) return (window._ak1 && window._ak1.fall(r.id)) ? 'kuend' : (afArch ? 'arch' : '')" in zs, "Accounts: archiviert + Abo offen → 'kuend', auch ohne Archiv-Schalter sichtbar")
ko = stueck("    function afKonten(g){", "    // Eine Konto-Zeile im gemeinsamen Raster")
check(ko.index("if(gbRows.length || akRows.length){") < ko.index("for(const r of g.arch.sort(nach))") and "`${A.titel || 'Abo kündigen'} · ${fl.length}`" in ko and "af-ak1-zaehler" in ko, "Accounts: Abschnitt „Abo kündigen · n“ mit Zähler über dem Archiv")
az = stueck("      else if(z === 'kuend'){", "      // Tooltip: alles, was die Zeile weglässt")
check("b.addEventListener('click'" in az and "window._ak1.gekuendigt(String(r.id))" in az and "if(window._ak1.darf && !window._ak1.darf(f)) zeile('', 'Abo läuft')" in az and "Admin-ID" not in az and "Admin-ID" not in ko and "geblowt · Abo läuft" in az and "aktiv · Abo läuft" in az and "timerHtml(f, false)" in az and "af-ak1-erkl" in ko
      and "kauf(a).localeCompare(kauf(b))" in ko and ".frist_am ||" in ko and "['Geblowt — Abo läuft noch', gbRows, A.erklGb || A.erkl, 'geblowt'], ['Aktiv — Abo läuft', akRows, A.erklAk, 'aktiv']" in ko and "...g.fertig, ...g.warten, ...g.arch].filter(" in ko and "if(aktiv) d.classList.remove('is-arch')" in az, "Accounts: beide Gruppen je ID mit eigenem Satz, Knopf nach darf_abhaken")
check("const zw = afAboZustand()" in ko and "if(gbRows.length && akRows.length){" in ko and "['alle', 'Alle'], ['geblowt', `Geblowt · ${gbRows.length}`], ['aktiv', `Aktiv · ${akRows.length}`]" in ko
      and "zw !== 'alle' && zw !== z" in ko and "b.addEventListener('click', ev => { ev.stopPropagation(); afAboZustandSetzen(v)" in ko
      and "return ['alle', 'geblowt', 'aktiv'].includes(v) ? v : 'alle'" in HTML, "AK4 Accounts: kleine Umschaltung Alle · Geblowt · Aktiv (nur bei beiden Gruppen, lokal gemerkt, unbekannt → Alle)")
check("kuend:[]" in HTML and "kuend:'is-arch is-kuend'" in HTML, "Gruppe und Zeilen-Klasse kennen 'kuend'")
br = stueck("  function tplBraucht(D, ids){", "  // FK1: Fälle laden")
check("if(f.hinweis === false) continue" in br and "if(f.zustand === 'aktiv') continue" in br, "„Braucht dich“ zeigt weiter nur die FK1-Zeilen (FTMO Futures), nie aktive")
check(".ak1-t.is-rot b{" in HTML and "#af-view .af-ak4-chip.is-on{" in HTML, "CSS: Timer-Töne, Umschaltung")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
