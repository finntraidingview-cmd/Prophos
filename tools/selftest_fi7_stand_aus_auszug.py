"""Selbsttest FI7 Stufe 2 „Anfangsstand aus dem Auszug“ (02.12.2026) — bank_auszug.py ohne Netz: der Endsaldo jedes gelesenen Auszugs wird zum
Stichtag-Stand (zahlungsmittel_stand) des Konto-Zahlungsmittels; erster Auszug = Anfangsstand, spätere schreiben fort; nie überschrieben,
Hand-Stand am selben Tag → Differenz im Hinweis; EUR+USD-Mischdatei → je Währung das passende Zahlungsmittel.

Aufruf: python3 tools/selftest_fi7_stand_aus_auszug.py   → „ALLES GRÜN“ oder Exit 1. Nur erfundene Beispieldaten."""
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


T = [{"waehrung": "EUR", "endsaldo": 1234.5, "von": "2026-11-01", "bis": "2026-11-30", "anfangssaldo": 1234.5}]   # Probe (b) geht auf

# (1) erster Auszug → Anfangsstand
neu, h = AZ.stand_aus_auszug(T, [], "abcdef12-0000")
pruef("erster Auszug: ein Stand 1.234,50 EUR zum 30.11.", len(neu) == 1 and neu[0]["betrag"] == 1234.5 and neu[0]["stichtag"] == "2026-11-30"
      and neu[0]["waehrung"] == "EUR" and h == [])
pruef("Notiz „Kontoauszug 01.11.2026 – 30.11.2026 · Auszug abcdef12 · geprüft: Anfangssaldo + Buchungen“",
      neu[0]["notiz"] == "Kontoauszug 01.11.2026 – 30.11.2026 · Auszug abcdef12 · geprüft: Anfangssaldo + Buchungen")
pruef("automatischer Stand wird als auto erkannt, Hand-Stand nicht", AZ.stand_ist_auto({"notiz": neu[0]["notiz"], "gesetzt_von": None})
      and not AZ.stand_ist_auto({"notiz": "von Ina erfragt", "gesetzt_von": "u1"}) and not AZ.stand_ist_auto({"notiz": "Kontoauszug", "gesetzt_von": "u1"}))

# (2) Folge-Auszug schreibt fort
alt = [{"betrag": 1000, "waehrung": "EUR", "stichtag": "2026-10-31", "notiz": "Kontoauszug 01.10.2026 – 31.10.2026", "gesetzt_von": None}]
neu, h = AZ.stand_aus_auszug(T, alt)
pruef("Folge-Auszug (älterer Auto-Stand) → neuer Stand, kein Hinweis", len(neu) == 1 and neu[0]["stichtag"] == "2026-11-30" and h == [])

# (3) nie überschreiben: jüngerer Stand bleibt
neu, h = AZ.stand_aus_auszug(T, [{"betrag": 5, "waehrung": "EUR", "stichtag": "2026-12-01", "notiz": "Hand", "gesetzt_von": "u"}])
pruef("jüngerer Stand vorhanden → nichts, Hinweis juenger_vorhanden", neu == [] and h[0]["art"] == "juenger_vorhanden")

# (4) Hand-Stand am selben Tag mit anderem Betrag → nichts geschrieben, Differenz gezeigt
neu, h = AZ.stand_aus_auszug(T, [{"betrag": 1200, "waehrung": "EUR", "stichtag": "2026-11-30", "notiz": "von Chris erfragt", "gesetzt_von": "u"}])
pruef("Hand-Stand gleicher Tag 1.200 → nicht überschrieben, Differenz +34,50", neu == [] and h[0]["art"] == "hand_gleicher_tag" and h[0]["differenz"] == 34.5)
neu, h = AZ.stand_aus_auszug(T, [{"betrag": 1234.5, "waehrung": "EUR", "stichtag": "2026-11-30", "notiz": "Hand", "gesetzt_von": "u"}])
pruef("gleicher Tag, gleicher Betrag → schon_gesetzt", neu == [] and h[0]["art"] == "schon_gesetzt")

# (5) folgt auf einen älteren Hand-Stand → neuer Stand mit „vorher …“, Hinweis mit Differenz
neu, h = AZ.stand_aus_auszug(T, [{"betrag": 900, "waehrung": "EUR", "stichtag": "2026-11-15", "notiz": "erfragt", "gesetzt_von": "u"}])
pruef("nach Hand-Stand: neuer Stand + Notiz „vorher Hand-Stand 900,00 am 15.11.2026“ + Differenz 334,50",
      len(neu) == 1 and "vorher Hand-Stand 900,00 am 15.11.2026" in neu[0]["notiz"] and h[0]["art"] == "nach_hand" and h[0]["differenz"] == 334.5)

# (6) ohne Endsaldo → nichts
neu, h = AZ.stand_aus_auszug([{"waehrung": "EUR", "endsaldo": None, "bis": "2026-11-30"}], [])
pruef("ohne Endsaldo → kein Stand, Hinweis", neu == [] and h[0]["art"] == "kein_endsaldo")

# (7) Währungen getrennt: USD-Stand stört EUR nicht
neu, h = AZ.stand_aus_auszug(T + [{"waehrung": "USD", "endsaldo": 50, "von": "2026-11-01", "bis": "2026-11-30", "anfangssaldo": 50}],
                             [{"betrag": 9, "waehrung": "USD", "stichtag": "2026-12-01", "notiz": "x", "gesetzt_von": "u"}])
pruef("EUR neu, USD bleibt (jüngerer USD-Stand)", [n["waehrung"] for n in neu] == ["EUR"] and h[0]["waehrung"] == "USD")

# (8) Teile je Währung aus dem Auszug
a = {"waehrung": "EUR", "endsaldo": 10, "von": "2026-11-01", "bis": "2026-11-30",
     "teile": [{"waehrung": "EUR", "endsaldo": 10, "von": "2026-11-01", "bis": "2026-11-30", "anfangssaldo": 4},
               {"waehrung": "usd", "endsaldo": 20, "anfangssaldo": 20}],
     "zeilen": [{"datum": "2026-11-03", "betrag": 6, "waehrung": "EUR", "text": "Eingang"}]}
tt = AZ.auszug_teile_je_waehrung(a, "EUR")
pruef("Teile: EUR + USD, USD erbt Zeitraum", [t["waehrung"] for t in tt] == ["EUR", "USD"] and tt[1]["bis"] == "2026-11-30")
pruef("ohne Teile: ein Teil in Auszugswährung", AZ.auszug_teile_je_waehrung({"waehrung": None, "endsaldo": 3, "bis": "2026-11-30"}, "USD")[0]["waehrung"] == "USD")

# (8b) Endsaldo-Probe (Prüfer-Stopp 02.12.2026): nur schreiben, wenn die Rechnung aufgeht
Z = {"EUR": [{"datum": "2026-11-05", "betrag": 200}, {"datum": "2026-11-20", "betrag": -100}]}
def probe(endsaldo, anfang=None, staende=(), quelle=None, z=Z):
    t = [{"waehrung": "EUR", "endsaldo": endsaldo, "von": "2026-11-01", "bis": "2026-11-30", "anfangssaldo": anfang, "quelle": quelle}]
    return AZ.stand_aus_auszug(t, list(staende), "p", z)
neu, h = probe(-1100, 1000)
pruef("Vorzeichen-Dreher (−1.100 statt 1.100) → kein Stand, Hinweis „Endsaldo bitte prüfen“ mit beiden Zahlen",
      neu == [] and h[0]["art"] == "endsaldo_pruefen" and h[0]["endsaldo"] == -1100 and h[0]["gerechnet"][0]["betrag"] == 1100
      and "Endsaldo bitte prüfen" in h[0]["text"] and "1100.00" in h[0]["text"])
neu, h = probe(1200, 1000)
pruef("Zwischensumme (1.200 = nur bis 05.11.) statt Endsaldo → kein Stand, Hinweis", neu == [] and h[0]["art"] == "endsaldo_pruefen")
neu, h = probe(1100, 1000, z={"USD": Z["EUR"]})
pruef("falsche Währung (Zeilen gehören zum USD-Teil, EUR-Rechnung 1.000 ≠ 1.100) → kein Stand", neu == [] and h[0]["art"] == "endsaldo_pruefen")
neu, h = probe(1100)
pruef("erster Auszug ohne Anfangssaldo/Saldo-Spalte → kein Stand (b ist Pflicht), Hinweis ohne Rechnung",
      neu == [] and h[0]["art"] == "endsaldo_pruefen" and h[0]["gerechnet"] == [])
neu, h = probe(1100.8, 1000)
pruef("(b) Anfangssaldo + Σ Zeilen = Endsaldo (±1) → Stand", len(neu) == 1 and h == [])
neu, h = probe(1100, None, [{"betrag": 1000, "waehrung": "EUR", "stichtag": "2026-10-31", "notiz": "Kontoauszug Okt", "gesetzt_von": None}])
pruef("(a) vorheriger Stand 31.10. + Buchungen = Endsaldo → Stand, Notiz „geprüft gegen den vorherigen Stand“",
      len(neu) == 1 and "geprüft gegen den vorherigen Stand" in neu[0]["notiz"])
neu, h = probe(1100, None, [{"betrag": 1000, "waehrung": "EUR", "stichtag": "2026-10-15", "notiz": "Kontoauszug", "gesetzt_von": None}])
pruef("(a) vorheriger Stand mit Lücke (15.10.) zählt nicht → kein Stand", neu == [] and h[0]["art"] == "endsaldo_pruefen")
neu, h = probe(1100, 1000, [{"betrag": 1000, "waehrung": "EUR", "stichtag": "2026-11-10", "notiz": "erfragt", "gesetzt_von": "u"}])
pruef("Hand-Stand 10.11. mitten im Zeitraum: (b) geht auf → Stand + „vorher Hand-Stand“", len(neu) == 1 and h[0]["art"] == "nach_hand")
CSV = ("Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance\n"
       "TRANSFER,Current,2026-11-02 10:00:00,2026-11-02 10:00:01,Apex Payout,500.00,0.00,EUR,COMPLETED,1500.00\n"
       "CARD_PAYMENT,Current,2026-11-10 10:00:00,2026-11-10 10:00:01,Tradeify,-120.00,0.00,EUR,COMPLETED,1380.00\n"
       "CARD_PAYMENT,Current,2026-11-28 10:00:00,2026-11-28 10:00:01,Apex,-80.00,0.00,EUR,COMPLETED,1300.00\n")
erg = AZ.csv_lesen(CSV)
pruef("CSV mit Saldo-Spalte: Anfangssaldo 1.000 aus der ersten Zeile, Quelle saldo_spalte",
      erg["anfangssalden"] == {"EUR": 1000.0} and erg["endsaldo_quelle"] == "saldo_spalte" and erg["endsaldo"] == 1300)
ac = dict(erg, vorschlag=AZ._vorschlag_mit_proben(erg))
tc = AZ.auszug_teile_je_waehrung(ac, "EUR")
neu, h = AZ.stand_aus_auszug(tc, [], "c", AZ.zeilen_je_waehrung(ac, tc))
pruef("(c) Saldo-Spalte: 1.000 + 500 − 120 − 80 = 1.300 → Stand, Notiz „geprüft: Saldo-Spalte“",
      len(neu) == 1 and neu[0]["betrag"] == 1300 and "Saldo-Spalte" in neu[0]["notiz"])
erg_ab = AZ.csv_lesen(CSV.split("\n")[0] + "\n" + "\n".join(reversed([x for x in CSV.split("\n")[1:] if x])) + "\n")
pruef("CSV absteigend sortiert: gleicher Anfangssaldo 1.000", erg_ab["anfangssalden"] == {"EUR": 1000.0} and erg_ab["endsaldo"] == 1300)
ki = AZ.ki_antwort_lesen('{"von":"2026-11-01","bis":"2026-11-30","anfangssaldo":1000,"endsaldo":1100,"waehrung":"EUR",'
                         '"zeilen":[{"datum":"2026-11-05","betrag":100,"text":"x"}]}')
pruef("KI: anfangssaldo wird gelesen (Prompt fragt ihn ab)", ki["anfangssalden"] == {"EUR": 1000} and ki["endsaldo_quelle"] == "ki"
      and "anfangssaldo" in open(AZ.__file__, encoding="utf-8").read().split("def _pdf_lesen")[1].split("def _vorschlag_mit_proben")[0])

# (9) IO: _stand_fortschreiben mit gefälschter DB — Mischdatei EUR + USD, zwei Konten derselben ID
U, KE, KU, ZE, ZU, AID = "u-1", "k-eur", "k-usd", "z-eur", "z-usd", "a-1"
DB = {
    "bank_auszuege": [dict(a, id=AID, konto_id=KE, status="gelesen")],
    "bank_konten": [{"id": KE, "user_id": U, "waehrung": "EUR"}, {"id": KU, "user_id": U, "waehrung": "USD"}],
    "zahlungsmittel": [{"id": ZE, "user_id": U, "waehrung": "EUR", "bank_konto_id": KE, "aktiv": True, "art": "konto"},
                       {"id": ZU, "user_id": U, "waehrung": "USD", "bank_konto_id": KU, "aktiv": True, "art": "konto"}],
    "zahlungsmittel_stand": [{"id": "s0", "zahlungsmittel_id": ZE, "betrag": 4, "waehrung": "EUR", "stichtag": "2026-10-31",
                              "notiz": "Kontoauszug alt", "gesetzt_von": None, "created_at": "1"}],
}
eingefuegt = []


def _filter(rows, params):
    out = list(rows)
    for k, v in (params or {}).items():
        if k in ("select", "order", "limit"):
            continue
        v = str(v)
        if v.startswith("eq."):
            out = [r for r in out if str(r.get(k)) == v[3:]]
        elif v == "not.is.null":
            out = [r for r in out if r.get(k) is not None]
    return out


K._sb = lambda m, t, p=None, **kw: _filter(DB.get(t, []), p)
AZ.A["_sb_all"] = lambda t, p=None: _filter(DB.get(t, []), p)
AZ.A["sb_insert"] = lambda t, row: (eingefuegt.append((t, row)), DB.setdefault(t, []).append(row))[1]
erg = AZ._stand_fortschreiben(AID)
staende = [r for t, r in eingefuegt if t == "zahlungsmittel_stand"]
pruef("IO: zwei Stände geschrieben (EUR aufs EUR-Zahlungsmittel, USD aufs USD-Zahlungsmittel)",
      sorted((r["zahlungsmittel_id"], r["waehrung"], r["betrag"]) for r in staende) == [(ZE, "EUR", 10.0), (ZU, "USD", 20.0)])
pruef("IO: automatisch (gesetzt_von leer), Stichtag = bis, user_id gesetzt",
      all(r["gesetzt_von"] is None and r["stichtag"] == "2026-11-30" and r["user_id"] == U for r in staende))
eingefuegt.clear()
AZ._stand_fortschreiben(AID)
pruef("IO: zweiter Lauf schreibt nichts doppelt", eingefuegt == [])
DB["bank_auszuege"][0]["status"] = "fehler"
pruef("IO: ungelesener Auszug → nichts", AZ._stand_fortschreiben(AID) is None and eingefuegt == [])
DB["bank_auszuege"][0]["status"] = "gelesen"

# (10) IO: Zuordnung nie still raten (Prüfer-Stopp)
DB["zahlungsmittel_stand"] = []
DB["zahlungsmittel"].append({"id": "z-eur2", "user_id": U, "waehrung": "EUR", "bank_konto_id": KE, "aktiv": True, "art": "konto", "name": "Zweit"})
eingefuegt.clear()
erg = AZ._stand_fortschreiben(AID)
pruef("IO: zwei Zahlungsmittel am selben Konto → EUR nicht geschrieben, Hinweis zm_mehrdeutig „bitte zuordnen“; USD geschrieben",
      [r["waehrung"] for t, r in eingefuegt] == ["USD"] and any(h["art"] == "zm_mehrdeutig" and "bitte zuordnen" in h["text"] for h in erg["hinweise"]))
DB["zahlungsmittel"].pop()
DB["bank_konten"].append({"id": "k-usd2", "user_id": U, "waehrung": "USD"})
DB["zahlungsmittel"].append({"id": "z-usd2", "user_id": U, "waehrung": "USD", "bank_konto_id": "k-usd2", "aktiv": True, "art": "konto"})
DB["zahlungsmittel_stand"] = []
eingefuegt.clear()
erg = AZ._stand_fortschreiben(AID)
pruef("IO: zwei USD-Konten für den USD-Teil → USD nicht geschrieben, Hinweis waehrung_mehrdeutig; EUR geschrieben",
      [r["waehrung"] for t, r in eingefuegt] == ["EUR"] and any(h["art"] == "waehrung_mehrdeutig" for h in erg["hinweise"]))
eingefuegt.clear()
DB["zahlungsmittel_stand"] = []
DB["bank_auszuege"][0]["teile"][0]["endsaldo"] = -10
erg = AZ._stand_fortschreiben(a=DB["bank_auszuege"][0], schreiben=False)
pruef("IO nur prüfen (GET-Anzeige): Vorzeichen-Dreher → Hinweis endsaldo_pruefen in der Antwort, nichts geschrieben",
      eingefuegt == [] and any(h["art"] == "endsaldo_pruefen" for h in erg["hinweise"]))

print("\nALLES GRÜN" if not fehler else f"\n{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
