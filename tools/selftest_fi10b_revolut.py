"""Selbsttest FI10b Revolut-Format (30.11.2026) — ohne Netz, nur erfundene Zeilen: Originalbetrag einer Fremdwährungs-Kartenzahlung
(„Revolut Kurs: 1,00€ = 1,14$“ + „221,40$“) → genauer Treffer gegen einen USD-Kauf; EUR- + USD-Kontoauszug in EINER Datei (KI-Antwort wie beim
PDF bzw. Revolut-CSV mit Currency-Spalte) → zwei Währungsteile mit eigenem Endsaldo, im Monats-Abgleich auf das EUR- und das USD-Unterkonto
verteilt; „übernehmen“ einer USD-Zeile bucht aufs USD-Konto.

Aufruf: python3 tools/selftest_fi10b_revolut.py   → „ALLES GRÜN“ oder Exit 1."""
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from flask import Flask  # noqa: E402

import kapital_app as K  # noqa: E402
import bank_app as BA  # noqa: E402
import bank_auszug as AZ  # noqa: E402

fehler = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        fehler.append(name)


AZ.B = BA
# ── Originalbetrag ──
pruef("Revolut-Zeile: Kurs ignoriert, 221,40 $ erkannt", AZ.original_aus_text("Testfirma Inc · Revolut Kurs: 1,00€ = 1,14$ · 221,40$", "EUR") == (221.4, "USD"))
pruef("nur Kurs → kein Original", AZ.original_aus_text("Revolut Kurs: 1,00€ = 1,14$", "EUR") is None)
pruef("Betrag in derselben Währung zählt nicht", AZ.original_aus_text("Gebühr 2,50€", "EUR") is None)
pruef("USD-Zeile mit Euro-Original, Tausenderpunkt", AZ.original_aus_text("Kurs: 1,00$ = 0,88€ 1.250,00€", "USD") == (1250.0, "EUR"))
pruef("„$ 99.00“ vorangestellt", AZ.original_aus_text("CARD PAYMENT $ 99.00", "EUR") == (99.0, "USD"))

# ── KI-Antwort eines Revolut-PDFs mit EUR- + USD-Teil (erfundene Zeilen) ──
ki = {"von": "2026-11-01", "bis": "2026-11-30", "waehrung": "EUR", "endsaldo": 1000,
      "konten": [{"waehrung": "EUR", "endsaldo": 1500.25}, {"waehrung": "USD", "endsaldo": 300.5}],
      "zeilen": [
          {"datum": "2026-11-03", "betrag": -194.21, "waehrung": "EUR", "text": "Testfirma Inc", "gegenseite": "",
           "original": {"betrag": 221.40, "waehrung": "USD"}},
          {"datum": "2026-11-04", "betrag": -50.00, "waehrung": "EUR", "text": "Beispiel Prop · Revolut Kurs: 1,00€ = 1,15$ · 57,50$"},   # Original nur im Text
          {"datum": "2026-11-10", "betrag": 800.00, "waehrung": "EUR", "text": "Einzahlung"},
          {"datum": "2026-11-12", "betrag": -99.00, "waehrung": "USD", "text": "TESTFIRMA2 LLC"},
          {"datum": "2026-11-20", "betrag": 1000.00, "waehrung": "USD", "text": "Payout Beispiel"}]}
r = AZ.ki_antwort_lesen("Hier: " + json.dumps(ki))
teile = {t["waehrung"]: t for t in r["teile"]}
pruef("PDF: zwei Teile EUR + USD mit eigenem Endsaldo und Zeitraum", set(teile) == {"EUR", "USD"} and teile["EUR"]["endsaldo"] == 1500.25
      and teile["USD"]["endsaldo"] == 300.5 and teile["USD"]["bis"] == "2026-11-30" and r["endsaldo"] is None)
pruef("PDF: Zeilen tragen Währung + Original (Feld bzw. aus dem Text)", r["zeilen"][0]["original"] == {"betrag": 221.4, "waehrung": "USD"}
      and r["zeilen"][1]["original"] == {"betrag": 57.5, "waehrung": "USD"} and r["zeilen"][3]["waehrung"] == "USD")
r1 = AZ.ki_antwort_lesen(json.dumps({"von": "2026-11-01", "bis": "2026-11-30", "waehrung": "EUR", "endsaldo": 10,
                                     "zeilen": [{"datum": "2026-11-02", "betrag": -5, "text": "x"}]}))
pruef("PDF mit einer Währung wie bisher (keine Teile)", r1["teile"] == [] and r1["endsaldo"] == 10 and r1["waehrung"] == "EUR")
r2 = AZ.ki_antwort_lesen(json.dumps({"von": "2026-11-01", "bis": "2026-11-30", "waehrung": "EUR", "endsaldo": 100,
                                     "zeilen": [{"datum": "2026-11-02", "betrag": -50, "waehrung": "USD", "text": "Testfirma", "original": {"betrag": 57.5, "waehrung": "USD"}},
                                                {"datum": "2026-11-03", "betrag": -5, "waehrung": "EUR", "text": "x"}]}))
pruef("reiner EUR-Auszug mit USD-getaggter Kartenzahlung: kein zweiter Teil, Endsaldo bleibt", r2["teile"] == [] and r2["endsaldo"] == 100
      and r2["waehrung"] == "EUR" and "waehrung" not in r2["zeilen"][0] and r2["zeilen"][0]["original"]["betrag"] == 57.5)
pruef("Regex: englischer Kurs „€1.00 = $1.1405“ zählt nicht", AZ.original_aus_text("Revolut Rate €1.00 = $1.1405 $221.40", "EUR") == (221.4, "USD"))
pruef("Regex: Kartennummer/Bestellnr ohne Nachkommastellen nie ein Betrag", AZ.original_aus_text("Card 1234 USD", "EUR") is None
      and AZ.original_aus_text("Bestellnr 100 221,40$", "EUR") == (221.4, "USD"))

# ── Revolut-CSV mit Currency-Spalte (beide Konten in einer Datei) ──
CSV = """Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance
CARD_PAYMENT,Current,2026-11-03 10:00:00,2026-11-03 10:01:00,Testfirma Inc,-194.21,0.00,EUR,COMPLETED,1305.79
TOPUP,Current,2026-11-10 09:00:00,2026-11-10 09:00:00,Einzahlung,800.00,0.00,EUR,COMPLETED,2105.79
CARD_PAYMENT,Current,2026-11-12 12:00:00,2026-11-12 12:00:00,TESTFIRMA2 LLC,-99.00,0.00,USD,COMPLETED,201.00
TRANSFER,Current,2026-11-20 12:00:00,2026-11-20 12:00:00,Payout Beispiel,1000.00,0.00,USD,COMPLETED,1201.00
"""
c = AZ.csv_lesen(CSV)
ct = {t["waehrung"]: t for t in c["teile"]}
pruef("CSV: Teile je Währung mit Endsaldo aus der Saldo-Spalte", ct["EUR"]["endsaldo"] == 2105.79 and ct["USD"]["endsaldo"] == 1201.0 and c["waehrung"] is None)

# ── grobe Zuordnung mit Original ──
Z = [{"key": "a", "datum": "2026-11-03", "betrag": -194.21, "waehrung": "EUR", "text": "Testfirma Inc", "original": {"betrag": 221.4, "waehrung": "USD"}}]
t, _ = AZ.grob_zuordnen(Z, [{"id": "k", "typ": "kauf", "datum": "2026-11-03", "betrag": -221.4, "waehrung": "USD", "firma": "Testfirma"}], 0.85)
pruef("Original 221,40 $ ↔ USD-Kauf 221,40 → genau (nicht ca.)", t["a"]["genau"])
t2, _ = AZ.grob_zuordnen([dict(Z[0], original=None)], [{"id": "k", "typ": "kauf", "datum": "2026-11-03", "betrag": -221.4, "waehrung": "USD", "firma": "Testfirma"}], 0.85)
pruef("ohne Original: nur ca. über den Kurs", t2["a"]["genau"] is False)

# ── Route: EIN PDF (beide Teile) beim EUR-Konto, Gruppe EUR + USD ──
U = "aaaaaaaa-0000-0000-0000-000000000001"
ZE, ZU = "aaaaaaaa-0000-0000-0000-0000000000e1", "aaaaaaaa-0000-0000-0000-0000000000e2"
KE, KU, AP = "aaaaaaaa-0000-0000-0000-0000000000b1", "aaaaaaaa-0000-0000-0000-0000000000b2", "aaaaaaaa-0000-0000-0000-0000000000c1"
DB = {
    "id_gruppen": [{"id": "g-ht", "name": "HT", "verwalter_user_id": None}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}],
    "zahlungsmittel": [{"id": ZE, "user_id": U, "name": "Revolut EUR", "waehrung": "EUR", "art": "konto", "bank_konto_id": KE, "aktiv": True, "konto_gruppe": "Revolut", "created_at": "1"},
                       {"id": ZU, "user_id": U, "name": "Revolut USD", "waehrung": "USD", "art": "konto", "bank_konto_id": KU, "aktiv": True, "konto_gruppe": "Revolut", "created_at": "2"}],
    "bank_konten": [{"id": KE, "user_id": U, "start_saldo": 0, "waehrung": "EUR"}, {"id": KU, "user_id": U, "start_saldo": 0, "waehrung": "USD"}],
    "bank_buchungen": [],
    "bank_auszuege": [dict(r, id=AP, konto_id=KE, status="gelesen", created_at="2026-11-30T10:00:00Z")],
    "transactions": [{"id": "t1", "user_id": U, "kind": "account_purchase", "amount": -221.4, "currency": "USD", "occurred_at": "2026-11-03", "account_firm": "Testfirma", "zahlungsmittel_id": ZE},
                     {"id": "t2", "user_id": U, "kind": "account_purchase", "amount": -99, "currency": "USD", "occurred_at": "2026-11-12", "account_firm": "Testfirma2", "zahlungsmittel_id": ZU}],
    "pending_payouts": [],
}
eingefuegt = []


def _filter(rows, params):
    out = rows
    for kk, v in (params or {}).items():
        if not isinstance(v, str) or kk in ("select", "order", "limit"):
            continue
        if v.startswith("eq."):
            out = [x for x in out if str(x.get(kk)) == v[3:]]
        elif v.startswith("in.("):
            m = set(v[4:-1].split(","))
            out = [x for x in out if str(x.get(kk)) in m]
        elif v.startswith("gte."):
            out = [x for x in out if str(x.get(kk) or "") >= v[4:]]
        elif v == "not.is.null":
            out = [x for x in out if x.get(kk) is not None]
    return out


K._sb = lambda methode, tabelle, params=None, body=None, prefer=None, timeout=15: _filter(DB.get(tabelle, []), params) if methode == "GET" else []
K._gate = lambda: (None, None)
K._admin_uid = lambda: "tester"
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: _filter(DB.get(t, []), p), "sb_insert": lambda t, b: eingefuegt.extend(b if isinstance(b, list) else [b]) or b,
                      "sb_update": lambda t, p, b: [b], "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co",
                      "SUPABASE_SERVICE_KEY": "k", "_SB_SESSION": None})
cl = app.test_client()
d = cl.get(f"/admin/zahlungsmittel/monatsabgleich?zm={ZE}&fx=0.85").get_json()
uk = {u["waehrung"]: u for u in d["unterkonten"]}
pruef("Route: USD-Unterkonto nimmt den USD-Teil der Datei beim EUR-Konto", uk["USD"]["auszug"] and uk["USD"]["auszug"]["id"] == AP
      and uk["USD"]["auszug"]["aus_datei_von"] == "Revolut EUR" and uk["USD"]["auszug"]["endsaldo"] == 300.5 and not uk["USD"].get("falsche_waehrung"))
pruef("Route: EUR-Unterkonto Endsaldo des EUR-Teils, keine falsche Währung", uk["EUR"]["auszug"]["endsaldo"] == 1500.25 and not uk["EUR"].get("falsche_waehrung"))
zl = {x["key"]: x for x in d["zeilen"]}
pruef("Route: 3 EUR- + 2 USD-Zeilen, jede beim richtigen Unterkonto", len(zl) == 5 and zl[f"{AP}:3"]["waehrung"] == "USD" and zl[f"{AP}:3"]["bank_konto_id"] == KU
      and zl[f"{AP}:0"]["bank_konto_id"] == KE)
pruef("Route: EUR-Kartenzahlung mit Original trifft den USD-Kauf genau", zl[f"{AP}:0"]["prophos"]["id"] == "tx:t1" and zl[f"{AP}:0"]["prophos"]["genau"])
pruef("Route: USD-Zeile trifft USD-Kauf genau, beide Zeilen „fehlt“ im Bank-Abgleich", zl[f"{AP}:3"]["prophos"]["id"] == "tx:t2" and zl[f"{AP}:3"]["bank"] == "fehlt")
pruef("Route: Saldo je Währung aus dem jeweiligen Teil", d["je_waehrung"]["EUR"]["auszug"] == 1500.25 and d["je_waehrung"]["USD"]["auszug"] == 300.5)
rr = cl.post("/admin/bank/auszug/uebernehmen", json={"auszug_id": AP, "konto_id": KU, "zeilen": [{"i": 3, "art": "Account-Kauf"}]})
pruef("übernehmen USD-Zeile mit konto_id → Buchung aufs USD-Konto", rr.status_code == 200 and eingefuegt and eingefuegt[-1]["konto_id"] == KU
      and eingefuegt[-1]["auszug_zeile"] == 3 and eingefuegt[-1]["betrag"] == -99.0)
n = len(eingefuegt)
rr = cl.post("/admin/bank/auszug/uebernehmen", json={"auszug_id": AP, "zeilen": [{"i": 3, "art": "Account-Kauf"}]})
pruef("übernehmen USD-Zeile ohne konto_id (EUR-Konto) → nichts", rr.status_code == 400 and len(eingefuegt) == n)
# Gegenblick: zweites EUR-Konto in der Gruppe nimmt die Mischdatei NICHT (keine doppelten EUR-Zeilen), EUR-Zeilen nicht auf ein anderes EUR-Konto
ZW, KW = "aaaaaaaa-0000-0000-0000-0000000000e3", "aaaaaaaa-0000-0000-0000-0000000000b3"
DB["zahlungsmittel"].append({"id": ZW, "user_id": U, "name": "Wio EUR", "waehrung": "EUR", "art": "konto", "bank_konto_id": KW, "aktiv": True, "konto_gruppe": "Revolut", "created_at": "3"})
DB["bank_konten"].append({"id": KW, "user_id": U, "start_saldo": 0, "waehrung": "EUR"})
d = cl.get(f"/admin/zahlungsmittel/monatsabgleich?zm={ZE}&fx=0.85").get_json()
keys = [x["key"] for x in d["zeilen"]]
pruef("zweites EUR-Konto: Mischdatei nicht doppelt, Wio ohne Auszug", len(keys) == len(set(keys)) == 5
      and next(u for u in d["unterkonten"] if u["bank_konto_id"] == KW)["auszug"] is None)
rr = cl.post("/admin/bank/auszug/uebernehmen", json={"auszug_id": AP, "konto_id": KW, "zeilen": [{"i": 2, "art": "Zahlung von HT"}]})
pruef("übernehmen EUR-Zeile auf anderes EUR-Konto → 409", rr.status_code == 409 and len(eingefuegt) == n)

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
