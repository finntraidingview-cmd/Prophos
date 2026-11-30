"""Selbsttest FI13 Zahlungsmittel löschen (30.11.2026, Finn: „ich kann nix löschen geht irgendwie nicht“) — ohne Netz, nur erfundene Werte:
DELETE /admin/zahlungsmittel/eintrag löscht ohne Buchungen wirklich (Wallet-Adresse in id_wallets bleibt), meldet bei Buchungen „N Buchungen
→ archiviert“, archiviert bei Fremdschlüssel (Payout) mit Grund, und der Standard rückt nach. Dazu die Menü-Ursache im Frontend als Textprüfung.

Aufruf: python3 tools/selftest_fi13_zm_loeschen.py   → „ALLES GRÜN“ oder Exit 1."""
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


U = "aaaaaaaa-0000-0000-0000-000000000001"
Z_W1, Z_W2, Z_K, Z_P = ("aaaaaaaa-0000-0000-0000-0000000000a1", "aaaaaaaa-0000-0000-0000-0000000000a2",
                        "aaaaaaaa-0000-0000-0000-0000000000a3", "aaaaaaaa-0000-0000-0000-0000000000a4")
K_K = "aaaaaaaa-0000-0000-0000-0000000000b3"
ADR1, ADR2 = "0x" + "1" * 40, "0x" + "2" * 40
DB = {
    "id_gruppen": [{"id": "g-ht", "name": "HT", "verwalter_user_id": None}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}],
    "zahlungsmittel": [
        {"id": Z_W1, "user_id": U, "name": "Wallet A", "waehrung": "USDT", "art": "wallet", "wallet_adresse": ADR1, "aktiv": True, "standard": True, "created_at": "1"},
        {"id": Z_W2, "user_id": U, "name": "Wallet B", "waehrung": "USDT", "art": "wallet", "wallet_adresse": ADR2, "aktiv": True, "standard": False, "created_at": "2"},
        {"id": Z_K, "user_id": U, "name": "Konto C", "waehrung": "EUR", "art": "konto", "bank_konto_id": K_K, "aktiv": True, "standard": False, "created_at": "3"},
        {"id": Z_P, "user_id": U, "name": "Konto P", "waehrung": "EUR", "art": "konto", "aktiv": True, "standard": False, "created_at": "4"}],
    "bank_konten": [{"id": K_K, "user_id": U, "waehrung": "EUR", "start_saldo": 0}],
    "bank_buchungen": [{"id": f"dddddddd-0000-0000-0000-00000000000{i}", "konto_id": K_K, "datum": "2026-11-2" + str(i), "betrag": 10, "art": "Zahlung von HT"}
                       for i in range(1, 4)],
    "id_wallets": [{"id": 1, "person_uid": U, "chain": "eth", "address": ADR1}, {"id": 2, "person_uid": U, "chain": "eth", "address": ADR2}],
    "zahlungsmittel_stand": [], "transactions": [], "pending_payouts": [], "bank_auszuege": [],
}
FK_SPERRE = {Z_P}   # wie pending_payouts.bank_zahlungsmittel_id (on delete no action) — Löschen scheitert am Fremdschlüssel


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


RPC = []


def f_sb(methode, tabelle, params=None, body=None, prefer=None, timeout=15):
    if methode == "POST" and tabelle.startswith("rpc/"):
        RPC.append((tabelle, body))
        return True
    if methode == "GET":
        return _filter(DB.get(tabelle, []), params)
    if methode == "DELETE":
        weg = _filter(DB.get(tabelle, []), params)
        if tabelle == "zahlungsmittel" and any(str(r["id"]) in FK_SPERRE for r in weg):
            raise RuntimeError("409 foreign key")
        DB[tabelle] = [r for r in DB.get(tabelle, []) if r not in weg]
    return []


def f_update(t, p, b):
    for r in _filter(DB.get(t, []), p):
        r.update(b)
    return [b]


K._sb = f_sb
K._gate = lambda: (None, None)
K._admin_uid = lambda: "tester"
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: _filter(DB.get(t, []), p), "sb_insert": lambda t, b: b, "sb_update": f_update,
                      "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "k",
                      "_SB_SESSION": None, "_wd_login": lambda: ("u", None)})
c = app.test_client()
zm = lambda i: next((z for z in DB["zahlungsmittel"] if z["id"] == i), None)

# 1) Standard-Wallet ohne Buchungen → wirklich gelöscht, nächstes wird Standard, Adresse bleibt in id_wallets
r = c.delete("/admin/zahlungsmittel/eintrag", json={"id": Z_W1})
d = r.get_json() or {}
pruef("Wallet ohne Buchungen: gelöscht (nicht archiviert)", r.status_code == 200 and d.get("archiviert") is False and zm(Z_W1) is None and d.get("buchungen") == 0)
pruef("Standard rückt nach (ältestes aktives, per RPC)", d.get("neuer_standard") == Z_W2
      and ("rpc/zahlungsmittel_standard_setzen", {"p_id": Z_W2}) in RPC)
pruef("Wallet-Adresse bleibt in id_wallets", any(w["address"] == ADR1 for w in DB["id_wallets"]))

# 2) Konto mit 3 Buchungen → archiviert, Meldung „3 Buchungen“
r = c.delete("/admin/zahlungsmittel/eintrag", json={"id": Z_K})
d = r.get_json() or {}
pruef("Konto mit Buchungen: archiviert, Anzahl + Grund zurück", r.status_code == 200 and d.get("archiviert") is True and d.get("buchungen") == 3
      and d.get("grund") == "3 Buchungen" and zm(Z_K) and zm(Z_K)["aktiv"] is False)
pruef("Bankkonto und Buchungen bleiben", len(DB["bank_buchungen"]) == 3 and DB["bank_konten"])

# 3) Fremdschlüssel (Payout) → archiviert mit Grund, kein 502
r = c.delete("/admin/zahlungsmittel/eintrag", json={"id": Z_P})
d = r.get_json() or {}
pruef("Fremdschlüssel: archiviert statt Fehler, Grund genannt", r.status_code == 200 and d.get("archiviert") is True and d.get("grund") == "Payout verknüpft"
      and zm(Z_P)["aktiv"] is False)

# 4) Unbekannte ID → 404 mit Grund (Frontend zeigt ihn im Toast)
r = c.delete("/admin/zahlungsmittel/eintrag", json={"id": "aaaaaaaa-0000-0000-0000-0000000000ff"})
pruef("unbekanntes Zahlungsmittel → 404 mit Text", r.status_code == 404 and "nicht gefunden" in (r.get_json() or {}).get("error", ""))

# 5) Frontend: Ursache „Menü ging nie auf“ behoben, Löschen + Toast verdrahtet
html = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prophos.html"), encoding="utf-8").read()
pruef("Außen-Klick-Handler nutzt composedPath (nicht closest am ersetzten Knopf)",
      "ev.composedPath().some(el => el && el.id === 'zm-ids')" in html and "!ev.target.closest('#zm-ids')" not in html)
pruef("Menü heißt „Löschen“, Ergebnis/Fehler als Toast", "z.belegt ? 'Archivieren' : 'Löschen'" in html and "nicht gelöscht — " in html
      and "atToast(txt, d.archiviert ? 'warn' : 'ok')" in html)

# 6) Umbenennen per PATCH name (Wallet + Konto) — dieselbe Route wie das Inline-Feld
for i in (Z_W2, Z_K):
    r = c.patch("/admin/zahlungsmittel/eintrag", json={"id": i, "name": "  Neuer   Name  "})
    pruef(f"Umbenennen {zm(i)['art']}: Name normalisiert gespeichert", r.status_code == 200 and zm(i)["name"] == "Neuer Name")
r = c.patch("/admin/zahlungsmittel/eintrag", json={"id": Z_W2, "name": "  "})
pruef("Umbenennen leer → 400 mit Grund", r.status_code == 400 and "Name fehlt" in (r.get_json() or {}).get("error", ""))

# 7) Frontend: Umbenennen + Firmen-Chips in der Zeile
pruef("Menü hat „Umbenennen“, Feld außerhalb des Haupt-Knopfs, Enter/Esc", "data-zm-umb>Umbenennen</button>" in html
      and "${umb ? nameHtml : ''}${zmZeileFirmenHtml(z, uid)}" in html and "if(ev.key === 'Enter'){ ev.preventDefault(); zmUmbSpeichern(f) }" in html)
pruef("Firmen-Standard in der Zeile, eigener Block leer", "function zmZeileFirmenHtml(z, uid)" in html and "function zmFirmenHtml(" not in html
      and "$('zm-ids')?.addEventListener('change'" in html and "#adm-pane-zm .zm-zeile .zm-zeile-haupt{display:contents}" in html)

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
