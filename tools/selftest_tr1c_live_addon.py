#!/usr/bin/env python3
"""Selbsttest TR1c LIVE-ADD-ON (Finn 30.11.2026: „Weil es Live-Accounts sind bei Jacob … wenn er das Add-on hat, dann muss er bei TradingView →
Trading → ‚Verbinden‘ auf ‚Live‘ klicken und nicht auf ‚Demo‘“).

Aufruf:  python3 tools/selftest_tr1c_live_addon.py
Ohne Netz, ohne Browser (nachgebauter Tradovate-Dialog, keine echte Maus). Prüft:
 1 puls_umgebung: nur Feld umgebung='live' oder Marke '@umgebung=live' → live, alles andere demo; tv_bruecke_auspacken behält die Marke als Feld.
 2 cdp_connect_dialog: Standard sucht „Demo“ (bitgleich), umgebung='live' sucht „Live“, nie umgekehrt; Schalter außerhalb des Dialogs zählen nicht.
 3 _cdp_dialog_verbinden: Demo-Konto klickt Demo (Spur/Meldungen wie vorher), Live-Konto klickt Live und nie Demo; Live fehlt/mehrdeutig/bleibt aus
   → kein Connect; Aufrufer reicht puls_umgebung(cmd) durch; UIA-Weg verbindet Live nie.
 4 PC-Tab (prophos.html): tvUmgebungMarke nur bei accounts.echtgeld, Marke vorn in tvV2KontoKontext und im Order-Weg.
 5 Panel reicht geschwister unverändert durch (Marke kommt beim Bot an)."""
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


# ── 1 puls_umgebung ───────────────────────────────────────────────────────────────────────────────────────────────────────
U = ob.puls_umgebung
check(U({"umgebung": "live"}) == "live" and U({"geschwister": ["@kb=1:2", "@umgebung=live", "123"]}) == "live" and U({"umgebung": " LIVE "}) == "live",
      "Feld umgebung='live' bzw. Marke '@umgebung=live' → live")
check(all(U(c) == "demo" for c in ({}, None, "x", {"umgebung": "demo"}, {"umgebung": "Live-Demo"}, {"geschwister": ["@umgebung=demo"]},
                                    {"geschwister": ["umgebung=live"]}, {"geschwister": ["@umgebung=liveX"]}, {"umgebung": None, "geschwister": None})),
      "alles andere (leer, demo, kaputt, ohne @, falscher Wert) → demo")
c = ob.tv_bruecke_auspacken({"geschwister": ["@umgebung=live", "@plan_id=p1", "2332402", "2332403"]})
check(c.get("umgebung") == "live" and c["geschwister"] == ["2332402", "2332403"] and U(c) == "live",
      f"tv_bruecke_auspacken: Marke wird Feld umgebung, nie Kontonummer, puls_umgebung bleibt live ({c})")
c2 = ob.tv_bruecke_auspacken({"geschwister": ["@plan_id=p1", "2332402"]})
check("umgebung" not in c2 or c2.get("umgebung") in (None, ""), "ohne Marke kein Feld umgebung (Demo)")


# ── 2 cdp_connect_dialog ──────────────────────────────────────────────────────────────────────────────────────────────────
def kn(text, x, an=None):
    return {"text": text, "rect": [x, 100, 60, 24], "an": an}


def blick(live_an=None, demo_an=False, live_n=1, extra_live_draussen=False, nm_an=None):
    knoepfe = [kn("Demo", 110, demo_an)] + [kn("Live", 180 + 70 * i, live_an) for i in range(live_n)] + [kn("Connect", 400)]
    umg = [kn("Live", 900, False)] if extra_live_draussen else []
    return {"dialoge": [{"titel": "Tradovate", "text": "Connect to Tradovate", "rect": [100, 50, 500, 300], "knoepfe": knoepfe,
                         "nicht_merken": {"text": "Don't remember me", "rect": [110, 200, 120, 20], "an": nm_an}}],
            "umgebung": umg, "login": {}}


D = ob.cdp_connect_dialog
d_demo, d_live = D(blick()), D(blick(), "live")
check(d_demo and [k["text"] for k in d_demo["demo"]] == ["Demo"] and d_live and [k["text"] for k in d_live["demo"]] == ["Live"],
      "Standard findet „Demo“, umgebung='live' findet „Live“ (Schlüssel demo = Schalter der gewünschten Umgebung)")
check(len(D(blick(extra_live_draussen=True), "live")["demo"]) == 1, "„Live“ außerhalb des Dialogs (Chartseite) zählt nie")
check(len(D(blick(live_n=0), "live")["demo"]) == 0 and len(D(blick(live_n=2), "live")["demo"]) == 2, "Live fehlt → 0, doppelt → 2 (Aufrufer bricht ab)")
check(D(blick(), "unsinn")["demo"][0]["text"] == "Demo" and D(blick(), None)["demo"][0]["text"] == "Demo", "unbekannte Umgebung → Demo wie bisher")


# ── 3 _cdp_dialog_verbinden mit nachgebautem Dialog ──────────────────────────────────────────────────────────────────────
class Sitzung:
    def __init__(self, zustand, klick_wirkt=True):
        self.z, self.klicks, self.ws, self.klick_wirkt = zustand, [], None, klick_wirkt

    def klick(self, rect, name):
        self.klicks.append(name)
        if not self.klick_wirkt:
            return True
        if name in ("Demo", "Live"):
            self.z[name.lower() + "_an"] = True
            self.z[("live" if name == "Demo" else "demo") + "_an"] = False
        return True


class Ort:
    aktuell = None

    def __init__(self, name, ws, s, anfang, eigen=False):
        self.s = s

    def blick(self):
        z = self.s.z
        return blick(live_an=z.get("live_an"), demo_an=z.get("demo_an"), live_n=z.get("live_n", 1), nm_an=z.get("nm_an"))


ob._K3Ort = Ort
ob._cdp_kachel_weg = lambda s, trail: None
ob._warte = lambda *a, **k: None
ob._cdp_http = lambda pfad: []
ob._puls_diagnose_senden = lambda **k: None


def lauf(umg, **z):
    s = Sitzung(dict({"demo_an": False, "live_an": False, "nm_an": False}, **{k: v for k, v in z.items() if k != "klick_wirkt"}),
                klick_wirkt=z.get("klick_wirkt", True))
    trail = []
    code, text, vorher = ob._cdp_dialog_verbinden(s, False, trail, umg)
    return code, text, s.klicks, trail


code, text, klicks, trail = lauf("demo")
check(code == "" and klicks[:1] == ["Demo"] and "Connect" in klicks and "Live" not in klicks and "[Login] Umgebung Live (Live-Add-on)" not in trail,
      f"Demo-Konto: klickt Demo, dann Connect, nie Live ({klicks})")
code, text, klicks, trail = lauf("demo", demo_an=True)
check(code == "" and "Demo" not in klicks and "[Login] Demo ist schon gewählt" in trail, "Demo schon an: kein Klick, Spur-Text wie vorher")
code, text, klicks, trail = lauf("live")
check(code == "" and klicks[:1] == ["Live"] and "Demo" not in klicks and "Connect" in klicks and "[Login] Umgebung Live (Live-Add-on)" in trail,
      f"Live-Konto: klickt Live, dann Connect, nie Demo ({klicks})")
code, text, klicks, trail = lauf("live", live_an=True)
check(code == "" and "Live" not in klicks and "Demo" not in klicks and "[Login] Live ist schon gewählt" in trail, "Live schon an: kein Umgebungs-Klick")
code, text, klicks, _t = lauf("live", live_n=0)
check(code == "demo" and "Live-Schalter" in text and "nie Demo statt Live" in text and klicks == [], f"Live fehlt im Dialog → kein Klick, kein Connect ({text})")
code, text, klicks, _t = lauf("live", live_n=2)
check(code == "demo" and "nicht eindeutig (2)" in text and klicks == [], "Live doppelt → kein Klick, kein Connect")
code, text, klicks, _t = lauf("live", klick_wirkt=False)
check(code == "demo" and "nicht nachweislich gewählt" in text and "Connect" not in klicks, f"Live-Klick ohne Wirkung → kein Connect ({klicks})")
code, text, klicks, _t = lauf("demo", klick_wirkt=False)
check(code == "" and "Connect" in klicks, "Demo-Klick ohne lesbare Wirkung → wie bisher weiter (Demo-Weg bitgleich)")
code, text, klicks, _t = lauf("demo", live_an=True, klick_wirkt=False)
check(code == "demo" and "Live war vorbelegt" in text and "Connect" not in klicks, f"Demo-Konto, Live vorbelegt, Demo-Klick ohne Wirkung → kein Connect ({text})")
code, text, klicks, _t = lauf("demo", live_an=True)
check(code == "" and klicks[:1] == ["Demo"] and "Connect" in klicks, "Demo-Konto, Live vorbelegt, Demo-Klick wirkt → Connect")
d_fehlt = blick()
d_fehlt["dialoge"][0]["knoepfe"] = [k for k in d_fehlt["dialoge"][0]["knoepfe"] if k["text"] != "Demo"]
ob._K3Ort = type("OrtOhneDemo", (), {"__init__": lambda self, *a, **k: None, "blick": lambda self: d_fehlt})
code, text, klicks, _t = lauf("demo")
check(code == "demo" and text == ("Demo-Schalter im Tradovate-Dialog nicht eindeutig (0) — Prop-Konten leben auf Demo, ohne ihn wird nicht verbunden."),
      "Demo fehlt: Meldung bitgleich wie vor TR1c (Schlüssel-Text)")
ob._K3Ort = Ort

src = open(os.path.join(WURZEL, "mt5-copier", "order_bot.py"), encoding="utf-8").read()
check("_cdp_dialog_verbinden(s, bool(cmd.get(\"sitzung_merken\")), trail, puls_umgebung(cmd))" in src,
      "_cdp_tradovate_verbinden reicht puls_umgebung(cmd) an den Connect-Dialog")
i = src.index("def anmelden(el):")
uia = src[i:i + 1600]
check(uia.index('puls_umgebung(cmd) == "live"') < uia.index('_tv_uia_klick(el, "Demo", trail)') and "nicht verbunden" in uia,
      "UIA-Weg: Live-Konto bricht VOR dem Demo-Klick ab")
check(src.count("return ab(TV_UIA_LIVE_GRUND") == 3 and src.index("return ab(TV_UIA_LIVE_GRUND") < src.index("abmelden(broker[0])"),
      "UIA-Weg: Live bricht vor dem Abmelden, vor neuem Tab und vor dem Demo-Klick ab")
check("_cdp_login_ort(s, vorher, benutzer, opts, trail, umgebung=puls_umgebung(cmd))" in src and "Live ist nicht mehr nachweislich gewählt" in src,
      "Connect-Wiederholung (Netzfehler/nochmal) prüft bei Live vorher, dass Live an ist")
check('"umgebung")' in src[src.index("TV_BRUECKE_FELDER = ("):src.index("def tv_bruecke_auspacken")], "umgebung steht in TV_BRUECKE_FELDER")

# ── 4 PC-Tab ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
html = open(os.path.join(WURZEL, "prophos.html"), encoding="utf-8").read()
check("function tvUmgebungMarke(acc){ return (acc && acc.echtgeld === true) ? ['@umgebung=live'] : [] }" in html,
      "tvUmgebungMarke: Marke nur bei accounts.echtgeld === true")
check("geschwister: [...tvUmgebungMarke(acc), ...kb, ...geschwister]" in html, "tvV2KontoKontext: Marke VORN (tv-lesen, tv-close, Polar)")
j = html.index("if(_kb.length) geschwister = [..._kb, ...geschwister]")
check("window._tvUmgebungMarke((accounts || []).find(a => String(a.id) === String(plan.masterAccountId)))" in html[j:j + 600]
      and "geschwister = [..._umg, ...geschwister]" in html[j:j + 600], "Order-Weg (tv-konto): Marke vor die Konto-Liste")
check(html.count("? ['@umgebung=live']") == 1 and html.count("['@umgebung=live']") == 2, "Marke nur an einer Stelle erzeugt (dazu ein Kommentar)")

# ── 5 Panel ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
pan = open(os.path.join(WURZEL, "mt5-copier", "panel.py"), encoding="utf-8").read()
check(pan.count('cmd["geschwister"] = [str(x).strip()[:60] for x in g][:60] if isinstance(g, list) else []') >= 3,
      "Panel reicht geschwister in tv-konto/tv-lesen/tv-close unverändert durch ('@umgebung=live' passt in 60 Zeichen)")

print()
if FEHLER:
    print(f"✗ {len(FEHLER)} Fehler")
    sys.exit(1)
print("✓ alles grün")
