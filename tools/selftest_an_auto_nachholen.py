"""Selbsttest AUTO-NACHHOLEN (14.12.2026): an_kandidat — wer wird vom Backend nachgeholt, wer nie."""
import os, sys, re
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
src = open(os.path.join(os.path.dirname(__file__), "..", "app.py"), encoding="utf-8").read()
i = src.index("AN_TAKT_S, AN_MAX"); j = src.index("def an_tick(")
k = src.index("def _ap_iso_ts(v):"); l = src.index("def ap_blow_auto_pruefen")
ns = {"re": re, "datetime": datetime, "timezone": timezone, "timedelta": timedelta}
exec(src[k:l] + src[i:j], ns)
K = ns["an_kandidat"]
J = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)
iso = lambda m: (J - timedelta(minutes=m)).isoformat()
fehl = 0
def pr(name, p, soll):
    global fehl
    ok, g = K(p, J)
    if ok != soll:
        fehl += 1
    print(("OK   " if ok == soll else "FEHL ") + name + " → " + str(ok) + " (" + g + ")")
rot = lambda **kw: {"start_fehler": dict({"status": "rot", "unklar": False, "at": iso(40), "schritt": "konto", "msg": "Nichts platziert · Tradovate-Login nicht geschafft"}, **kw)}
pr("nie geclaimt, 30 min drüber", {"start_um": iso(30)}, True)
pr("nie geclaimt, erst 5 min drüber", {"start_um": iso(5)}, False)
pr("ohne Startzeit (Hand-Start)", {"start_um": None}, False)
pr("Fehlstart rot, nichts gesendet, 40 min alt", {"start_um": iso(60), "start_um_gestartet_at": iso(59), "mt5_baseline": rot()}, True)
pr("Fehlstart frisch (10 min)", {"start_um": iso(20), "start_um_gestartet_at": iso(19), "mt5_baseline": rot(at=iso(10))}, False)
pr("Fehlstart UNKLAR", {"start_um": iso(60), "start_um_gestartet_at": iso(59), "mt5_baseline": rot(unklar=True)}, False)
pr("geclaimt ohne start_fehler", {"start_um": iso(60), "start_um_gestartet_at": iso(59)}, False)
pr("Gegenrichtung aufgegeben (verbrauch)", {"start_um": iso(120), "start_um_gestartet_at": iso(30), "start_claim_art": "verbrauch",
   "mt5_baseline": rot(schritt="riegel_aufgegeben", msg="[Verbund] Gegenrichtung noch offen — nicht gestartet")}, True)
pr("Konto deaktiviert", {"start_um": iso(60), "start_um_gestartet_at": iso(59), "mt5_baseline": rot(msg="Failed to login: No active accounts found")}, False)
pr("Handel gesperrt", {"start_um": iso(60), "start_um_gestartet_at": iso(59), "mt5_baseline": rot(msg="Handel am Konto gesperrt (account_info.trade_allowed = False)")}, False)
pr("Winning-Day-Farmer", {"start_um": iso(30), "notes": "Winning-Day-Farmer · Tag 2"}, False)
pr("winning_day true", {"start_um": iso(30), "winning_day": True}, False)
pr("Polar", {"start_um": iso(30), "route": "polar"}, False)
pr("Funded-CFD-Echo", {"start_um": iso(30), "mt5_baseline": {"funded_plan": {"art": "cfd"}}}, False)
pr("schon 5× nachgeholt", {"start_um": iso(30), "mt5_baseline": {"auto_nachholen": {"n": 5, "at": iso(90)}}}, False)
pr("letztes Nachholen vor 10 min", {"start_um": iso(30), "mt5_baseline": {"auto_nachholen": {"n": 1, "at": iso(10)}}}, False)
pr("letztes Nachholen vor 45 min", {"start_um": iso(30), "mt5_baseline": {"auto_nachholen": {"n": 1, "at": iso(45)}}}, True)
pr("Tagesfenster zu", {"start_um": iso(30), "mt5_baseline": {"auto_nachholen": {"ende": True}}}, False)
# HÖCHSTENS 3 START-VERSUCHE (29.12.2026): PC-Tab und Railway zusammen
cl = {"start_um": iso(120), "start_um_gestartet_at": iso(59)}
pr("1. Start rot (versuche 0)", dict(cl, mt5_baseline=rot()), True)
pr("2. Start rot (versuche 1)", dict(cl, mt5_baseline=rot(versuche=1)), True)
pr("3. Start rot (versuche 2) → liegen lassen", dict(cl, mt5_baseline=rot(versuche=2)), False)
pr("versuche 2, davon 1 Windows-Abfrage", dict(cl, mt5_baseline=rot(versuche=2, uac_n=1)), True)
pr("versuche 3, davon 2 ohne Lauf nachgeholt", dict(cl, mt5_baseline=dict(rot(versuche=3), auto_nachholen={"n": 2, "leer_n": 2, "at": iso(90)})), True)
pr("versuche 4, davon 2 ohne Lauf → 3 Starts", dict(cl, mt5_baseline=dict(rot(versuche=4), auto_nachholen={"n": 2, "leer_n": 2, "at": iso(90)})), False)
pr("Sperre vor dem Klick zählt nicht (big_trade_nah, versuche 4)", dict(cl, mt5_baseline=rot(versuche=4, schritt="big_trade_nah", msg="Puls bleibt im Konto, nichts gesendet")), True)
pr("nie geclaimt bleibt bei AN_MAX (versuche 3)", {"start_um": iso(30), "mt5_baseline": {"start_fehler": {"versuche": 3}}}, True)
print("ALLES OK" if not fehl else f"{fehl} FEHLER")
sys.exit(1 if fehl else 0)
