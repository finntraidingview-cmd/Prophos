"""Selbsttest FI14 Zahlungsmittel-Seite + Transfer (30.11.2026) — ohne Netz, nur erfundene Werte: Umrechnung/Vorschlag/Differenz, Zuordnung zur
on-chain-Bewegung (nie doppelt), Wallet-Liste (Transfer an der on-chain-Zeile, ohne Treffer zaehlt False), Konto-Umbuchungen als Transfer,
Route POST/DELETE /admin/zahlungsmittel/transfer (mit SQL FI14 über die RPC, ohne SQL: Konto↔Konto wie FI12, mit Wallet 503 mit Grund).

Aufruf: python3 tools/selftest_fi14_transfer.py   → „ALLES GRÜN“ oder Exit 1."""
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
pruef("in €: EUR 1:1, USDT × fx, unbekannt None", ZM.in_eur(100, "EUR", 0.8) == 100 and ZM.in_eur(100, "USDT", 0.8) == 80 and ZM.in_eur(1, "SOL", 0.8) is None)
pruef("Vorschlag: EUR→USDT zum Kurs, USD↔USDT 1:1, EUR→EUR 1:1, unbekannt None",
      ZM.ankunft_vorschlag(1000, "EUR", "USDT", 0.8) == 1250.0 and ZM.ankunft_vorschlag(50, "USD", "USDC", 0.8) == 50
      and ZM.ankunft_vorschlag(10, "EUR", "EUR", 0.8) == 10 and ZM.ankunft_vorschlag(10, "EUR", "GBP", 0.8) is None
      and ZM.ankunft_vorschlag(100, "USDT", "EUR", 0.8) == 80)
pruef("Differenz in €: 1.000 € → 1.150 USDT bei 0,85 = 22,50 €", ZM.transfer_gebuehr(1000, "EUR", 1150, "USDT", 0.85) == 22.5)
TX = [{"tx_key": "k1", "dir": "rein", "sym": "USDT", "amount": 1148, "ts": "2026-11-29T10:00:00Z", "chain": "arb"},
      {"tx_key": "k2", "dir": "rein", "sym": "USDT", "amount": 1150, "ts": "2026-11-20T10:00:00Z", "chain": "arb"},
      {"tx_key": "k3", "dir": "raus", "sym": "USDT", "amount": 200, "ts": "2026-11-28T10:00:00Z", "chain": "arb"},
      {"tx_key": "k4", "dir": "rein", "sym": "SOL", "amount": 1150, "ts": "2026-11-29T10:00:00Z", "chain": "sol"}]
pruef("Zuordnung: nächster Treffer im Fenster (k1), nie außerhalb 3 Tage / Nicht-Stable", ZM.transfer_zuordnen(TX, "rein", 1150, "2026-11-28") == "k1")
pruef("Zuordnung: schon belegte nicht doppelt", ZM.transfer_zuordnen(TX, "rein", 1150, "2026-11-28", {"k1"}) is None)
pruef("Zuordnung: Betrag mehr als 2 % daneben → keine", ZM.transfer_zuordnen(TX, "rein", 1300, "2026-11-29") is None)
NAMEN = {"zk": "Revolut Test", "zw": "Chris Wallet"}
T1 = {"id": "t1", "von_zm": "zk", "nach_zm": "zw", "datum": "2026-11-29", "betrag": 1000, "waehrung": "EUR", "betrag_an": 1150, "waehrung_an": "USDT",
      "gebuehr_eur": 22.5, "notiz": None, "wallet_tx_von": None, "wallet_tx_nach": None}
T2 = dict(T1, id="t2", datum="2026-11-10", betrag=10, betrag_an=11.8)   # nicht on-chain gesehen
wl = ZM.wallet_liste(TX, [T1, T2], "zw", NAMEN)
k1 = next(e for e in wl if e["id"] == "w:k1")
pruef("Wallet: Transfer steht an der on-chain-Zeile (keine eigene), zählt dort", k1["typ"] == "transfer" and k1["text"] == "von Revolut Test"
      and k1["betrag"] == 1148 and k1.get("zaehlt", True) is not False and not any(e["id"] == "z:t1" for e in wl))
z2 = next(e for e in wl if e["id"] == "z:t2")
pruef("Wallet: Transfer ohne on-chain-Treffer eigene Zeile, zaehlt False", z2["zaehlt"] is False and "noch nicht on-chain" in z2["sub"] and z2["betrag"] == 11.8)
summe = sum(e["betrag"] for e in wl if e.get("zaehlt", True) is not False and e["waehrung"] == "USDT")
pruef("Wallet: Summe der zählenden Zeilen = nur on-chain (kein Doppel)", summe == 1148 + 1150 - 200)
T3 = dict(T1, id="t3", wallet_tx_nach="k1")                      # gespeichert auf k1
T4 = dict(T1, id="t4", datum="2026-11-29", wallet_tx_nach=None)   # sucht — darf k1 nicht nehmen
wl2 = ZM.wallet_liste(TX, [T4, T3], "zw", NAMEN)
pruef("Wallet: gespeicherte Zuordnung hat Vorrang, kein Transfer verschwindet", next(e for e in wl2 if e["id"] == "w:k1")["transfer_id"] == "t3"
      and any(e.get("transfer_id") == "t4" for e in wl2))
T5 = dict(T1, id="t5", wallet_tx_nach="alt-nicht-geladen")
wl3 = ZM.wallet_liste(TX, [T5], "zw", NAMEN)
pruef("Wallet: gespeicherte on-chain-Zeile nicht geladen → eigene Zeile, zaehlt False", any(e["id"] == "z:t5" and e["zaehlt"] is False for e in wl3))
kl = ZM.konto_transfers_markieren([{"id": "b:1", "typ": "umbuchung", "umbuchung_id": "t1", "betrag": -1000, "loeschbar": True},
                                   {"id": "b:2", "typ": "umbuchung", "umbuchung_id": "fremd", "betrag": -5, "loeschbar": True}], [T1], "zk", NAMEN)
pruef("Konto: Umbuchung eines Transfers → typ transfer mit gesendet/angekommen, alte FI12-Umbuchung bleibt",
      kl[0]["typ"] == "transfer" and kl[0]["transfer_id"] == "t1" and kl[0]["text"] == "an Chris Wallet" and "angekommen 1.150,00 USDT" in kl[0]["sub"]
      and "Differenz 22,50 €" in kl[0]["sub"] and kl[1]["typ"] == "umbuchung")

# ── Route mit gefälschtem Supabase ──
U, U2 = "aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000002"
ZK, ZK2, ZW, ZF = ("aaaaaaaa-0000-0000-0000-0000000000c1", "aaaaaaaa-0000-0000-0000-0000000000c2", "aaaaaaaa-0000-0000-0000-0000000000c3",
                   "aaaaaaaa-0000-0000-0000-0000000000c9")
KK, KK2 = "aaaaaaaa-0000-0000-0000-0000000000d1", "aaaaaaaa-0000-0000-0000-0000000000d2"
ADR = "0x" + "3" * 40
DB = {
    "id_gruppen": [{"id": "g-ht", "name": "HT", "verwalter_user_id": None}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}, {"user_id": U2, "gruppe_id": "g-ht"}],
    "zahlungsmittel": [
        {"id": ZK, "user_id": U, "name": "Konto EUR", "waehrung": "EUR", "art": "konto", "bank_konto_id": KK, "aktiv": True, "standard": True, "created_at": "1"},
        {"id": ZK2, "user_id": U, "name": "Konto USD", "waehrung": "USD", "art": "konto", "bank_konto_id": KK2, "aktiv": True, "standard": False, "created_at": "2"},
        {"id": ZW, "user_id": U, "name": "Wallet", "waehrung": "USDT", "art": "wallet", "wallet_adresse": ADR, "aktiv": True, "standard": False, "created_at": "3"},
        {"id": ZF, "user_id": U2, "name": "Fremd", "waehrung": "EUR", "art": "konto", "bank_konto_id": KK, "aktiv": True, "standard": True, "created_at": "4"}],
    "bank_konten": [{"id": KK, "user_id": U, "waehrung": "EUR", "start_saldo": 0}, {"id": KK2, "user_id": U, "waehrung": "USD", "start_saldo": 0}],
    "bank_buchungen": [], "transactions": [], "pending_payouts": [], "zahlungsmittel_stand": [], "bank_auszuege": [],
    "id_wallets": [{"id": "w-1", "person_uid": U, "chain": "arb", "address": ADR}],
    "wallet_tx": [{"tx_key": "arb:h1", "wallet_id": "w-1", "dir": "rein", "sym": "USDT", "amount": 1170, "ts": "2026-11-29T08:00:00Z", "chain": "arb", "hash": "h1"}],
}
SQL_DA = {"ja": False}
RPC = []


def _filter(rows, params):
    out = rows
    for kk, v in (params or {}).items():
        if not isinstance(v, str) or kk in ("select", "order", "limit", "or"):
            continue
        if v.startswith("eq."):
            out = [r for r in out if str(r.get(kk)) == v[3:]]
        elif v.startswith("in.("):
            m = set(v[4:-1].split(","))
            out = [r for r in out if str(r.get(kk)) in m]
    if (params or {}).get("or"):
        ids = [x.split(".eq.")[1] for x in params["or"].strip("()").split(",")]
        out = [r for r in out if str(r.get("von_zm")) in ids or str(r.get("nach_zm")) in ids]
    return out


def f_sb(methode, tabelle, params=None, body=None, prefer=None, timeout=15):
    if tabelle == "zm_transfer" and not SQL_DA["ja"]:
        raise RuntimeError("404 relation does not exist")
    if methode == "POST" and tabelle == "rpc/zm_transfer_buchen":
        if not SQL_DA["ja"]:
            raise RuntimeError("404")
        RPC.append(body)
        tid = f"eeeeeeee-0000-0000-0000-{len(RPC):012d}"
        DB.setdefault("zm_transfer", []).append({"id": tid, "von_zm": body["p_von"], "nach_zm": body["p_nach"], "datum": body["p_datum"],
                                                 "betrag": body["p_betrag"], "waehrung": body["p_waehrung"], "betrag_an": body["p_betrag_an"],
                                                 "waehrung_an": body["p_waehrung_an"], "gebuehr_eur": body["p_gebuehr"], "notiz": body["p_notiz"],
                                                 "wallet_tx_von": body["p_wallet_tx_von"], "wallet_tx_nach": body["p_wallet_tx_nach"]})
        for k, b, txt in ((body["p_von_konto"], -body["p_betrag"], body["p_text_von"]), (body["p_nach_konto"], body["p_betrag_an"], body["p_text_nach"])):
            if k:
                DB["bank_buchungen"].append({"id": f"bbbbbbbb-0000-0000-0000-{len(DB['bank_buchungen']) + 1:012d}", "konto_id": k, "datum": body["p_datum"],
                                             "betrag": b, "art": "Umbuchung", "quelle": "hand", "umbuchung_id": tid, "text": txt})
        return tid
    if methode == "GET":
        return _filter(DB.get(tabelle, []), params)
    if methode == "DELETE":
        weg = _filter(DB.get(tabelle, []), params)
        DB[tabelle] = [r for r in DB.get(tabelle, []) if r not in weg]
        if tabelle == "zm_transfer":   # wie der Trigger zm_transfer_loeschen
            ids = {str(r["id"]) for r in weg}
            DB["bank_buchungen"] = [r for r in DB["bank_buchungen"] if str(r.get("umbuchung_id")) not in ids]
    return []


def f_insert(t, body):
    zeilen = body if isinstance(body, list) else [body]
    for i, b in enumerate(zeilen):
        DB.setdefault(t, []).append(dict(b, id=b.get("id") or f"ffffffff-0000-0000-0000-{len(DB.get(t, [])) + 1:012d}"))
    return body


K._sb = f_sb
K._gate = lambda: (None, None)
K._admin_uid = lambda: "tester"
K.tageskurs = lambda: {"fx": 0.85, "quelle": "Test", "stand": "2026-11-28"}
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: _filter(DB.get(t, []), p), "sb_insert": f_insert, "sb_update": lambda t, p, b: [b],
                      "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "k",
                      "_SB_SESSION": None, "_wd_login": lambda: ("u", None)})
c = app.test_client()

# ohne SQL FI14
r = c.post("/admin/zahlungsmittel/transfer", json={"von": ZK, "nach": ZW, "datum": "2026-11-29", "betrag": 1000})
pruef("ohne SQL: Konto → Wallet → 503 mit Grund", r.status_code == 503 and "SQL FI14" in r.get_json()["error"])
r = c.post("/admin/zahlungsmittel/transfer", json={"von": ZK, "nach": ZK2, "datum": "2026-11-29", "betrag": 100})
d = r.get_json()
paar = [b for b in DB["bank_buchungen"] if b.get("umbuchung_id") == d.get("umbuchung_id")]
pruef("ohne SQL: Konto → Konto wie FI12-Umbuchung, EUR→USD zum Kurs", r.status_code == 200 and d["als"] == "umbuchung" and d["betrag_an"] == 117.65
      and sorted(b["betrag"] for b in paar) == [-100, 117.65])
DB["bank_buchungen"].clear()

# mit SQL FI14
SQL_DA["ja"] = True
ZM._TRANSFER_DA["ja"] = None
r = c.post("/admin/zahlungsmittel/transfer", json={"von": ZK, "nach": ZW, "datum": "2026-11-29", "betrag": 1000, "betrag_an": 1170, "notiz": "Test"})
d = r.get_json()
pruef("Konto → Wallet: RPC, nur Konto-Seite gebucht (Wallet zählt on-chain)", r.status_code == 200 and len(RPC) == 1 and RPC[0]["p_nach_konto"] is None
      and RPC[0]["p_von_konto"] == KK and len(DB["bank_buchungen"]) == 1 and DB["bank_buchungen"][0]["betrag"] == -1000)
pruef("Konto → Wallet: Differenz in €, on-chain-Eingang zugeordnet", d["gebuehr_eur"] == round(1000 - 1170 * 0.85, 2) and d["onchain"]
      and RPC[0]["p_wallet_tx_nach"] == "arb:h1")
r = c.post("/admin/zahlungsmittel/transfer", json={"von": ZK, "nach": ZF, "datum": "2026-11-29", "betrag": 10})
pruef("andere ID → 400", r.status_code == 400)
DB["wallet_tx"].append({"tx_key": "arb:h2", "wallet_id": "w-1", "dir": "rein", "sym": "USDT", "amount": 1171, "ts": "2026-11-29T09:00:00Z", "chain": "arb", "hash": "h2"})
r = c.post("/admin/zahlungsmittel/transfer", json={"von": ZK, "nach": ZW, "datum": "2026-11-29", "betrag": 1000, "betrag_an": 1170})
pruef("zweiter ähnlicher Transfer bekommt NICHT dieselbe on-chain-Zeile", r.status_code == 200 and RPC[-1]["p_wallet_tx_nach"] == "arb:h2")
DB["zm_transfer"].pop(); DB["bank_buchungen"].pop(); DB["wallet_tx"].pop()
r = c.post("/admin/zahlungsmittel/transfer", json={"von": ZK, "nach": ZK, "datum": "2026-11-29", "betrag": 10})
pruef("auf sich selbst → 400", r.status_code == 400)
r = c.post("/admin/zahlungsmittel/transfer", json={"von": ZK, "nach": ZW, "datum": "kaputt", "betrag": 10})
pruef("Datum kaputt → 400", r.status_code == 400)

# Seiten-Daten
d = c.get(f"/admin/zahlungsmittel/buchungen?zm={ZW}").get_json()
pruef("Wallet-Seite: on-chain-Zeile trägt den Transfer, keine Doppelzeile", d["ok"] and len(d["buchungen"]) == 1 and d["buchungen"][0]["typ"] == "transfer"
      and d["buchungen"][0]["betrag"] == 1170 and d["konto_waehrung"] == "USDT")
d = c.get(f"/admin/zahlungsmittel/buchungen?zm={ZK}").get_json()
pruef("Konto-Seite: Umbuchung als Transfer mit Gegenseite", d["ok"] and d["buchungen"][0]["typ"] == "transfer" and d["buchungen"][0]["text"] == "an Wallet"
      and d["buchungen"][0]["transfer_id"])

# Löschen
tid = DB["zm_transfer"][0]["id"]
r = c.delete("/admin/zahlungsmittel/transfer", json={"id": tid})
pruef("Transfer löschen: Transfer + Bank-Zeile weg", r.status_code == 200 and not DB["zm_transfer"] and not DB["bank_buchungen"])
r = c.delete("/admin/zahlungsmittel/transfer", json={"id": tid})
pruef("Transfer löschen: unbekannt → 404", r.status_code == 404)

# Frontend-Verdrahtung (Text)
html = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prophos.html"), encoding="utf-8").read()
pruef("Frontend: eigene Seite #zm-seite statt Popup, Konto UND Wallet öffnen sie", 'id="zm-seite"' in html and "zmPopupDom('zmd-popup'" not in html
      and "if(!zmFinRo && (z.art === 'wallet' || z.bank_konto_id)){ zmMenue = ''; zmDetailAuf(z); return }" in html)
pruef("Frontend: Saldo danach zählt Käufe/Payouts nur nach dem Bank-Stichtag, Gruppenwechsel schließt die Seite",
      "if(bankStich && /^[tp]:/.test(String(b.id)) && String(b.datum) <= bankStich) continue" in html and "window._zmGruppeNeu = () => { if(zmD) zmSeiteZu(true);" in html)
pruef("Frontend: Transfer-Formular ruft die Route, Saldo danach, Direktlink", "/admin/zahlungsmittel/transfer?ansicht=admin" in html
      and "function zmSaldoDanach(" in html and "window._zmSeiteWunsch = zmLink[2]" in html)

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
