"""Selbsttest XH5 (03.12.2026): VERBUNDENE FIRMEN — Blue Guardian + Tradeify CFD zählen je ID für die Gegenrichtung als eine Firma.
Anlass: Julian (Emin) — Tradeify CFD …2456 + Funded …3018 gesperrt wegen Cross-Hedge mit Blue Guardian (XH1: 51 Überschneidungen seit 23.10.).

Prüft ohne Netz:
  A) app.py: ap_verbund_aus_zeilen, ap_gegen_key (gleiche Firma bitgleich), ap_verbund_fest (Ausgleich dreht keine Verbund-Tranche gegen Partner).
  B) Riegel-Nachstellung: alle BG/TCFD-Pläne seit 06.10. (tools/selftest_xh5_plaene.json, Stand 03.12. 05:50 Dubai) in Startreihenfolge —
     der Start-Riegel (Spiegel von prophos_gegenrichtung_frei_konto: gleiche ID, Gegenrichtung, offener Plan mit demselben Gegen-Schlüssel)
     sperrt; ein gesperrter Start wartet, bis der Gegen-Trade zu ist (+5 min). Ohne Verbund: die 51 XH1-Fälle gehen durch (Gegenprobe),
     mit Verbund: 0 gegenläufige BG↔TCFD-Überschneidungen.
  C) Nachtlauf-Simulation je Unternehmen (Spiegel von trade_plans_a00_verbund_richtung): Pläne in Anlege-Reihenfolge, ein Planer-Plan
     übernimmt die Richtung eines Verbund-Partners derselben ID in ± 180 min; danach Riegel wie B → 0 Überschneidungen (HT und Emin).
  D) Tab (prophos.html): firmGegenKey wie ap_gegen_key (jsc, falls vorhanden).
Aufruf: python3 tools/selftest_xh5_firmen_verbund.py"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, WURZEL)
os.environ.setdefault("PROPHOS_FRONTEND", "1")
os.environ["SUPABASE_SERVICE_KEY"] = ""
with contextlib.redirect_stdout(io.StringIO()):
    import app  # noqa: E402

FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


VB = app.ap_verbund_aus_zeilen([{"firmen": ["Blue Guardian", "Tradeify CFD"], "an": True}])

# ══ A) app.py ══
check(VB == (("blueguardian", "tradeifycfd"),), f"Verbund aus Zeilen ({VB})")
check(app.ap_verbund_aus_zeilen([{"firmen": ["Blue Guardian", "Tradeify CFD"], "an": False}, {"firmen": ["FTMO"], "an": True}, None]) == (),
      "Verbund aus: an=false / nur eine Firma / Müll → keiner")
check(app.AP_VERBUND_STANDARD == VB, "Rückfall-Standard = BG + TCFD")
bg = app.ap_firma_key([], "Blue Guardian")
tc = app.ap_firma_key([], "Tradeify CFD")
check(app.ap_gegen_key(bg, VB) == app.ap_gegen_key(tc, VB) == "verbund:blueguardian+tradeifycfd", "BG und TCFD teilen den Gegen-Schlüssel")
andere = ["Tradeify", "FTMO", "FTMO Futures", "FundedNext", "FundedNext Futures", "FundingPips", "The5%ers", "Apex Trader", "Lucid Trading",
          "Topstep", "Fusion Markets", "Audacity Capital", "MyFundedFutures"]
check(all(app.ap_gegen_key(app.ap_firma_key([], f), VB) == app.ap_firma_key([], f) for f in andere),
      "alle anderen Firmen: Gegen-Schlüssel = Firmen-Schlüssel (bitgleich)")
check(app.ap_gegen_key(tc, ()) == tc, "ohne Verbund: TCFD = eigener Schlüssel")
G = [{"plan_id": "p1", "user_id": "u1", "firma_key": tc, "richtung": "sell", "start_min": 600},
     {"plan_id": "p2", "user_id": "u1", "firma_key": bg, "richtung": "buy", "start_min": 700},
     {"plan_id": "p3", "user_id": "u1", "firma_key": bg, "richtung": "sell", "start_min": 1000},
     {"plan_id": "p4", "user_id": "u2", "firma_key": bg, "richtung": "buy", "start_min": 610},
     {"plan_id": "p5", "user_id": "u1", "firma_key": "ftmo", "richtung": "buy", "start_min": 600}]
f = app.ap_verbund_fest(G, [], VB)
check(f == {}, f"ap_verbund_fest: Tranchen schon gegenläufig (TCFD sell ↔ BG buy) bzw. gemischt → nichts fest, die lösende Drehung bleibt erlaubt ({f})")
Ga = [dict(G[0], richtung="buy"), G[1], G[3], G[4]]
fa = app.ap_verbund_fest(Ga, [], VB)
check(fa.get(f"u1|{bg}", {}).get("richtung") == "buy" and fa.get(f"u1|{tc}", {}).get("richtung") == "buy",
      f"ap_verbund_fest: TCFD buy ↔ BG buy (100 min) → beide Tranchen fest auf buy (Ausgleich dreht keine davon in den Selbst-Hedge) ({fa})")
f_m = app.ap_verbund_fest(Ga + [{"plan_id": "p6", "user_id": "u1", "firma_key": bg, "richtung": "sell", "start_min": 650}], [], VB)
check(f_m.get(f"u1|{tc}") is None, "TCFD mit BG-Partnern in beiden Richtungen (± 180 min) → nicht fest (nichts entschieden)")
check(f"u2|{bg}" not in fa and "u1|ftmo" not in fa, "andere ID / andere Firma: nichts fest")
f2 = app.ap_verbund_fest([dict(G[1], richtung="sell")], [{"user_id": "u1", "firma_key": tc, "richtung": "sell", "plan_id": "o1"}], VB)
check(f2.get(f"u1|{bg}", {}).get("richtung") == "sell", "laufender TCFD-Trade sell legt die BG-Tranche sell derselben ID fest")
check(app.ap_verbund_fest([G[1]], [{"user_id": "u1", "firma_key": tc, "richtung": "sell", "plan_id": "o1"}], VB) == {},
      "laufender TCFD sell, BG-Tranche buy (gegenläufig) → nicht fest: Bot/Hand dürfen auf sell drehen")
f3 = app.ap_verbund_fest([G[1], {"plan_id": "p9", "user_id": "u1", "firma_key": bg, "richtung": "sell", "start_min": 710}], [], VB)
check(f3 == {}, "gleiche Firma (BG ↔ BG) legt nichts fest — Richtung je Trade frei wie bisher")
check(app.ap_verbund_fest(G, [], ()) == {}, "ohne Verbund: nichts fest (bitgleich)")

# ══ B/C) Nachstellung mit echten Plänen ══
P = json.load(open(os.path.join(HIER, "selftest_xh5_plaene.json"), encoding="utf-8"))


def ts(x):
    if not x:
        return None
    t = str(x).replace("Z", "+00:00")
    m = re.match(r"^(.*T\d\d:\d\d:\d\d)(\.\d+)?(.*)$", t)     # Python 3.9: Bruchteile auf 6 Stellen
    if m:
        t = m.group(1) + ("." + (m.group(2)[1:] + "000000")[:6] if m.group(2) else "") + m.group(3)
    return datetime.fromisoformat(t)


plaene = []
for pid, uid, grp, firma, r, s, e, c, auto, hand, start_um, status in P:
    s, e = ts(s), ts(e)
    if s and e and e > s:
        plaene.append({"id": pid, "user": uid, "grp": grp, "firma": firma, "fk": app.ap_firma_key([], firma), "r": r, "s": s, "e": e,
                       "c": ts(c), "auto": bool(auto), "hand": bool(hand)})


def ueberschneidungen(liste):
    """gegenläufige BG↔TCFD-Paare derselben ID, die gleichzeitig offen sind"""
    n, je = 0, {}
    for p in liste:
        je.setdefault(p["user"], []).append(p)
    for ps in je.values():
        for a in ps:
            for b in ps:
                if a["firma"] == "Blue Guardian" and b["firma"] == "Tradeify CFD" and a["r"] != b["r"] and max(a["s"], b["s"]) < min(a["e"], b["e"]):
                    n += 1
    return n


def riegel(liste, verbund):
    """Spiegel des Start-Riegels: in Startreihenfolge; ist bei derselben ID ein Plan mit demselben Gegen-Schlüssel in Gegenrichtung offen,
    wartet der Start bis zu dessen Ende + 5 min (Claim-Trigger rollt). → (Liste mit verschobenen Zeiten, Zahl der Sperren)"""
    out, sperren = [], 0
    offen = []
    for p in sorted(liste, key=lambda x: (x["s"], x["id"])):
        q = dict(p)
        k = app.ap_gegen_key(q["fk"], verbund)
        for _ in range(50):
            blocker = [o for o in offen if o["user"] == q["user"] and app.ap_gegen_key(o["fk"], verbund) == k and o["r"] != q["r"]
                       and o["s"] <= q["s"] < o["e"]]
            if not blocker:
                break
            sperren += 1
            d = max(o["e"] for o in blocker) + timedelta(minutes=5) - q["s"]
            q["s"], q["e"] = q["s"] + d, q["e"] + d
        offen.append(q)
        out.append(q)
    return out, sperren


roh = ueberschneidungen(plaene)
check(roh == 51, f"Ausgangslage: {roh} gegenläufige BG↔TCFD-Überschneidungen (XH1: 51)")
ohne, _ = riegel(plaene, ())
check(ueberschneidungen(ohne) == 51, f"Gegenprobe ohne Verbund: der heutige Riegel (je Firma) lässt alle {ueberschneidungen(ohne)} durch")
mit, sp = riegel(plaene, VB)
check(ueberschneidungen(mit) == 0, f"mit Verbund: 0 durchgelassen ({ueberschneidungen(mit)}; {sp} Starts gewartet)")
# gleiche Firma bitgleich: Pläne nur einer Firma → mit und ohne Verbund dieselben Zeiten
nur_bg = [p for p in plaene if p["firma"] == "Blue Guardian"]
a_, _ = riegel(nur_bg, ())
b_, _ = riegel(nur_bg, VB)
check([(x["id"], x["s"]) for x in a_] == [(x["id"], x["s"]) for x in b_], "nur Blue Guardian: Riegel mit und ohne Verbund identisch (gleiche Firma unverändert)")


def nachtlauf(liste, verbund, fenster=180):
    """Spiegel trade_plans_a00_verbund_richtung: in Anlege-Reihenfolge übernimmt ein Planer-Plan (auto, nicht Hand) die Richtung, wenn alle
    Partner (andere Verbund-Firma, dieselbe ID, Start ± fenster) eine Richtung haben. → (Liste, Zahl der Drehungen)"""
    vb = [set(v) for v in verbund]
    out, dreh = [], 0
    for p in sorted(liste, key=lambda x: (x["c"], x["id"])):
        q = dict(p)
        v = next((x for x in vb if q["fk"] in x), None)
        if v and q["auto"] and not q["hand"]:
            rs = {o["r"] for o in out if o["user"] == q["user"] and o["fk"] in v and o["fk"] != q["fk"]
                  and abs((o["s"] - q["s"]).total_seconds()) < fenster * 60}
            if len(rs) == 1 and q["r"] not in rs:
                q["r"] = next(iter(rs))
                dreh += 1
        out.append(q)
    return out, dreh


for grp in ("Hermann Technologies", "Emin"):
    teil = [p for p in plaene if p["grp"] == grp]
    vorher = ueberschneidungen(teil)
    nl, dreh = nachtlauf(teil, VB)
    nach_planer = ueberschneidungen(nl)
    fertig, sp = riegel(nl, VB)
    check(ueberschneidungen(fertig) == 0,
          f"Nachtlauf-Simulation {grp}: vorher {vorher}, nach Planer-Drehung {nach_planer} ({dreh} gedreht), nach Riegel 0 "
          f"(Ergebnis {ueberschneidungen(fertig)}, {sp} Starts gewartet)")
    check(nach_planer < vorher or vorher == 0, f"{grp}: der Planer allein nimmt schon Überschneidungen weg ({vorher} → {nach_planer})")

# ══ D) Tab-Spiegel (jsc) ══
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
html = open(os.path.join(WURZEL, "prophos.html"), encoding="utf-8").read()


def js_fn(name):
    m = re.search(r"\n  function %s\(.*?\n  }\n" % name, html, re.S)
    return m.group(0) if m else ""


if os.path.exists(JSC) and js_fn("firmGegenKey"):
    src = js_fn("istTradeifyCfd") + js_fn("firmNormRichtung") + "let _firmenVerbund = [['Blue Guardian', 'Tradeify CFD']]\n" + js_fn("firmGegenKey") + \
        "const F = " + json.dumps(["Blue Guardian", "Tradeify CFD", "TradeifyCFD"] + andere) + ";\nprint(JSON.stringify(F.map(f => firmGegenKey(f))))\n" + \
        "print(JSON.stringify(F.map(f => firmGegenKey(f, []))))\n"
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(src)
    r = subprocess.run([JSC, fh.name], capture_output=True, text=True, timeout=30)
    zeilen = r.stdout.strip().splitlines()
    mit_js, ohne_js = (json.loads(zeilen[0]), json.loads(zeilen[1])) if len(zeilen) >= 2 else (None, None)
    check(bool(mit_js) and mit_js[0] == mit_js[1] == mit_js[2] and mit_js[0].startswith("verbund:")
          and all(not x.startswith("verbund:") for x in mit_js[3:]), f"Tab firmGegenKey: BG = TCFD, andere unverändert ({mit_js})")
    check(bool(ohne_js) and mit_js[3:] == ohne_js[3:] and ohne_js[0] != ohne_js[1], "Tab firmGegenKey ohne Verbund: eigene Schlüssel")
else:
    print("· jsc fehlt oder firmGegenKey nicht gefunden — Tab-Spiegel übersprungen")
    if not js_fn("firmGegenKey"):
        FEHLER.append("firmGegenKey nicht in prophos.html")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
