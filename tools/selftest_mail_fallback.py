#!/usr/bin/env python3
"""Selbsttest Mail-Fallback (04.12.2026, Finn: „wenn keine E-Mail kommt … 24 bis 48 Stunden … geht Atlas eigenständig hin und holt sich ein eigenes Update …
wieder in diesen 24 Stunden“). Ohne Netz: app.ki_nachlauf_rechnen rein rechnend mit nachgebauten Konten/Aufträgen.
Aufruf:  python3 tools/selftest_mail_fallback.py"""
import contextlib
import io
import os
import sys
from datetime import datetime, timedelta, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
os.environ.setdefault("PROPHOS_FRONTEND", "1")
os.environ["SUPABASE_SERVICE_KEY"] = ""
with contextlib.redirect_stdout(io.StringIO()):
    import app  # noqa: E402

FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


J = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
ZIEL = J - timedelta(days=3)
AKT = J - timedelta(days=2, hours=12)   # aktiviert vor 60 h
KONTO = {"id": "k1", "user_id": "u1", "firm": "FTMO Futures", "account_type": "challenge", "external_id": "FTMO194158", "name": "50k FTMO194158 → Challenge",
         "ziel_erreicht_at": ZIEL.isoformat(), "review_notiz": None}
REGEL = {"firma": "FTMO Futures", "ereignis": "bestanden", "aktiv": True, "freigabe": "mail", "mail_hinweis": "Freigabe-Mail", "lesezeichen": "FTMO Futures",
         "schritte": "Agreement zeichnen.", "nummer_muster": r"FTMO\d{6}", "start": "atlas"}
START = {"id": "a1", "pc_id": "pc-x", "user_id": "u1", "account_id": "k1", "status": "fertig", "erstellt_at": (ZIEL + timedelta(hours=1)).isoformat(),
         "updated_at": AKT.isoformat(), "kontext": {"aufgabe": "funded_aktivieren", "account_id": "k1"}, "ergebnis": {}}


def rechnen(auftraege, jetzt=J, konto=KONTO, regel=REGEL, urteile=()):
    d = {"konten": [konto], "auftraege": list(auftraege), "regeln": [regel], "ext_alle": {"u1": {}}, "mails": [], "urteile": list(urteile),
         "namen": {}, "gruppe": {}, "gruppen_name": {}, "pc_der_id": {"u1": "pc-x"}}
    return app.ki_nachlauf_rechnen(d, jetzt)


def fb(out):
    return [s for s in out if s["art"] == "lesen" and s["zeile"]["kontext"].get("aufgabe") == "mail_fallback"]


w0 = app.ki_ablauf_warte_min("k1", "fallback0", 1440, 2880)
check(1440 <= w0 <= 2880, f"Wartezeit Runde 1 gestreut 24–48 h ({w0} min)")
o = rechnen([START], jetzt=AKT + timedelta(minutes=w0 - 5))
check(not fb(o) and any(s["art"] == "notiz" and "selbst nach" in s["text"] for s in o), "vor Ablauf: kein Fallback, Notiz nennt den Zeitpunkt")
o = rechnen([START], jetzt=AKT + timedelta(minutes=w0 + 1))
f = fb(o)
check(len(f) == 1 and f[0]["zeile"]["pc_id"] == "pc-x" and f[0]["zeile"]["kontext"]["runde"] == 1 and "STAND NACHSEHEN" in f[0]["zeile"]["auftrag"],
      "nach 24–48 h ohne Mail: genau ein Auftrag mail_fallback, Runde 1, am PC der Aktivierung")
offen = dict(f[0]["zeile"], id="f1", erstellt_at=(AKT + timedelta(minutes=w0 + 1)).isoformat(), updated_at=(AKT + timedelta(minutes=w0 + 2)).isoformat())
o = rechnen([START, offen], jetzt=AKT + timedelta(minutes=w0 + 3))
check(not fb(o) and any(s["art"] == "notiz" and "gerade selbst nach" in s["text"] for s in o), "Fallback läuft: kein zweiter, Notiz „Atlas sieht gerade selbst nach“")
fertig1 = dict(offen, status="fertig", ergebnis={"bericht": "noch unter Prüfung"})
t1 = AKT + timedelta(minutes=w0 + 2)
w1 = app.ki_ablauf_warte_min("k1", "fallback1", 1440, 2880)
o = rechnen([START, fertig1], jetzt=t1 + timedelta(minutes=w1 - 5))
check(not fb(o), "Runde 1 ohne Ergebnis: nächste Runde erst nach weiteren 24–48 h")
o = rechnen([START, fertig1], jetzt=t1 + timedelta(minutes=w1 + 1))
check(len(fb(o)) == 1 and fb(o)[0]["zeile"]["kontext"]["runde"] == 2, "danach Runde 2 (wiederholt sich)")
mit = dict(fertig1, ergebnis={"konto_neu_voll": "FTMO555666"})
o = rechnen([START, mit], jetzt=t1 + timedelta(minutes=10))
check(any(s["art"] == "anlegen" and s["nummer"] == "FTMO555666" for s in o) and not fb(o), "Fallback meldet neue Nummer → Nachfolger anlegen, kein weiterer Fallback")
o = rechnen([START], jetzt=AKT + timedelta(minutes=w0 + 1), urteile=[{"account_id": "k1", "freigabe": True, "mail_datum": (AKT + timedelta(hours=1)).isoformat()}])
check(not fb(o), "Freigabe-Mail ist da → kein Fallback (Mail bleibt der Trigger)")
o = rechnen([START], jetzt=AKT + timedelta(days=11))
check(not fb(o), "nach KI_NACHLAUF_MAIL_TAGE kein Fallback mehr")
# Start per Mail (Tradeify CFD): ohne „Phase 2 Started“-Mail liest der Fallback ein frisches Konto
RT = {"firma": "Tradeify CFD", "ereignis": "bestanden", "aktiv": True, "freigabe": "mail", "mail_hinweis": "Phase 2", "lesezeichen": "Overview",
      "schritte": "", "nummer_muster": r"^\d{6,8}$", "start": "mail", "nur_typ": ["phase1"]}
KT = dict(KONTO, firm="Tradeify CFD", account_type="phase1", external_id="1227796", ziel_erreicht_at=(J - timedelta(days=2, hours=12)).isoformat())
w = app.ki_ablauf_warte_min("k1", "fallback0", 1440, 2880)
o = rechnen([], jetzt=J - timedelta(days=2, hours=12, minutes=30) + timedelta(minutes=w + 1), konto=KT, regel=RT)
f = fb(o)
check(len(f) == 1 and f[0]["zeile"]["kontext"].get("zugang_lesen") is True and "frisches Phase 2-Konto" in f[0]["zeile"]["auftrag"],
      "Start per Mail ohne Mail: Fallback sucht das frische Phase-2-Konto mit Zugangsdaten")
print()
# „Jetzt Update" + nächste Aktion (Finn 04.12.2026): vor Ablauf nennt die Kette den Fallback-Zeitpunkt; mit zwang = Konto sofort ein mail_fallback
o = rechnen([START], jetzt=AKT + timedelta(hours=1))
nx = [s for s in o if s["art"] == "naechste"]
check(len(nx) == 1 and nx[0]["at"] == (AKT + timedelta(minutes=w0)).isoformat() and not nx[0]["laeuft"], "nächste Aktion = Mail-Fallback zum gewürfelten Zeitpunkt")
d_ = {"konten": [KONTO], "auftraege": [START], "regeln": [REGEL], "ext_alle": {"u1": {}}, "mails": [], "urteile": [], "namen": {}, "gruppe": {},
      "gruppen_name": {}, "pc_der_id": {"u1": "pc-x"}, "zwang": "k1"}
f = fb(app.ki_nachlauf_rechnen(d_, AKT + timedelta(hours=1)))
check(len(f) == 1 and f[0]["zeile"]["kontext"]["runde"] == 1, "Jetzt Update: sofort ein mail_fallback trotz Wartezeit")
f = fb(app.ki_nachlauf_rechnen(dict(d_, zwang="anderes"), AKT + timedelta(hours=1)))
check(not f, "Jetzt Update für ein anderes Konto: hier nichts")

print(f"{len(FEHLER)} ROT" + (": " + " | ".join(FEHLER) if FEHLER else " — alles grün"))
sys.exit(1 if FEHLER else 0)
