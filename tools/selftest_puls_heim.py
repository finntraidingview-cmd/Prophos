#!/usr/bin/env python3
"""Selbsttest: Riegel „Puls bleibt zu Hause" (app.py puls_heim_nah / puls_heim_schwellen / puls_heim_big_trades / puls_heim_kurs_frisch,
19.10.2026 — Finn: „knapp am TP oder an der Liq darf der Puls nicht mehr raus … fest 2.000 $ vor TP und 2.000 $ vor der Liq").
Rein rechnend, ohne Netz. Zahlen frei erfunden.  Aufruf: python3 tools/selftest_puls_heim.py"""
import os
import re
import sys
from datetime import datetime, timezone, timedelta

HIER = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HIER), "app.py")
FUNKTIONEN = ("_wd_num", "_ap_norm", "_ap_de", "plan_ist_apex_hedge", "puls_heim_schwellen", "puls_heim_nah", "puls_heim_kurs_frisch", "puls_heim_big_trades",
              "puls_heim_wd_alt", "puls_heim_wd_trades", "puls_heim_wd_schwellen", "puls_heim_apex_trades", "puls_heim_apex_schwellen", "puls_heim_fenster", "puls_heim_im_fenster", "puls_heim_ist_big",
              "puls_heim_zweit_regel", "puls_heim_zweit_urteil", "puls_heim_markt_oeffnung")
KONSTANTEN = ("PULS_HEIM_WD_ALT_S", "PULS_HEIM_KURS_MAX_ALTER_S", "PULS_HEIM_CODE_NAH", "PULS_HEIM_CODE_UNKLAR", "PULS_HEIM_WD_USD", "PULS_HEIM_CODE_ZWEIT",
              "PULS_HEIM_ZWEIT_USD", "PULS_HEIM_ECHO_ROUTEN", "PULS_HEIM_CODE_FIRMA", "PULS_HEIM_CODE_MARKT", "PULS_HEIM_MARKT_NY")


def lade():
    src = open(APP, encoding="utf-8").read()
    ns = {"re": re, "datetime": datetime, "timezone": timezone}
    teile = []
    for k in KONSTANTEN:
        teile.append(re.search(rf"^{k} = .*$", src, re.M).group(0))
    for name in FUNKTIONEN:
        i = src.index(f"\ndef {name}(") + 1
        teile.append(src[i:src.find("\n\n\n", i)])
    exec("\n".join(teile), ns)
    return ns


def main():
    ns = lade()
    nah, schw, frisch, big = ns["puls_heim_nah"], ns["puls_heim_schwellen"], ns["puls_heim_kurs_frisch"], ns["puls_heim_big_trades"]
    f = []
    ok = lambda b, t: f.append(t) if not b else None
    regel = {"aktiv": True, "tp_usd": 2000, "liq_usd": 2000, "firmen": {"apextrader": {"liq_usd": 1500}}}

    # Schwellen: Standard, Firmen-Override, aus
    ok(schw(regel, "Tradeify") == (2000.0, 2000.0), f"Standard: {schw(regel, 'Tradeify')}")
    ok(schw(regel, "Apex Trader") == (2000.0, 1500.0), f"Apex-Override: {schw(regel, 'Apex Trader')}")
    ok(schw(dict(regel, aktiv=False), "Tradeify") is None, "aktiv=false nicht None")
    ok(schw(None, "x") is None, "ohne Regel nicht None")

    # BUY 3 NQ, Einstieg 30.000, TP 30.075 (= 4.500 $), Liq 29.925 (= −4.500 $); Punktwert 20
    z = {"richtung": "buy", "punktwert": 20, "kt": 3, "tp_level_nq": 30075, "sl_level_nq": 29925, "sl_art": "liquidation",
         "liq_level_nq": None, "liq_regel_level_nq": 29930}
    r = nah(z, 30000, (2000, 2000))                  # Rest TP 75 Pkt·60 = 4.500 $, Liq engste 29.930 → 70 Pkt = 4.200 $
    ok(r["nah"] is False, f"Mitte: {r}")
    ok(r["rest_tp_usd"] == 4500 and r["rest_liq_usd"] == 4200 and r["liq_level"] == 29930, f"Reste/engste Liq: {r}")
    r = nah(z, 30045, (2000, 2000))                  # 30 Pkt vor TP = 1.800 $ → nah
    ok(r["nah"] is True and "vor dem TP" in r["grund"], f"nah am TP: {r}")
    r = nah(z, 29960, (2000, 2000))                  # 30 Pkt über engster Liq (29.930) = 1.800 $ → nah
    ok(r["nah"] is True and "vor der Liq" in r["grund"], f"nah an Liq: {r}")
    r = nah(z, 30080, (2000, 2000))                  # schon über dem TP → Rest ≤ 0 → nah
    ok(r["nah"] is True and r["rest_tp_usd"] < 0, f"über TP: {r}")
    r = nah(z, 30045, (1000, 1000))                  # strengere Schwelle: 1.800 $ > 1.000 → frei
    ok(r["nah"] is False, f"Schwelle 1.000: {r}")
    # SELL gespiegelt: Einstieg 30.000, TP 29.925, Liq 30.075
    zs = {"richtung": "sell", "punktwert": 20, "kt": 3, "tp_level_nq": 29925, "sl_level_nq": 30075, "sl_art": "bracket"}
    ok(nah(zs, 30000, (2000, 2000))["nah"] is False, "SELL Mitte")
    ok(nah(zs, 29950, (2000, 2000))["nah"] is True, "SELL nah TP")
    ok(nah(zs, 30050, (2000, 2000))["nah"] is True, "SELL nah Liq")
    # MNQ: Punktwert 2, 10 Kontrakte → 1 Pkt = 20 $; 30 Pkt vor TP = 600 $ → nah
    zm = dict(z, punktwert=2, kt=10)
    ok(nah(zm, 30045, (2000, 2000))["nah"] is True, "MNQ nah")
    ok(nah(zm, 29960, (2000, 2000))["rest_liq_usd"] == 600, f"MNQ Liq-Rest: {nah(zm, 29960, (2000, 2000))}")
    # nicht prüfbar → None
    ok(nah(z, None, (2000, 2000))["nah"] is None, "ohne Kurs nicht None")
    ok(nah(dict(z, tp_level_nq=None), 30000, (2000, 2000))["nah"] is None, "ohne TP nicht None")
    ok(nah(dict(z, sl_level_nq=None, liq_regel_level_nq=None), 30000, (2000, 2000))["nah"] is None, "ohne Liq nicht None")
    ok(nah(dict(z, kt=None), 30000, (2000, 2000))["nah"] is None, "ohne Kontrakte nicht None")
    ok(nah(dict(z, richtung=""), 30000, (2000, 2000))["nah"] is None, "ohne Richtung nicht None")

    # Kurs frisch: Minute jünger als 5 min (+60 s Toleranz) zählt, älter nicht; MNQ fällt auf NQ zurück
    jetzt = datetime(2026, 10, 19, 10, 0, tzinfo=timezone.utc)
    kurse = {"NQ": {"kurs": 30000, "minute": "2026-10-19T09:58:00+00:00"}}
    ok(frisch(kurse, "NQ", jetzt) == 30000, "frisch NQ")
    ok(frisch(kurse, "MNQ", jetzt) == 30000, "MNQ → NQ")
    ok(frisch({"NQ": {"kurs": 30000, "minute": "2026-10-19T09:50:00+00:00"}}, "NQ", jetzt) is None, "10 min alt nicht None")
    ok(frisch({}, "NQ", jetzt) is None, "leer nicht None")

    # FD2 (Finn 27.11.2026, Vorfall Plan d2750aae: NQ-Minutenkerzen fehlten 5,5 h, MNQ war frisch → 50 min „kein frischer NQ-Kurs"):
    # ist die gefragte Wurzel alt, zählt die frische andere (NQ ↔ MNQ); beide alt bleibt None; die Grenze selbst (300 + 60 s) bleibt
    j27 = datetime(2026, 11, 27, 3, 46, 55, tzinfo=timezone.utc)                    # 1. Sperre am 27.11.
    nq_alt, mnq_fr = {"kurs": 25210.25, "minute": "2026-11-26T23:00:00+00:00", "quelle": "NQ"}, {"kurs": 25214.5, "minute": "2026-11-27T03:46:00+00:00", "quelle": "MNQ"}
    nq_fr, mnq_alt = {"kurs": 25215.0, "minute": "2026-11-27T03:45:00+00:00", "quelle": "NQ"}, {"kurs": 25100.0, "minute": "2026-11-26T23:00:00+00:00", "quelle": "MNQ"}
    s = {}
    ok(frisch({"NQ": nq_fr, "MNQ": mnq_fr}, "NQ", j27, s) == 25215.0 and s == {"quelle": "NQ", "ersatz": False}, f"FD2 NQ frisch: NQ, kein Ersatz — {s}")
    s = {}
    ok(frisch({"NQ": nq_alt, "MNQ": mnq_fr}, "NQ", j27, s) == 25214.5 and s == {"quelle": "MNQ", "ersatz": True}, f"FD2 NQ alt + MNQ frisch: MNQ als Ersatz — {s}")
    ok(frisch({"NQ": nq_alt, "MNQ": mnq_fr}, "NQ", j27) == 25214.5, "FD2 Ersatz auch ohne spur")
    s = {}
    ok(frisch({"NQ": nq_alt, "MNQ": mnq_alt}, "NQ", j27, s) is None and s == {}, f"FD2 beide alt: None wie bisher, spur leer — {s}")
    s = {}
    ok(frisch({"NQ": nq_fr, "MNQ": mnq_alt}, "MNQ", j27, s) == 25215.0 and s == {"quelle": "NQ", "ersatz": True}, f"FD2 MNQ gefragt, MNQ alt + NQ frisch: NQ als Ersatz — {s}")
    s = {}
    ok(frisch({"NQ": nq_fr, "MNQ": mnq_fr}, "MNQ", j27, s) == 25214.5 and s == {"quelle": "MNQ", "ersatz": False}, f"FD2 MNQ gefragt + frisch: MNQ — {s}")
    s = {}
    ok(frisch({}, "NQ", j27, s) is None and frisch(None, "MNQ", j27, s) is None and s == {}, "FD2 leere Tabelle: None")
    s = {}
    ok(frisch({"NQ": nq_fr}, "MNQ", j27, s) == 25215.0 and s == {"quelle": "NQ", "ersatz": True}, f"FD2 MNQ fehlt ganz: NQ als Ersatz — {s}")
    s = {}     # kurs_jetzt_wahl kopiert eine ganz fehlende Wurzel aus der anderen und trägt deren Herkunft: quelle MNQ unter dem Schlüssel NQ
    ok(frisch({"NQ": dict(mnq_fr), "MNQ": mnq_fr}, "NQ", j27, s) == 25214.5 and s == {"quelle": "MNQ", "ersatz": True}, f"FD2 kopierte Wurzel: Herkunft MNQ — {s}")
    ok(frisch({"NQ": {"kurs": None, "minute": "2026-11-27T03:46:00+00:00"}, "MNQ": mnq_fr}, "NQ", j27) == 25214.5, "FD2 NQ ohne Kurs: MNQ")
    ok(frisch({"NQ": {"kurs": 25215.0, "minute": "kaputt"}, "MNQ": mnq_fr}, "NQ", j27) == 25214.5, "FD2 NQ-Minute unlesbar: MNQ")
    ok(frisch({"NQ": {"kurs": 25215.0, "minute": None}}, "NQ", j27) is None, "FD2 Minute fehlt, kein Ersatz: None")
    grenze = j27 - timedelta(seconds=ns["PULS_HEIM_KURS_MAX_ALTER_S"] + 60)
    ok(frisch({"NQ": nq_alt, "MNQ": dict(mnq_fr, minute=grenze.isoformat())}, "NQ", j27) == 25214.5, "FD2 Ersatz genau an der Grenze (360 s) zählt")
    ok(frisch({"NQ": nq_alt, "MNQ": dict(mnq_fr, minute=(grenze - timedelta(seconds=1)).isoformat())}, "NQ", j27) is None,
       "FD2 Ersatz 1 s über der Grenze: None — Grenze nicht gelockert")
    ok(frisch({"NQ": nq_alt, "MNQ": mnq_fr}, None, j27) == 25214.5 and frisch({"NQ": nq_alt, "MNQ": mnq_fr}, "nq", j27) == 25214.5, "FD2 Wurzel leer/klein = NQ")

    # Big Trades dieses PCs
    pl = [{"id": "a", "status": "open", "route": "tvv2", "hedge_eur": 800, "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
          {"id": "b", "status": "open", "route": "tvv2", "orbit_v3": True, "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
          {"id": "c", "status": "open", "route": "tvv2", "hedge_eur": 800, "winning_day": True, "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
          {"id": "d", "status": "open", "route": "tvv2", "hedge_eur": 0, "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
          {"id": "e", "status": "open", "route": "tvv2", "hedge_eur": 800, "mt5_baseline": {"hedge": {"pc": "pc-2"}}},
          {"id": "f", "status": "planned", "route": "tvv2", "hedge_eur": 800, "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
          {"id": "g", "status": "open", "route": "mt5v2", "hedge_eur": 800, "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
          {"id": "h", "status": "open", "route": "tsv2", "hedge_eur": 500, "mt5_baseline": {"hedge": {"pc": "pc-1"}}}]
    ids = sorted(p["id"] for p in big(pl, "pc-1"))
    ok(ids == ["a", "b", "h"], f"Big Trades pc-1: {ids}")
    ok([p["id"] for p in big(pl, "pc-1", ausser="a")] == ["b", "h"], "ausser")
    ok(big(pl, "pc-9") == [], "fremder PC")

    # Winning Days dieses PCs (22.10.2026): eigene 100-$-Grenze
    wdt, wds = ns["puls_heim_wd_trades"], ns["puls_heim_wd_schwellen"]
    pl2 = pl + [{"id": "i", "status": "open", "route": "tvv2", "konto_typ": "winning_days", "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
                {"id": "j", "status": "open", "route": "tvv2", "winning_day": True, "mt5_baseline": {"hedge": {"pc": "pc-2"}}}]
    ok(sorted(p["id"] for p in wdt(pl2, "pc-1")) == ["c", "i"], f"WDs pc-1: {[p['id'] for p in wdt(pl2, 'pc-1')]}")
    # Alt-WD (29.12.2026, Carsten pc-8uf5j1): Winning Day > 24 h offen sperrt nicht mehr; ohne/kaputtes started_at wie bisher
    jz = datetime(2026, 12, 29, 2, 30, tzinfo=timezone.utc)
    pl3 = [{"id": "alt", "status": "open", "route": "tvv2", "winning_day": True, "started_at": "2026-12-25T02:10:33.69+00:00", "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
           {"id": "neu", "status": "open", "route": "tvv2", "winning_day": True, "started_at": "2026-12-28T20:00:00.000Z", "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
           {"id": "ohne", "status": "open", "route": "tvv2", "winning_day": True, "mt5_baseline": {"hedge": {"pc": "pc-1"}}},
           {"id": "kaputt", "status": "open", "route": "tvv2", "winning_day": True, "started_at": "gestern", "mt5_baseline": {"hedge": {"pc": "pc-1"}}}]
    ok(sorted(p["id"] for p in wdt(pl3, "pc-1", jetzt=jz)) == ["kaputt", "neu", "ohne"], f"Alt-WD: {[p['id'] for p in wdt(pl3, 'pc-1', jetzt=jz)]}")
    ok(ns["puls_heim_wd_alt"](pl3[0], jz) is True and ns["puls_heim_wd_alt"](pl3[1], jz) is False, "puls_heim_wd_alt Grenze")
    ok([p["id"] for p in wdt(pl2, "pc-1", ausser="c")] == ["i"], "WD ausser")
    ok(sorted(p["id"] for p in big(pl2, "pc-1")) == ["a", "b", "h"], "WDs bleiben aus der Big-Trade-Liste")
    ok(wds({"aktiv": True}) == (100.0, 100.0), "WD-Standard 100/100")
    ok(wds({"aktiv": True, "wd_tp_usd": 150, "wd_liq_usd": 80}) == (150.0, 80.0), "WD aus der Regel")
    # Prio-Stufe Apex-Challenge (02.11.2026): eigene Liste, Grenze wie WD, bis Finn anders sagt
    apt, aps = ns["puls_heim_apex_trades"], ns["puls_heim_apex_schwellen"]
    ax = {"id": "x", "status": "open", "route": "tvv2", "hedge_eur": 50, "mt5_baseline": {"apex_hedge": {"status": "mit"}, "hedge": {"pc": "pc-1"}}}
    ay = dict(ax, id="y", mt5_baseline={"apex_hedge": {"status": "mit"}, "hedge": {"pc": "pc-2"}})
    az = dict(ax, id="z", mt5_baseline={"hedge_art": "apex", "apex_hedge": {"status": "ohne"}, "hedge": {"pc": "pc-1"}})
    ok([p["id"] for p in apt(pl2 + [ax, ay], "pc-1")] == ["x"], "Apex-Stufe: nur Apex mit Hedge dieses PCs")
    ok(apt([ax], "pc-1", ausser="x") == [], "Apex ausser")
    ok(apt([dict(ax, status="planned")], "pc-1") == [], "Apex nur offen")
    ok("x" not in [p["id"] for p in wdt(pl2 + [ax], "pc-1")] and "x" not in [p["id"] for p in big(pl2 + [ax], "pc-1")], "Apex nicht in WD- und Big-Liste")
    ok(apt([az], "pc-1") == [], "vorgemerkt ohne Umstellung zählt nicht als Apex-Hedge")
    ok(aps({"aktiv": True}) == (100.0, 100.0), "Apex-Standard wie WD")
    ok(aps({"aktiv": True, "wd_tp_usd": 150, "wd_liq_usd": 80}) == (150.0, 80.0), "Apex folgt der WD-Grenze")
    ok(aps({"aktiv": True, "apex_tp_usd": 300, "apex_liq_usd": 0}) == (300.0, 0.0), "eigene Apex-Spalten gehen vor")
    ok(aps({"aktiv": True, "wd_aktiv": False}) is None and aps(None) is None, "Apex aus, wenn die WD-Grenze aus ist")
    ok(wds({"aktiv": True, "wd_aktiv": False}) is None and wds({"aktiv": False}) is None and wds(None) is None, "WD aus")
    # MNQ-WD BUY 3 Kt, TP 29.595,25: 15 Pkt davor = 90 $ → nah; 20 Pkt = 120 $ → frei
    zw = {"richtung": "buy", "punktwert": 2, "kt": 3, "tp_level_nq": 29595.25, "sl_level_nq": 27337.5}
    ok(nah(zw, 29580.25, (100.0, 100.0))["nah"] is True, "WD 90 $ vor TP = nah")
    ok(nah(zw, 29575.25, (100.0, 100.0))["nah"] is False, "WD 120 $ vor TP = frei")

    # NUR TV WARTET + ZWEI ORBIT (30.10.2026, ZWEI-ORBIT Stück 1)
    fe, imf, ib = ns["puls_heim_fenster"], ns["puls_heim_im_fenster"], ns["puls_heim_ist_big"]
    ok(fe("tvv2") == "tv" and fe("polar") == "tv" and fe("tsv2") == "tsx" and fe("mt5") is None and fe("mt5v2") is None and fe(None) == "alle",
       "Fenster je Route: tvv2/polar tv, tsv2 tsx, Echo None, unbekannt alle")
    ok(sorted(p["id"] for p in imf(pl, "tv")) == ["a", "b", "c", "d", "e", "f"] or all(fe(p.get("route")) == "tv" for p in imf(pl, "tv")), "nur TV-Fenster")
    ok([p["id"] for p in imf(pl, "tsx")] == ["h"], f"nur TopstepX-Fenster: {[p['id'] for p in imf(pl, 'tsx')]}")
    ok(len(imf(pl, "alle")) == len(pl), "alle = keine Auswahl")
    ok(ib({"route": "tvv2", "orbit_v3": True}) and ib({"route": "tsv2", "hedge_eur": 300}) and ib({"route": "polar"}), "Big Trades erkannt")
    ok(not ib({"route": "tvv2"}) and not ib({"route": "tvv2", "hedge_eur": 300, "winning_day": True})
       and not ib({"route": "tvv2", "hedge_eur": 300, "mt5_baseline": {"apex_hedge": {"status": "mit"}}}) and not ib({"route": "mt5", "hedge_eur": 1}),
       "kein Big Trade: ohne Hedge, Winning Day, Apex-WD-Weg, Echo")
    zr, zu = ns["puls_heim_zweit_regel"], ns["puls_heim_zweit_urteil"]
    ok(zr(None) == (1, 2500.0) and zr({"big_max_je_id": 2, "zweit_usd": 3000}) == (2, 3000.0) and zr({"big_max_je_id": "x"}) == (1, 2500.0)
       and zr({"big_max_je_id": 0}) == (1, 2500.0), "Zweit-Regel: Standard 1/2.500, ungültig → 1")
    A = lambda nah_, tp=3000, liq=4000: {"name": "Apex …0001", "art": "BUY 2 NQ", "nah": nah_, "grund": "1.800 $ vor dem TP", "rest_tp_usd": tp, "rest_liq_usd": liq}
    ok(zu([], 1, 2500)["frei"], "keiner läuft → frei")
    r1 = zu([A(False)], 1, 2500)
    ok(not r1["frei"] and r1["code"] == "zweit_wartet" and "höchstens 1" in r1["grund"], f"big_max 1 + einer läuft → wartet (heute): {r1}")
    ok(zu([A(False)], 2, 2500)["frei"], "big_max 2, der andere > 2.500 $ weg → frei")
    r2 = zu([A(True, 1800)], 2, 2500)
    ok(not r2["frei"] and r2["code"] == "zweit_wartet" and r2["rest_tp_usd"] == 1800 and "2.500" in r2["grund"], f"anderer in der Spanne → wartet: {r2}")
    ok(zu([A(None)], 2, 2500)["code"] == "big_trade_unklar", "nicht prüfbar → unklar (fail-closed)")
    ok(zu([A(False), A(False)], 2, 2500)["code"] == "zweit_wartet", "schon 2 bei big_max 2 → wartet")
    ok(zu([{"name": "x", "gesendet": True, "nah": None}], 2, 2500)["code"] == "zweit_wartet", "gerade gesendet → wartet")
    # JE FIRMA NUR EINER + MARKTERÖFFNUNG (03.11.2026, Z5)
    F = [{"name": "150k …3058", "firma": "Tradeify"}]
    bis = datetime(2026, 11, 3, 14, 35, tzinfo=timezone.utc)
    r3 = zu([], 1, 2500, F)
    ok(not r3["frei"] and r3["code"] == "firma_laeuft" and r3["firma"] == "Tradeify" and "je Firma nur einer" in r3["grund"], f"nichts im Fenster, Firma läuft → gesperrt: {r3}")
    ok(zu([A(False)], 2, 2500, F)["code"] == "firma_laeuft", "big_max 2, Firma doppelt → gesperrt")
    ok(zu([A(False)], 1, 2500, F)["code"] == "zweit_wartet", "big_max 1, einer im Fenster → alter Weg (voll) vor Firma")
    r4 = zu([A(False)], 2, 2500, None, bis)
    ok(not r4["frei"] and r4["code"] == "markt_oeffnung" and r4["bis"] == bis.isoformat() and "18:35 Dubai" in r4["grund"], f"Markteröffnung + 1 läuft → gesperrt: {r4}")
    ok(zu([], 2, 2500, None, bis)["frei"], "Markteröffnung, keiner läuft → frei")
    ok(zu([A(False), A(False)], 2, 2500, None, bis)["code"] == "zweit_wartet" and "höchstens 2" in zu([A(False), A(False)], 2, 2500, None, bis)["grund"],
       "Markteröffnung, schon 2 → voll wie bisher")
    mo = ns["puls_heim_markt_oeffnung"]
    u = lambda *a: datetime(*a, tzinfo=timezone.utc)   # noqa: E731
    ok(mo(u(2026, 11, 3, 14, 30)) == u(2026, 11, 3, 14, 35) and mo(u(2026, 11, 3, 14, 28)) == u(2026, 11, 3, 14, 35), "Winter: 18:28/18:30 Dubai im Fenster, Ende 18:35")
    ok(mo(u(2026, 11, 3, 14, 27, 59)) is None and mo(u(2026, 11, 3, 14, 35)) is None and mo(u(2026, 11, 3, 14, 40)) is None, "18:27:59 / 18:35 / 18:40 Dubai → außerhalb")
    ok(mo(u(2026, 7, 1, 13, 30)) == u(2026, 7, 1, 13, 35) and mo(u(2026, 7, 1, 14, 30)) is None, "Sommer (EDT): 17:30 Dubai im Fenster, 18:30 nicht — wandert mit")

    if f:
        print("FEHLER:\n  " + "\n  ".join(f))
        sys.exit(1)
    print("OK selftest_puls_heim: Schwellen, Nähe BUY/SELL/MNQ, nicht prüfbar, Kurs-Frische, Big Trades je PC, Winning Days (100 $)")


if __name__ == "__main__":
    main()
