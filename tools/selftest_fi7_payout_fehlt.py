"""Selbsttest FI7 Stufe 4 „Payout fehlt“ (02.12.2026) — bank_auszug.py ohne Netz: Bank-Payouts ohne Eingang, ≥ N Tage nach der Anfrage.
Rot („fehlt“) nur, wenn gelesene Auszüge den Zeitraum Anfrage … +N lückenlos abdecken und kein Kandidat da ist; Kandidat → „vorschlag“,
nicht abgedeckt → „auszug_fehlt“, ohne Konto-Zahlungsmittel → „kein_konto“. Nie falscher Alarm.

Aufruf: python3 tools/selftest_fi7_payout_fehlt.py   → „ALLES GRÜN“ oder Exit 1. Nur erfundene Beispieldaten."""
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


WEGE = {"Apex Trader": "bank", "Topstep": "bank", "Tradeify": "rise"}
HEUTE = "2026-12-02"


def po(pid, uid, firma, betrag, req, status="received", da=None):
    return {"id": pid, "user_id": uid, "account_firm": firma, "account_name": "PA …" + pid[-4:], "amount": betrag, "currency": "EUR",
            "status": status, "requested_at": req, "received_at": None, "bank_angekommen_at": da}


# (1) Abdeckung
pruef("abgedeckt: ein Auszug über den ganzen Zeitraum", AZ._abgedeckt([("2026-11-01", "2026-11-30")], "2026-11-05", "2026-11-15"))
pruef("abgedeckt: zwei aneinanderstoßende Auszüge", AZ._abgedeckt([("2026-11-11", "2026-11-30"), ("2026-11-01", "2026-11-10")], "2026-11-05", "2026-11-15"))
pruef("nicht abgedeckt: Lücke", not AZ._abgedeckt([("2026-11-01", "2026-11-09"), ("2026-11-11", "2026-11-30")], "2026-11-05", "2026-11-15"))
pruef("nicht abgedeckt: Auszug endet vorher / beginnt später", not AZ._abgedeckt([("2026-11-01", "2026-11-14")], "2026-11-05", "2026-11-15")
      and not AZ._abgedeckt([("2026-11-06", "2026-11-30")], "2026-11-05", "2026-11-15"))
pruef("nicht abgedeckt: kein Auszug", not AZ._abgedeckt([], "2026-11-05", "2026-11-15"))

# (2) Ampel
P = [po("p-rot", "u1", "Apex Trader", 2000, "2026-11-05"),                # abgedeckt, kein Kandidat → fehlt
     po("p-vor", "u1", "Topstep", 1500, "2026-11-06"),                    # Kandidat → vorschlag
     po("p-grau", "u2", "Apex Trader", 900, "2026-11-10"),                # Auszug endet 15.11. → auszug_fehlt
     po("p-ohne", "u3", "Topstep", 700, "2026-11-01"),                    # kein Konto → kein_konto
     po("p-jung", "u1", "Apex Trader", 800, "2026-11-25"),                # erst 7 Tage → nicht in der Liste
     po("p-rise", "u1", "Tradeify", 3000, "2026-11-01"),                  # Rise-Firma → nicht in der Liste
     po("p-da", "u1", "Apex Trader", 2200, "2026-11-01", da="2026-11-04"),  # angekommen → nicht in der Liste
     po("p-pend", "u2", "Topstep", 400, "2026-11-01", status="pending")]   # offen (noch nicht abgehakt), Auszug deckt 01.–11.11. ab → fehlt
SP = {"z1": [("2026-11-01", "2026-11-30")], "z2": [("2026-10-01", "2026-11-15")]}
EIN = {"u1": [{"zahlungsmittel_id": "z1", "name": "Revolut"}], "u2": [{"zahlungsmittel_id": "z2", "name": "N26"}]}
KAND = {"p-vor": [{"pending_id": "p-vor", "i": 3, "datum": "2026-11-12", "betrag": 1490}]}
L = AZ.payout_fehlt_liste(P, WEGE, SP, KAND, EIN, HEUTE)
amp = {x["id"]: x["ampel"] for x in L}
pruef("rot nur mit Abdeckung ohne Kandidat", amp.get("p-rot") == "fehlt")
pruef("Kandidat → vorschlag (mit Vorschlägen)", amp.get("p-vor") == "vorschlag" and next(x for x in L if x["id"] == "p-vor")["vorschlaege"][0]["i"] == 3)
pruef("Auszug deckt Anfrage +10 nicht ab → auszug_fehlt (grau, kein Alarm)", amp.get("p-grau") == "auszug_fehlt")
pruef("offener (pending) Payout, Zeitraum abgedeckt, nichts gefunden → fehlt (status bleibt im Feld)", amp.get("p-pend") == "fehlt")
pruef("ohne Konto-Zahlungsmittel → kein_konto", amp.get("p-ohne") == "kein_konto")
pruef("zu jung / Rise-Firma / angekommen → nicht in der Liste", not ({"p-jung", "p-rise", "p-da"} & set(amp)))
pruef("Reihenfolge: rot zuerst (älteste Anfrage oben), kein_konto zuletzt", [x["id"] for x in L[:2]] == ["p-pend", "p-rot"] and L[-1]["id"] == "p-ohne")
r = next(x for x in L if x["id"] == "p-rot")
pruef("Felder für die Anzeige", set(r) == {"id", "user_id", "firma", "konto", "betrag", "waehrung", "status", "angefragt_am", "erhalten_am", "tage",
                                         "ampel", "aktuell_bis", "konten", "auszug_fehlt_fuer", "vorschlaege"}
      and r["tage"] == 27 and r["aktuell_bis"] == "2026-11-30" and r["konten"] == [{"zahlungsmittel_id": "z1", "name": "Revolut",
                                                                                  "aktuell_bis": "2026-11-30", "abgedeckt": True}])
g = next(x for x in L if x["id"] == "p-grau")
pruef("auszug_fehlt nennt das Konto, dessen Auszug fehlt", g["auszug_fehlt_fuer"] == [{"zahlungsmittel_id": "z2", "name": "N26"}])

# (2b) Prüfer-Stopp: ID mit zwei Konten — rot erst, wenn JEDES in Frage kommende Konto den Zeitraum hat
P2 = [po("p-mehr", "u9", "Apex Trader", 2000, "2026-11-05")]
EIN2 = {"u9": [{"zahlungsmittel_id": "z-eur", "name": "Revolut EUR"}, {"zahlungsmittel_id": "z-usd", "name": "Revolut USD"}]}
L = AZ.payout_fehlt_liste(P2, WEGE, {"z-eur": [("2026-11-01", "2026-11-30")]}, {}, EIN2, HEUTE)
pruef("zwei Konten, nur EUR hochgeladen → auszug_fehlt (nicht rot), fehlt für Revolut USD, aktuell_bis leer",
      L[0]["ampel"] == "auszug_fehlt" and L[0]["auszug_fehlt_fuer"] == [{"zahlungsmittel_id": "z-usd", "name": "Revolut USD"}]
      and L[0]["aktuell_bis"] is None)
L = AZ.payout_fehlt_liste(P2, WEGE, {"z-eur": [("2026-11-01", "2026-11-30")], "z-usd": [("2026-11-01", "2026-11-20")]}, {}, EIN2, HEUTE)
pruef("beide Konten lückenlos → fehlt (rot), aktuell_bis = das ältere (20.11.)", L[0]["ampel"] == "fehlt" and L[0]["aktuell_bis"] == "2026-11-20")
pruef("tage=30: 27 Tage alt → nicht in der Liste", "p-rot" not in {x["id"] for x in AZ.payout_fehlt_liste(P, WEGE, SP, KAND, EIN, HEUTE, tage=30)})

# (3) IO: payout_fehlt_lesen mit gefälschter DB — Mike-Fall: Apex 2.271 hat einen Eingang im Auszug → vorschlag/auto-Kandidat, nicht rot
U = "u-mike"
DB = {
    "payout_wege": [{"firma": f, "weg": w} for f, w in WEGE.items()],
    "pending_payouts": [dict(po("p-2271", U, "Apex Trader", 2271, "2026-11-17")),
                        dict(po("p-1830", U, "Topstep", 1830, "2026-11-10"))],
    "zahlungsmittel": [{"id": "z1", "user_id": U, "name": "Revolut EUR", "bank_konto_id": "k1", "aktiv": True, "waehrung": "EUR", "art": "konto"}],
    "bank_konten": [{"id": "k1", "user_id": U, "waehrung": "EUR"}],
    "bank_auszuege": [{"id": "a1", "konto_id": "k1", "status": "gelesen", "von": "2026-11-01", "bis": "2026-11-30", "waehrung": "EUR",
                       "zeilen": [{"datum": "2026-11-20", "betrag": 2250, "text": "apex payout"}]}],
}


def _filter(rows, params):
    out = list(rows)
    for k, v in (params or {}).items():
        if k in ("select", "order", "limit"):
            continue
        v = str(v)
        if v.startswith("eq."):
            out = [r for r in out if str(r.get(k)) == v[3:]]
        elif v.startswith("in.("):
            werte = [x.strip('"') for x in v[4:-1].split(",")]
            out = [r for r in out if str(r.get(k)) in werte]
        elif v == "is.null":
            out = [r for r in out if r.get(k) is None]
        elif v == "not.is.null":
            out = [r for r in out if r.get(k) is not None]
    return out


geschrieben = []
K._sb = lambda m, t, p=None, **kw: _filter(DB.get(t, []), p)
K._in = lambda xs: "in.(" + ",".join(str(x) for x in xs) + ")"
K.tageskurs = lambda: {"fx": 0.86}
AZ.A["_sb_all"] = lambda t, p=None: _filter(DB.get(t, []), p)
AZ.A["sb_update"] = lambda *a, **kw: geschrieben.append(a) or []
L, ein = AZ.payout_fehlt_lesen({U}, HEUTE)
amp = {x["id"]: x["ampel"] for x in L}
pruef("IO: Apex 2.271 mit „apex payout“ im Auszug → vorschlag (nicht rot)", amp.get("p-2271") == "vorschlag")
pruef("IO: Topstep 1.830 ohne Eingang, Auszug deckt 10.–20.11. ab → fehlt", amp.get("p-1830") == "fehlt")
pruef("IO: Eingangskonto genannt, nichts geschrieben", ein == {U: [{"zahlungsmittel_id": "z1", "name": "Revolut EUR", "payout_eingang": False}]}
      and geschrieben == [])
DB["bank_konten"].append({"id": "k2", "user_id": U, "waehrung": "USD"})
DB["zahlungsmittel"].append({"id": "z2", "user_id": U, "name": "Revolut USD", "bank_konto_id": "k2", "aktiv": True, "waehrung": "USD", "art": "konto"})
L, ein = AZ.payout_fehlt_lesen({U}, HEUTE)
pruef("IO: zweites Konto (USD) ohne Auszug → Topstep nicht rot, auszug_fehlt für Revolut USD",
      {x["id"]: x["ampel"] for x in L}.get("p-1830") == "auszug_fehlt"
      and next(x for x in L if x["id"] == "p-1830")["auszug_fehlt_fuer"] == [{"zahlungsmittel_id": "z2", "name": "Revolut USD"}])
DB["zahlungsmittel"][0]["payout_eingang"] = True
L, ein = AZ.payout_fehlt_lesen({U}, HEUTE)
pruef("IO: Revolut EUR als Payout-Eingang markiert, dessen Auszug lückenlos → nur dieses Konto zählt → rot",
      {x["id"]: x["ampel"] for x in L}.get("p-1830") == "fehlt" and ein == {U: [{"zahlungsmittel_id": "z1", "name": "Revolut EUR", "payout_eingang": True}]})
DB["zahlungsmittel"][0]["payout_eingang"] = False
DB["zahlungsmittel"][1]["payout_eingang"] = True
L, _ = AZ.payout_fehlt_lesen({U}, HEUTE)
pruef("IO: USD-Konto als Payout-Eingang markiert, ohne Auszug → auszug_fehlt", {x["id"]: x["ampel"] for x in L}.get("p-1830") == "auszug_fehlt")
DB["zahlungsmittel"][1]["payout_eingang"] = False
DB["bank_auszuege"][0]["teile"] = [{"waehrung": "EUR", "endsaldo": 1, "von": "2026-11-01", "bis": "2026-11-30"},
                                   {"waehrung": "USD", "endsaldo": 2, "von": "2026-11-01", "bis": "2026-11-30"}]
L, _ = AZ.payout_fehlt_lesen({U}, HEUTE)
pruef("IO: EUR+USD-Mischdatei auf dem EUR-Konto deckt auch Revolut USD ab → rot",
      {x["id"]: x["ampel"] for x in L}.get("p-1830") == "fehlt")
DB["bank_auszuege"][0]["teile"] = None
DB["zahlungsmittel"].pop()
DB["bank_konten"].pop()
DB["bank_auszuege"][0]["bis"] = "2026-11-18"
L, _ = AZ.payout_fehlt_lesen({U}, HEUTE)
pruef("IO: Auszug nur bis 18.11. → Topstep grau (auszug_fehlt)", {x["id"]: x["ampel"] for x in L}.get("p-1830") == "auszug_fehlt")
pruef("IO: keine IDs → leer", AZ.payout_fehlt_lesen(set(), HEUTE) == ([], {}))

print("\nALLES GRÜN" if not fehler else f"\n{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
