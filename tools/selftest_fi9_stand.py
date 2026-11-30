"""Selbsttest FI9 Stichtag-Kontostand je Zahlungsmittel (30.11.2026) — ohne Netz: geltender Stand, Saldo = Stand + Bewegungen danach (Bank-Buchungen
nach dem Stichtag, vorgemerkte Käufe/Payouts ab max(Stand, Bank-Stichtag)), Monats-Abgleich ab Stand, Routen Stand setzen/entfernen und GET mit
gefälschtem Supabase (Rechte je Gruppe, Validierung, Antwortfelder).

Aufruf: python3 tools/selftest_fi9_stand.py   → „ALLES GRÜN“ oder Exit 1. Nur erfundene Beispieldaten."""
import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from flask import Flask  # noqa: E402

import kapital_app as K  # noqa: E402
import bank_app as BA  # noqa: E402
import bank_auszug as AZ  # noqa: E402
import zahlungsmittel_app as ZM  # noqa: E402

fehler = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        fehler.append(name)


# ── rein rechnend ──
V = [{"id": "s1", "stichtag": "2026-11-20", "betrag": 900, "created_at": "2026-11-21T10:00:00Z"},
     {"id": "s2", "stichtag": "2026-11-25", "betrag": 1000, "created_at": "2026-11-25T09:00:00Z"},
     {"id": "s3", "stichtag": "2026-11-25", "betrag": 1050, "created_at": "2026-11-25T11:00:00Z"},   # gleicher Tag, später korrigiert
     {"id": "s4", "stichtag": "2026-11-10", "betrag": 5, "created_at": "2026-11-30T08:00:00Z"}]      # spät eingetragen, alter Stichtag
pruef("geltender Stand: jüngster Stichtag, dann zuletzt gesetzt", ZM.stand_aktiv(V)["id"] == "s3" and ZM.stand_aktiv([]) is None)

ST = {"betrag": 1000, "stichtag": "2026-11-25"}
BU = [{"datum": "2026-11-24", "betrag": -400},   # Sheet vor dem Stand → zählt nicht
      {"datum": "2026-11-25", "betrag": -50},    # am Stichtag → steckt im Stand
      {"datum": "2026-11-26", "betrag": 200},    # Hand danach
      {"datum": "2026-11-28", "betrag": -99}]    # übernommene Auszug-Zeile danach
KA = [{"id": "k1", "amount": -99, "currency": "EUR", "occurred_at": "2026-11-27"},   # vor dem Bank-Stichtag 28.11. → schon gebucht
      {"id": "k2", "amount": -160, "currency": "EUR", "occurred_at": "2026-11-29"},  # danach → vorgemerkt
      {"id": "k0", "amount": -75, "currency": "EUR", "occurred_at": "2026-11-20"}]   # vor dem Stand → zählt nicht
EI = [{"id": "p1", "amount": 300, "currency": "EUR", "occurred_at": "2026-11-29"}]
r = ZM.stand_saldo(ST, BU, "2026-11-28", KA, EI, "EUR")
pruef("Saldo = 1000 + (200 − 99) − 160 + 300 = 1241", r["saldo"] == 1241.0 and r["bank_ab"] == 101.0 and r["n_ab"] == 2)
pruef("vorgemerkt ab max(Stand, Bank-Stichtag) = 28.11.", r["ab"] == "2026-11-28" and r["vorgemerkt_kaeufe"] == 160.0 and r["vorgemerkt_eingaenge"] == 300.0)
r2 = ZM.stand_saldo(ST, BU, "2026-10-01", KA, [], "EUR")
pruef("Bank-Stichtag vor dem Stand → vorgemerkt ab Stand (k1 + k2, nicht k0)", r2["ab"] == "2026-11-25" and r2["vorgemerkt_kaeufe"] == 259.0)
r3 = ZM.stand_saldo(ST, BU, None, KA, EI, "USD")
pruef("USD-Zahlungsmittel: vorgemerkt (EUR) zählt nicht", r3["saldo"] == 1101.0 and r3["vorgemerkt_kaeufe"] == 0)
r4 = ZM.stand_saldo({"betrag": 0, "stichtag": "2026-11-30"}, BU, None, [], [], "EUR")
pruef("Stand 0 heute ohne Bewegungen → 0", r4["saldo"] == 0.0 and r4["n_ab"] == 0)

# Monats-Abgleich ab Stand
Z = [{"datum": "2026-11-26", "betrag": 200, "text": "Einzahlung"}, {"datum": "2026-11-28", "betrag": -99, "text": "Kauf"}]
BUa = [dict(b, id=f"b{i}") for i, b in enumerate(BU)]
g = AZ.abgleich(Z, BUa, 0, "2026-11-26", "2026-11-28", 1101, stand=ST)
pruef("Abgleich: Saldo Prophos ab Stand = 1000 + 200 − 99, Differenz 0", g["saldo_bank"] == 1101.0 and g["differenz"] == 0.0 and g["stand"]["stichtag"] == "2026-11-25")
g2 = AZ.abgleich(Z, BUa, 0, "2026-11-01", "2026-11-20", 500, stand=ST)
pruef("Abgleich: Auszug endet vor dem Stand → kein Prophos-Saldo", g2["saldo_prophos"] is None and g2["differenz"] is None)
g3 = AZ.abgleich(Z, BUa, 0, "2026-11-26", "2026-11-28", 1101)
pruef("Abgleich ohne Stand wie bisher (Start + alle Buchungen bis „bis“)", g3["saldo_bank"] == round(-400 - 50 + 200 - 99, 2) and g3["stand"] is None)

# ── Routen mit gefälschtem Supabase ──
U, U2, Z1, Z2, KT = ("aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000002", "aaaaaaaa-0000-0000-0000-0000000000a1",
                     "aaaaaaaa-0000-0000-0000-0000000000a2", "aaaaaaaa-0000-0000-0000-0000000000b1")
DB = {
    "id_gruppen": [{"id": "g-ht", "name": "HT", "verwalter_user_id": None}, {"id": "g-em", "name": "Emin", "verwalter_user_id": "x"}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}, {"user_id": U2, "gruppe_id": "g-em"}],
    "zahlungsmittel": [{"id": Z1, "user_id": U, "name": "Testbank", "waehrung": "EUR", "art": "konto", "bank_konto_id": KT, "aktiv": True, "standard": True},
                       {"id": Z2, "user_id": U2, "name": "Fremd", "waehrung": "EUR", "art": "konto", "aktiv": True, "standard": True}],
    "bank_konten": [{"id": KT, "user_id": U, "start_saldo": 0, "waehrung": "EUR", "bank": "Testbank", "zweck": "Account-Kauf"}],
    "bank_buchungen": [dict(b, id=f"b{i}", konto_id=KT, quelle="sheet" if b["datum"] < "2026-11-25" else "hand") for i, b in enumerate(BU)],
    "transactions": [dict(t, zahlungsmittel_id=Z1, kind="account_purchase") for t in KA],
    "zahlungsmittel_stand": [],
}
eingefuegt = []


def _filter(rows, params):
    out = rows
    for kk, v in (params or {}).items():
        if not isinstance(v, str):
            continue
        if v.startswith("eq."):
            out = [r for r in out if str(r.get(kk)) == v[3:]]
        elif v.startswith("in.("):
            m = set(v[4:-1].split(","))
            out = [r for r in out if str(r.get(kk)) in m]
    return out


def f_sb(methode, tabelle, params=None, body=None, prefer=None, timeout=15):
    if methode == "GET":
        return _filter(DB.get(tabelle, []), params)
    if methode == "DELETE":
        weg = _filter(DB.get(tabelle, []), params)
        DB[tabelle] = [r for r in DB.get(tabelle, []) if r not in weg]
    return []


def f_insert(t, body):
    zeile = dict(body, id=f"cccccccc-0000-0000-0000-{len(eingefuegt):012d}", created_at=f"2026-11-30T1{len(eingefuegt)}:00:00Z")
    DB.setdefault(t, []).append(zeile)
    eingefuegt.append(zeile)
    return zeile


ROLLE = {"erlaubt": None}
K._sb = f_sb
K._gate = lambda: (ROLLE["erlaubt"], None)
K._admin_uid = lambda: "tester"
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: _filter(DB.get(t, []), p), "sb_insert": f_insert, "sb_update": lambda t, p, b: [b],
                      "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "k", "_SB_SESSION": None})
c = app.test_client()
d = c.get("/admin/zahlungsmittel?gruppe=g-ht").get_json()
z1 = next(z for z in d["zahlungsmittel"] if z["id"] == Z1)
pruef("GET ohne Stand: stand_da, kein Stand-Saldo", d.get("stand_da") is True and z1["stand"] is None and z1["stand_saldo"] is None)
r = c.post("/admin/zahlungsmittel/stand", json={"zahlungsmittel_id": Z1, "betrag": "", "stichtag": "2026-11-25"})
pruef("POST ohne Betrag → 400", r.status_code == 400 and not eingefuegt)
r = c.post("/admin/zahlungsmittel/stand", json={"zahlungsmittel_id": Z1, "betrag": "1000", "stichtag": "2030-01-01"})
pruef("POST Stichtag in der Zukunft → 400", r.status_code == 400 and not eingefuegt)
ROLLE["erlaubt"] = {"g-em"}
r = c.post("/admin/zahlungsmittel/stand", json={"zahlungsmittel_id": Z1, "betrag": "1000", "stichtag": "2026-11-25"})
pruef("Verwalter Emin: HT-Zahlungsmittel → 404, nichts geschrieben", r.status_code == 404 and not eingefuegt)
ROLLE["erlaubt"] = None
r = c.post("/admin/zahlungsmittel/stand", json={"zahlungsmittel_id": Z1, "betrag": "1000,00", "stichtag": "2026-11-25", "notiz": "laut Kunde"})
pruef("POST: Stand mit Komma-Betrag, Währung + ID vom Zahlungsmittel", r.status_code == 200 and eingefuegt and eingefuegt[0]["betrag"] == 1000.0
      and eingefuegt[0]["user_id"] == U and eingefuegt[0]["waehrung"] == "EUR" and eingefuegt[0]["notiz"] == "laut Kunde")
d = c.get("/admin/zahlungsmittel?gruppe=g-ht").get_json()
z1 = next(z for z in d["zahlungsmittel"] if z["id"] == Z1)
# Bank-Stichtag (jüngste Sheet-Buchung) 24.11. < Stand → vorgemerkt ab 25.11.: k1 (27.11.) + k2 (29.11.) = 259; Bank danach 200 − 99 = 101
pruef("GET: Stand-Saldo 1000 + 101 − 259 = 842, Käufe-Anzeige ab Stand", z1["stand_saldo"]["saldo"] == 842.0 and z1["kaeufe"]["vorgemerkt"] == 259.0
      and z1["stand"]["betrag"] == 1000.0 and len(z1["staende"]) == 1)
r = c.post("/admin/zahlungsmittel/stand", json={"zahlungsmittel_id": Z1, "betrag": 1200, "stichtag": "2026-11-29"})
d = c.get("/admin/zahlungsmittel?gruppe=g-ht").get_json()
z1 = next(z for z in d["zahlungsmittel"] if z["id"] == Z1)
pruef("neuer Stand ersetzt den alten für die Rechnung, Verlauf bleibt", z1["stand"]["betrag"] == 1200.0 and len(z1["staende"]) == 2 and z1["stand_saldo"]["saldo"] == 1200.0)
ROLLE["erlaubt"] = {"g-em"}
r = c.delete("/admin/zahlungsmittel/stand", json={"id": z1["stand"]["id"]})
pruef("Verwalter Emin: fremden Stand entfernen → 404", r.status_code == 404)
ROLLE["erlaubt"] = None
r = c.delete("/admin/zahlungsmittel/stand", json={"id": z1["stand"]["id"]})
d = c.get("/admin/zahlungsmittel?gruppe=g-ht").get_json()
z1 = next(z for z in d["zahlungsmittel"] if z["id"] == Z1)
pruef("Stand entfernen → voriger gilt wieder", r.status_code == 200 and z1["stand"]["betrag"] == 1000.0 and z1["stand_saldo"]["saldo"] == 842.0)

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
