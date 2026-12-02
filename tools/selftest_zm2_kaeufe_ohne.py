"""Selbsttest ZM2-B Käufe ohne Zahlungsmittel (Finn 02.12.2026: jeder Kauf trägt ein Zahlungsmittel, fehlende in einem Klick zuordnen — auch mehrere) — ohne
Netz, nur erfundene Werte. GET /admin/zahlungsmittel/kaeufe-ohne: nur Käufe (account_purchase) ohne Zahlungsmittel ab „seit“, nur IDs der gewählten Gruppe,
fremde Gruppe ohne Recht → 403. PATCH /admin/zahlungsmittel/kauf: mehrere zuordnen; fremde ID / Nicht-Kauf / unbekannte Buchung / inaktives Zahlungsmittel /
schon zugeordnet ohne ueberschreiben → ganze Anfrage abgelehnt, nichts geändert; mit ueberschreiben → gesetzt; Betrag/Datum unverändert.

Aufruf: python3 tools/selftest_zm2_kaeufe_ohne.py   → „ALLES GRÜN“ oder Exit 1."""
import copy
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


U, U2, UE = "aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000002", "aaaaaaaa-0000-0000-0000-0000000000e1"
Z1, Z2, ZA, ZE = ("aaaaaaaa-0000-0000-0000-0000000000a1", "aaaaaaaa-0000-0000-0000-0000000000a2", "aaaaaaaa-0000-0000-0000-0000000000a3",
                  "aaaaaaaa-0000-0000-0000-0000000000e2")
T = lambda n: "bbbbbbbb-0000-0000-0000-%012d" % n   # noqa: E731
DB0 = {
    "id_gruppen": [{"id": "g-ht", "name": "HT", "verwalter_user_id": None}, {"id": "g-em", "name": "Emin", "verwalter_user_id": None}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}, {"user_id": U2, "gruppe_id": "g-ht"}, {"user_id": UE, "gruppe_id": "g-em"}],
    "zahlungsmittel": [
        {"id": Z1, "user_id": U, "name": "Revolut", "waehrung": "EUR", "art": "konto", "aktiv": True, "standard": True, "created_at": "1"},
        {"id": Z2, "user_id": U, "name": "Wio", "waehrung": "USD", "art": "konto", "aktiv": True, "standard": False, "created_at": "2"},
        {"id": ZA, "user_id": U, "name": "Alt", "waehrung": "EUR", "art": "konto", "aktiv": False, "standard": False, "created_at": "3"},
        {"id": ZE, "user_id": UE, "name": "Emin Bank", "waehrung": "EUR", "art": "konto", "aktiv": True, "standard": True, "created_at": "4"}],
    "transactions": [
        {"id": T(1), "user_id": U, "kind": "account_purchase", "zahlungsmittel_id": None, "amount": 249, "currency": "usd", "occurred_at": "2026-12-01",
         "account_name": "150k TDFY1", "account_firm": "Tradeify", "notes": None},
        {"id": T(2), "user_id": U, "kind": "account_purchase", "zahlungsmittel_id": None, "amount": 99, "currency": "USD", "occurred_at": "2026-12-02",
         "account_name": "150k TDFY1", "account_firm": "Tradeify", "notes": "Reset"},
        {"id": T(3), "user_id": U, "kind": "account_purchase", "zahlungsmittel_id": None, "amount": 500, "currency": "EUR", "occurred_at": "2026-11-20",
         "account_name": "alt", "account_firm": "FTMO", "notes": None},                                                         # vor „seit“
        {"id": T(4), "user_id": U, "kind": "payout", "zahlungsmittel_id": None, "amount": 1000, "currency": "USD", "occurred_at": "2026-12-02",
         "account_name": "x", "account_firm": "Apex", "notes": None},                                                           # kein Kauf
        {"id": T(5), "user_id": U, "kind": "account_purchase", "zahlungsmittel_id": Z2, "amount": 150, "currency": "USD", "occurred_at": "2026-12-02",
         "account_name": "100k", "account_firm": "Apex", "notes": None},                                                        # schon zugeordnet
        {"id": T(6), "user_id": U2, "kind": "account_purchase", "zahlungsmittel_id": None, "amount": 80, "currency": "USD", "occurred_at": "2026-12-02",
         "account_name": "50k", "account_firm": "Lucid", "notes": None},                                                        # andere ID, gleiche Gruppe
        {"id": T(7), "user_id": UE, "kind": "account_purchase", "zahlungsmittel_id": None, "amount": 70, "currency": "USD", "occurred_at": "2026-12-02",
         "account_name": "50k", "account_firm": "Lucid", "notes": None}],                                                       # Emins Gruppe
}
DB = copy.deepcopy(DB0)


def _filter(rows, params):
    out = rows
    for kk, v in (params or {}).items():
        if not isinstance(v, str) or kk in ("select", "order", "limit"):
            continue
        if kk == "or":   # (zahlungsmittel_id.is.null,zahlungsmittel_id.eq.X)
            teile = v.strip("()").split(",")
            def passt(r):
                for t in teile:
                    f, op, w = t.split(".", 2)
                    if (op == "is" and w == "null" and r.get(f) is None) or (op == "eq" and str(r.get(f)) == w):
                        return True
                return False
            out = [r for r in out if passt(r)]
        elif v.startswith("eq."):
            out = [r for r in out if str(r.get(kk)) == v[3:]]
        elif v.startswith("neq."):
            out = [r for r in out if str(r.get(kk)) != v[4:]]
        elif v == "is.null":
            out = [r for r in out if r.get(kk) is None]
        elif v.startswith("gte."):
            out = [r for r in out if str(r.get(kk) or "") >= v[4:]]
        elif v.startswith("in.("):
            m = set(v[4:-1].split(","))
            out = [r for r in out if str(r.get(kk)) in m]
    if "occurred_at.desc" in str((params or {}).get("order") or ""):
        out = sorted(out, key=lambda r: (str(r.get("occurred_at")), str(r.get("id"))), reverse=True)
    return out


def f_sb(methode, tabelle, params=None, body=None, prefer=None, timeout=15):
    if methode == "GET":
        return [dict(r) for r in _filter(DB.get(tabelle, []), params)]
    return []


def f_update(t, p, b):
    rows = _filter(DB.get(t, []), p)
    for r in rows:
        if t == "transactions" and "zahlungsmittel_id" in b:   # wie der Trigger: nur aktiv + gleiche ID, sonst bleibt der alte Wert
            z = next((x for x in DB["zahlungsmittel"] if x["id"] == b["zahlungsmittel_id"]), None)
            if not z or not z["aktiv"] or z["user_id"] != r["user_id"]:
                continue
        r.update(b)
    return rows


GATE = {"erlaubt": None}
K._sb = f_sb
K._gate = lambda: (GATE["erlaubt"], None)
K._admin_uid = lambda: "tester"
BA._namen = lambda: {U: "Jacob", U2: "Mike", UE: "Amir"}
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: [dict(r) for r in _filter(DB.get(t, []), p)], "sb_insert": lambda t, b: b, "sb_update": f_update,
                      "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "k",
                      "_SB_SESSION": None, "_wd_login": lambda: ("u", None)})
c = app.test_client()
tx = lambda i: next(t for t in DB["transactions"] if t["id"] == T(i))   # noqa: E731

# 1) Liste
r = c.get("/admin/zahlungsmittel/kaeufe-ohne?gruppe=g-ht")
d = r.get_json() or {}
ids = [k["tx_id"] for k in d.get("kaeufe") or []]
pruef("Liste HT: nur Käufe ohne Zahlungsmittel ab 01.12., beide IDs der Gruppe, neueste zuerst", r.status_code == 200 and d.get("ok")
      and set(ids) == {T(1), T(2), T(6)} and ids.index(T(2)) < ids.index(T(1)) and d.get("mehr") is False)
k2 = next(k for k in d["kaeufe"] if k["tx_id"] == T(2))
pruef("Eintrag: Name, Firma, Konto, Betrag, Währung groß, Datum, Art reset", k2 == {"tx_id": T(2), "user_id": U, "name": "Jacob", "firma": "Tradeify",
      "konto": "150k TDFY1", "betrag": 99.0, "waehrung": "USD", "am": "2026-12-02", "art": "reset"})
pruef("ohne Payout, ohne schon Zugeordnete, ohne Käufe vor „seit“, ohne Emins Gruppe", T(4) not in ids and T(5) not in ids and T(3) not in ids and T(7) not in ids)
d = c.get("/admin/zahlungsmittel/kaeufe-ohne?gruppe=g-ht&seit=2026-11-01").get_json() or {}
pruef("seit=2026-11-01 → auch der November-Kauf", T(3) in [k["tx_id"] for k in d.get("kaeufe") or []])
pruef("seit kaputt → 400", c.get("/admin/zahlungsmittel/kaeufe-ohne?seit=gestern").status_code == 400)
GATE["erlaubt"] = {"g-em"}
d = c.get("/admin/zahlungsmittel/kaeufe-ohne?gruppe=g-ht").get_json() or {}
pruef("Verwalter Emin: HT nicht wählbar → genau seine Gruppe, nie HT-Käufe", set(k["tx_id"] for k in d.get("kaeufe") or []) == {T(7)} and d.get("gruppe") == "g-em")
GATE["erlaubt"] = None


def patch(body):
    r = c.patch("/admin/zahlungsmittel/kauf", json=body)
    return r.status_code, (r.get_json() or {})


vorher = copy.deepcopy(DB["transactions"])
# 2) mehrere zuordnen
s, d = patch({"tx_ids": [T(1), T(2)], "zahlungsmittel_id": Z1})
pruef("zwei Käufe auf einmal zugeordnet", s == 200 and d.get("gesetzt") == 2 and tx(1)["zahlungsmittel_id"] == Z1 and tx(2)["zahlungsmittel_id"] == Z1)
pruef("Betrag/Datum/Firma unverändert", all(tx(i)["amount"] == v["amount"] and tx(i)["occurred_at"] == v["occurred_at"] and tx(i)["account_firm"] == v["account_firm"]
                                            for i, v in ((1, vorher[0]), (2, vorher[1]))))
# 3) alles-oder-nichts
DB["transactions"] = copy.deepcopy(vorher)
s, d = patch({"tx_ids": [T(1), T(6)], "zahlungsmittel_id": Z1})
pruef("Buchung einer anderen ID dabei → 403, NICHTS geändert", s == 403 and tx(1)["zahlungsmittel_id"] is None and tx(6)["zahlungsmittel_id"] is None)
s, d = patch({"tx_ids": [T(1), T(4)], "zahlungsmittel_id": Z1})
pruef("Nicht-Kauf (Payout) dabei → 400, nichts geändert", s == 400 and tx(1)["zahlungsmittel_id"] is None and tx(4)["zahlungsmittel_id"] is None)
s, d = patch({"tx_ids": [T(1), "bbbbbbbb-0000-0000-0000-000000000099"], "zahlungsmittel_id": Z1})
pruef("unbekannte Buchung dabei → 404, nichts geändert", s == 404 and tx(1)["zahlungsmittel_id"] is None)
s, d = patch({"tx_ids": [T(1)], "zahlungsmittel_id": ZA})
pruef("inaktives Zahlungsmittel → 409, nichts geändert", s == 409 and tx(1)["zahlungsmittel_id"] is None)
s, d = patch({"tx_ids": [T(1), T(5)], "zahlungsmittel_id": Z1})
pruef("schon zugeordnet ohne ueberschreiben → 409, nichts geändert", s == 409 and tx(1)["zahlungsmittel_id"] is None and tx(5)["zahlungsmittel_id"] == Z2)
s, d = patch({"tx_ids": [T(1), T(5)], "zahlungsmittel_id": Z1, "ueberschreiben": True})
pruef("mit ueberschreiben → beide auf Z1", s == 200 and d.get("gesetzt") == 2 and tx(5)["zahlungsmittel_id"] == Z1)
s, d = patch({"tx_ids": [T(1)], "zahlungsmittel_id": Z1})
pruef("dasselbe Zahlungsmittel noch einmal → ok (kein Überschreiben nötig)", s == 200 and d.get("gesetzt") == 1)
# 4) Rechte: Zahlungsmittel einer fremden Gruppe
DB["transactions"] = copy.deepcopy(vorher)
GATE["erlaubt"] = {"g-em"}
s, d = patch({"tx_ids": [T(1)], "zahlungsmittel_id": Z1})
pruef("Verwalter einer anderen Gruppe → abgelehnt (Zahlungsmittel nicht gefunden), nichts geändert", s == 404 and tx(1)["zahlungsmittel_id"] is None)
GATE["erlaubt"] = None
# 5) Eingaben
pruef("tx_ids fehlt/leer/ungültig → 400", patch({"zahlungsmittel_id": Z1})[0] == 400 and patch({"tx_ids": [], "zahlungsmittel_id": Z1})[0] == 400
      and patch({"tx_ids": ["x"], "zahlungsmittel_id": Z1})[0] == 400)
pruef("mehr als 500 → 400", ZM.kauf_ids_pruefen([T(i) for i in range(501)])[1] is not None and ZM.kauf_ids_pruefen([T(1), T(1)])[0] == [T(1)])

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
