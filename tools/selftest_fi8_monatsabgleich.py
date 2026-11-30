"""Selbsttest FI8 Monats-Abgleich (30.11.2026) — bank_auszug.py ohne Netz: Kontoauszug ↔ alles, was Prophos für ein Konto-Zahlungsmittel
kennt (Bank-Buchungen + nach dem Stichtag vorgemerkte Käufe, angekommene Payouts, Hand-Transaktionen), „Betrag weicht ab“, „nur in Prophos“,
Saldo Auszug vs. Prophos, Monats-Fälligkeit, Route GET /admin/bank/auszug mit gefälschtem Supabase.

Aufruf: python3 tools/selftest_fi8_monatsabgleich.py   → „ALLES GRÜN“ oder Exit 1. Nur erfundene Beispieldaten, keine echten Konten."""
import os
import sys
import warnings
from datetime import date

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


# ── erfundener Oktober-Auszug (CSV) ──
CSV = """Date,Description,Amount,Balance,Currency
2026-10-02,Testfirma Challenge 50k,-99.00,901.00,EUR
2026-10-04,Einzahlung Muster GmbH,500.00,1401.00,EUR
2026-10-06,Testfirma Challenge 100k,-161.50,1239.50,EUR
2026-10-12,Payout Beispielfirma,800.00,2039.50,EUR
2026-10-20,Unbekannt Shop,-42.00,1997.50,EUR
2026-10-25,Kartengebuehr,-2.50,1995.00,EUR
"""
au = AZ.csv_lesen(CSV)
pruef("CSV: 6 Zeilen, Endsaldo 1.995", len(au["zeilen"]) == 6 and au["endsaldo"] == 1995.0 and au["bis"] == "2026-10-25")

# Bank-Buchungen (Sheet bis 04.10. → Stichtag 04.10.) + eine Hand-Buchung
BU = [{"id": "s1", "datum": "2026-10-02", "betrag": -99, "quelle": "sheet"},
      {"id": "s2", "datum": "2026-10-04", "betrag": 500, "quelle": "sheet"},
      {"id": "h1", "datum": "2026-10-26", "betrag": -2.40, "quelle": "hand"},       # Gebühr leicht anders getippt → weicht ab
      {"id": "h2", "datum": "2026-10-15", "betrag": -30, "quelle": "hand"}]         # steht nicht im Auszug → nur in Prophos
KAEUFE = [{"id": "t1", "kind": "account_purchase", "amount": -160, "currency": "EUR", "occurred_at": "2026-10-05", "account_firm": "Testfirma", "account_name": "100k A"},
          {"id": "t0", "kind": "account_purchase", "amount": -99, "currency": "EUR", "occurred_at": "2026-10-01", "account_firm": "Testfirma", "account_name": "50k"},   # vor Stichtag → schon im Sheet
          {"id": "t2", "kind": "account_purchase", "amount": -75, "currency": "EUR", "occurred_at": "2026-10-18", "account_firm": "Testfirma", "account_name": "25k"},   # nicht im Auszug
          {"id": "t3", "kind": "account_purchase", "amount": -50, "currency": "USD", "occurred_at": "2026-10-18", "account_firm": "X", "account_name": "usd"},
          {"id": "t4", "kind": "manual", "amount": 20, "currency": "EUR", "occurred_at": "2026-11-03", "notes": "nach dem Auszug"}]
PAYOUTS = [{"id": "aaaaaaaa-0000-0000-0000-0000000000b1", "user_id": "aaaaaaaa-0000-0000-0000-000000000009", "status": "received", "amount": 800, "currency": "EUR", "account_firm": "Beispielfirma", "account_name": "Fund 1", "bank_angekommen_at": "2026-10-08"}]

stich = max(b["datum"] for b in BU if b["quelle"] in ("auszug", "sheet"))
posten, andere = AZ.prophos_posten(KAEUFE, PAYOUTS, stich, "EUR")
pruef("Posten: nur nach dem Stichtag, nur EUR, Kauf negativ", sorted(p["id"] for p in posten) == ["po:aaaaaaaa-0000-0000-0000-0000000000b1", "tx:t1", "tx:t2", "tx:t4"] and andere == 1
      and next(p for p in posten if p["id"] == "tx:t1")["betrag"] == -160)
pruef("Posten: Hand-Transaktion + → Zahlung von HT", next(p for p in posten if p["id"] == "tx:t4")["art_vorschlag"] == "Zahlung von HT")

g = AZ.abgleich(au["zeilen"], BU, 400, au["von"], au["bis"], au["endsaldo"], prophos=posten)
pruef("passt: Sheet-Kauf + Einzahlung", sorted(p["buchung_id"] for p in g["passt"]) == ["s1", "s2"])
f = {x["i"]: x for x in g["fehlt"]}
pruef("Payout 800 (4 Tage später angekommen) = vorgemerkt ✓, Art Payout", f.get(3, {}).get("prophos", {}).get("id") == "po:aaaaaaaa-0000-0000-0000-0000000000b1"
      and f[3]["prophos"]["differenz"] == 0.0 and f[3]["art"] == "Payout")
pruef("Kauf 161,50 vs. Prophos 160 → vorgemerkt, Betrag weicht ab (−1,50)", f.get(2, {}).get("prophos", {}).get("id") == "tx:t1"
      and f[2]["prophos"]["differenz"] == -1.5 and f[2]["art"] == "Account-Kauf")
pruef("Unbekannt −42 → fehlt ohne Prophos", 4 in f and "prophos" not in f[4])
pruef("Gebühr −2,50 vs. Hand −2,40 → Betrag weicht ab (nicht fehlt, nicht nur)",
      g["abweichend"] == [{"i": 5, "buchung_id": "h1", "betrag_prophos": -2.4, "differenz": -0.1}] and 5 not in f and "h1" not in g["nur"])
pruef("nur in Prophos: Hand −30 (Bank) und Kauf −75 (vorgemerkt); Hand +20 im November nicht (nach „bis“)",
      g["nur"] == ["h2"] and [p["id"] for p in g["nur_prophos"]] == ["tx:t2"])
# Saldo Prophos am 25.10. = Start 400 + Bank bis 25.10. (−99 +500 −30) + vorgemerkt bis 25.10. (−160 +800 −75) = 1.336
pruef("Saldo: Bank 771, vorgemerkt +565, Prophos 1.336, Differenz +659",
      g["saldo_bank"] == 771.0 and g["vorgemerkt"] == 565.0 and g["saldo_prophos"] == 1336.0 and g["differenz"] == 659.0)

# genauer Posten schlägt die unscharfe Bank-Buchung
g2 = AZ.abgleich([{"datum": "2026-10-10", "betrag": -100}], [{"id": "b", "datum": "2026-10-10", "betrag": -95}], 0, "2026-10-01", "2026-10-31",
                 prophos=[{"id": "tx:k", "typ": "kauf", "datum": "2026-10-09", "betrag": -100, "art_vorschlag": "Account-Kauf"}])
pruef("genauer Posten vor unscharfer Buchung", g2["fehlt"][0].get("prophos", {}).get("id") == "tx:k" and not g2["abweichend"] and g2["nur"] == ["b"])
# zu weit auseinander → zwei Umsätze
g3 = AZ.abgleich([{"datum": "2026-10-10", "betrag": -2.5}], [{"id": "b", "datum": "2026-10-10", "betrag": -1}], 0, "2026-10-01", "2026-10-31")
pruef("−2,50 vs. −1 → kein „weicht ab“", not g3["abweichend"] and g3["nur"] == ["b"])
g4 = AZ.abgleich([{"datum": "2026-10-10", "betrag": 100}], [{"id": "b", "datum": "2026-10-10", "betrag": -100}], 0, "2026-10-01", "2026-10-31")
pruef("anderes Vorzeichen → kein „weicht ab“", not g4["abweichend"])
# ohne Posten wie BK6
g5 = AZ.abgleich(au["zeilen"], BU, 400, au["von"], au["bis"], au["endsaldo"])
pruef("ohne Posten: Saldo Prophos = Bank-Saldo", g5["saldo_prophos"] == g5["saldo_bank"] == 771.0 and g5["vorgemerkt"] == 0)

pruef("Monat offen: Oktober bis 25.10. am 30.11. erledigt (7 Tage Spiel)", AZ.monat_offen("2026-10-25", date(2026, 11, 30)) is False)
pruef("Monat offen: bis 20.10. → fällig", AZ.monat_offen("2026-10-20", date(2026, 11, 30)) is True)
pruef("Monat offen: September am 01.11. → fällig, ohne Auszug fällig", AZ.monat_offen("2026-09-30", date(2026, 11, 1)) is True and AZ.monat_offen(None) is True)

# ── Route mit gefälschtem Supabase ──
K_HT, ZM, AU = "aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000002", "aaaaaaaa-0000-0000-0000-000000000003"
U = "aaaaaaaa-0000-0000-0000-000000000009"
DB = {
    "bank_konten": [{"id": K_HT, "user_id": U, "start_saldo": 400, "waehrung": "EUR"}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}],
    "bank_buchungen": [dict(b, konto_id=K_HT) for b in BU],
    "bank_auszuege": [{"id": AU, "konto_id": K_HT, "status": "gelesen", "zeilen": au["zeilen"], "von": au["von"], "bis": au["bis"],
                       "endsaldo": au["endsaldo"], "waehrung": "EUR", "created_at": "2026-11-30T00:00:00Z"}],
    "zahlungsmittel": [{"id": ZM, "bank_konto_id": K_HT}],
    "transactions": [dict(t, zahlungsmittel_id=ZM) for t in KAEUFE],
    "pending_payouts": [dict(p, bank_zahlungsmittel_id=ZM) for p in PAYOUTS],
}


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
        elif v == "not.is.null":
            out = [r for r in out if r.get(kk) is not None]
    return out


eingefuegt, geaendert = [], []
K._sb = lambda methode, tabelle, params=None, body=None, prefer=None, timeout=15: _filter(DB.get(tabelle, []), params) if methode == "GET" else []
K._gate = lambda: (None, None)
K._admin_uid = lambda: "tester"
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: _filter(DB.get(t, []), p), "sb_insert": lambda t, b: eingefuegt.extend(b) or b,
                      "sb_update": lambda t, p, b: geaendert.append((t, p, b)) or [b],
                      "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "k", "_SB_SESSION": None})
c = app.test_client()
d = c.get(f"/admin/bank/auszug?konto={K_HT}").get_json()
ga = (d or {}).get("abgleich") or {}
pruef("Route: Abgleich mit Posten des Zahlungsmittels, Stichtag 04.10.", ga.get("stichtag") == "2026-10-04" and ga.get("saldo_prophos") == 1336.0
      and [p["id"] for p in ga.get("nur_prophos", [])] == ["tx:t2"] and ga.get("posten_andere_waehrung") == 1)
# Übernehmen (Gegenblick-Stopp): Posten später als die Auszug-Zeile → Stichtag muss ihn danach überdecken
DB["pending_payouts"][0]["bank_angekommen_at"] = "2026-10-14"      # „angekommen“ erst 2 Tage nach dem Eingang geklickt
DB["transactions"][0]["occurred_at"] = "2026-10-08"                # Kauf 2 Tage nach der Abbuchung erfasst
r = c.post("/admin/bank/auszug/uebernehmen", json={"auszug_id": AU, "zeilen": [{"i": 3, "art": "Payout"}, {"i": 2, "art": "Account-Kauf"}]})
neu = {e["auszug_zeile"]: e for e in eingefuegt}
pruef("Übernehmen: Payout auf Eingangstag laut Auszug, Ankunftstag zurückgesetzt", r.status_code == 200 and neu[3]["datum"] == "2026-10-12"
      and any(t == "pending_payouts" and p == {"id": "eq.aaaaaaaa-0000-0000-0000-0000000000b1"} and b == {"bank_angekommen_at": "2026-10-12"} for t, p, b in geaendert))
pruef("Übernehmen: Kauf-Buchung auf den Tag des Postens (Stichtag deckt ihn)", neu[2]["datum"] == "2026-10-08" and neu[2]["betrag"] == -161.5)
st_neu = max(x["datum"] for x in list(neu.values()))
posten2, _ = AZ.prophos_posten([dict(t) for t in DB["transactions"]], [dict(p, bank_angekommen_at="2026-10-12") for p in DB["pending_payouts"]], st_neu, "EUR")
pruef("danach: weder Payout noch dieser Kauf vorgemerkt", not any(p["id"] in ("po:aaaaaaaa-0000-0000-0000-0000000000b1", "tx:t1") for p in posten2))
r = c.post("/admin/bank/auszug/uebernehmen", json={"auszug_id": AU, "zeilen": [{"i": 5, "art": "Account-Kauf"}]})
pruef("Übernehmen: „Betrag weicht ab“-Zeile → nichts", r.status_code == 400)
DB["pending_payouts"][0]["status"] = "pending"
d = c.get(f"/admin/bank/auszug?konto={K_HT}").get_json()
pruef("Payout nicht erhalten → kein Posten", not any(str(f.get("prophos", {}).get("id", "")).startswith("po:") for f in d["abgleich"]["fehlt"]))
DB["zahlungsmittel"] = []
d = c.get(f"/admin/bank/auszug?konto={K_HT}").get_json()
pruef("Route: Konto ohne Zahlungsmittel → wie BK6 (nur Bank-Buchungen)", d["abgleich"]["vorgemerkt"] == 0 and d["abgleich"]["saldo_prophos"] == 771.0)
pruef("Liste: abgeglichen bis + Monat offen", AZ.letzte_je_konto([K_HT])[K_HT]["abgeglichen_bis"] == "2026-10-25")

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
