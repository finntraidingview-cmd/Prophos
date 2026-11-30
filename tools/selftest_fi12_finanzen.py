"""Selbsttest FI12 Finanzen → Person (30.11.2026) — ohne Netz, nur erfundene Werte: Zahlungsmittel „beides“ (EUR+USD: Bankkonto EUR, Stand je
Währung, Saldo in € zum Tageskurs), Konto-Detail-Liste aller Bewegungen, Hand-Transaktionen (Einzahlung = Zahlung von HT, Auszahlung an Kunde −),
Umbuchung beidseitig (eine Einfügung, umbuchung_id, Löschen nimmt beide, Ändern gesperrt), Tageskurs-Route.

Aufruf: python3 tools/selftest_fi12_finanzen.py   → „ALLES GRÜN“ oder Exit 1."""
import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from flask import Flask, jsonify  # noqa: E402

import kapital_app as K  # noqa: E402
import bank_app as BA  # noqa: E402
import zahlungsmittel_app as ZM  # noqa: E402

fehler = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        fehler.append(name)


# ── rein rechnend ──
pruef("Bankkonto-Währung: beides → EUR", ZM.bank_waehrung("EUR+USD") == "EUR" and ZM.bank_waehrung("USD") == "USD")
l = ZM.buchungs_liste(
    [{"id": "b1", "datum": "2026-11-27", "betrag": 500, "art": "Zahlung von HT", "quelle": "hand", "text": "Einzahlung"},
     {"id": "b2", "datum": "2026-11-28", "betrag": -200, "art": "Umbuchung", "quelle": "hand", "text": "an OKX"},
     {"id": "b3", "datum": "2026-11-25", "betrag": -2.5, "art": "Account-Kauf", "quelle": "auszug", "text": "Gebühr"},
     {"id": "b4", "datum": "2026-10-02", "betrag": -99, "art": "Account-Kauf", "quelle": "sheet", "text": "alt"}],
    [{"id": "t1", "kind": "account_purchase", "amount": 99, "currency": "EUR", "occurred_at": "2026-11-29", "account_firm": "Testfirma A", "account_name": "50k"}],
    [{"id": "p1", "amount": 800, "currency": "USD", "account_firm": "Testfirma B", "bank_angekommen_at": "2026-11-26"}], "EUR")
pruef("Liste: neueste oben, Typen", [x["typ"] for x in l] == ["kauf", "umbuchung", "hand", "payout", "auszug", "sheet"])
pruef("Liste: Kauf negativ, Payout positiv, nur Hand löschbar", l[0]["betrag"] == -99 and l[3]["betrag"] == 800 and l[3]["waehrung"] == "USD"
      and [x["loeschbar"] for x in l] == [False, True, True, False, False, False])

# ── Routen mit gefälschtem Supabase ──
U, U2 = "aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000002"
Z_EUR, Z_USD, Z_FREMD = "aaaaaaaa-0000-0000-0000-0000000000e1", "aaaaaaaa-0000-0000-0000-0000000000e2", "aaaaaaaa-0000-0000-0000-0000000000e9"
K_EUR, K_USD, K_FREMD = "aaaaaaaa-0000-0000-0000-0000000000b1", "aaaaaaaa-0000-0000-0000-0000000000b2", "aaaaaaaa-0000-0000-0000-0000000000b9"
DB = {
    "id_gruppen": [{"id": "g-ht", "name": "HT", "verwalter_user_id": None}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}, {"user_id": U2, "gruppe_id": "g-ht"}],
    "zahlungsmittel": [{"id": Z_EUR, "user_id": U, "name": "Revolut EUR", "waehrung": "EUR", "art": "konto", "bank_konto_id": K_EUR, "aktiv": True, "standard": True, "created_at": "1"},
                       {"id": Z_USD, "user_id": U, "name": "Revolut USD", "waehrung": "USD", "art": "konto", "bank_konto_id": K_USD, "aktiv": True, "standard": False, "created_at": "2"},
                       {"id": Z_FREMD, "user_id": U2, "name": "Fremd", "waehrung": "EUR", "art": "konto", "bank_konto_id": K_FREMD, "aktiv": True, "standard": True, "created_at": "3"}],
    "bank_konten": [{"id": K_EUR, "user_id": U, "waehrung": "EUR", "start_saldo": 0}, {"id": K_USD, "user_id": U, "waehrung": "USD", "start_saldo": 0},
                    {"id": K_FREMD, "user_id": U2, "waehrung": "EUR", "start_saldo": 0}],
    "bank_buchungen": [], "zahlungsmittel_stand": [], "transactions": [], "pending_payouts": [],
}
n_id = [0]


def _filter(rows, params):
    out = rows
    for kk, v in (params or {}).items():
        if not isinstance(v, str) or kk in ("select", "order", "limit"):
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
    if methode == "POST" and tabelle.startswith("rpc/"):
        return True
    return []


def f_insert(t, body):
    zeilen = body if isinstance(body, list) else [body]
    out = []
    for b in zeilen:
        n_id[0] += 1
        z = dict(b, id=b.get("id") or f"cccccccc-0000-0000-0000-{n_id[0]:012d}", created_at=f"2026-11-30T10:{n_id[0]:02d}:00Z")
        DB.setdefault(t, []).append(z)
        out.append(z)
    return out if isinstance(body, list) else out[0]


def f_update(t, p, b):
    for r in _filter(DB.get(t, []), p):
        r.update(b)
    return [b]


K._sb = f_sb
K._gate = lambda: (None, None)
K._admin_uid = lambda: "tester"
K.tageskurs = lambda: {"fx": 0.8, "quelle": "EZB-Referenzkurs (Test)", "stand": "2026-11-28"}
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: _filter(DB.get(t, []), p), "sb_insert": f_insert, "sb_update": f_update,
                      "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "k",
                      "_SB_SESSION": None, "_wd_login": lambda: ("u", None)})
c = app.test_client()

d = c.get("/zahlungsmittel/kurs").get_json()
pruef("Kurs-Route: € je $ + 1 € = x $", d["ok"] and d["fx"] == 0.8 and d["kurs"] == 1.25 and "EZB" in d["quelle"])

# Konto „beides“ anlegen
r = c.post("/admin/zahlungsmittel/eintrag", json={"user_id": U, "art": "konto", "name": "OKX", "waehrung": "EUR+USD"})
neu = r.get_json().get("zahlungsmittel") or {}
bk = next((k for k in DB["bank_konten"] if k["id"] == neu.get("bank_konto_id")), {})
pruef("beides anlegen: Zahlungsmittel EUR+USD, Bankkonto EUR", r.status_code == 200 and neu.get("waehrung") == "EUR+USD" and bk.get("waehrung") == "EUR")
ZB = neu.get("id")
r = c.post("/admin/zahlungsmittel/stand", json={"zahlungsmittel_id": ZB, "betrag": 400, "stichtag": "2026-11-25"})
pruef("Stand bei beides ohne Währung → 400", r.status_code == 400)
c.post("/admin/zahlungsmittel/stand", json={"zahlungsmittel_id": ZB, "betrag": 400, "stichtag": "2026-11-25", "waehrung": "EUR"})
c.post("/admin/zahlungsmittel/stand", json={"zahlungsmittel_id": ZB, "betrag": 250, "stichtag": "2026-11-25", "waehrung": "USD"})
DB["bank_buchungen"].append({"id": "dddddddd-0000-0000-0000-000000000001", "konto_id": neu["bank_konto_id"], "datum": "2026-11-27", "betrag": 50,
                             "art": "Zahlung von HT", "quelle": "hand", "text": "Einzahlung"})
d = c.get("/admin/zahlungsmittel?gruppe=g-ht").get_json()
zb = next(z for z in d["zahlungsmittel"] if z["id"] == ZB)
# EUR-Teil: 400 + 50 = 450; USD-Teil 250 $ × 0,8 = 200 € → 650 €
pruef("beides: Saldo in € = EUR-Teil + USD-Teil × Kurs", zb["stand_saldo"]["saldo"] == 650.0 and zb["stand_saldo"]["teile"] == {"EUR": 450.0, "USD": 250.0}
      and zb["stand"]["waehrung"] == "EUR")

# Hand-Transaktionen
r = c.post("/admin/bank/buchung", json={"konto_id": K_EUR, "datum": "2026-11-29", "betrag": 120, "art": "Auszahlung an Kunde", "text": "an Kunde"})
b = DB["bank_buchungen"][-1]
pruef("Auszahlung an Kunde: Vorzeichen −", r.status_code == 200 and b["betrag"] == -120 and b["art"] == "Auszahlung an Kunde" and b["quelle"] == "hand")
r = c.post("/admin/bank/buchung", json={"konto_id": K_EUR, "datum": "2026-11-29", "betrag": 1, "art": "Umbuchung"})
pruef("Umbuchung nicht als Einzel-Buchung", r.status_code == 400)

# Umbuchung beidseitig
vorher = len(DB["bank_buchungen"])
r = c.post("/admin/zahlungsmittel/umbuchung", json={"von": Z_EUR, "an": Z_USD, "datum": "2026-11-30", "betrag": 100, "betrag_an": 116, "notiz": "Test"})
paar = DB["bank_buchungen"][vorher:]
pruef("Umbuchung: zwei Zeilen, ein Paar, Vorzeichen + Währungsbetrag", r.status_code == 200 and len(paar) == 2 and paar[0]["konto_id"] == K_EUR
      and paar[0]["betrag"] == -100 and paar[1]["konto_id"] == K_USD and paar[1]["betrag"] == 116 and paar[0]["umbuchung_id"] == paar[1]["umbuchung_id"]
      and paar[0]["art"] == paar[1]["art"] == "Umbuchung")
r = c.post("/admin/zahlungsmittel/umbuchung", json={"von": Z_EUR, "an": Z_FREMD, "datum": "2026-11-30", "betrag": 10})
pruef("Umbuchung zu einer anderen ID → 400", r.status_code == 400)
r = c.post("/admin/zahlungsmittel/umbuchung", json={"von": Z_EUR, "an": Z_EUR, "datum": "2026-11-30", "betrag": 10})
pruef("Umbuchung auf sich selbst → 400", r.status_code == 400)
r = c.patch("/admin/bank/buchung", json={"id": paar[0]["id"], "betrag": -5, "art": "Zahlung an HT"})
pruef("Umbuchung ändern → 400", r.status_code == 400)
d = c.get(f"/admin/zahlungsmittel/buchungen?zm={Z_USD}").get_json()
pruef("Konto-Detail: Umbuchung beim Ziel sichtbar, löschbar", d["ok"] and d["buchungen"][0]["typ"] == "umbuchung" and d["buchungen"][0]["betrag"] == 116
      and d["buchungen"][0]["loeschbar"] and d["konto_waehrung"] == "USD")
r = c.delete("/admin/bank/buchung", json={"id": paar[1]["id"]})
pruef("Umbuchung löschen nimmt beide Seiten", r.status_code == 200 and r.get_json().get("paar") and not [x for x in DB["bank_buchungen"] if x.get("umbuchung_id") == paar[0]["umbuchung_id"]])

# ── Nachtrag 4: Startsaldo beim Anlegen zählt als Stand, wenn kein Stichtag-Stand da ist (nichts geschrieben) ──
st = ZM.start_stand({"start_saldo": 3687, "waehrung": "USD", "created_at": "2026-11-30T09:15:00+00:00"}, "USD")
pruef("Startsaldo → Stand am Vortag des Anlegens (Dubai), Währung des Bankkontos", st["betrag"] == 3687.0 and st["waehrung"] == "USD"
      and st["stichtag"] == "2026-11-29" and st["aus_start"] and st["id"] is None)
st2 = ZM.start_stand({"start_saldo": 0, "waehrung": "EUR", "created_at": "2026-11-29T21:30:00Z"}, "EUR")
pruef("Anlegen 01:30 Dubai am 30.11. → Stichtag 29.11.", st2["stichtag"] == "2026-11-29")
Z_S, K_S = "aaaaaaaa-0000-0000-0000-0000000000f1", "aaaaaaaa-0000-0000-0000-0000000000f2"
DB["zahlungsmittel"].append({"id": Z_S, "user_id": U, "name": "Revolut USD alt", "waehrung": "USD", "art": "konto", "bank_konto_id": K_S, "aktiv": True, "standard": False, "created_at": "9"})
DB["bank_konten"].append({"id": K_S, "user_id": U, "waehrung": "USD", "start_saldo": 3687, "created_at": "2026-11-30T08:00:00+00:00"})
DB["bank_buchungen"].append({"id": "dddddddd-0000-0000-0000-0000000000f3", "konto_id": K_S, "datum": "2026-11-30", "betrag": -87, "art": "Zahlung an HT", "quelle": "hand"})
anzahl_staende = len(DB["zahlungsmittel_stand"])
d = c.get("/admin/zahlungsmittel?gruppe=g-ht").get_json()
zs = next(z for z in d["zahlungsmittel"] if z["id"] == Z_S)
pruef("Konto ohne Stand: Startsaldo 3.687 $ + Buchung am Anlege-Tag −87 = 3.600 $, nichts geschrieben",
      zs["stand"] and zs["stand"]["aus_start"] and zs["stand_saldo"]["saldo"] == 3600.0 and len(DB["zahlungsmittel_stand"]) == anzahl_staende)
ze = next(z for z in d["zahlungsmittel"] if z["id"] == Z_EUR)
pruef("Konto mit echtem Stand bleibt beim Stand", ze["stand"] is None or not ze["stand"].get("aus_start") or ze["stand_saldo"] is not None)

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
