"""Selbsttest FI10 Monats-Abgleich mit EUR- + USD-Konto (30.11.2026) — ohne Netz: grobe Zuordnung Auszug-Zeilen ↔ Prophos-Käufe/Payouts (Umrechnung
±5 %, Datum ±3 Tage, Händlertext, eindeutig vor unscharf, nie doppelt), Konto-Gruppe im Formular, Route /admin/zahlungsmittel/monatsabgleich mit
zwei erfundenen CSV-Auszügen (EUR + USD) und gefälschtem Supabase (Gruppe, Salden je Währung + gesamt €, nur in Prophos, Rechte).

Aufruf: python3 tools/selftest_fi10_monatsabgleich.py   → „ALLES GRÜN“ oder Exit 1. Nur erfundene Beispieldaten."""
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


FX = 0.85
# ── rein rechnend ──
pruef("Firmen-Wörter", AZ.firmen_woerter("Apex Trader") >= {"apex"} and "fundednext" in AZ.firmen_woerter("FundedNext Futures")
      and "trader" not in AZ.firmen_woerter("Apex Trader"))
pruef("Händlertext: Firma oder Zahlungsdienst", AZ.text_passt("APEXTRADERFUNDING.COM", "Apex Trader") and AZ.text_passt("STRIPE*XYZ", "Lucid Trading")
      and not AZ.text_passt("REWE Markt", "FTMO"))
Z = [{"key": "e0", "datum": "2026-11-03", "betrag": -99.0, "waehrung": "EUR", "text": "FTMO Prague"},
     {"key": "u0", "datum": "2026-11-05", "betrag": -117.65, "waehrung": "USD", "text": "TRADEIFY LLC"},     # 100 € ≈ 117,65 $ → 100,00 €
     {"key": "u1", "datum": "2026-11-05", "betrag": -119.0, "waehrung": "USD", "text": "Shop"},             # 101,15 € — passt auch auf 100 €
     {"key": "e1", "datum": "2026-11-20", "betrag": 850.0, "waehrung": "EUR", "text": "Payout"},
     {"key": "e2", "datum": "2026-11-21", "betrag": -50.0, "waehrung": "EUR", "text": "REWE"}]
P = [{"id": "k1", "typ": "kauf", "datum": "2026-11-02", "betrag": -99.0, "waehrung": "EUR", "firma": "FTMO"},
     {"id": "k2", "typ": "kauf", "datum": "2026-11-04", "betrag": -100.0, "waehrung": "EUR", "firma": "Tradeify"},
     {"id": "k3", "typ": "kauf", "datum": "2026-11-10", "betrag": -75.0, "waehrung": "EUR", "firma": "Lucid Trading"},   # nicht im Auszug
     {"id": "p1", "typ": "payout", "datum": "2026-11-16", "betrag": 1000.0, "waehrung": "USD", "firma": "Apex Trader", "tol_tage": 5}]
t, nur = AZ.grob_zuordnen(Z, P, FX)
pruef("EUR-Kauf genau (gleiche Währung, Cent)", t["e0"]["id"] == "k1" and t["e0"]["genau"] and t["e0"]["text_passt"])
pruef("USD-Zeile ↔ EUR-Kauf ca., Händlertext schlägt die zweite Zeile", t["u0"]["id"] == "k2" and not t["u0"]["genau"] and t["u0"]["text_passt"]
      and abs(t["u0"]["diff_eur"]) < 0.01 and "u1" not in t)
pruef("Payout 1000 $ ↔ 850 € Eingang, 4 Tage später", t["e1"]["id"] == "p1" and t["e1"]["diff_eur"] == 0.0)
pruef("nur in Prophos: Kauf 75 €, REWE ohne Treffer", [p["id"] for p in nur] == ["k3"] and "e2" not in t)
t2, _ = AZ.grob_zuordnen([{"key": "x", "datum": "2026-11-05", "betrag": -110.0, "waehrung": "EUR", "text": ""}], [P[1]], FX)
pruef("10 % daneben → kein Treffer (Grenze 5 %)", not t2)
t3, _ = AZ.grob_zuordnen([{"key": "x", "datum": "2026-11-09", "betrag": -100.0, "waehrung": "EUR", "text": "Tradeify"}], [P[1]], FX)
pruef("5 Tage daneben → kein Treffer (Kauf ±3)", not t3)
t4, n4 = AZ.grob_zuordnen([{"key": "a", "datum": "2026-11-04", "betrag": -100.0, "waehrung": "EUR", "text": ""},
                           {"key": "b", "datum": "2026-11-04", "betrag": -100.0, "waehrung": "EUR", "text": ""}], [P[1]], FX)
pruef("ein Posten nie zweimal", len(t4) == 1 and not n4)

f, err = ZM.felder({"konto_gruppe": "  Wio   Bank "}, False)
pruef("Konto-Gruppe: Leerzeichen normiert, leer = None", f["konto_gruppe"] == "Wio Bank" and ZM.felder({"konto_gruppe": ""}, False)[0]["konto_gruppe"] is None
      and ZM.felder({"konto_gruppe": "x" * 41}, False)[1])

# ── Route mit zwei Auszügen (EUR + USD) ──
CSV_EUR = """Date,Description,Amount,Balance,Currency
2026-11-03,FTMO Prague,-99.00,901.00,EUR
2026-11-20,Payout,850.00,1751.00,EUR
2026-11-21,REWE,-50.00,1701.00,EUR
"""
CSV_USD = """Date,Description,Amount,Balance,Currency
2026-11-05,TRADEIFY LLC,-117.65,382.35,USD
"""
ae, au = AZ.csv_lesen(CSV_EUR), AZ.csv_lesen(CSV_USD)
U, UX = "aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000009"
ZE, ZU, ZW = "aaaaaaaa-0000-0000-0000-0000000000e1", "aaaaaaaa-0000-0000-0000-0000000000e2", "aaaaaaaa-0000-0000-0000-0000000000e3"
KE, KU, KW = "aaaaaaaa-0000-0000-0000-0000000000b1", "aaaaaaaa-0000-0000-0000-0000000000b2", "aaaaaaaa-0000-0000-0000-0000000000b3"
AE, AU = "aaaaaaaa-0000-0000-0000-0000000000c1", "aaaaaaaa-0000-0000-0000-0000000000c2"
DB = {
    "id_gruppen": [{"id": "g-ht", "name": "HT", "verwalter_user_id": None}, {"id": "g-em", "name": "Emin", "verwalter_user_id": "x"}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}],
    "zahlungsmittel": [{"id": ZE, "user_id": U, "name": "Wio EUR", "waehrung": "EUR", "art": "konto", "bank_konto_id": KE, "aktiv": True, "konto_gruppe": "Wio", "created_at": "1"},
                       {"id": ZU, "user_id": U, "name": "Wio USD", "waehrung": "USD", "art": "konto", "bank_konto_id": KU, "aktiv": True, "konto_gruppe": " wio ", "created_at": "2"},
                       {"id": ZW, "user_id": U, "name": "Revolut", "waehrung": "EUR", "art": "konto", "bank_konto_id": KW, "aktiv": True, "konto_gruppe": None, "created_at": "3"}],
    "bank_konten": [{"id": KE, "user_id": U, "start_saldo": 1000, "waehrung": "EUR"}, {"id": KU, "user_id": U, "start_saldo": 500, "waehrung": "USD"},
                    {"id": KW, "user_id": U, "start_saldo": 0, "waehrung": "EUR"}],
    "bank_buchungen": [{"id": "b1", "konto_id": KE, "datum": "2026-11-03", "betrag": -99, "quelle": "sheet", "text": "FTMO"}],
    "bank_auszuege": [dict(ae, id=AE, konto_id=KE, status="gelesen", waehrung="EUR", created_at="2026-11-30T10:00:00Z"),
                      dict(au, id=AU, konto_id=KU, status="gelesen", waehrung="USD", created_at="2026-11-30T10:01:00Z")],
    "transactions": [{"id": "t1", "user_id": U, "kind": "account_purchase", "amount": -99, "currency": "EUR", "occurred_at": "2026-11-02", "account_firm": "FTMO", "zahlungsmittel_id": ZE},
                     {"id": "t2", "user_id": U, "kind": "account_purchase", "amount": -100, "currency": "EUR", "occurred_at": "2026-11-04", "account_firm": "Tradeify", "zahlungsmittel_id": None},
                     {"id": "t3", "user_id": U, "kind": "account_purchase", "amount": -75, "currency": "EUR", "occurred_at": "2026-11-10", "account_firm": "Lucid Trading", "zahlungsmittel_id": ZU},
                     {"id": "t4", "user_id": U, "kind": "account_purchase", "amount": -60, "currency": "EUR", "occurred_at": "2026-11-10", "account_firm": "Apex Trader", "zahlungsmittel_id": ZW}],
    "pending_payouts": [{"id": "p1", "user_id": U, "status": "received", "amount": 1000, "currency": "USD", "account_firm": "Apex Trader",
                         "received_at": "2026-11-16", "bank_angekommen_at": None, "bank_zahlungsmittel_id": None}],
}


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
        elif v.startswith("gte."):
            out = [r for r in out if str(r.get(kk) or "") >= v[4:]]
        elif v == "not.is.null":
            out = [r for r in out if r.get(kk) is not None]
    if (params or {}).get("order", "").startswith("created_at.desc"):
        out = sorted(out, key=lambda r: str(r.get("created_at") or ""), reverse=True)
    return out


ROLLE = {"erlaubt": None}
K._sb = lambda methode, tabelle, params=None, body=None, prefer=None, timeout=15: _filter(DB.get(tabelle, []), params) if methode == "GET" else []
K._gate = lambda: (ROLLE["erlaubt"], None)
K._admin_uid = lambda: "tester"
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: _filter(DB.get(t, []), p), "sb_insert": lambda t, b: b, "sb_update": lambda t, p, b: [b],
                      "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "k", "_SB_SESSION": None})
c = app.test_client()
d = c.get(f"/admin/zahlungsmittel/monatsabgleich?zm={ZE}&fx={FX}").get_json()
pruef("Route ok, Gruppe „Wio“ = EUR + USD (Revolut nicht)", d.get("ok") and sorted(u["waehrung"] for u in d["unterkonten"]) == ["EUR", "USD"])
z = {x["key"]: x for x in d["zeilen"]}
pruef("alle 4 Zeilen beider Auszüge zusammen", len(d["zeilen"]) == 4)
pruef("EUR-Kauf: gebucht + Prophos genau", z[f"{AE}:0"]["bank"] == "passt" and z[f"{AE}:0"]["prophos"]["id"] == "tx:t1" and z[f"{AE}:0"]["prophos"]["genau"])
pruef("USD-Zeile ↔ Kauf ohne Zahlungsmittel (EUR) ca.", z[f"{AU}:0"]["prophos"]["id"] == "tx:t2" and z[f"{AU}:0"]["prophos"]["ohne_zm"]
      and z[f"{AU}:0"]["bank"] == "fehlt" and z[f"{AU}:0"]["art"] == "Account-Kauf")
pruef("Payout ohne Ankunftstag: über received_at, Art Payout", z[f"{AE}:1"]["prophos"]["id"] == "po:p1" and z[f"{AE}:1"]["art"] == "Payout")
pruef("nur in Prophos: Lucid (USD-Unterkonto), nicht Apex auf Revolut", [p["id"] for p in d["nur_prophos"]] == ["tx:t3"])
je = d["je_waehrung"]
# EUR: Start 1000 + Buchung −99 (bis 21.11.) = 901; Auszug 1701 → +800 · USD: Start 500, keine Buchung; Auszug 382,35 → −117,65
pruef("Saldo je Währung", je["EUR"]["auszug"] == 1701.0 and je["EUR"]["prophos"] == 901.0 and je["EUR"]["differenz"] == 800.0
      and je["USD"]["auszug"] == 382.35 and je["USD"]["differenz"] == -117.65)
pruef("Gesamt € = EUR + USD × Kurs", d["gesamt_eur"]["auszug"] == round(1701 + 382.35 * FX, 2) and d["gesamt_eur"]["differenz"] == round(800 - 117.65 * FX, 2))
d2 = c.get(f"/admin/zahlungsmittel/monatsabgleich?zm={ZW}&fx={FX}").get_json()
pruef("ohne Gruppe: nur das eine Konto, ohne Auszug leer", [u["waehrung"] for u in d2["unterkonten"]] == ["EUR"] and not d2["zeilen"] and d2["unterkonten"][0]["auszug"] is None)
ROLLE["erlaubt"] = {"g-em"}
pruef("Verwalter Emin: HT-Konto → 404", c.get(f"/admin/zahlungsmittel/monatsabgleich?zm={ZE}").status_code == 404)
ROLLE["erlaubt"] = None
# Gegenblick: Datei auf dem falschen Unterkonto (EUR-Auszug beim USD-Konto) → nicht mitgerechnet, gemeldet; USD-Differenz offen
DB["bank_auszuege"][1]["waehrung"] = "EUR"
d3 = c.get(f"/admin/zahlungsmittel/monatsabgleich?zm={ZE}&fx={FX}").get_json()
uk = {u["waehrung"]: u for u in d3["unterkonten"]}
pruef("falsche Währung: Unterkonto gemeldet, Zeilen + Saldo nicht mitgerechnet", uk["USD"].get("falsche_waehrung") == "EUR" and len(d3["zeilen"]) == 3
      and d3["je_waehrung"]["USD"]["differenz"] is None and d3["gesamt_eur"]["differenz"] is None)
DB["bank_auszuege"][1]["waehrung"] = "USD"
pruef("Zahlungsdienst nur als ganzes Wort", not AZ.text_passt("Sunrise Cafe", "X") and AZ.text_passt("RISE WORKS INC", "X")
      and not AZ.text_passt("Blue Bottle Coffee", "Blue Guardian"))

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
