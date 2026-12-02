#!/usr/bin/env python3
"""Selbsttest SL2 (02.12.2026): Tradeify-WD-Pläne blieben mit wd_sl „Rückfall ohne Würfel“ stehen und starteten nie (Liq-Schutz-Guard im Tab).
Fälle von heute (nachgestellt):
  · Emin · Tradeify WD …0887 (Plan f424e15e, Gruppe): letzter Trade 30.11. ohne Schluss-Balance, Lesung 27.11. → Liq-Schutz „Balance seit dem letzten Trade nicht
    nachgelesen“; der GRUPPEN-Balance-Takt lud nur Challenge-Konten → nie ein Lese-Auftrag. Jetzt: Konten geplanter Pläne + Payout-Ereignisse wie im HT-Takt.
  · EzPoker · Tradeify WD …0826 (Plan ba3276d0, HT): Payout-Stand 30.11. nach der Lesung 25.11. → „Balance vor dem letzten Payout gelesen“; jede Lesung scheitert
    („No active accounts“) → der Grund kommt jetzt an den Plan (wd_sl.nach_grund) und ins Radar („… · SL nicht nachgewürfelt: …“).
Echt aus app.py (exec der Funktionen), DB/Netz nachgebaut. Aufruf:  python3 tools/selftest_sl2_wd_sl_haenger.py"""
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app.py"), encoding="utf-8").read()
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


def fn(n):
    i = SRC.index(f"\ndef {n}(") + 1
    return SRC[i:SRC.index("\n\n\n", i)]


def zeile(anfang):
    i = SRC.index(anfang)
    return SRC[i:SRC.index("\n", i)]


# ══ 1) Gruppen-Balance-Takt: Winning-Days-Konto eines geplanten Plans wird gelesen ══
ns = {"re": re, "time": time, "datetime": datetime, "timedelta": timedelta, "timezone": timezone, "AP_BAL_AUTO_TAKT_S": 600, "AP_TYPEN": ("challenge", "phase1", "phase2"),
      "_ap_bal_auto_gr": {"at": 0.0, "tag": "", "versuche": {}, "gesendet": [], "uebersprungen": []}, "print": lambda *a, **k: None}
exec(fn("ap_bal_auto_gruppen_kandidaten"), ns)
exec(fn("ap_bal_auto_gruppen_tick"), ns)
EMIN, KWD, KCH = "emin-0000-0000", "ec807fce-bfd8-4aab-b4f8-f07802ce53e3", "11111111-1111-1111-1111-111111111111"
gr = [{"ids": {EMIN}, "letzter_lauf": None}]
ACC = {KCH: {"id": KCH, "user_id": EMIN, "account_type": "challenge"}, KWD: {"id": KWD, "user_id": EMIN, "account_type": "winning_days", "firm": "Tradeify"}}
gesehen = {}


def kandidaten(lauf, tag, pl, accs, letzt, e, dd, ar=None, payout=None):
    gesehen.update(accs=set(accs), payout=payout)
    return {str(p["master_account_id"]): "Plan geplant, Balance seit dem letzten Trade nicht gelesen" for p in pl if p["status"] == "planned"}


def konten_laden(p):
    if "account_type" in p:   # alte Abfrage: nur Challenge-Typen
        return [a for a in ACC.values() if a["account_type"] in ns["AP_TYPEN"]]
    ids = re.findall(r"[0-9a-f-]{36}", p.get("id", ""))
    return [ACC[i] for i in ids if i in ACC]


sent = {}
ns.update(sb_select=lambda t, p: [{"aktiv": True}], ap_planer_gruppen=lambda nur_aktiv=False: gr, _ap_tz=lambda z: timezone.utc, AP_TZ_TAG="x",
          _sb_all=lambda t, p: [{"id": "f424e15e", "user_id": EMIN, "master_account_id": KWD, "status": "planned"}] if t == "trade_plans" else [],
          _ap_konten_laden=konten_laden, _ap_balance_karten=lambda: ({}, {}), ap_letzt_je_konto=lambda p: {}, _ap_archiviert=lambda: set(),
          ap_bal_auto_kandidaten=kandidaten, ap_bal_auto_nie_gelesen=lambda *a, **k: {}, ap_bal_auto_ohne_wert=lambda *a, **k: {},
          _ap_payout_ereignisse=lambda ids: {KWD: datetime(2026, 11, 24, 13, 8, tzinfo=timezone.utc)} if KWD in set(ids) else {},
          _wd_sl_schutz_bal_payout=lambda konten, payout: dict(payout or {}, **({KWD: datetime(2026, 11, 30, tzinfo=timezone.utc)} if any(a["id"] == KWD for a in konten) else {})),
          _ap_bal_auto_senden=lambda kand, accs, d, tag, merk, uids_offen=None, wer="": sent.update(kand=kand, accs=set(accs)) or ["x"])
ns["ap_bal_auto_gruppen_tick"](datetime(2026, 12, 2, 5, tzinfo=timezone.utc))
check(KWD in gesehen.get("accs", set()) and KWD in sent.get("kand", {}),
      f"Gruppe: Winning-Days-Konto …0887 mit geplantem Plan wird zur Lesung geschickt (vorher nur Challenge-Konten geladen) → {sent.get('kand')}")
check((gesehen.get("payout") or {}).get(KWD) == datetime(2026, 11, 30, tzinfo=timezone.utc), "Gruppe: Payout-Ereignisse wie im HT-Takt, Liq-Schutz-Konten strenger (LS1b)")
check(KWD in sent.get("accs", set()), "Sende-Teil kennt das Konto (sonst kein Auftrag)")
# Fehler beim Payout-Abgleich: Takt läuft weiter, nur ohne Abgleich
ns["_ap_bal_auto_gr"]["at"] = 0
ns["_ap_payout_ereignisse"] = lambda ids: (_ for _ in ()).throw(RuntimeError("x"))
sent.clear()
ns["ap_bal_auto_gruppen_tick"](datetime(2026, 12, 2, 5, 30, tzinfo=timezone.utc))
check(KWD in sent.get("kand", {}) and gesehen.get("payout") is None, "Payout-Ereignisse nicht lesbar → Lesung trotzdem, ohne Payout-Abgleich")
# Fremde ID-Konten werden über die id-Abfrage nie geladen (user_id-Filter)
check('_ap_konten_laden({"id": "in.(" + ",".join(_pk[i:i + 150]) + ")", "user_id": in_uids})' in fn("ap_bal_auto_gruppen_tick"),
      "Konten geplanter Pläne nur der Gruppen-IDs (user_id-Filter)")

# ══ 2) wd_sl_nach_tick: Grund an den Plan, Radar-Zusatz ══
m = {"datetime": datetime, "timedelta": timedelta, "timezone": timezone, "re": re, "print": lambda *a, **k: None}
exec(zeile("WD_SL_RUECKFALL_GRUND = ") + "\n" + zeile("WD_SL_NACH_VORLAUF_S = ") + "\n" + zeile("WD_SL_NACH_SPERRE_S = "), m)
for n in ("_ap_ts", "wd_sl_nach_kandidat", "_wd_sl_nach_zusatz", "_wd_sl_ohne", "wd_sl_nach_tick"):
    exec(fn(n), m)
JETZT = datetime(2026, 12, 2, 0, 0, tzinfo=timezone.utc)
RF = m["WD_SL_RUECKFALL_GRUND"]


def plan(pid, aid, nach=None):
    ws = {"ohne": True, "grund": RF, "regel": "sl_wuerfel"}
    if nach:
        ws["nach_grund"] = nach
    return {"id": pid, "status": "planned", "notes": "Winning-Day-Farmer", "master_account_id": aid, "master_name": "150k …",
            "start_um": "2026-12-02T02:12:00+00:00", "updated_at": "2026-12-01T20:12:17Z", "mt5_baseline": {"wd_sl": ws, "andere": 1}}


DB = {"plaene": [], "upd": []}
SCHUTZ_ERG = {"ba3276d0": {"ohne": True, "sperre": True, "sperre_art": "daten", "grund": "Liq-Schutz: Balance vor dem letzten Payout gelesen — erst neu lesen — kein Plan"},
              "ok-plan": {"ohne": False, "usd": 3633, "grund": "Liq-Schutz: SL 3633 $ = 3.890 $ bis zur Liquidation − 256 $ (1 Payout(s))"}}
m.update(_wd_sl_wuerfel_lesen=lambda: (None, None), _wd_sl_fest_lesen=lambda: {}, _wd_sl_schutz_lesen=lambda: {"tradeify": {"vor_liq": [200, 500]}},
         wd_sl_schutz_rc=lambda s: {}, wd_sl_schutz_konto=lambda s, a: s["tradeify"], wd_sl_recovery_konto=lambda rc, p, a: False,
         wd_sl_schutz_fuer_plan=lambda cfg, p, acc, liq, fr, rnd=None: dict(SCHUTZ_ERG[p["id"]]),
         sb_select=lambda t, p: [dict(x) for x in DB["plaene"]], _wd_sl_konten_select=lambda p: [{"id": "acc1"}], _liq_regeln_laden=lambda: [1],
         _wd_fruehere_trades=lambda mids, streng=False: [], sb_update=lambda t, f, u: (DB["upd"].append((dict(f), u)) or [{"id": 1}]))
DB["plaene"] = [plan("ba3276d0", "acc1")]
r = m["wd_sl_nach_tick"](JETZT)
check(r["uebersprungen"] and len(DB["upd"]) == 1, f"übersprungen (Balance vor dem Payout) → genau EINE Notiz am Plan ({len(DB['upd'])})")
f, u = DB["upd"][0]
ws = u["mt5_baseline"]["wd_sl"]
check(ws["grund"] == RF and ws["nach_grund"].startswith("Liq-Schutz: Balance vor dem letzten Payout") and ws["nach_versuch_at"] and u["mt5_baseline"]["andere"] == 1
      and set(u) == {"mt5_baseline"}, "Notiz: wd_sl.grund bleibt der Rückfall (Tab startet so nicht), nach_grund + nach_versuch_at, andere Baseline-Schlüssel bleiben, kein SL")
check(f.get("start_um_gestartet_at") == "is.null" and f.get("updated_at") == "eq.2026-12-01T20:12:17Z" and f.get("mt5_baseline->wd_sl->>grund") == f"eq.{RF}",
      "Notiz mit denselben Guards wie das Nachwürfeln (nicht geclaimt, updated_at, Rückfall)")
DB["upd"].clear()
DB["plaene"] = [plan("ba3276d0", "acc1", nach=SCHUTZ_ERG["ba3276d0"]["grund"])]
m["wd_sl_nach_tick"](JETZT)
check(DB["upd"] == [], "gleicher Grund im nächsten Takt → nichts geschrieben (kein Dauer-Update)")
DB["upd"].clear()
DB["plaene"] = [plan("ok-plan", "acc1")]
m["wd_sl_nach_tick"](JETZT)
check(len(DB["upd"]) == 1 and DB["upd"][0][1].get("master_sl") == 3633 and DB["upd"][0][1]["mt5_baseline"]["wd_sl"]["grund"].startswith("Liq-Schutz: SL 3633")
      and "nach_grund" not in DB["upd"][0][1]["mt5_baseline"]["wd_sl"], "funktionierendes Nachwürfeln: genau das bisherige Update (SL gesetzt), keine Notiz")
Z = m["_wd_sl_nach_zusatz"]
check(Z({"wd_sl": {"grund": RF, "nach_grund": "Liq-Schutz: Balance vor dem letzten Payout gelesen — erst neu lesen — kein Plan"}})
      == " · SL nicht nachgewürfelt: Liq-Schutz: Balance vor dem letzten Payout gelesen — erst neu lesen — kein Plan", "Radar-Zusatz nennt den Grund")
check(Z({"wd_sl": {"grund": "Liq-Schutz: SL 1 $", "nach_grund": "x"}}) == "" and Z({}) == "" and Z(None) == "", "kein Zusatz ohne Rückfall/Grund")
w = fn("wd_sl_nach_tick") if False else SRC[SRC.index('"start_fehler": {"msg": str(base["start_fehler"].get("msg") or "")[:200]'):][:200]
check('(globals().get("_wd_sl_nach_zusatz") or (lambda _b: ""))(base)' in w, "Radar-Zeile hängt den Zusatz an „nie gestartet · Grund …“")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
