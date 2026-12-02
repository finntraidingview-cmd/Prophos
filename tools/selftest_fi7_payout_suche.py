"""Selbsttest FI7 Stufe 3 „Payout-Suche beim Import“ (02.12.2026) — bank_auszug.py ohne Netz: jeder Eingang > 0 gegen die offenen/erhaltenen
Payouts derselben ID (±7 %, Anfrage … +21 Tage, Text). Automatisch nur eindeutig + Text + erhalten + Bank-Firma, sonst Vorschlag; nie zwei
Payouts auf eine Buchung. Echte Fälle aus der FI6-Probe: Mike · Apex 2.271 → „apex payout“ 2.250 am 20.11. = automatisch,
Simon · Tradeify 2.700 → „okx deposit“ 2.731 = NICHT automatisch.

Aufruf: python3 tools/selftest_fi7_payout_suche.py   → „ALLES GRÜN“ oder Exit 1. IDs erfunden."""
import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import kapital_app as K  # noqa: E402
import bank_auszug as AZ  # noqa: E402

fehler = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        fehler.append(name)


WEGE = {"Apex Trader": "bank", "Topstep": "bank", "Tradeify": "rise", "FundingPips": "rise"}


def po(pid, firma, betrag, req, status="received", w="EUR", da=None):
    return {"id": pid, "account_firm": firma, "account_name": "PA …" + pid[-4:], "amount": betrag, "currency": w, "status": status,
            "requested_at": req, "bank_angekommen_at": da}


# Mikes Payouts (Werte wie in Prophos, Okt./Nov. 2026)
MIKE = [po("p-apex-2236", "Apex Trader", 2236, "2026-10-26"), po("p-top-1830", "Topstep", 1830, "2026-10-26"),
        po("p-apex-1781", "Apex Trader", 1781, "2026-11-05"), po("p-tfy-3652", "Tradeify", 3652, "2026-11-12"),
        po("p-apex-2271", "Apex Trader", 2271, "2026-11-17"), po("p-fp-1114", "FundingPips", 1114.95, "2026-11-18"),
        po("p-top-959", "Topstep", 959.08, "2026-11-20"), po("p-top-812", "Topstep", 812.89, "2026-12-01", status="pending")]
Z_MIKE = [{"i": 0, "datum": "2026-10-30", "betrag": 2208, "waehrung": "EUR", "text": "apex payout"},
          {"i": 1, "datum": "2026-11-12", "betrag": 1783, "waehrung": "EUR", "text": "apex payout"},
          {"i": 2, "datum": "2026-11-13", "betrag": -125, "waehrung": "EUR", "text": "apex activation"},
          {"i": 3, "datum": "2026-11-20", "betrag": 2250, "waehrung": "EUR", "text": "apex payout"}]

# (1) Mike · Apex 2.271 → „apex payout“ 2.250 am 20.11. = echter, automatischer Treffer
e = AZ.payout_suche(Z_MIKE, MIKE, 0.86, WEGE)
a = {t["i"]: t for t in e["auto"]}
pruef("Mike: 20.11. 2.250 „apex payout“ → Apex 2.271 automatisch", a.get(3, {}).get("pending_id") == "p-apex-2271" and a[3]["datum"] == "2026-11-20"
      and a[3]["text_passt"] and a[3]["abweichung_pct"] == 0.9)
pruef("Mike: 30.10. 2.208 → Apex 2.236, 12.11. 1.783 → Apex 1.781 automatisch",
      a.get(0, {}).get("pending_id") == "p-apex-2236" and a.get(1, {}).get("pending_id") == "p-apex-1781")
pruef("Mike: Ausgang (−125) wird nie gesucht, keine Vorschläge", 2 not in a and e["vorschlaege"] == [])

# (2) Simon · Tradeify 2.700 → „okx deposit“ 2.731 = NICHT automatisch (Fehltreffer FI6-Probe)
SIMON = [po("p-tfy-2700", "Tradeify", 2700, "2026-11-17"), po("p-top-8200", "Topstep", 8200, "2026-11-21")]
Z_SIMON = [{"i": 0, "datum": "2026-11-22", "betrag": 2731, "waehrung": "EUR", "text": "okx deposit"}]
e = AZ.payout_suche(Z_SIMON, SIMON, 0.86, WEGE)
pruef("Simon: „okx deposit“ 2.731 → NICHT automatisch, nur Vorschlag ohne Text", e["auto"] == [] and len(e["vorschlaege"]) == 1
      and e["vorschlaege"][0]["pending_id"] == "p-tfy-2700" and not e["vorschlaege"][0]["text_passt"])
e = AZ.payout_suche(Z_SIMON, SIMON, 0.86, dict(WEGE, Tradeify="bank"))
pruef("Simon: auch wenn Tradeify auf die Bank zahlte → ohne Text nicht automatisch", e["auto"] == [] and e["vorschlaege"][0]["bestaetigbar"])
pruef("Simon: Rise-Firma → Vorschlag nicht per „✓ auf Bank“ bestätigbar, Grund genannt",
      AZ.payout_suche(Z_SIMON, SIMON, 0.86, WEGE)["vorschlaege"][0]["bestaetigbar"] is False
      and "Bankkonto" in AZ.payout_suche(Z_SIMON, SIMON, 0.86, WEGE)["vorschlaege"][0]["grund"])

# (3) mehrdeutig: zwei Apex-Payouts passen auf eine Zeile → beide Vorschlag, keiner automatisch
P2 = [po("p-a1", "Apex Trader", 2250, "2026-11-10"), po("p-a2", "Apex Trader", 2260, "2026-11-12")]
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-20", "betrag": 2255, "waehrung": "EUR", "text": "APEX TRADER FUNDING"}], P2, 0.86, WEGE)
pruef("mehrdeutig (2 Payouts, 1 Zeile) → 2 Vorschläge, nichts automatisch", e["auto"] == [] and len(e["vorschlaege"]) == 2)
# ein Payout, zwei passende Zeilen → nicht automatisch
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-20", "betrag": 2250, "text": "apex payout"},
                     {"i": 1, "datum": "2026-11-21", "betrag": 2251, "text": "apex payout"}], P2[:1], 0.86, WEGE)
pruef("mehrdeutig (1 Payout, 2 Zeilen) → nichts automatisch", e["auto"] == [] and len(e["vorschlaege"]) == 2)

# (4) offen (pending) mit Text → Vorschlag „erst abhaken“, nie automatisch
e = AZ.payout_suche([{"i": 0, "datum": "2026-12-05", "betrag": 812.89, "text": "TOPSTEP LLC"}], MIKE, 0.86, WEGE)
pruef("offener Payout (pending) → Vorschlag, Grund „erst abhaken“", e["auto"] == [] and e["vorschlaege"][0]["pending_id"] == "p-top-812"
      and "abhaken" in e["vorschlaege"][0]["grund"])

# (5) Zeitfenster Anfrage … +21 Tage, Betrag ±7 %
P = [po("p-x", "Topstep", 1000, "2026-11-01")]
zf = lambda d, b=1000: AZ.payout_suche([{"i": 0, "datum": d, "betrag": b, "text": "topstep"}], P, 0.86, WEGE)
pruef("Tag der Anfrage und +21 Tage zählen", len(zf("2026-11-01")["auto"]) == 1 and len(zf("2026-11-22")["auto"]) == 1)
pruef("vor der Anfrage und +22 Tage → nichts", zf("2026-10-31") == {"auto": [], "vorschlaege": []} and zf("2026-11-23") == {"auto": [], "vorschlaege": []})
pruef("−2,5 % automatisch, −7 % nur Vorschlag, −8 % nichts", len(zf("2026-11-05", 975)["auto"]) == 1
      and zf("2026-11-05", 930)["auto"] == [] and len(zf("2026-11-05", 930)["vorschlaege"]) == 1 and zf("2026-11-05", 920) == {"auto": [], "vorschlaege": []})

# (5b) Prüfer-Stopp 02.12.2026: Kauf-Prozessoren nie automatisch, enge Toleranz
AP = [po("p-ap", "Apex Trader", 2000, "2026-11-01")]
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-10", "betrag": 2100, "text": "PayPal Europe", "gegenseite": "PAYPAL"}], AP, 0.86, WEGE)
pruef("PayPal-Eingang 2.100 € ↔ Apex-Payout 2.000 € → nur Vorschlag (text_art prozessor)", e["auto"] == [] and len(e["vorschlaege"]) == 1
      and e["vorschlaege"][0]["text_art"] == "prozessor")
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-10", "betrag": 2000, "text": "PAYPAL *STRIPE"}], AP, 0.86, WEGE)
pruef("PayPal/Stripe auf den Cent → trotzdem nur Vorschlag", e["auto"] == [] and len(e["vorschlaege"]) == 1)
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-10", "betrag": 2100, "text": "APEX TRADER FUNDING"}], AP, 0.86, WEGE)
pruef("5 % Abweichung bei gleicher Währung, Firmenwort → nur Vorschlag", e["auto"] == [] and len(e["vorschlaege"]) == 1)
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-10", "betrag": 1990, "text": "Rise Works Inc"}], AP, 0.86, WEGE)
pruef("Auszahlungsdienst (Rise) + 0,5 % → automatisch", len(e["auto"]) == 1 and e["auto"][0]["text_art"] == "dienst")
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-10", "betrag": 1990, "text": "Transfer from Max Muster via Wise", "gegenseite": "WISE"}], AP, 0.86, WEGE)
pruef("Wise-Eingang (privates Konto möglich) ± 0,5 % → nur Vorschlag (Prüfer 02.12.2026)", e["auto"] == [] and len(e["vorschlaege"]) == 1
      and e["vorschlaege"][0]["text_art"] == "prozessor")
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-10", "betrag": 1990, "text": "Deel Inc payment"}], AP, 0.86, WEGE)
pruef("Deel bleibt Auszahlungsdienst → automatisch", len(e["auto"]) == 1)
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-10", "betrag": 2440, "waehrung": "USD", "text": "APEX"}], AP, 0.86, WEGE)
pruef("über den Kurs: USD 2.440 × 0,86 = 2.098 € (4,9 %) + Firmenwort → automatisch", len(e["auto"]) == 1)
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-10", "betrag": 2440, "waehrung": "USD", "text": "PAYPAL"}], AP, 0.86, WEGE)
pruef("über den Kurs mit PayPal → nur Vorschlag", e["auto"] == [] and len(e["vorschlaege"]) == 1)
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-10", "betrag": 2000, "text": "apex payout"},
                     {"i": 1, "datum": "2026-11-11", "betrag": 2010, "text": "PAYPAL"}], AP, 0.86, WEGE)
pruef("Firmenwort-Zeile + PayPal-Zeile auf denselben Payout → mehrdeutig, nichts automatisch", e["auto"] == [] and len(e["vorschlaege"]) == 2)

# (6) Währungen: USD-Zeile gegen EUR-Payout über Kurs, Kartenzahlung über Originalbetrag
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-05", "betrag": 1163, "waehrung": "USD", "text": "TOPSTEP"}], P, 0.86, WEGE)
pruef("USD 1.163 × 0,86 = 1.000,18 € → Topstep 1.000 € automatisch", len(e["auto"]) == 1)
e = AZ.payout_suche([{"i": 0, "datum": "2026-11-05", "betrag": 870, "waehrung": "EUR", "text": "Topstep",
                      "original": {"betrag": 1000, "waehrung": "USD"}}], [po("p-u", "Topstep", 1000, "2026-11-01", w="USD")], 0.5, WEGE)
pruef("Originalbetrag 1.000 USD trifft USD-Payout auf den Cent (Kurs egal)", len(e["auto"]) == 1 and e["auto"][0]["abweichung_pct"] == 0)

# (7) nie zwei Payouts auf eine Buchung: belegte Zeile, angekommener Payout
pruef("belegte Zeile → nichts", AZ.payout_suche(Z_MIKE[3:], MIKE, 0.86, WEGE, belegt={3}) == {"auto": [], "vorschlaege": []})
pruef("schon angekommener Payout → nichts", AZ.payout_suche(Z_MIKE[3:], [dict(MIKE[4], bank_angekommen_at="2026-11-20")], 0.86, WEGE)
      == {"auto": [], "vorschlaege": []})

# (8) IO: payout_treffer mit gefälschter DB
U, KID, ZID, AID = "u-mike", "k-rev", "z-rev", "a-1"
DB = {
    "bank_auszuege": [{"id": AID, "konto_id": KID, "status": "gelesen", "waehrung": "EUR", "zeilen": [
        {"datum": "2026-11-20", "betrag": 2250, "text": "apex payout"}, {"datum": "2026-11-22", "betrag": 2731, "text": "okx deposit"}]}],
    "bank_konten": [{"id": KID, "user_id": U, "waehrung": "EUR"}],
    "zahlungsmittel": [{"id": ZID, "user_id": U, "waehrung": "EUR", "bank_konto_id": KID, "aktiv": True, "art": "konto"}],
    "pending_payouts": [dict(MIKE[4], user_id=U, received_tx_id="tx-1"), dict(SIMON[0], user_id=U)],
    "payout_wege": [{"firma": f, "weg": w} for f, w in WEGE.items()],
    "transactions": [{"id": "tx-1", "kind": "payout", "zahlungsmittel_id": "z-vorher"}],
}
upd = []


def _filter(rows, params):
    out = list(rows)
    for k, v in (params or {}).items():
        if k in ("select", "order", "limit"):
            continue
        v = str(v)
        if v.startswith("eq."):
            out = [r for r in out if str(r.get(k)) == v[3:]]
        elif v == "is.null":
            out = [r for r in out if r.get(k) is None]
        elif v == "not.is.null":
            out = [r for r in out if r.get(k) is not None]
    return out


def _update(t, params, body):
    rows = _filter(DB.get(t, []), params)
    for r in rows:
        r.update(body)
    upd.append((t, dict(params), dict(body), len(rows)))
    return rows


K._sb = lambda m, t, p=None, **kw: _filter(DB.get(t, []), p)
K.tageskurs = lambda: {"fx": 0.86}
AZ.A["_sb_all"] = lambda t, p=None: _filter(DB.get(t, []), p)
AZ.A["sb_update"] = _update
a = DB["bank_auszuege"][0]
e = AZ.payout_treffer(a)
pruef("IO ohne anwenden (Anzeige): nichts geschrieben, 1 auto + 1 Vorschlag mit zahlungsmittel_id",
      upd == [] and len(e["auto"]) == 1 and len(e["vorschlaege"]) == 1 and e["vorschlaege"][0]["zahlungsmittel_id"] == ZID)
e = AZ.payout_treffer(a, anwenden=True)
pp = DB["pending_payouts"][0]
pruef("IO anwenden: Mike-Payout angekommen am 20.11. auf dem Revolut-Zahlungsmittel (wie „✓ auf Bank“)",
      pp["bank_angekommen_at"] == "2026-11-20" and pp["bank_zahlungsmittel_id"] == ZID and e["auto"][0]["gesetzt"] is True)
pruef("IO anwenden: bedingt (nur ohne Eingang, nur erhalten), Payout-Buchung bekommt das Zahlungsmittel",
      upd[0][1].get("bank_angekommen_at") == "is.null" and upd[0][1].get("status") == "eq.received"
      and any(t == "transactions" and b == {"zahlungsmittel_id": ZID} for t, _, b, _ in upd))
pruef("IO anwenden: Simon-Payout (okx deposit) bleibt ohne Eingang", DB["pending_payouts"][1].get("bank_angekommen_at") is None
      and not any(p.get("id") == f"eq.{SIMON[0]['id']}" for t, p, *_ in upd))
upd.clear()
e = AZ.payout_treffer(a, anwenden=True)
pruef("IO zweiter Lauf: Zeile belegt → kein zweiter Payout darauf, nichts geschrieben",
      upd == [] and e["auto"] == [] and all(t["i"] != 0 for t in e["vorschlaege"]))
m = (a.get("vorschlag") or {}).get("payout_auto") or []
pruef("IO: Merker am Auszug (vorschlag.payout_auto) mit Vorwert der Payout-Buchung",
      len(m) == 1 and m[0]["pending_id"] == MIKE[4]["id"] and m[0]["tx_id"] == "tx-1" and m[0]["tx_zm_vorher"] == "z-vorher")
pruef("IO Rücknahme: payout_tx_vorher → Vorwert z-vorher, Merker verbraucht, zweite Rücknahme → leer",
      AZ.payout_tx_vorher(MIKE[4]["id"]) == "z-vorher" and DB["bank_auszuege"][0]["vorschlag"]["payout_auto"] == []
      and AZ.payout_tx_vorher(MIKE[4]["id"]) is None)
src = open(os.path.join(os.path.dirname(AZ.__file__), "zahlungsmittel_app.py"), encoding="utf-8").read()
zur = src.split('if body.get("zurueck") is True:')[1].split("return jsonify")[0]
pruef("Rücknahme-Weg (payout-bank zurueck) setzt die Payout-Buchung auf payout_tx_vorher(pid), nicht fest auf leer",
      "bank_auszug.payout_tx_vorher(pid)" in zur and '{"zahlungsmittel_id": None}' not in zur)
pruef("IO: ungelesener Auszug → None", AZ.payout_treffer(dict(a, status="fehler")) is None)

print("\nALLES GRÜN" if not fehler else f"\n{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
