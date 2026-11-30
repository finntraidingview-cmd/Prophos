#!/usr/bin/env python3
"""Selbsttest SCHLIESSEN AUF DEM PC + KONTO FEST (Finn 02.11.2026 ~19:10 „Zurück zu den Basics“, /goal Master-Exit → Fusion zu ≤ 1 s, egal ob der Prophos-Tab
lädt, fehlt oder gedrosselt ist). Panel: scharf_setzen / scharf_entscheid / _scharf_runde (Reader-Stand → close-Auftrag an den Copier), konto_fest_sperre;
order_bot: kein Puls-Chrome-Neustart bei kein_neustart. Fälle: Normalfall ≤ 1 s, Simon (Tab weg, nur Datei + Reader), Konto nicht sicher, Kontowechsel,
blind/alt, nie gesehen, altes Userscript, Kontowechsel-Versuch bei offenem Trade wartet. Ohne Netz. Aufruf: python3 tools/selftest_schliessen_am_pc.py"""
import ast
import json
import os
import random
import re
import sys
import tempfile
import threading
import types

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(W, "mt5-copier", "panel.py"), encoding="utf-8").read()
BOT = open(os.path.join(W, "mt5-copier", "order_bot.py"), encoding="utf-8").read()
HTML = open(os.path.join(W, "prophos.html"), encoding="utf-8").read()
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


tmp = tempfile.mkdtemp()
IDLE = [1e9]   # Sekunden ohne Eingabe am PC (Attrappe für _win_leerlauf_s)
uhr = [10000.0]
ns = {"os": os, "re": re, "json": json, "random": random, "threading": threading, "HERE": tmp, "datetime": __import__("datetime").datetime, "time": types.SimpleNamespace(time=lambda: uhr[0], sleep=lambda s: None),
      "HEDGE_SOLO_LOCK": threading.Lock(), "print": lambda *a, **k: None, "_win_leerlauf_s": lambda: IDLE[0]}
for n in ast.parse(SRC).body:
    if isinstance(n, ast.FunctionDef) and n.name == "read_json":
        exec(ast.get_source_segment(SRC, n), ns)
i = SRC.index("SCHARF_PFAD = os.path.join(HERE")
j = SRC.index("_TAB_PULS_OEFFNEN_CODE = (")
exec(SRC[i:j], ns)
ID = "FTDFYSLX150811161322"
NB = [ID, "FTDFYSLX150811161399", "FTDFYSLX150811169999", "APEX6416990000045"]   # …161399 beginnt wie ID: gekürzt mehrdeutig


def stand(konto=ID, pos=None, ok=True, alter=0.05, ts=None, version="0.10.9", blind=False, tab="puls-mvz4o89y50p23m", leer=True, exit=False, fill_konto=None):
    """exit=True: Exit-Fill der Gegenseite (buy 1 MNQ, Master war sell 1) im selben Konto, 0,05 s alt — seit 03.11.2026 der einzige Beweis für den Panel-Close."""
    return {"an": True, "konto": konto, "positionen": pos if pos is not None else [], "positionen_ok": ok, "alter_s": alter, "blind": blind,
            "positionen_ts": ts if ts is not None else uhr[0] * 1000, "script_version": version, "positionen_tab": tab, "leer_beweis": leer,
            "fills": [{"tab_id": "puls-mvz4o89y50p23m", "seite": "buy", "menge": 1, "preis": 28100.0, "at": (uhr[0] - 0.05) * 1000, "symbol": "MNQZ6",
                       "konto": fill_konto if fill_konto is not None else konto, "art": "market"}] if exit else []}


READER = {"tabs": [{"tab_id": "puls-mvz4o89y50p23m", "rolle": "broker", "version": "0.10.9"}]}


POS = [{"symbol": "MNQZ6", "wurzel": "MNQ", "richtung": "sell", "menge_zahl": 1, "pnl": None}]


def frisch_scharf(ticket=111, ext=ID, nb=NB):
    if os.path.exists(ns["SCHARF_PFAD"]):
        os.remove(ns["SCHARF_PFAD"])
    for f in ("hedge_solo_auftrag.json", "hedge_solo_ergebnis.json"):
        p = os.path.join(tmp, f)
        if os.path.exists(p):
            os.remove(p)
    return ns["scharf_setzen"]({"ext_id": ext, "wurzel": "MNQ", "nachbarn": nb, "richtung": "sell", "menge": 1}, "plan-88b28130", ticket, READER)


def auftraege():
    return [a for a in (ns["read_json"](os.path.join(tmp, "hedge_solo_auftrag.json"), []) or []) if a.get("aktion") == "close"]


def lauf(folge, takt=0.1):
    """folge = Liste von Stand-Erzeugern (je Runde frisch, eigener positionen_ts); je Stand eine Runde, dann takt Sekunden weiter
    → Zeitpunkt des ersten Close-Auftrags oder None."""
    for mach in folge:
        n = ns["_scharf_runde"](mach(), uhr[0])
        if n:
            return uhr[0]
        uhr[0] += takt if takt is not None else ns["scharf_takt"](ns["scharf_laden"]())
    return None


# 1) Normalfall: Position gesehen, dann flach → Close ≤ 1 s nach der ersten flachen Lesung
check(frisch_scharf(), "Hedge-Open mit Feld scharf → gemerkt (Datei)")
uhr[0] += 5
lauf([lambda: stand(pos=POS)] * 3)
t_flach = uhr[0]
t_zu = lauf([lambda: stand(exit=True)] * 15)
check(t_zu is not None and t_zu - t_flach <= 1.0, f"Normalfall: Close {t_zu - t_flach:.2f} s nach der ersten flachen Lesung (≤ 1 s)" if t_zu else "Normalfall: Close")
a = auftraege()
check(len(a) == 1 and a[0]["ticket"] == 111 and a[0]["grund"] == "master_ende_panel", "genau ein close-Auftrag an den Copier (hedge_solo_auftrag.json)")
# Quittung → gelöst
json.dump({a[0]["cmd_id"]: {"ok": True, "ticket": 111}}, open(os.path.join(tmp, "hedge_solo_ergebnis.json"), "w"))
ns["_scharf_runde"](stand(exit=True), uhr[0])
check(ns["scharf_laden"]() == [], "Copier quittiert ok → Eintrag gelöst")

# 2) SIMON: Prophos-Tab weg — es braucht nur Datei + Reader (kein Tab-Aufruf im Weg)
frisch_scharf(222)
uhr[0] += 5
w = SRC[SRC.index("def _scharf_runde("):SRC.index("def _scharf_wache():")]
check("mtcApi" not in w and "tradePlans" not in w, "Schließ-Weg ohne Prophos-Tab: nur hedge_scharf.json + Reader-Stand + Copier-Datei")
lauf([lambda: stand(pos=POS)] * 2)
check(lauf([lambda: stand(exit=True)] * 10) is not None, "Simon-Fall: Tab weg, Reader sieht Position weg → Fusion-Close vom Panel")

# 3) Konto nicht sicher: gekürzt und mehrdeutig (zwei Konten derselben ID beginnen gleich) → nie
frisch_scharf(333)
uhr[0] += 5
kurz = "FTDFYSLX1508111613… 149,969.50 USD"
lauf([lambda: stand(konto=kurz, pos=POS)] * 2)
check(lauf([lambda: stand(konto=kurz, exit=True)] * 20) is None, "gekürzter Kontotext passt auf zwei Konten der ID → nie schließen (Tab-Weg bleibt)")
frisch_scharf(334, nb=[ID, "APEX6416990000045"])
uhr[0] += 5
lauf([lambda: stand(konto=kurz, pos=POS)] * 2)
check(lauf([lambda: stand(konto=kurz, exit=True)] * 10) is None, "S9 zu 9e4f53e8: Fill nur mit gekürztem Kontotext → nie")
check(lauf([lambda: stand(konto=kurz, exit=True, fill_konto=ID)] * 10) is not None, "gekürzt, aber unter den Konten der ID eindeutig → schließt")

# 4) Kontowechsel: Position im Konto gesehen, dann anderes Konto flach → nie; zurück ins Konto → muss neu gesehen werden
frisch_scharf(444)
uhr[0] += 5
lauf([lambda: stand(pos=POS)] * 2)
check(lauf([lambda: stand(konto="FTDFYSLX150811169999", exit=True)] * 10) is None, "anderes Konto flach → nie schließen")
check(lauf([lambda: stand(exit=True)] * 10) is None, "zurück im Konto, aber Position seit dem Wechsel nicht neu gesehen → nie")

# 5) blind / alt / altes Userscript / nie gesehen
frisch_scharf(555)
uhr[0] += 5
lauf([lambda: stand(pos=POS)] * 2)
check(lauf([lambda: stand(ok=False, exit=True)] * 10 + [lambda: stand(alter=3.0, exit=True)] * 10 + [lambda: stand(blind=True, exit=True)] * 10) is None, "blind, alter Stand → nie schließen")
frisch_scharf(556)
uhr[0] += 5
lauf([lambda: stand(pos=POS, version="0.10.7")] * 2)
check(lauf([lambda: stand(version="0.10.7", exit=True)] * 10) is None, "Userscript älter als 0.10.8 → nie (bestehender Weg)")
frisch_scharf(557)
uhr[0] += 5
check(lauf([lambda: stand(exit=True)] * 20) is None, "Position im Konto nie gesehen → nie schließen")
# 6) Hedge jünger als 3 s
frisch_scharf(558)
lauf([lambda: stand(pos=POS)])
check(lauf([lambda: stand(exit=True)] * 10) is None, "Hedge jünger als 3 s → wartet")
# 7) keine Quittung → nach 2 s erneut
frisch_scharf(559)
uhr[0] += 5
lauf([lambda: stand(pos=POS)] * 2)
lauf([lambda: stand(exit=True)] * 10)
uhr[0] += 2.1
ns["_scharf_runde"](stand(exit=True), uhr[0])
check(len(auftraege()) == 2, "ohne Quittung nach 2 s ein zweiter close-Auftrag (Copier antwortet schon_zu, wenn zu)")

# APEX gekürzt (Chris pc-c19p2l a6f5c630 …0007, 02.11.2026 19:20): Reader „PAAPEX668794000000“ passt auf 7 Konten der ID → nur mit Puls-Beleg
APX = ["PAAPEX668794000000" + str(i) for i in range(1, 8)]
def apex_lauf(beleg_res):
    if os.path.exists(ns["SCHARF_PFAD"]):
        os.remove(ns["SCHARF_PFAD"])
    ns["scharf_setzen"]({"ext_id": "PAAPEX6687940000007", "wurzel": "MNQ", "nachbarn": APX, "richtung": "sell", "menge": 1}, "a6f5c630", 900, READER)
    ns["puls_beleg_merken"](beleg_res)
    uhr[0] += 5
    lauf([lambda: stand(konto="PAAPEX668794000000", pos=POS)] * 2)
    t0 = uhr[0]
    t = lauf([lambda: stand(konto="PAAPEX668794000000", exit=True, fill_konto="PAAPEX6687940000007")] * 15)
    return None if t is None else t - t0
d = apex_lauf({"ok": True, "konto_aktiv": "PAAPEX6687940000007"})
check(d is not None and d <= 1.0, f"Apex gekürzt + Puls-Beleg „…0007“ (letzter Lauf bewiesen) → Close {d:.2f} s nach der ersten flachen Lesung" if d is not None else "Apex mit Beleg → Close")
check(apex_lauf({"ok": True, "konto_aktiv": "PAAPEX6687940000005"}) is None, "Beleg auf ein anderes Apex-Konto → nie schließen")
check(apex_lauf({"ok": True, "konto_aktiv": "PAAPEX668794000000…"}) is None and apex_lauf({"ok": False, "konto_aktiv": "PAAPEX6687940000007"}) is None,
      "Beleg nur gekürzt bzw. Lauf nicht ok → leer → nie")
check(apex_lauf({}) is None, "danach ein TradingView-Lauf ohne Beleg (Konto unbekannt) → nie")
# S9: Beleg nur ohne Eingabe am PC seit dem Beleg
IDLE[0] = 2.0
d2 = apex_lauf({"ok": True, "konto_aktiv": "PAAPEX6687940000007"})
check(d2 is None, "Eingabe am PC nach dem Beleg (Hand/Parsec) → Beleg ungültig → nie (Tab schließt)")
IDLE[0] = 1e9
G = ns["puls_beleg_gueltig"]
check(G(100.0, 110.0, 10.0) and not G(100.0, 110.0, 9.9) and not G(100.0, 110.0, None) and not G(0, 110.0, 50.0),
      "puls_beleg_gueltig: Ruhe seit dem Beleg → gültig; Eingabe danach / Leerlauf unbekannt / kein Beleg → ungültig")
check(SRC.count("puls_beleg_merken(res)   # PULS-BELEG") == 5, "Beleg nach jedem TV-Lauf: tv-konto, tv-lesen, tv-konten-liste, tv-close, tv-order")
# NACHHOLEN
k = SRC.index('if u.path == "/api/hedge-scharf":')
w = SRC[k:SRC.index('if u.path == "/api/hedge-solo":', k)]
check("scharf_copier_solo()" in w and "ticket not in offen" in w and '"schon": True' in w and "scharf_setzen(" in w,
      "Panel /api/hedge-scharf: nur mit offenem Ticket im Copier, schon scharf → nichts")
check("offen[ticket] != str(body.get(\"plan_id\") or \"\")[:8]" in w and '"code": "fremd"' in w, "Nachholen nur, wenn der Copier das Ticket diesem Plan zuordnet (plan8), sonst fremd")
check("async function hedgeScharfNachholen(_tp)" in HTML and "await hedgeScharfNachholen(_tp)" in HTML and "window.mtcApi('hedge-scharf'" in HTML,
      "Tab meldet offene TV-Hedges dieses PCs nach (einmal je Ticket, Fehler → 60 s)")

# S9: nur Puls-Chrome, Flach nur mit Leer-Beweis
frisch_scharf(700)
uhr[0] += 5
lauf([lambda: stand(pos=POS, tab="t1abc")] * 2)
check(lauf([lambda: stand(tab="t1abc", exit=True)] * 10) is None, "Reader-Tab im normalen Chrome (nicht „puls-“) → nie schließen")
lauf([lambda: stand(pos=POS)] * 2)
check(lauf([lambda: stand(leer=False, exit=True)] * 10) is None, "flach ohne Leer-Beweis (leer_beweis false) → nie, der Tab entscheidet")
check(lauf([lambda: stand(exit=True)] * 10) is not None, "flach mit Leer-Beweis + Exit-Fill → schließt")
# VORFALL MARC e72df7a0 (03.11.2026): flach ohne Exit-Fill (Konto-/Login-Wechsel, Tradovate-Abriss) → nie, auch nach langer Zeit
frisch_scharf(720)
uhr[0] += 5
lauf([lambda: stand(pos=POS)] * 2)
check(lauf([lambda: stand()] * 400) is None and not auftraege(), "Marc e72df7a0: flach ohne Exit-Fill, 40 s lang → nie schließen (der Tab entscheidet)")
check(lauf([lambda: stand(exit=True)] * 5) is not None, "kommt danach der passende Exit-Fill → schließt")
# S9-NACHSCHÄRFUNG zu 9e4f53e8 (03.11.2026)
frisch_scharf(730)
uhr[0] += 5
lauf([lambda: stand(pos=POS)] * 2)
check(lauf([lambda: dict(stand(exit=True), leer_beweis=None)] * 10) is None, "(a) Leer-Beweis fehlt (nicht True) → nie, auch mit Fill")
check(lauf([lambda: stand(exit=True, fill_konto="FTDFYSLX1508111613")] * 10) is None, "(b) Fill-Konto gekürzt → nie")
check(lauf([lambda: stand(exit=True, fill_konto="FTDFYSLX150811169999")] * 10) is None, "(b) Fill eines Nachbarkontos (volle Gegen-Order) → nie")
frisch_scharf(731, nb=[ID, "APEX6416990000045"])
uhr[0] += 5
lauf([lambda: stand(konto=ID + " 150,000.00 USD", pos=POS)] * 2)
check(lauf([lambda: stand(konto=ID + " 150,412.50 USD", exit=True, fill_konto=ID)] * 10) is not None, "(c) nur die Balance im Kontotext geändert → zählt als dasselbe Konto, schließt")
frisch_scharf(732, nb=[ID, "APEX6416990000045"])
uhr[0] += 5
lauf([lambda: stand(konto="FTDFYSLX1508111613… 149,969.50 USD", pos=POS)] * 2)
check(lauf([lambda: stand(konto=ID, exit=True, fill_konto=ID)] * 10) is None, "(c) Reader-Konto seit „Position da“ gewechselt (gekürzt → voll) → nie, muss neu gesehen werden")
K = ns["scharf_konto_kern"]
check(K("ftdfyslx150811161322 150,000.00 USD") == ID and K("") == "" and K(None) == "", "scharf_konto_kern: Kennung ohne Balance")
# S9: liegengebliebener Eintrag
frisch_scharf(701)
uhr[0] += 10
ns["_scharf_runde"](None, uhr[0], {999})
check(len(ns["scharf_laden"]()) == 1, "Ticket fehlt in der Copier-Liste, Hedge jünger als 30 s → bleibt")
uhr[0] += 25
ns["_scharf_runde"](None, uhr[0], {999})
check(ns["scharf_laden"]() == [], "Ticket nicht mehr offen im Copier (anders zugegangen) → gelöst")
frisch_scharf(702)
uhr[0] += 60
ns["_scharf_runde"](None, uhr[0], None)
check(len(ns["scharf_laden"]()) == 1, "Copier-Liste nicht prüfbar → nichts lösen")
uhr[0] += 3 * 3600
ns["_scharf_runde"](None, uhr[0], None)
check(ns["scharf_laden"]() == [] and ns["SCHARF_MAX_S"] == 3 * 3600, "Verfall nach 3 h (statt 12 h)")
# BIG TRADES ÜBER 3 H (Eingang 03.11.2026, b167a248 5,5 h / 8e1a558f 4,2 h: Eintrag lief nach 3 h ab, der Tab schloss 2–3 s nach dem Toast)
frisch_scharf(710)
for _ in range(4 * 60):                       # 4 h, der Copier meldet das Ticket jede Minute offen
    uhr[0] += 60
    ns["_scharf_runde"](None, uhr[0], {710})
e710 = (ns["scharf_laden"]() or [{}])[0]
check(e710.get("ticket") == 710 and ns["scharf_konto_fest"]() == [ID], "Big Trade 4 h, Copier meldet das Ticket offen → Eintrag bleibt scharf, „kein Neustart“ hält")
uhr[0] += 2
ns["_scharf_runde"](None, uhr[0], {710})
check(abs(float(ns["scharf_laden"]()[0].get("copier_offen_at") or 0) - (uhr[0] - 2)) < 1e-6, "Copier-Beleg höchstens 1×/min geschrieben")
lauf([lambda: stand(pos=POS)] * 2)
check(lauf([lambda: stand(exit=True)] * 10) is not None, "nach 4 h: Master weg mit Exit-Fill → Panel schließt (nicht mehr der Tab nach 1 s)")
frisch_scharf(711)
t711 = uhr[0]
for _ in range(4 * 60):
    uhr[0] += 60
    ns["_scharf_runde"](None, uhr[0], {711} if uhr[0] - t711 < 3.5 * 3600 else None)
check(ns["scharf_laden"]() == [], "Copier-Beleg nach 3 h älter als 2 min (Copier aus) → abgelaufen wie bisher")
frisch_scharf(712)
for _ in range(24):
    uhr[0] += 3600
    ns["_scharf_runde"](None, uhr[0], {712})
check(ns["scharf_laden"]() == [], "harte Grenze 23 h auch mit Copier-Beleg")
L = ns["scharf_lebt"]
check(L({"at": 0}, 3 * 3600 - 1) and not L({"at": 0}, 3 * 3600) and L({"at": 0, "copier_offen_at": 5 * 3600 - 100}, 5 * 3600)
      and not L({"at": 0, "copier_offen_at": 5 * 3600 - 130}, 5 * 3600) and not L({"at": 0, "copier_offen_at": 23 * 3600}, 23 * 3600), "scharf_lebt: Grenzen 3 h / 2 min / 23 h")
# S9: scharf nur mit Puls-Reader ≥ 0.10.8
if os.path.exists(ns["SCHARF_PFAD"]):
    os.remove(ns["SCHARF_PFAD"])
check(ns["scharf_setzen"]({"ext_id": ID, "wurzel": "MNQ"}, "p", 800, {"tabs": [{"tab_id": "puls-x", "version": "0.10.7"}]}) is False
      and ns["scharf_setzen"]({"ext_id": ID, "wurzel": "MNQ"}, "p", 801, {"tabs": [{"tab_id": "t-x", "version": "0.10.9"}]}) is False
      and ns["scharf_setzen"]({"ext_id": ID, "wurzel": "MNQ"}, "p", 802, None) is False, "kein Eintrag ohne Puls-Chrome-Reader ≥ 0.10.8 (alt, normales Chrome, Reader weg)")
check(ns["scharf_setzen"]({"ext_id": ID, "wurzel": "MNQ"}, "p", 803, READER) is True, "Puls-Reader 0.10.9 → Eintrag")

# LESE-SPERRE Market Opening (Finn-Korrektur 02.11.2026: kein „Konto fest bei offenem Trade“)
import calendar
def dubai(h, m):   # 02.11.2026 h:m Dubai → epoch
    return calendar.timegm((2026, 11, 2, h, m, 0)) - 4 * 3600
L = ns["lese_sperre_markt"]
check(L(dubai(18, 30))[0] and L(dubai(18, 39) + 59)[0], "18:30–18:39:59 Dubai gesperrt")
check(not L(dubai(18, 29) + 59)[0] and not L(dubai(18, 40))[0] and not L(dubai(17, 0))[0], "18:29:59, 18:40 und 17:00 frei (kein 17:00-Fenster)")
uhr[0] = dubai(18, 35)
r = json.loads(ns["_lese_sperre_antwort"]("ANDERES123456", "/api/tv-lesen"))
check(r["code"] == "puls_beschaeftigt" and r["retry_ok"] and r["lese_sperre"] and "Market Opening" in r["msg"], "Antwort wie ein laufender Lauf (puls_beschaeftigt, retry_ok) → der Aufrufer wartet")
uhr[0] = dubai(18, 45)
check(ns["_lese_sperre_antwort"]("X12345", "/api/tv-lesen") is None, "außerhalb des Fensters → frei")
frisch_scharf(650)
uhr[0] = dubai(18, 35)
check(ns["_lese_sperre_antwort"](ID, "/api/tv-lesen") is None and ns["_lese_sperre_antwort"]("ANDERES123456", "/api/tv-lesen") is not None,
      "18:35: Heimweg ins Konto des offenen Trades frei, ein anderes Konto wartet")
ns["scharf_loesen"](650, "test")
frisch_scharf(666)
uhr[0] = dubai(19, 0)
check(ns["_lese_sperre_antwort"]("ANDERES123456", "/api/tv-lesen") is None, "offener Trade allein sperrt keine Lesung mehr (Heim-Wache-Regel bleibt)")
check("konto_fest_sperre" not in SRC and "_konto_fest_antwort" not in SRC, "kein „Konto fest bei offenem Trade“ mehr im Panel")
for pfad in ("/api/tv-lesen", "/api/tv-konten-liste"):
    k = SRC.index(f'if u.path == "{pfad}":')
    check("_lese_sperre_antwort(konto, u.path)" in SRC[k:k + 2500], f"{pfad} prüft die Lese-Sperre vor dem Lauf")
k = SRC.index('if u.path == "/api/tv-close":')
check("_lese_sperre_antwort" not in SRC[k:SRC.index('if u.path == "/api/tv-order":')], "tv-close nie gesperrt, auch 18:30–18:40 (Schließen hat Vorrang)")
k = SRC.index('if u.path == "/api/tv-konto":')
check("_lese_sperre_antwort" not in SRC[k:SRC.index('if u.path == "/api/tsx-konto":')], "Trade-Starts (tv-konto) nicht betroffen")
check(SRC.count('cmd["kein_neustart"] = True') == 3, "bleibt: kein Puls-Chrome-Neustart bei offenem TV-Trade mit Hedge (tv-konto, tsx-konto, tsx-lesen)")

# order_bot: Neustart verboten
bns = {}
for n in ast.parse(BOT).body:
    if isinstance(n, ast.FunctionDef) and n.name in ("kein_neustart_grund",):
        exec(ast.get_source_segment(BOT, n), bns)
check(bns["kein_neustart_grund"]({"kein_neustart": True}) and bns["kein_neustart_grund"]({}) is None and bns["kein_neustart_grund"]("x") is None, "kein_neustart_grund")
w2 = BOT[BOT.index("def _puls_mit_neustart("):BOT.index("def _puls_mit_neustart(") + 5000]   # PF1: Vorab-Neustart-Block davor
check('if verboten and art != "nein":' in w2 and BOT.count("verboten=kein_neustart_grund(") == 2, "Neustart-Wrapper: verboten → kein Neustart (Orbit und Topstep)")
# Tab
check("scharf: scharfOpen" in HTML and "plan.route !== 'tvv2'" in HTML, "Tab schickt scharf nur bei TradingView-Trades (tvv2) mit dem Hedge-Open")
check('scharf_setzen(body.get("scharf"), auftrag.get("plan_id"), erg.get("ticket"), _rs)' in SRC and 'scharf_loesen(auftrag.get("ticket")' in SRC,
      "Panel: scharf nach der Open-Quittung, gelöst beim Close vom Tab")
check("threading.Thread(target=_scharf_wache, daemon=True).start()" in SRC, "Schließ-Wache startet mit dem Panel")
sp = open(os.path.join(tmp, "scharf_spur.log"), encoding="utf-8").read()
check("gemerkt" in sp and "CLOSE gesendet" in sp and "Fusion zu" in sp and "gelöst" in sp and "Lage · Konto nicht sicher" in sp and "Puls-Beleg" in sp,
      "Spur auf Platte (scharf_spur.log): gemerkt, Lage-Wechsel, Puls-Beleg, CLOSE gesendet, Fusion zu, gelöst")
n_zeilen = len(sp.splitlines())
check(0 < n_zeilen < 600, f"Spur nur bei Wechseln, kein Takt-Spam ({n_zeilen} Zeilen für den ganzen Test)")
# S9: Spur anhängen, gedrosselt, gekürzt
for f in (ns["SCHARF_SPUR_PFAD"],):
    os.remove(f)
ns["_SCHARF_SPUR_LETZT"].clear()
for k in range(30):   # Grund flackert 30× in 3 s
    ns["scharf_spur"](1, "Lage", "a" if k % 2 else "b", nur_bei_wechsel=True)
    uhr[0] += 0.1
n_lage = len(open(ns["SCHARF_SPUR_PFAD"], encoding="utf-8").read().splitlines())
check(1 <= n_lage <= 4, f"flackernder Grund: höchstens 1 Lage-Zeile je s ({n_lage} Zeilen in 3 s)")
for k in range(2500):
    ns["scharf_spur"](2, "x", str(k))
n_ges = len(open(ns["SCHARF_SPUR_PFAD"], encoding="utf-8").read().splitlines())
check(n_ges <= ns["SCHARF_SPUR_MAX"] + ns["SCHARF_SPUR_KUERZEN_JE"], f"Datei bleibt bei ~2.000 Zeilen ({n_ges})")
w = SRC[SRC.index("def scharf_spur("):SRC.index("def scharf_konto_bezug(")]
check('open(SCHARF_SPUR_PFAD, "a"' in w and "with SCHARF_SPUR_LOCK:" in w, "anhängen statt neu schreiben, ein Lock für Handler und Wache")
r = SRC[SRC.index("def _scharf_runde("):SRC.index("def _scharf_wache():")]
check(r.index("_scharf_close_senden(e2)") < r.index('scharf_spur(e.get("ticket"), "Lage"'), "Lage-Zeile erst nach dem Close-Auftrag (Datei-Sperre bremst den Close nie)")
# NACHSCHÄRFEN (Eingang 02.11.2026): Exit-Fill → schon bei der ersten flachen Lesung; Takt 0,05 s. Zeiten wie die Spuren (Exit = 0):
# Jacob 98c946a0 erste flache Lesung +0,35 s (Mike e8f2c337, Jacob e6fadf3b ähnlich)
def spur(fill, erste_flach=0.35, takt=None, **fk):   # takt None = wie die Wache (0,1 s, ab der ersten flachen Lesung 0,05 s)
    if os.path.exists(ns["SCHARF_PFAD"]):
        os.remove(ns["SCHARF_PFAD"])
    ns["scharf_setzen"]({"ext_id": ID, "wurzel": "MNQ", "nachbarn": [ID], "richtung": "buy", "menge": 1}, "98c946a0", 990, READER)
    uhr[0] += 5
    lauf([lambda: stand(pos=POS)] * 3, takt)
    exit_t = uhr[0]
    while uhr[0] < exit_t + erste_flach:
        ns["_scharf_runde"](stand(pos=POS), uhr[0]); uhr[0] += takt if takt is not None else ns["scharf_takt"](ns["scharf_laden"]())
    f = dict({"tab_id": "puls-mvz4o89y50p23m", "seite": "sell", "menge": 1, "preis": 28774.5, "at": (exit_t + 0.10) * 1000, "symbol": "MNQZ6",
              "konto": ID, "art": "market"}, **fk) if fill else None
    t = lauf([lambda: dict(stand(), fills=[f] if f else [])] * 40, takt)
    return None if t is None else t - exit_t
d_fill, d_ohne = spur(True), spur(False)
check(d_fill is not None and d_fill <= 0.45, f"mit Exit-Fill: CLOSE {d_fill:.2f} s nach dem Exit (Ziel ≤ 0,45 s)" if d_fill is not None else "mit Exit-Fill")
check(d_ohne is None, "ohne Fill: nie (seit 03.11.2026, Vorfall Marc e72df7a0) — flach allein ist kein Beweis")
check(ns["SCHARF_TAKT_S"] == 0.1 and ns["SCHARF_TAKT_FLACH_S"] == 0.05 and ns["SCHARF_FLACH_LESUNGEN"] == 2 and ns["SCHARF_FLACH_S"] == 0.3,
      "Takt 0,1 s, ab der ersten flachen Lesung 0,05 s")
check(ns["scharf_takt"]([]) == 0.1 and ns["scharf_takt"]([{"status": "offen", "flach_seit": None}]) == 0.1
      and ns["scharf_takt"]([{"status": "offen", "flach_seit": 1.0}]) == 0.05 and ns["scharf_takt"]([{"status": "schliesst", "flach_seit": 1.0}]) == 0.1,
      "scharf_takt: 0,05 s nur bei offenem Eintrag mit Flach-Strecke")
w = SRC[SRC.index("def _scharf_wache():"):SRC.index("# ══ LESE-SPERRE")]
check("scharf_takt(scharf_laden())" in w and "time.sleep(1.0)" in w, "Wache schläft nach scharf_takt, ohne Eintrag 1 s wie früher")
for name, fk in (("Gleichrichtung", {"seite": "buy"}), ("Teilmenge", {"menge": 2}), ("alt (5 s)", {"at": (uhr[0] - 100) * 1000}),
                 ("normales Chrome", {"tab_id": "t1abc"}), ("anderes Konto", {"konto": "FTDFYSLX150811169999"}), ("andere Wurzel", {"symbol": "NQZ6"})):
    d = spur(True, **fk)
    check(d is None, f"Fill passt nicht ({name}) → nie schließen")
if os.path.exists(ns["SCHARF_PFAD"]):
    os.remove(ns["SCHARF_PFAD"])
ns["scharf_setzen"]({"ext_id": ID, "wurzel": "MNQ", "nachbarn": [ID]}, "alt", 991, READER)
e_alt = ns["scharf_laden"]()[0]
check(ns["scharf_exit_fill"](e_alt, {"fills": [{"tab_id": "puls-x", "seite": "sell", "menge": 1, "at": uhr[0] * 1000, "konto": ID}]}, uhr[0]) is None,
      "Eintrag ohne richtung/menge (alter Tab) → nie Abkürzung")
check("richtung: (plan.richtung === 'buy' || plan.richtung === 'sell') ? plan.richtung : null, menge: Number(plan.masterContracts) || null" in HTML,
      "Tab schickt richtung und menge mit scharf")
print("ROT:" if FEHLER else "alles grün", FEHLER if FEHLER else "")
sys.exit(1 if FEHLER else 0)
