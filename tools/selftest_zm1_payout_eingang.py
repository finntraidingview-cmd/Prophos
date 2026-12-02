"""Selbsttest ZM1-B Payout-Eingang am Zahlungsmittel (Finn 02.12.2026: je Person EIN als Payout-Eingang markiertes Zahlungsmittel, Vorbelegung beim „erhalten“) —
ohne Netz, nur erfundene Werte. PATCH /admin/zahlungsmittel/eintrag {id, payout_eingang: true|false}: setzen → nur einer je ID (die anderen derselben ID false,
andere IDs unberührt), wechseln, wegnehmen, Archivieren nimmt es weg, ohne Spalte (SQL fehlt) kein Fehler beim Lesen und 409 beim Setzen, fremde Gruppe ohne
Recht → abgelehnt; GET /admin/zahlungsmittel-Select trägt das Feld. Dazu die SQL-Datei (Spalte, Teil-Index wie standard).

Aufruf: python3 tools/selftest_zm1_payout_eingang.py   → „ALLES GRÜN“ oder Exit 1."""
import os
import sys
import warnings

warnings.filterwarnings("ignore")
W = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, W)

from flask import Flask  # noqa: E402

import kapital_app as K  # noqa: E402
import bank_app as BA  # noqa: E402
import zahlungsmittel_app as ZM  # noqa: E402

fehler = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        fehler.append(name)


U, U2 = "aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000002"
A1, A2, A3, B1 = ("aaaaaaaa-0000-0000-0000-0000000000a1", "aaaaaaaa-0000-0000-0000-0000000000a2", "aaaaaaaa-0000-0000-0000-0000000000a3",
                  "aaaaaaaa-0000-0000-0000-0000000000b1")
DB = {
    "id_gruppen": [{"id": "g-ht", "name": "HT", "verwalter_user_id": None}, {"id": "g-em", "name": "Emin", "verwalter_user_id": None}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}, {"user_id": U2, "gruppe_id": "g-em"}],
    "zahlungsmittel": [
        {"id": A1, "user_id": U, "name": "Revolut", "waehrung": "EUR", "art": "konto", "aktiv": True, "standard": True, "payout_eingang": False, "created_at": "1"},
        {"id": A2, "user_id": U, "name": "Wio USD", "waehrung": "USD", "art": "konto", "aktiv": True, "standard": False, "payout_eingang": False, "created_at": "2"},
        {"id": A3, "user_id": U, "name": "Alt", "waehrung": "EUR", "art": "konto", "aktiv": False, "standard": False, "payout_eingang": False, "created_at": "3"},
        {"id": B1, "user_id": U2, "name": "Fremd", "waehrung": "EUR", "art": "konto", "aktiv": True, "standard": True, "payout_eingang": True, "created_at": "4"}],
    "bank_konten": [], "bank_buchungen": [], "id_wallets": [], "zahlungsmittel_stand": [], "transactions": [], "pending_payouts": [], "bank_auszuege": [],
}
SPALTE = {"da": True}
SELECTS = []


def _filter(rows, params):
    out = rows
    for kk, v in (params or {}).items():
        if not isinstance(v, str) or kk in ("select", "order", "limit"):
            continue
        if v.startswith("eq."):
            out = [r for r in out if str(r.get(kk)).lower() == v[3:].lower()]
        elif v.startswith("neq."):
            out = [r for r in out if str(r.get(kk)) != v[4:]]
        elif v.startswith("in.("):
            m = set(v[4:-1].split(","))
            out = [r for r in out if str(r.get(kk)) in m]
    return out


def _spalte_pruefen(params, body=None):
    s = str((params or {}).get("select") or "") + "," + ",".join((body or {}).keys())
    if "payout_eingang" in s and not SPALTE["da"]:
        raise RuntimeError("400 column zahlungsmittel.payout_eingang does not exist")


def eindeutig():
    for uid in {r["user_id"] for r in DB["zahlungsmittel"]}:
        if sum(1 for r in DB["zahlungsmittel"] if r["user_id"] == uid and r.get("payout_eingang")) > 1:
            raise RuntimeError("23505 zahlungsmittel_ein_payout_eingang")


def f_sb(methode, tabelle, params=None, body=None, prefer=None, timeout=15):
    if methode == "POST" and tabelle.startswith("rpc/"):
        return True
    if tabelle == "zahlungsmittel":
        _spalte_pruefen(params, body if methode == "PATCH" else None)
    if methode == "GET":
        if tabelle == "zahlungsmittel":
            SELECTS.append(str((params or {}).get("select") or ""))
        return [dict(r) for r in _filter(DB.get(tabelle, []), params)]
    if methode == "PATCH":
        rows = _filter(DB.get(tabelle, []), params)
        for r in rows:
            r.update(body or {})
        if tabelle == "zahlungsmittel":
            eindeutig()
        return [dict(r) for r in rows]
    return []


def f_update(t, p, b):
    if t == "zahlungsmittel":
        _spalte_pruefen(None, b)
    for r in _filter(DB.get(t, []), p):
        r.update(b)
    return [b]


GATE = {"erlaubt": None}
K._sb = f_sb
K._gate = lambda: (GATE["erlaubt"], None)
K._admin_uid = lambda: "tester"
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: _filter(DB.get(t, []), p), "sb_insert": lambda t, b: b, "sb_update": f_update,
                      "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "k",
                      "_SB_SESSION": None, "_wd_login": lambda: ("u", None)})
c = app.test_client()
zm = lambda i: next(z for z in DB["zahlungsmittel"] if z["id"] == i)   # noqa: E731
pe = lambda uid: sorted(z["id"] for z in DB["zahlungsmittel"] if z["user_id"] == uid and z.get("payout_eingang"))   # noqa: E731


def patch(body):
    r = c.patch("/admin/zahlungsmittel/eintrag", json=body)
    return r.status_code, (r.get_json() or {})


# 1) setzen → genau einer je ID, die andere ID bleibt unberührt
s, d = patch({"id": A1, "payout_eingang": True})
pruef("setzen: 200, Antwort trägt das Zahlungsmittel mit payout_eingang", s == 200 and d.get("ok") and (d.get("zahlungsmittel") or {}).get("payout_eingang") is True)
pruef("… nur A1 ist Payout-Eingang der ID; fremde ID (B1) unberührt", pe(U) == [A1] and pe(U2) == [B1])
pruef("… Standard bleibt, wo er war", zm(A1)["standard"] is True and zm(A2)["standard"] is False)
# 2) wechseln
s, d = patch({"id": A2, "payout_eingang": True})
pruef("wechseln auf A2: A1 verliert es, nie zwei", s == 200 and pe(U) == [A2])
# 3) wegnehmen
s, d = patch({"id": A2, "payout_eingang": False})
pruef("wegnehmen: keiner mehr", s == 200 and pe(U) == [] and (d.get("zahlungsmittel") or {}).get("payout_eingang") is False)
# 4) archivieren nimmt es weg (PATCH aktiv false und DELETE mit Buchungen → archiviert)
patch({"id": A2, "payout_eingang": True})
s, d = patch({"id": A2, "aktiv": False})
pruef("archivieren (PATCH aktiv false) nimmt den Payout-Eingang weg", s == 200 and zm(A2)["aktiv"] is False and zm(A2)["payout_eingang"] is False and pe(U) == [])
s, d = patch({"id": A3, "payout_eingang": True})
pruef("archiviertes Zahlungsmittel → 400, nichts gesetzt", s == 400 and "aktivieren" in d.get("error", "") and pe(U) == [])
s, d = patch({"id": A1, "payout_eingang": True, "aktiv": False})
pruef("Payout-Eingang + Archivieren in einem Aufruf → 400", s == 400 and pe(U) == [] and zm(A1)["aktiv"] is True)
s, d = patch({"id": A1, "payout_eingang": "ja"})
pruef("kein bool → 400", s == 400)
patch({"id": A1, "payout_eingang": True})
_tx = ZM._tx_anzahl
ZM._tx_anzahl = lambda ids: ({A1: 3}, True)   # Buchungen → DELETE archiviert
r = c.delete("/admin/zahlungsmittel/eintrag", json={"id": A1})
ZM._tx_anzahl = _tx
pruef("DELETE mit Buchungen → archiviert, Payout-Eingang weg", r.status_code == 200 and (r.get_json() or {}).get("archiviert") is True
      and zm(A1)["aktiv"] is False and zm(A1)["payout_eingang"] is False)
zm(A1)["aktiv"] = True
# 5) fremde Gruppe ohne Recht
GATE["erlaubt"] = {"g-ht"}
s, d = patch({"id": B1, "payout_eingang": False})
pruef("fremde ID (andere Gruppe) ohne Recht → abgelehnt, nichts geändert", s == 404 and pe(U2) == [B1])
s, d = patch({"id": A1, "payout_eingang": True})
pruef("eigene Gruppe darf", s == 200 and pe(U) == [A1])
GATE["erlaubt"] = None
# 6) GET-Select trägt das Feld; ohne Spalte kein Fehler, Setzen → 409
SELECTS.clear()
ZM._felder_sel()
pruef("Select (GET /admin/zahlungsmittel) trägt payout_eingang", "payout_eingang" in ZM._felder_sel())
SPALTE["da"] = False
ZM._PE_DA["ja"] = None
pruef("ohne Spalte: Select ohne payout_eingang, kein Fehler", "payout_eingang" not in ZM._felder_sel())
s, d = patch({"id": A2, "name": "Wio USD 2"})
pruef("ohne Spalte: normales Umbenennen geht weiter", s == 200 and zm(A2)["name"] == "Wio USD 2")
s, d = patch({"id": A2, "aktiv": False})
pruef("ohne Spalte: Archivieren geht weiter (ohne das Feld)", s == 200 and zm(A2)["aktiv"] is False)
s, d = patch({"id": A1, "payout_eingang": True})
pruef("ohne Spalte: Setzen → 409 mit Hinweis auf das SQL", s == 409 and "SQL" in d.get("error", ""))
SPALTE["da"] = True
# 7) SQL
sql = open(os.path.join(W, "sql", "2026-12-02_zm1_payout_eingang.sql"), encoding="utf-8").read()
pruef("SQL: Spalte boolean not null default false, eindeutiger Teil-Index je user_id, idempotent",
      "add column if not exists payout_eingang boolean not null default false" in sql
      and "create unique index if not exists zahlungsmittel_ein_payout_eingang on public.zahlungsmittel (user_id) where payout_eingang;" in sql)

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
