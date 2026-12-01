#!/usr/bin/env python3
"""Selbsttest AL2 (Finn 01.12.2026): 🔴-Alarme kamen bei 0 Geräten an. Vorfall 30.11.2026: Chris · Apex 100k …0009 (Plan e87176c1) und
Marco · Apex 100k …0005 (Plan 9e8c5000) liefen stundenlang ohne Hedge, 8× „Master läuft ohne Hedge“ in alarm_log mit zugestellt 0 / geraete 0.
Ursache: push_geraete.endpoint ist eindeutig, /push/subscribe schrieb die Zeile per Upsert auf die gerade eingeloggte ID um, und das Frontend
meldet bei jedem Laden still neu an — das einzige Gerät der Master-ID gehörte in der Zeit einer anderen ID.
Geprüft wird mit den ECHTEN Funktionen aus app.py (Text-Ausschnitte) gegen eine falsche Datenbank und einen falschen Push-Sender:
kein Netz, kein Push, keine Datenbank.  Aufruf: python3 tools/selftest_al2_alarm_zustellung.py"""
import os
import re
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HIER), "app.py")
FUNKTIONEN = ("alarm_zustell_grund", "push_master_geraet_halten", "alarm_senden", "push_subscribe")
MASTER, MASTER2, CHRIS, MARCO = ("48f272b4-0000-4000-8000-000000000001", "728b4d23-0000-4000-8000-000000000002",
                                 "7b1bc9a3-0000-4000-8000-000000000003", "1c96cf0f-0000-4000-8000-000000000004")
EP = "https://push.example.invalid/send/mac-chrome"


class Welt:
    """Falsche Datenbank (push_geraete mit eindeutigem endpoint, alarm_log) + falscher Push-Sender."""

    def __init__(self, empf):
        self.geraete, self.log, self.gesendet, self.aufrufer, self.body = [], [], [], "", {}
        self.empf, self.bereit, self.wirft_bei = dict(empf), True, set()

    # — Datenbank —
    def sb_select(self, table, params):
        assert table == "push_geraete", table
        ep = str(params.get("endpoint", "")).replace("eq.", "", 1)
        return [dict(g) for g in self.geraete if g["endpoint"] == ep]

    def sb_update(self, table, params, body):
        assert table == "push_geraete", table
        ep, u = (str(params.get(k, "")).replace("eq.", "", 1) for k in ("endpoint", "user_id"))
        treffer = [g for g in self.geraete if g["endpoint"] == ep and g["user_id"] == u]
        for g in treffer:
            g.update(body)
        return treffer

    def sb_anfrage(self, methode, url, **kw):
        if url.endswith("/alarm_log"):
            self.log.append(kw["json"])
        elif url.endswith("/push_geraete") and methode == "POST":      # Upsert on_conflict=endpoint, merge-duplicates
            z = kw["json"]
            alt = next((g for g in self.geraete if g["endpoint"] == z["endpoint"]), None)
            alt.update(z) if alt else self.geraete.append(dict(z))
        else:
            raise AssertionError(f"unerwartete Anfrage {methode} {url}")
        return type("R", (), {"raise_for_status": lambda s: None, "status_code": 201})()

    # — Push —
    def push_an_user(self, uid, titel, text, **kw):
        if uid in self.wirft_bei:
            raise RuntimeError("Push-Dienst kaputt")
        if not self.bereit:
            return 0, 0
        rows = [g for g in self.geraete if g["user_id"] == uid]
        self.gesendet += [(uid, titel)] * len(rows)
        return len(rows), len(rows)

    def anmelden(self, ns, uid):
        """Ein Laden von Prophos in dem einen Browser: pushAbgleich → POST /push/subscribe als uid."""
        self.aufrufer = uid
        self.body = {"sub": {"endpoint": EP, "keys": {"p256dh": f"p-{uid[:4]}", "auth": f"a-{uid[:4]}"}}, "geraet": "Mac · Chrome"}
        return ns["push_subscribe"]()


def lade(welt, schutz=True):
    src = open(APP, encoding="utf-8").read()
    compile(src, "app.py", "exec")                        # Syntax der ganzen Datei (py_compile direkt ist hier gesperrt)
    teile = []
    for name in FUNKTIONEN:
        i = src.index(f"\ndef {name}(") + 1
        teile.append(src[i:src.find("\n\n\n", i)])
    anfrage = type("Req", (), {"method": "POST", "get_json": lambda s, silent=False: welt.body})()
    ns = {"re": re, "time": time, "SUPABASE_URL": "https://db.example.invalid", "ALARM_ZEICHEN": {1: "🔴 ", 2: "🟠 ", 3: ""},
          "ALARM_LINK": "https://example.invalid/#trades", "_alarm": {"letzt": []}, "_wt_now_iso": lambda: "2026-12-01T00:00:00+00:00",
          "_alarm_empfaenger": lambda: dict(welt.empf), "push_an_user": welt.push_an_user, "push_bereit": lambda: welt.bereit,
          "_sb_anfrage": welt.sb_anfrage, "_sb_headers": lambda prefer=None: {}, "sb_select": welt.sb_select, "sb_update": welt.sb_update,
          "request": anfrage, "push_uid": lambda req: welt.aufrufer, "jsonify": lambda d: d, "print": lambda *a, **k: None}
    exec("\n".join(teile), ns)
    if not schutz:                                        # ALTE LOGIK: ohne die Prüfung schreibt der Upsert die Zeile immer um
        ns["push_master_geraet_halten"] = lambda endpoint, uid: None
    return ns


def ohne_hedge(ns, uid, pid):
    return ns["alarm_senden"](1, "ohne_hedge", "Master läuft ohne Hedge", "Chris · Apex Trader 100k …0009: Trade läuft seit 1 min, kein offener Fusion-Hedge",
                              uid=uid, plan_id=pid, schluessel=f"{pid}|ohne_hedge|0", tag=f"alarm-ohne_hedge-{pid[:8]}")


def main():
    f = []
    ok = lambda b, t: f.append(t) if not b else None
    pid = "e87176c1-0e75-46ba-b5cd-d6a416060b43"
    empf = {MASTER: 1, MASTER2: 2}                         # wie live: Finn + Pascal ab 🔴, Pascal ab 🟠 (ohne Gerät)

    # 1) rein rechnend: der Grund
    g = lade(Welt(empf))["alarm_zustell_grund"]
    for args, kw, soll in (((2, 1, 1), {}, ""), ((2, 0, 0), {}, "kein Gerät"), ((0, 0, 0), {}, "kein Empfänger"), ((1, 1, 0), {}, "Push abgelehnt"),
                           ((0, 0, 0), {"schon": 1}, ""), ((1, 0, 0), {"schon": 1}, "kein Gerät"), ((1, 0, 0), {"fehler": "Fehler KeyError"}, "Fehler KeyError"),
                           ((1, 1, 1), {"fehler": "Fehler KeyError"}, "")):
        ok(g(*args, **kw) == soll, f"Grund {args} {kw}: {g(*args, **kw)!r} statt {soll!r}")
    ok(g(2, 0, 0, bereit=False).startswith("Push aus"), "Grund ohne VAPID")

    # 2) DER VORFALL mit der alten Logik: Master meldet sein Gerät an, dann lädt Chris Prophos im selben Browser → Zeile wandert
    w = Welt(empf)
    ns = lade(w, schutz=False)
    w.anmelden(ns, MASTER)
    ok(ohne_hedge(ns, CHRIS, pid) == (1, 1), "alt: vor dem ID-Wechsel kommt die 🔴 an")
    w.anmelden(ns, CHRIS)
    ok([x["user_id"] for x in w.geraete] == [CHRIS], f"alt: Zeile müsste zu Chris gewandert sein: {w.geraete}")
    ok(ohne_hedge(ns, CHRIS, pid) == (0, 0), "alt: nach dem ID-Wechsel müsste die 🔴 bei 0/0 landen (so stand es im alarm_log)")
    z = w.log[-1]
    ok(z["zugestellt"] == 0 and z["geraete"] == 0 and z["prio"] == 1, f"alt: alarm_log-Zeile {z}")
    ok(z["daten"].get("zustellung") == {"grund": "kein Gerät", "empfaenger": 2}, f"neu sichtbar: Grund fehlt in daten: {z['daten']}")

    # 3) MIT DEM FIX: das Gerät bleibt bei der Master-ID, die 🔴 kommt an, alarm_log zeigt 1/1
    w = Welt(empf)
    ns = lade(w)
    ok(w.anmelden(ns, MASTER) == {"ok": True}, "neu: erste Anmeldung der Master-ID wie bisher")
    antwort = w.anmelden(ns, CHRIS)
    ok(antwort == {"ok": True, "master_geraet": True}, f"neu: Antwort an Chris {antwort}")
    ok(len(w.geraete) == 1 and w.geraete[0]["user_id"] == MASTER, f"neu: Zeile muss bei der Master-ID bleiben: {w.geraete}")
    ok(w.geraete[0]["p256dh"] == f"p-{CHRIS[:4]}" and w.geraete[0]["auth"] == f"a-{CHRIS[:4]}", "neu: Schlüssel werden trotzdem aufgefrischt")
    ok(ohne_hedge(ns, CHRIS, pid) == (1, 1), "neu: 🔴 von Chris erreicht das Master-Gerät")
    ok(ohne_hedge(ns, MARCO, "9e8c5000-beba-416a-912f-b571dcf6116b") == (1, 1), "neu: 🔴 von Marco erreicht das Master-Gerät")
    ok(w.gesendet == [(MASTER, "🔴 Master läuft ohne Hedge")] * 2, f"neu: gesendet {w.gesendet}")
    z = w.log[-1]
    ok(z["zugestellt"] == 1 and z["geraete"] == 1 and "zustellung" not in z["daten"], f"neu: alarm_log-Zeile {z}")
    ok(z["uid"] == MARCO and z["plan_id"].startswith("9e8c5000") and z["art"] == "ohne_hedge", f"neu: Kopf der Zeile {z}")

    # 4) Grenzen des Schutzes: Master-ID holt ein gewandertes Gerät zurück, zweite Master-ID darf übernehmen, fremdes Gerät wandert wie bisher
    w = Welt(empf)
    ns = lade(w)
    w.anmelden(ns, CHRIS)
    w.anmelden(ns, MARCO)
    ok(w.geraete[0]["user_id"] == MARCO, "Gerät ohne Master-ID wandert wie bisher mit dem Login")
    w.anmelden(ns, MASTER)
    ok(w.geraete[0]["user_id"] == MASTER, "Master-ID holt das Gerät beim eigenen Laden")
    w.anmelden(ns, MASTER2)
    ok(w.geraete[0]["user_id"] == MASTER2 and ohne_hedge(ns, CHRIS, pid) == (1, 1), "zweite Master-ID darf übernehmen, 🔴 kommt weiter an")
    w.empf = {}                                            # Empfänger nicht lesbar → wie bisher (kein Schutz, aber auch kein Absturz)
    w.anmelden(ns, CHRIS)
    ok(w.geraete[0]["user_id"] == CHRIS, "ohne lesbare Empfänger: Anmeldung wie bisher")
    w = Welt(empf)
    ns = lade(w)
    w.anmelden(ns, MASTER)
    w.sb_select = None                                     # Prüfung selbst scheitert → Anmeldung läuft weiter (wie bisher), nichts wirft
    ns["sb_select"] = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("DB weg"))
    ok(w.anmelden(ns, CHRIS) == {"ok": True}, "Prüfung scheitert: Anmeldung antwortet trotzdem ok")

    # 5) Sichtbarkeit je Fall — nur 🔴 schreibt den Grund, daten des Aufrufers bleiben erhalten, alte „zustellung“ wird nicht mitgeschleppt
    w = Welt(empf)
    ns = lade(w)
    senden = ns["alarm_senden"]
    ok(senden(1, "fusion_blind", "Fusion-Blindgänger", "t", daten={"lkey": ["konto", "1"], "zustellung": {"grund": "alt"}}) == (0, 0), "kein Gerät → 0/0")
    ok(w.log[-1]["daten"] == {"lkey": ["konto", "1"], "zustellung": {"grund": "kein Gerät", "empfaenger": 2}}, f"🔴 kein Gerät: {w.log[-1]['daten']}")
    senden(2, "nicht_gestartet", "Trade nicht gestartet", "t")
    ok(w.log[-1]["daten"] == {} and w.log[-1]["prio"] == 2, f"🟠 ohne Gerät: kein Eintrag in daten ({w.log[-1]})")
    w.empf = {MASTER2: 2}
    senden(1, "push", "⚠ Gegenhedge", "t", uid=MASTER2, ausser={MASTER2})
    ok(w.log[-1]["daten"] == {}, f"Weg (a): einziger Empfänger hat die Meldung schon → keine Lücke ({w.log[-1]['daten']})")
    w.empf = {}
    senden(1, "ohne_hedge", "Master läuft ohne Hedge", "t")
    ok(w.log[-1]["daten"] == {"zustellung": {"grund": "kein Empfänger", "empfaenger": 0}}, f"🔴 kein Empfänger: {w.log[-1]['daten']}")
    w.empf, w.bereit = dict(empf), False
    senden(1, "ohne_hedge", "Master läuft ohne Hedge", "t")
    ok(w.log[-1]["daten"]["zustellung"]["grund"].startswith("Push aus"), f"🔴 Push aus: {w.log[-1]['daten']}")
    # ein Empfänger wirft → der andere bekommt sie trotzdem (vorher brach die Schleife ab)
    w = Welt(empf)
    ns = lade(w)
    w.geraete = [{"user_id": MASTER2, "endpoint": EP}]
    w.wirft_bei = {MASTER}
    ok(ns["alarm_senden"](1, "ohne_hedge", "Master läuft ohne Hedge", "t") == (1, 1), "Fehler beim ersten Empfänger darf den zweiten nicht kosten")
    w.wirft_bei = {MASTER, MASTER2}
    ok(ns["alarm_senden"](1, "ohne_hedge", "Master läuft ohne Hedge", "t") == (0, 0), "alle Empfänger werfen → 0/0, wirft nie")
    ok(w.log[-1]["daten"] == {"zustellung": {"grund": "Fehler RuntimeError", "empfaenger": 2}}, f"🔴 Fehler: {w.log[-1]['daten']}")
    # UA1: „✅ erledigt“ (prio 1, push_prio 3) steht als ⚪ im Verlauf → kein 🔴-Eintrag
    ns["alarm_senden"](1, "uac_erledigt", "erledigt", "t", zeichen="✅ ", push_prio=3)
    ok(w.log[-1]["prio"] == 3 and w.log[-1]["daten"] == {}, f"✅ erledigt: {w.log[-1]}")

    if f:
        print(f"❌ {len(f)} Fehler:")
        for t in f:
            print("   -", t)
        sys.exit(1)
    print("✅ selftest_al2_alarm_zustellung: Vorfall nachgestellt (alt 0/0), Master-Gerät bleibt, 🔴 kommt an, Grund in alarm_log.daten — alles grün")


if __name__ == "__main__":
    main()
