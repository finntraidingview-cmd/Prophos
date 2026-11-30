#!/usr/bin/env python3
"""Selbsttest TR1f LIVE-KONTONUMMERN (30.11.2026, Orbit-Start „150k 1234503 → Funded · Elite Live“: „Nach dem Login zeigt TradingView
kein Konto (40 s)“, obwohl der Umschalter '1234502 -25.88 USD' zeigte und im Dropdown 1234502/1234503/1234504 standen).

Aufruf:  python3 tools/selftest_tr1f_live_kontonr.py
Ohne Netz, ohne Browser. Prüft:
 1 Demo (ohne Live-Lauf) bitgleich: reine Ziffern sind NIE eine Kontonummer.
 2 Live-Lauf: '1234502 -25.88 USD' ist verbunden, Ziel 1234503 genau einmal in der Liste, Kurse/Beträge/Kontrakte nie.
 3 Merker: tv_bruecke_auspacken bzw. _cdp_tradovate_verbinden setzen ihn nur bei puls_umgebung == 'live'; augen.js bekommt live:true.
 4 augen.js 0.9.0: Live-Regel nur mit live, bitgleiche alte Regeln."""
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, os.path.join(WURZEL, "mt5-copier"))
import order_bot as ob  # noqa: E402

FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


UMS = "1234502 -25.88 USD"
LISTE = [{"text": "1234502 -25.88 USD"}, {"text": "1234503 150,012.40 USD"}, {"text": "1234504 149,870.00 USD"}]
STAND = {"konto": {"schalter": {"rect": [72, 745, 199, 28]}, "aktiv": UMS}}
KEINE = ["21,543.25", "21543.25", "NQZ6", "BUY 1 NQZ6", "-25.88 USD", "150000.00", "150,000", "12345", "1234567890", "MNQZ2026",
         "v1234502", "1234502.5", "150000.00 USD"]

# ── 1 Demo bitgleich ──
ob._K3_LIVE["an"] = False
check(ob.k3_nr_treffer("1234502") is None and ob.k3_nr_treffer(UMS) is None and ob.cdp_kontonr(UMS) == "",
      "Demo: reine Ziffern sind keine Kontonummer")
check(ob.cdp_konto_verbunden(STAND) == "", "Demo: Umschalter '1234502 -25.88 USD' zählt nicht (wie bisher)")
check(ob.cdp_kontonr("PAAPEX0000000000008USD") == "PAAPEX0000000000008" and ob.cdp_kontonr("TDFYSL150300000000 USD") == "TDFYSL150300000000"
      and ob.cdp_kontonr("NQZ2026") == "", "Demo: alte Regeln unverändert")
check(ob.k3_scroll_aktion("anfang") == {"aktion": "anfang", "live": False} and ob.k3_scroll_aktion({"aktion": "zeige", "nr": "x"}) == {"aktion": "zeige", "nr": "x", "live": False},
      "Demo: konto_scroll bekommt ausdrücklich live:false (TR1g, kein geerbtes LIVE in augen.js)")
import json as _json  # noqa: E402
_q = open(os.path.join(WURZEL, "mt5-copier", "order_bot.py"), encoding="utf-8").read()
check(_json.dumps(ob.k3_scroll_aktion("lies")) == '{"aktion": "lies", "live": false}'
      and _q.count('"globalThis.prophosAugen.konto_scroll(" + json.dumps(k3_scroll_aktion(aktion)) + ")"') == 2
      and "globalThis.prophosAugen.konto_scroll(\" + json.dumps(aktion)" not in _q,
      "Demo: jeder konto_scroll-Ruf geht über k3_scroll_aktion → augen.js setzt LIVE=false (TR1g)")

# ── 2 Live-Lauf ──
check(ob.k3_nr_treffer("1234502", am_anfang=True, live=True).group(0) == "1234502", "live=True: Wort '1234502' ist eine Nummer")
ob._K3_LIVE["an"] = False
c = ob.tv_bruecke_auspacken({"geschwister": ["@umgebung=demo", "1234502"]})
check(ob._K3_LIVE["an"] is False, "Merker bleibt aus bei Demo-Befehl")
c = ob.tv_bruecke_auspacken({"geschwister": ["@umgebung=live", "@plan_id=p1", "1234502", "1234504"]})
check(ob._K3_LIVE["an"] is True and c["geschwister"] == ["1234502", "1234504"], "Merker an nach Live-Befehl (Brücke), Marke nie als Konto")
check(ob.cdp_kontonr(UMS) == "1234502", f"Live: Umschalter → '1234502' ({ob.cdp_kontonr(UMS)!r})")
check(ob.cdp_konto_verbunden(STAND) == UMS, "Live: verbunden (kein „kein Konto (40 s)“ mehr)")
check(ob.cdp_konto_verbunden({"konto": {"aktiv": UMS}}) == "", "Live: ohne Umschalter weiter nicht verbunden")
e, n = ob.cdp_konto_eintrag(LISTE, "1234503")
check(n == 1 and e is LISTE[1], "Live: Ziel 1234503 genau einmal im Dropdown")
check([ob.cdp_kontonr(x["text"]) for x in LISTE] == ["1234502", "1234503", "1234504"], "Live: Kontonummer je Listenzeile")
check(ob.k3_kontonr({"text": "1234503 150,012.40 USD"}) == "1234503", "Live: k3_kontonr")
check(ob.cdp_konto_passt(UMS, "1234502") and not ob.cdp_konto_passt(UMS, "1234503") and not ob.cdp_konto_passt("12345020 USD", "1234502"),
      "Live: genaues Wort, kein Teilstring")
fehl = [t for t in KEINE if ob.k3_nr_treffer(t) or ob.k3_nr_treffer(re.sub(r"\s", "", t).upper()) or ob.cdp_kontonr(t)]
fehl += [t for t in ["ID 1234502A", "1234502A USD"] if ob.cdp_kontonr(t) == "1234502"]
check(ob.k3_nr_im_text("1234503 150,012.40 USD").group(0) == "1234503" and ob.k3_nr_im_text("150,012.40 USD") is None, "Live: k3_nr_im_text auf rohem Text")
check(not fehl, f"Live: Kurse, Beträge, Kontrakte, 5- und 10-stellige Zahlen nie ({fehl})")
check(ob.cdp_kontonr("PAAPEX0000000000008USD") == "PAAPEX0000000000008" and ob.cdp_kontonr("TDFYSL150300000000 USD") == "TDFYSL150300000000",
      "Live: alte Nummern weiter zuerst (bitgleich)")
ok, grund = ob.cdp_abmelden_erlaubt(UMS, {"konto_treffer": 0, "liste_aktiv": UMS}) if hasattr(ob, "cdp_abmelden_erlaubt") else (True, "")
check(grund != "unlesbar", f"Live: aktives Konto lesbar für den Abmelde-Beleg ({grund!r})")
check(ob.k3_scroll_aktion("anfang") == {"aktion": "anfang", "live": True} and ob.k3_scroll_aktion({"aktion": "zeige", "nr": "1234503"}) == {"aktion": "zeige", "nr": "1234503", "live": True},
      "Live: konto_scroll bekommt live:true")
check(ob.cdp_abgemeldet(STAND) is False, "Live: mit Live-Nummer nicht als abgemeldet gewertet")


class FakeWs:
    def __init__(self):
        self.ausdruecke = []

    def rufe(self, methode, params, timeout=None):
        self.ausdruecke.append(params.get("expression"))
        return {"result": {"value": {"ok": True}}}


class FakeSitz:
    stand = ob._CdpSitzung.stand if hasattr(ob, "_CdpSitzung") else None


ws = FakeWs()
sitz_klasse = next((v for v in vars(ob).values() if isinstance(v, type) and "stand" in vars(v) and "_augen_laden" in vars(v)), None)
if sitz_klasse:
    o = object.__new__(sitz_klasse)
    o.ws, o.trail = ws, []
    o.stand({"kontoTexte": ["1234503"]})
    check('"live": true' in ws.ausdruecke[-1] and '"kontoTexte"' in ws.ausdruecke[-1], "stand(): augen.js bekommt live:true im Live-Lauf")
    ob._K3_LIVE["an"] = False
    o.stand({"kontoTexte": ["1234503"]})
    check('"live"' not in ws.ausdruecke[-1], "stand(): ohne Live-Lauf kein live-Feld (bitgleich)")
else:
    check(False, "Sitzungs-Klasse mit stand() gefunden")
ob._K3_LIVE["an"] = False
import inspect  # noqa: E402
check("k3_live_setzen(puls_umgebung(cmd) == \"live\")" in inspect.getsource(ob._cdp_tradovate_verbinden), "_cdp_tradovate_verbinden setzt den Merker")
for f in (ob._cdp_tradovate_verbinden, ob.modus_tvlesen_cdp, ob.modus_tvkontenliste, ob._cdp_sitzung_holen):
    check("k3_live_setzen(puls_umgebung(cmd) == \"live\")" in "\n".join(inspect.getsource(f).split("\n")[:12]),
          f"{f.__name__}: Merker am Anfang (auch Lese-Wege ohne Auspacken)")
check(bool(ob._cdp_tradovate_verbinden.__doc__), "_cdp_tradovate_verbinden: Docstring bleibt Docstring")

# ── 4 augen.js ──
js = open(os.path.join(WURZEL, "mt5-copier", "augen.js"), encoding="utf-8").read()
check("var VERSION = '0.9.0'" in js and "RX_KONTONR_LIVE" in js and "LIVE ? t.match(RX_KONTONR_LIVE)" in js, "augen.js 0.9.0 mit Live-Regel nur unter LIVE")
check("LIVE = opts.live === true" in js and "LIVE = aktion.live === true" in js, "augen.js: LIVE nur aus stand/konto_scroll mit live:true")
check("var RX_KONTONR = /[A-Z]{2,}[A-Z0-9_-]*?\\d{5,}/, RX_KONTONR4 = /[A-Z]{10,}\\d{4}(?!\\d)/;" in js
      and "var RX_KONTO = /[A-Z]{3,}[A-Z0-9]*\\d{5,}|[A-Z]{10,}\\d{4}(?!\\d)/;" in js, "augen.js: alte Regeln bitgleich")
jx = re.search(r"var RX_KONTONR_LIVE = /(.+?)/,", js).group(1)
check(jx == ob.K3_RX_KONTONR_LIVE.pattern, "augen.js und order_bot: dieselbe Live-Regel")

print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} FEHLER: {FEHLER}")
sys.exit(1 if FEHLER else 0)
