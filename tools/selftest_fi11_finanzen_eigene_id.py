"""Selbsttest FI11 (30.11.2026): Zahlungsmittel der eingeloggten ID unter dem Haupt-Menüpunkt „Finanzen“ — GET /admin/zahlungsmittel?user_id=.
Prüft ohne Netz (gefälschtes Supabase + Gate wie selftest_fi9_stand): Admin sieht genau diese ID bearbeitbar (ihre Gruppe, auch Emin-ID), Verwalter nur
IDs seiner Gruppe, Kunden-Login nur die EIGENE ID und nur lesend (nur_lesen, ohne „frei“-Auswahl), fremde ID ohne Gate → 403, ohne Login → 401,
Schreib-Route bleibt für den Kunden zu; ohne user_id unverändert (Gruppe). Dazu Quelltext-Prüfungen im Frontend (Haken, Nur-Lesen-Wache).

Aufruf: python3 tools/selftest_fi11_finanzen_eigene_id.py   → „ALLES GRÜN“ oder Exit 1. Nur erfundene Beispieldaten."""
import os
import re
import sys
import warnings

warnings.filterwarnings("ignore")
HIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HIER)

from flask import Flask, g, jsonify  # noqa: E402

import kapital_app as K  # noqa: E402
import bank_app as BA  # noqa: E402
import zahlungsmittel_app as ZM  # noqa: E402

fehler = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        fehler.append(name)


U, U3, U2, Z1, Z3, Z2 = ("aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000003", "aaaaaaaa-0000-0000-0000-000000000002",
                         "aaaaaaaa-0000-0000-0000-0000000000a1", "aaaaaaaa-0000-0000-0000-0000000000a3", "aaaaaaaa-0000-0000-0000-0000000000a2")
DB = {
    "id_gruppen": [{"id": "g-ht", "name": "HT", "verwalter_user_id": None}, {"id": "g-em", "name": "Emin", "verwalter_user_id": "x"}],
    "id_gruppe_mitglied": [{"user_id": U, "gruppe_id": "g-ht"}, {"user_id": U3, "gruppe_id": "g-ht"}, {"user_id": U2, "gruppe_id": "g-em"}],
    "zahlungsmittel": [{"id": Z1, "user_id": U, "name": "Testbank", "waehrung": "EUR", "aktiv": True, "standard": True},
                       {"id": Z3, "user_id": U3, "name": "Nachbar", "waehrung": "EUR", "aktiv": True, "standard": True},
                       {"id": Z2, "user_id": U2, "name": "Emin-Konto", "waehrung": "EUR", "aktiv": True, "standard": True}],
    "bank_konten": [{"id": "kk-frei", "user_id": U, "bank": "Zweitbank", "zweck": "Rest", "waehrung": "EUR", "aktiv": True}],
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
    return [dict(r) for r in out]   # Kopien wie echtes Supabase (die Route darf Felder aus der Antwort nehmen)


K._sb = lambda m, t, p=None, body=None, prefer=None, timeout=15: _filter(DB.get(t, []), p) if m == "GET" else []
ROLLE = {"login": U, "art": "admin", "erlaubt": None}


def f_gate():
    if not ROLLE["login"]:
        return None, (jsonify({"ok": False, "error": "Login fehlt"}), 401)
    g.kapital_uid = ROLLE["login"]
    if ROLLE["art"] == "kunde":
        return None, (jsonify({"ok": False, "error": "Nur für Admins oder den Verwalter der Gruppe"}), 403)
    return ROLLE["erlaubt"], None


K._gate = f_gate
K._admin_uid = lambda: "tester"
app = Flask("t")
BA.registrieren(app, {"_sb_all": lambda t, p: _filter(DB.get(t, []), p), "sb_insert": lambda t, b: b, "sb_update": lambda t, p, b: [b],
                      "_auth_liste_anfrage": lambda: None, "SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "k", "_SB_SESSION": None})
c = app.test_client()


def ids(d):
    return sorted(str(z["id"]) for z in (d or {}).get("zahlungsmittel") or [])


print("1) Route GET /admin/zahlungsmittel?user_id=")
r = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U}"); d = r.get_json()
pruef("Admin, eigene ID: nur ihre Zahlungsmittel, bearbeitbar, mit „frei“-Auswahl",
      r.status_code == 200 and ids(d) == [Z1] and d["nur_lesen"] is False and d["gruppe"]["id"] == "g-ht" and U in (d.get("frei") or {}))
r = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U2}"); d = r.get_json()
pruef("Admin per ID-Umschalter auf einer Emin-ID: deren Gruppe, nur diese ID", r.status_code == 200 and ids(d) == [Z2] and d["gruppe"]["id"] == "g-em")
ROLLE.update(art="admin", erlaubt={"g-em"}, login=U2)
r = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U2}")
pruef("Verwalter Emin: ID seiner Gruppe → 200", r.status_code == 200 and ids(r.get_json()) == [Z2])
r = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U}")
pruef("Verwalter Emin: HT-ID → 403, keine Daten", r.status_code == 403 and "zahlungsmittel" not in (r.get_json() or {}))
ROLLE.update(art="admin", erlaubt={"g-em"}, login=U)
r = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U}"); d = r.get_json() or {}
pruef("Verwalter, eigene ID außerhalb seiner Gruppe → eigene lesend statt 403", r.status_code == 200 and ids(d) == [Z1] and d.get("nur_lesen") is True)
ROLLE.update(art="kunde", erlaubt=None, login=U)
r = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U}"); d = r.get_json()
pruef("Kunden-Login, eigene ID: nur eigene, nur_lesen, keine „frei“-Auswahl, keine Gruppenliste",
      r.status_code == 200 and ids(d) == [Z1] and d["nur_lesen"] is True and not d.get("frei") and d.get("gruppen") == [])
DB["zahlungsmittel"][0]["notiz"] = "intern: Admin-Hinweis"
DB["zahlungsmittel_stand"] = [{"id": "st1", "zahlungsmittel_id": Z1, "betrag": 500, "waehrung": "EUR", "stichtag": "2026-11-28",
                               "notiz": "laut Kunde · Screenshot", "gesetzt_von": "tester", "created_at": "2026-11-28T10:00:00Z"}]
d = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U}").get_json()
z1 = d["zahlungsmittel"][0]
pruef("Kunden-Login: keine Admin-Notiz (Stand, Verlauf, Zahlungsmittel), kein gesetzt_von — Betrag/Stichtag bleiben",
      "notiz" not in z1 and z1["stand"] and "notiz" not in z1["stand"] and all("notiz" not in s and "gesetzt_von" not in s for s in z1["staende"])
      and z1["stand"]["betrag"] == 500 and z1["stand_saldo"] is not None)
ROLLE.update(art="admin")
d = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U}").get_json()
pruef("Admin sieht die Notizen weiter", d["zahlungsmittel"][0].get("notiz") == "intern: Admin-Hinweis" and d["zahlungsmittel"][0]["stand"].get("notiz") == "laut Kunde · Screenshot")
ROLLE.update(art="kunde")
DB["zahlungsmittel_stand"] = []
DB["zahlungsmittel"][0].pop("notiz")
r = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U3}")
pruef("Kunden-Login, fremde ID (gleiche Gruppe) → 403", r.status_code == 403 and "zahlungsmittel" not in (r.get_json() or {}))
r = c.get("/admin/zahlungsmittel?ansicht=admin")
pruef("Kunden-Login ohne user_id (Gruppen-Sicht) → 403 wie bisher", r.status_code == 403)
r = c.post("/admin/zahlungsmittel/stand", json={"zahlungsmittel_id": Z1, "betrag": "1", "stichtag": "2026-11-25"})
pruef("Kunden-Login: Schreib-Route bleibt zu (403)", r.status_code == 403)
ROLLE.update(login="")
r = c.get(f"/admin/zahlungsmittel?ansicht=admin&user_id={U}")
pruef("ohne Login → 401", r.status_code == 401)
ROLLE.update(art="admin", erlaubt=None, login=U)
d = c.get("/admin/zahlungsmittel?gruppe=g-ht").get_json()
pruef("ohne user_id unverändert: ganze Gruppe HT", ids(d) == sorted([Z1, Z3]) and d["nur_lesen"] is False and d["gruppe"]["id"] == "g-ht")

AUS = sorted(K.KAPITAL_OHNE_CHIP)[0]
DB["id_gruppe_mitglied"].append({"user_id": AUS, "gruppe_id": "g-ht"})
d = c.get("/admin/zahlungsmittel?gruppe=g-ht").get_json()
pruef("Zusatz: archivierte ID nicht in personen, ids_aus mitgeliefert",
      AUS not in [p["user_id"] for p in d["personen"]] and AUS in d.get("ids_aus", []) and U in [p["user_id"] for p in d["personen"]])

print("2) Frontend (Quelltext)")
html = open(os.path.join(HIER, "prophos.html"), encoding="utf-8").read()
pruef("Host #fin-zm-host in der Finanzen-Seite (data-view payouts)",
      html.index('id="fin-zm-host"') > html.index('data-view="payouts"') and html.index('id="fin-zm-host"') < html.index('id="fin-settle-card"'))
pruef("switchView öffnet/schließt den Block", "if(name === 'payouts') window._finZmOeffnen?.(); else window._finZmSchliessen?.()" in html)
pruef("zmLaden fragt auf der Finanzen-Seite nur die eingeloggte ID ab", "'/admin/zahlungsmittel?ansicht=admin&user_id=' + encodeURIComponent(zmDetail)" in html)
pruef("Nur-Lesen-Wache in zmKlick (nur Aufklappen)", "if(zmFinAn && (zmFinRo || !zmDaten) && !('zmAuf' in t.dataset)) return" in html)
pruef("Gegenblick: Admin-Sprung in die View „kasse“, Finanzen-Block vor dem Reiter, Generationsmarke",
      "switchView || switchView)('kasse')" in html and html.index("if(_zmFin){ finZmRender(); return }") < html.index("if(_zmTab){ zmTabRender(); return }")
      and "if(gen !== zmGen){ zmNochmal = true; return }" in html)
pruef("Nur-Lesen blendet Bearbeiten aus (CSS)", re.search(r"#adm-pane-zm\.zm-nurlesen :is\([^)]*\.zm-akt[^)]*#zm-neu", html) is not None)

pruef("Zusatz: inaktive Bankkonten zählen nicht, mit Ständen nur über aktives Konto-Zahlungsmittel",
      "if(k.aktiv === false) continue" in html and "if(zmStand && (!z || z.aktiv === false)) continue" in html and "erst als Zahlungsmittel anlegen" not in html)
pruef("Zusatz: archivierte IDs nur ohne Inhalt ausgeblendet", "if(g && !g.nWal && !g.nKto && !g.bankDa && !g.nFehlt) map.delete(String(u))" in html)

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
