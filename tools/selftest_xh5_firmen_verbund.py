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
check(app.AP_VERBUND_STANDARD == (("blueguardian", "tradeify", "tradeifycfd"),), "Rückfall-Standard = BG + TCFD + Tradeify (XH10a)")
bg = app.ap_firma_key([], "Blue Guardian")
tc = app.ap_firma_key([], "Tradeify CFD")
check(app.ap_gegen_key(bg, VB) == app.ap_gegen_key(tc, VB) == "verbund:blueguardian+tradeifycfd", "BG und TCFD teilen den Gegen-Schlüssel")
andere = ["Tradeify", "FTMO", "FTMO Futures", "FundedNext", "FundedNext Futures", "FundingPips", "The5%ers", "Apex Trader", "Lucid Trading",
          "Topstep", "Fusion Markets", "Audacity Capital", "MyFundedFutures"]
check(all(app.ap_gegen_key(app.ap_firma_key([], f), VB) == app.ap_firma_key([], f) for f in andere),
      "alle anderen Firmen: Gegen-Schlüssel = Firmen-Schlüssel (bitgleich)")
check(app.ap_gegen_key(tc, ()) == tc, "ohne Verbund: TCFD = eigener Schlüssel")
# ══ XH10a: Dreier-Verbund Blue Guardian + Tradeify CFD + Tradeify (Futures) ══
VB3 = app.ap_verbund_aus_zeilen([{"firmen": ["Blue Guardian", "Tradeify CFD", "Tradeify"], "an": True}])
tf = app.ap_firma_key([], "Tradeify")
check(VB3 == (("blueguardian", "tradeify", "tradeifycfd"),) and tf == "tradeify", f"Dreier-Verbund aus Zeilen ({VB3})")
check(app.ap_gegen_key(tf, VB3) == app.ap_gegen_key(bg, VB3) == app.ap_gegen_key(tc, VB3) == "verbund:blueguardian+tradeify+tradeifycfd",
      "Tradeify, BG und TCFD teilen den Gegen-Schlüssel")
check(all(app.ap_gegen_key(app.ap_firma_key([], f), VB3) == app.ap_firma_key([], f) for f in andere if f != "Tradeify"),
      "alle anderen Firmen (auch Lucid, Topstep, FTMO Futures) bitgleich")
G3 = [{"plan_id": "w1", "user_id": "u1", "firma_key": tf, "richtung": "sell", "start_min": 600},     # Tradeify WD/Pump sell
      {"plan_id": "b1", "user_id": "u1", "firma_key": bg, "richtung": "sell", "start_min": 650},
      {"plan_id": "w2", "user_id": "u1", "firma_key": tf, "richtung": "buy", "start_min": 900}]     # Tradeify gleiche Firma, andere Richtung später
f3v = app.ap_verbund_fest(G3, [], VB3)
check(f3v.get(f"u1|{bg}", {}).get("richtung") == "sell", f"BG-Tranche sell ist fest gegen den Tradeify-Partner (Ausgleich dreht sie nicht in den Selbst-Hedge) ({f3v})")
check(f"u1|{tf}" not in f3v, "Tradeify-Tranche gemischt (gleiche Firma, Richtung je Trade frei) → nicht fest: gleiche Firma bitgleich")
check(app.ap_verbund_fest([G3[0], G3[2]], [], VB3) == {}, "nur Tradeify ↔ Tradeify (gleiche Firma) legt nichts fest — Pump Trade 2 / WD wie bisher")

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
    """Spiegel des Start-Riegels, ereignisgesteuert: der jeweils nächste Start (auch ein verschobener) prüft alle schon gestarteten Pläne derselben ID —
    ist dort einer mit demselben Gegen-Schlüssel in Gegenrichtung offen, wartet der Start bis zu dessen Ende + 5 min (Claim-Trigger rollt) und kommt
    zu dieser Zeit wieder in die Reihe. → (Liste mit verschobenen Zeiten, Zahl der Sperren)"""
    import heapq
    reihe = [(p["s"], p["id"], i) for i, p in enumerate(liste)]
    heapq.heapify(reihe)
    plan = {i: dict(p) for i, p in enumerate(liste)}
    gestartet, sperren = {}, 0
    while reihe:
        s0, pid, i = heapq.heappop(reihe)
        q = plan[i]
        k = app.ap_gegen_key(q["fk"], verbund)
        blocker = [o for o in gestartet.get(q["user"], ()) if app.ap_gegen_key(o["fk"], verbund) == k and o["r"] != q["r"] and o["s"] <= q["s"] < o["e"]]
        if blocker:
            sperren += 1
            d = max(o["e"] for o in blocker) + timedelta(minutes=5) - q["s"]
            q["s"], q["e"] = q["s"] + d, q["e"] + d
            heapq.heappush(reihe, (q["s"], pid, i))
            continue
        gestartet.setdefault(q["user"], []).append(q)
    return [plan[i] for i in range(len(liste))], sperren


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

# ══ XH10a: Riegel-Nachstellung mit Tradeify (Futures) — echte Pläne seit 23.10. (tools/selftest_xh10_tradeify_plaene.json, Stand 03.12.) ══
PT = json.load(open(os.path.join(HIER, "selftest_xh10_tradeify_plaene.json"), encoding="utf-8"))
tradeify = []
for pid, uid, grp, firma, r, s_, e_, c_, auto, hand, start_um, status in PT:
    s_, e_ = ts(s_), ts(e_)
    if s_ and e_ and e_ > s_:
        tradeify.append({"id": pid, "user": uid, "grp": grp, "firma": firma, "fk": app.ap_firma_key([], firma), "r": r, "s": s_, "e": e_,
                         "c": ts(c_), "auto": bool(auto), "hand": bool(hand)})
ab = min(p["s"] for p in tradeify)
alle3 = [p for p in plaene if p["s"] >= ab] + tradeify


def ueber_quer(liste, firmen):
    """gegenläufige, gleichzeitig offene Paare derselben ID zwischen VERSCHIEDENEN Firmen der Menge (gleiche Firma zählt der alte Riegel)"""
    n, je = 0, {}
    for p in liste:
        if p["firma"] in firmen:
            je.setdefault(p["user"], []).append(p)
    for ps in je.values():
        ps = sorted(ps, key=lambda x: x["s"])
        for i, a_ in enumerate(ps):
            for b_ in ps[i + 1:]:
                if b_["s"] >= a_["e"]:
                    continue
                if a_["firma"] != b_["firma"] and a_["r"] != b_["r"] and max(a_["s"], b_["s"]) < min(a_["e"], b_["e"]):
                    n += 1
    return n


F3 = {"Blue Guardian", "Tradeify CFD", "Tradeify"}
roh3 = ueber_quer(alle3, F3)
check(roh3 > 0, f"XH10a Ausgangslage seit 23.10.: {roh3} gegenläufige Überschneidungen zwischen Tradeify, Blue Guardian und Tradeify CFD derselben ID")
m2, _ = riegel(alle3, VB)
check(ueber_quer(m2, {"Blue Guardian", "Tradeify CFD"}) == 0 and ueber_quer(m2, F3) > 0,
      f"mit dem alten Zweier-Verbund: BG↔TCFD 0, aber Tradeify↔BG/TCFD gehen noch durch ({ueber_quer(m2, F3)})")
m3, sp3 = riegel(alle3, VB3)
check(ueber_quer(m3, F3) == 0, f"mit dem Dreier-Verbund: 0 gegenläufige Überschneidungen über alle drei Firmen ({sp3} Starts gewartet)")
nur_t = [p for p in tradeify]
t_alt, _ = riegel(nur_t, ())
t_neu, _ = riegel(nur_t, VB3)
check([(x["id"], x["s"]) for x in t_alt] == [(x["id"], x["s"]) for x in t_neu],
      "nur Tradeify-Pläne (WD, Pump, Challenge, Final): Riegel mit und ohne Verbund identisch — gleiche Firma bitgleich")
for grp in ("Hermann Technologies", "Emin"):
    teil = [p for p in alle3 if p["grp"] == grp]
    nl, dreh = nachtlauf(teil, VB3)
    fertig, sp = riegel(nl, VB3)
    check(ueber_quer(fertig, F3) == 0, f"XH10a Nachtlauf-Simulation {grp}: vorher {ueber_quer(teil, F3)}, nach Planer {ueber_quer(nl, F3)} "
                                        f"({dreh} gedreht), nach Riegel {ueber_quer(fertig, F3)} ({sp} gewartet)")

# ══ XH10a-Fix: Vorrang Tradeify (ganzer Tag) + Obergrenze 90 min bei Verbund-Sperre für Nicht-CFD ══
def riegel_cap(liste, verbund, cap_min=90):
    """Spiegel des Claim-Triggers mit XH10a-Fix: gesperrt durch eine ANDERE Firma (Verbund) und der Plan ist kein CFD → höchstens cap_min ab dem ersten
    Versuch rollen, dann aufgeben (startet nicht). Gleiche Firma und CFD rollen wie bisher. → (Liste der gestarteten, aufgegebene, Sperren)"""
    import heapq
    reihe = [(p["s"], p["id"], i) for i, p in enumerate(liste)]
    heapq.heapify(reihe)
    plan = {i: dict(p, s0=p["s"]) for i, p in enumerate(liste)}
    gest, auf, sperren = {}, [], 0
    while reihe:
        _s, pid, i = heapq.heappop(reihe)
        q = plan[i]
        k = app.ap_gegen_key(q["fk"], verbund)
        bl = [o for o in gest.get(q["user"], ()) if app.ap_gegen_key(o["fk"], verbund) == k and o["r"] != q["r"] and o["s"] <= q["s"] < o["e"]]
        if bl:
            sperren += 1
            cfd = q["firma"] in ("Blue Guardian", "Tradeify CFD")
            vb = any(o["fk"] != q["fk"] for o in bl)
            ziel = max(o["e"] for o in bl) + timedelta(minutes=5)
            if vb and not cfd:
                grenze = q["s0"] + timedelta(minutes=cap_min)
                if q["s"] >= grenze:
                    auf.append(q)
                    continue
                ziel = min(ziel, grenze)
            d = ziel - q["s"]
            q["s"], q["e"] = q["s"] + d, q["e"] + d
            heapq.heappush(reihe, (q["s"], pid, i))
            continue
        gest.setdefault(q["user"], []).append(q)
    return [p for ps in gest.values() for p in ps], auf, sperren


def nachtlauf_vorrang(liste, verbund, vorrang=("tradeify",), fenster=180):
    """Spiegel trade_plans_verbund_richtung mit Vorrang: neuer Planer-Plan einer Nicht-Vorrang-Verbund-Firma übernimmt die eindeutige Richtung der
    Vorrang-Pläne derselben ID am deutschen Tag; sonst ±fenster-Partner-Regel."""
    vb = [set(v) for v in verbund]
    out, dreh = [], 0
    for p in sorted(liste, key=lambda x: (x["c"], x["id"])):
        q = dict(p)
        v = next((x for x in vb if q["fk"] in x), None)
        if v and q["auto"] and not q["hand"] and q["fk"] not in vorrang:
            tag = q["s"].astimezone(app._ap_tz("Europe/Berlin")).date()
            # wie die DB (prophos_verbund_vorrang_richtung): nur Vorrang-Pläne, die beim Anlegen noch geplant/laufend/ungelesen sind — hier: noch nicht zu Ende
            rs = {o["r"] for o in liste if o["user"] == q["user"] and o["fk"] in vorrang and o["e"] > q["s"]
                  and o["s"].astimezone(app._ap_tz("Europe/Berlin")).date() == tag}
            if len(rs) != 1:
                rs = {o["r"] for o in out if o["user"] == q["user"] and o["fk"] in v and o["fk"] != q["fk"] and abs((o["s"] - q["s"]).total_seconds()) < fenster * 60}
            if len(rs) == 1 and q["r"] not in rs:
                q["r"] = next(iter(rs))
                dreh += 1
        out.append(q)
    return out, dreh


# Einzelfall: WD Tradeify buy, BG sell läuft 6 h → WD rollt höchstens 90 min, dann aufgegeben; Pump Trade 2 genauso; gleiche Firma rollt wie bisher
from datetime import timezone as _tz
_t0 = datetime(2026, 12, 3, 8, 0, tzinfo=_tz.utc)
_bg = {"id": "bgX", "user": "uX", "grp": "HT", "firma": "Blue Guardian", "fk": bg, "r": "sell", "s": _t0, "e": _t0 + timedelta(hours=6), "c": _t0, "auto": True, "hand": False}
_wd = {"id": "wdX", "user": "uX", "grp": "HT", "firma": "Tradeify", "fk": tf, "r": "buy", "s": _t0 + timedelta(minutes=10), "e": _t0 + timedelta(hours=2), "c": _t0, "auto": False, "hand": False}
_p2 = dict(_wd, id="p2X", s=_t0 + timedelta(minutes=30), e=_t0 + timedelta(minutes=90))
gst, auf, _sp = riegel_cap([_bg, _wd, _p2], VB3)
check({a["id"] for a in auf} == {"wdX", "p2X"} and all(a["s"] - a["s0"] <= timedelta(minutes=90) for a in auf) and not any(g["id"] in ("wdX", "p2X") for g in gst),
      f"WD und Pump Trade 2 (Tradeify) gegen offenen BG: rollen höchstens 90 min, dann aufgegeben — nie gegen die offene Gegenposition gestartet "
      f"({[(a['id'], int((a['s'] - a['s0']).total_seconds() // 60)) for a in auf]})")
_tf2 = dict(_bg, id="tfY", firma="Tradeify", fk=tf)
gst2, auf2, _ = riegel_cap([_tf2, _wd], VB3)
check(not auf2 and any(g["id"] == "wdX" and g["s"] >= _tf2["e"] for g in gst2), "gleiche Firma (Tradeify ↔ Tradeify): rollt wie bisher ohne Obergrenze, startet nach dem Ende")
_cf = dict(_wd, id="cfX", firma="Tradeify CFD", fk=tc, auto=True)
gst3, auf3, _ = riegel_cap([_bg, _cf], VB3)
check(not auf3 and any(g["id"] == "cfX" for g in gst3), "CFD (TCFD) gegen BG: wie bisher (Fensterende-Regel im DB-Trigger, hier ohne Obergrenze)")

# Nachstellung seit 23.10. mit Vorrang (Teil 1) und Obergrenze (Teil 2): aufgegebene Tradeify-Starts je Woche
for grp in ("Hermann Technologies", "Emin"):
    teil = [p for p in alle3 if p["grp"] == grp]
    nl, dreh = nachtlauf_vorrang(teil, VB3)
    gst, auf, sp = riegel_cap(nl, VB3)
    auf_tf = [a for a in auf if a["firma"] == "Tradeify"]
    wochen = max(1.0, (max(p["s"] for p in teil) - min(p["s"] for p in teil)).days / 7.0)
    check(ueber_quer(gst, F3) == 0, f"XH10a-Fix {grp}: 0 gegenläufige Überschneidungen über die drei Firmen; Vorrang dreht {dreh}, aufgegeben {len(auf)} "
                                     f"(davon Tradeify {len(auf_tf)} = {len(auf_tf) / wochen:.1f} je Woche über {wochen:.1f} Wochen)")
    check(len(auf_tf) / wochen <= 1.0, f"XH10a-Fix {grp}: aufgegebene Tradeify-Starts nahe 0 ({len(auf_tf) / wochen:.2f} je Woche; Rest = Tage, an denen Tradeify selbst beide Richtungen handelt)")

# Alarm: aufgegebene Verbund-Sperre → 🟠 einmal je Plan
_ev = app.alarm_ereignisse([{"id": "pV", "user_id": "uX", "status": "planned", "master_firm": "Tradeify", "master_name": "150k …2310", "route": "tvv2",
                             "ss": {"art": "richtung", "verbund": True, "status": "aufgegeben", "at": "2026-12-03T09:00:00+00:00", "text": "[Verbund] …"}}],
                           {"uX": "Chris"}, datetime(2026, 12, 3, 9, 5, tzinfo=_tz.utc), "2026-12-03T08:00:00+00:00")
_va = [e for e in _ev if e[0] == "pV|verbund_aufgegeben"]
check(len(_va) == 1 and _va[0][1] == 2 and "[Verbund] Gegenrichtung noch offen" in _va[0][3], f"Alarm 🟠 „[Verbund] Gegenrichtung noch offen“ bei aufgegebener Verbund-Sperre ({_va[:1]})")
_ev2 = app.alarm_ereignisse([{"id": "pW", "user_id": "uX", "status": "planned", "master_firm": "Tradeify", "route": "tvv2",
                              "ss": {"art": "richtung", "status": "aufgegeben", "at": "2026-12-03T09:00:00+00:00"}}],
                            {"uX": "Chris"}, datetime(2026, 12, 3, 9, 5, tzinfo=_tz.utc), "2026-12-03T08:00:00+00:00")
check(not [e for e in _ev2 if e[0].endswith("|verbund_aufgegeben")], "ohne verbund-Marke (gleiche Firma/CFD) kein neuer Alarm — bitgleich")

# ══ D) Tab-Spiegel (jsc) ══
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
html = open(os.path.join(WURZEL, "prophos.html"), encoding="utf-8").read()


def js_fn(name):
    m = re.search(r"\n  function %s\(.*?\n  }\n" % name, html, re.S)
    return m.group(0) if m else ""


if os.path.exists(JSC) and js_fn("firmGegenKey"):
    src = js_fn("istTradeifyCfd") + js_fn("firmNormRichtung") + "let _firmenVerbund = [['Blue Guardian', 'Tradeify CFD']]\n" + js_fn("firmGegenKey") + \
        "const F = " + json.dumps(["Blue Guardian", "Tradeify CFD", "TradeifyCFD"] + andere) + ";\nprint(JSON.stringify(F.map(f => firmGegenKey(f))))\n" + \
        "print(JSON.stringify(F.map(f => firmGegenKey(f, []))))\n" + \
        "print(JSON.stringify(['Tradeify', 'Blue Guardian', 'Tradeify CFD', 'FTMO'].map(f => firmGegenKey(f, [['Blue Guardian', 'Tradeify CFD', 'Tradeify']]))))\n"
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(src)
    r = subprocess.run([JSC, fh.name], capture_output=True, text=True, timeout=30)
    zeilen = r.stdout.strip().splitlines()
    mit_js, ohne_js = (json.loads(zeilen[0]), json.loads(zeilen[1])) if len(zeilen) >= 2 else (None, None)
    check(bool(mit_js) and mit_js[0] == mit_js[1] == mit_js[2] and mit_js[0].startswith("verbund:")
          and all(not x.startswith("verbund:") for x in mit_js[3:]), f"Tab firmGegenKey: BG = TCFD, andere unverändert ({mit_js})")
    check(bool(ohne_js) and mit_js[3:] == ohne_js[3:] and ohne_js[0] != ohne_js[1], "Tab firmGegenKey ohne Verbund: eigene Schlüssel")
    drei_js = json.loads(zeilen[2]) if len(zeilen) >= 3 else None
    check(bool(drei_js) and drei_js[0] == drei_js[1] == drei_js[2] == "verbund:blueguardian+tradeify+tradeifycfd" and drei_js[3] == "ftmo",
          f"Tab firmGegenKey Dreier-Verbund wie app.py ({drei_js})")
else:
    print("· jsc fehlt oder firmGegenKey nicht gefunden — Tab-Spiegel übersprungen")
    if not js_fn("firmGegenKey"):
        FEHLER.append("firmGegenKey nicht in prophos.html")

# ══ E) XH10a-Fix 2 (03.12.2026, Prüfer-Stopp zu cf576aab): S1 Verbrauch bei „aufgegeben (Verbund)“, S2 Vorrang-Firma ohne Partner-Regel ══
# DB-Verhalten belegt die Trockenprobe (DO-Block in der Meldung, Rollback); hier nur die Textstellen und der Tab-Spiegel.
_sql = open(os.path.join(WURZEL, "sql", "2026-12-03_xh10a_verbund_tradeify.sql"), encoding="utf-8").read()
_gh = _sql[_sql.index("create or replace function public.trade_plans_gegenhedge()"):]
_i0 = _gh.index("if now() >= ende then")
_auf = _gh[_i0:_gh.index("if ziel > ende then", _i0)]
check("start_claim_art = 'verbrauch'" in _auf and "start_um_gestartet_at = now()" in _auf and "'start_fehler'" in _auf,
      "S1a: Aufgeben-Update verbraucht den Plan (claim_art verbrauch + Claim-Zeit + start_fehler)")
check(_gh.index("new.mt5_baseline->'start_sperre'->>'verbund' = 'true'") < _gh.index("ss := coalesce(old.mt5_baseline"),
      "S1a: Rekursions-Schutz (Verbrauch mit NEUER aufgegeben-Marke) steht vor allem anderen")
_pr = _sql[_sql.index("create or replace function public.trade_plans_verbund_richtung()"):]
check(_pr.index("unnest(v.vorrang)") < _pr.index("prophos_verbund_vorrang_richtung(new.id"), "S2: Vorrang-Firma → return new vor Vorrang/Partner-Regel")
_fs = _sql[_sql.index("function public.prophos_verbund_start_fehler"):]
check("'schritt', 'riegel_aufgegeben'" in _fs[:600] and " stable " in _fs[:200], "S1a: start_fehler schritt riegel_aufgegeben (alle Tabs: nie von selbst neu), stable")
_tick = html[html.index("if(!cfdIndexRoute(plan) && verbundAufgegeben(plan)){"):]
check(_tick.index("suClaimSetzen(plan.id, 'verbrauch'") < 600 and "sfMelden" not in _tick[:_tick.index("return\n")],
      "S1b: Tab verbraucht Verbund-aufgegeben ohne sfMelden (kein puls_fehlstarts)")
check(html.index("if(!cfdIndexRoute(plan) && verbundAufgegeben(plan)){") < html.index("if(cfdAufgegeben(plan)){"), "S1b: Verbund-Zweig vor dem CFD-Zweig")


def js_kurz(name):
    m = re.search(r"\n  function %s\(.*?\}\n(?=  )" % name, html, re.S)
    return m.group(0) if m else ""


if os.path.exists(JSC) and js_kurz("verbundAufgegeben"):
    S0 = "2026-12-03T10:00:00.000Z"
    faelle = [
        {"startUm": S0, "mt5Baseline": {"start_sperre": {"art": "richtung", "verbund": True, "status": "aufgegeben", "start": S0}}},
        {"startUm": "2026-12-03T11:00:00.000Z", "mt5Baseline": {"start_sperre": {"art": "richtung", "verbund": True, "status": "aufgegeben", "start": S0}}},
        {"startUm": S0, "mt5Baseline": {"start_sperre": {"art": "richtung", "status": "aufgegeben", "start": S0}}},
        {"startUm": S0, "mt5Baseline": {"start_sperre": {"art": "richtung", "verbund": True, "status": "wartet", "start": S0}}},
        {"startUm": S0, "mt5Baseline": {"start_sperre": {"art": "index_pause", "verbund": True, "status": "aufgegeben", "start": S0}}},
        {"startUm": S0, "mt5Baseline": None},
    ]
    src = js_kurz("cfdAufgegeben") + js_kurz("verbundAufgegeben") + "print(JSON.stringify(" + json.dumps(faelle) + ".map(p => verbundAufgegeben(p))))\n"
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(src)
    r = subprocess.run([JSC, fh.name], capture_output=True, text=True, timeout=30)
    erg = json.loads(r.stdout.strip().splitlines()[0]) if r.stdout.strip() else None
    check(erg == [True, False, False, False, False, False], f"S1b verbundAufgegeben: nur Verbund + aufgegeben + genau diese Startzeit ({erg} {r.stderr[:200]})")
else:
    FEHLER.append("verbundAufgegeben nicht in prophos.html oder jsc fehlt")

# ══ F) XH11 (03.12.2026): Einmal-Korrektur heute + XH11b Regel „mehrdeutig → nächster Partner“, Richtung neu bei verschobenem Start ══
# DB-Verhalten belegen die Trockenproben (DO-Blöcke mit Rollback, Meldung XH11); hier die Textstellen + das Modell „nächster Plan“.
_x11 = open(os.path.join(WURZEL, "sql", "2026-12-03_xh11_verbund_heute_ausrichten.sql"), encoding="utf-8").read()
check("raise exception" not in _x11, "XH11: Einmal-Korrektur ist keine Probe (kein raise exception)")
check("p.richtung = m.r0 and p.start_um = m.t0" in _x11 and "p.start_um_gestartet_at is null" in _x11,
      "XH11: Update nur, wenn der Plan seit dem Lesen unverändert und nicht geclaimt ist")
check("insert into public.auto_plan_umplanung" in _x11 and "'[XH11 Verbund heute] '" in _x11, "XH11: jede Änderung protokolliert")
check("not (public.prophos_firma_key(p.master_firm) = any (vvorrang))" in _x11, "XH11: Tradeify (Vorrang) wird nie angefasst")
check("< ab * 60" in _x11 and "array[15, 5]" in _x11, "XH11: verschobene Starts erst mit 15 min Abstand, sonst 5 min")
_xb = open(os.path.join(WURZEL, "sql", "2026-12-03_xh11b_verbund_naechster_partner.sql"), encoding="utf-8").read()
_xbc = "\n".join(z for z in _xb.splitlines() if not z.lstrip().startswith("--"))
check("array_length(rs, 1) <> 1" not in _xbc and _xbc.count("limit 1;") >= 3,
      "XH11b: Partner/Vorrang mehrdeutig → nächster Plan (kein „<> 1 → null“ mehr)")
check("before insert or update of richtung, start_um on public.trade_plans" in _xbc, "XH11b: Trigger auch bei verschobenem Start")
_tr = _xbc[_xbc.index("create or replace function public.trade_plans_verbund_richtung()"):]
check(_tr.index("(new.mt5_baseline->'start_sperre') is distinct from (old.mt5_baseline->'start_sperre')") < _tr.index("schieb := true"),
      "XH11b: Roll-Updates des Claim-Triggers (start_sperre) drehen nie")
check(_tr.index("unnest(v.vorrang)") < _tr.index("prophos_verbund_vorrang_richtung(new.id"), "XH11b: Vorrang-Firma bleibt ohne Drehung (S2)")
check("new.start_um_gestartet_at is not null or new.orbit_gesendet_at is not null or new.started_at is not null" in _tr,
      "XH11b: gestartete/geclaimte Pläne drehen nie")

check("after insert on public.trade_plans\n  referencing new table as neu for each statement" in _xbc,
      "XH11b-2: Gruppen-Ausrichtung nach dem Planer-Insert (Statement-Trigger mit Übergangstabelle)")
_gr = _xbc[_xbc.index("function public.trade_plans_verbund_richtung_gruppe()"):]
check("p.start_um_gestartet_at is null and p.orbit_gesendet_at is null and p.started_at is null" in _gr and "not (public.prophos_firma_key(p.master_firm) = any (coalesce(vvorrang" in _gr,
      "XH11b-2: Gruppe dreht nur ungestartete Nicht-Vorrang-Pläne")
check(_xbc.count("< now() + interval '180 minutes'") >= 2, "XH11b-2: frei_konto-Momentaufnahme sperrt nur Starts in ≤ 180 min (Zeile + Gruppe)")
check(_xbc.count("greatest(coalesce(p.started_at, p.start_um, p.created_at), now())") >= 5, "XH11b-2: laufende Position zählt als „jetzt“ bis zum Schließen")
check(_xbc.count("now()))) < 180 * 60) desc,") == 2, "XH11c-2: „laufend zuerst“ nur für Starts ≤ 180 min nach jetzt (Partner + Vorrang)")
_vf = _xbc[_xbc.index("function public.prophos_verbund_vorrang_richtung"):]
_vf = _vf[:_vf.index("end $f$")]
check("order by v.id limit 1;" in _vf and _vf.index("order by v.id limit 1;") < _vf.index("now()))) < 180 * 60) desc,"),
      "XH11c-2: Vorrang-Sortierung „laufend zuerst ≤ 180 min“ an der Plan-Abfrage, Verbund-Zeile weiter nach v.id")
check("array_length(public.prophos_gegen_firmen(new.master_firm), 1), 0) > 1" in _tr, "XH11c-2: Hand-Marke nur bei Verbund-Firmen")

check(_xbc.count("coalesce(greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes', false)") >= 6,
      "XH11c: laufend-Ausdruck nie NULL (NULL stünde bei order by … desc vorn)")
check("or new.mt5_baseline ? 'richtung_hand'" in _tr and _tr.count("new.mt5_baseline - 'richtung_hand'") == 2,
      "XH11c: Hand-Drehung markiert, beim Verschieben nie zurückgedreht; abgelehnte Drehung nimmt die Marke zurück")

# Modell „nächster Plan“: Ina 03.12. (Tradeify buy/sell gemischt) — vorher None, jetzt die Richtung des zeitlich nächsten Tradeify-Plans
def naechster(plaene, t):
    if not plaene:
        return None
    return sorted(plaene, key=lambda p: (abs(p[1] - t), p[1]))[0][0]
def alt(plaene):
    rs = {p[0] for p in plaene}
    return rs.pop() if len(rs) == 1 else None
_ina_tf = [("buy", 3 * 60 + 7), ("buy", 8 * 60 + 12), ("buy", 10 * 60 + 37), ("sell", 14 * 60 + 1), ("buy", 16 * 60 + 4), ("sell", 19 * 60 + 15)]
check(alt(_ina_tf) is None, "Modell: alte Regel gibt bei Ina keine Vorgabe (Ursache)")
_erw = {14 * 60 + 38: "sell", 16 * 60 + 18: "buy", 15 * 60 + 25: "buy", 6 * 60 + 15: "buy"}
check(all(naechster(_ina_tf, t) == r for t, r in _erw.items()), f"Modell: neue Regel = nächster Tradeify-Plan ({[(t, naechster(_ina_tf, t)) for t in _erw]})")

# ══ G) XH10b (03.12.2026, Slave 7): eine Richtung je ID × Tag über ALLE Firmen — sql/2026-12-03_xh10b_eine_richtung_je_id.sql ══
# DB-Verhalten belegt sql/2026-12-03_xh10b_probe.sql (Rollback). Hier: (1) ohne '*' bitgleich zu XH5/XH10a/XH11b (Text-Vergleich ohne
# Kommentare/Leerraum), (2) Prüfer-MUSS 1–3 zu 76dd00ac an den Textstellen, (3) Modell der Stufen gegen die Probe-Fälle.
def _sql_datei(name):
    return open(os.path.join(WURZEL, "sql", name), encoding="utf-8").read()


def _fn(sql, kopf, ende=None):
    i = sql.index(kopf)
    if ende:
        return sql[i:sql.index(ende, i) + len(ende)]
    m = re.compile(r"\nend \$\w*\$;").search(sql, i)
    return sql[i:m.end()]


def _norm(t):
    """Kommentare (-- bis Zeilenende, außerhalb von '…'), Dollar-Tags und Leerraum vereinheitlichen."""
    out, i, im_str = [], 0, False
    while i < len(t):
        c = t[i]
        if c == "'":
            im_str = not im_str
        elif not im_str and t.startswith("--", i):
            j = t.find("\n", i)
            i = len(t) if j < 0 else j
            continue
        out.append(c)
        i += 1
    t = re.sub(r"\$\w*\$", "$$", "".join(out))
    return re.sub(r"\s+", " ", t).strip()


_xb = _sql_datei("2026-12-03_xh10b_eine_richtung_je_id.sql")
_x11 = _sql_datei("2026-12-03_xh11b_verbund_naechster_partner.sql")
_x5 = _sql_datei("2026-12-03_xh5_firmen_verbund.sql")
_x10 = _sql_datei("2026-12-03_xh10a_verbund_tradeify.sql")
check("select 'Alle Firmen je ID', array['*'], false," in _xb and "where not exists (select 1 from public.firmen_verbund where name = 'Alle Firmen je ID')" in _xb,
      "XH10b: '*'-Zeile AUS angelegt, idempotent")
check("raise exception" not in _xb.lower().replace("raise exception 'probe", "") and "commit" not in _xb.lower().split("-- ═══ kontrolle")[0],
      "XH10b: Datei ohne raise/commit (läuft als eine Migration)")
# (1) bitgleich ohne '*': a00 ab der XH11b-Zeile, a01 ab der Verbund-Abfrage, Riegel/Lock/Claim nur mit den erwarteten Ergänzungen
_tr_b = _fn(_xb, "create or replace function public.trade_plans_verbund_richtung()")
_tr_11 = _fn(_x11, "create or replace function public.trade_plans_verbund_richtung()")
_cut = "if tg_op = 'UPDATE' and new.richtung is distinct from old.richtung and coalesce(array_length(public.prophos_gegen_firmen(new.master_firm), 1), 0) > 1"
_tb, _t11 = _norm(_tr_b), _norm(_tr_11)
check(_cut in _tb and _cut in _t11 and _tb[_tb.index(_cut):].replace("XH10b trade_plans_verbund_richtung", "XH11b trade_plans_verbund_richtung")
      == _t11[_t11.index(_cut):], "XH10b bitgleich: a00 ohne '*' = XH11b (ab Hand-Marke bis Ende)")
check(_tb.index("alle := public.prophos_verbund_alle(new.user_id);") < _tb.index(_cut) and "return new; end if; if tg_op = 'UPDATE' and new.richtung is distinct" in _tb,
      "XH10b: '*'-Zweig steht vor XH11b und endet immer mit return")
_gr_b, _gr_11 = _norm(_fn(_xb, "create or replace function public.trade_plans_verbund_richtung_gruppe()")), \
    _norm(_fn(_x11, "create or replace function public.trade_plans_verbund_richtung_gruppe()"))
_g_cut = "loop select richtung into m.richtung from public.trade_plans where id = m.id;"
check(_gr_b[_gr_b.index(_g_cut):].replace("XH10b ", "XH11b ") == _gr_11[_gr_11.index(_g_cut):]
      and "from public.firmen_verbund v where v.an and not ('*' = any (v.firmen)) order by v.id limit 1;" in _gr_b
      and "and (public.prophos_verbund_alle(p.user_id)).id is null" in _gr_b, "XH10b bitgleich: a01 ohne '*' = XH11b ('*'-Zeile kein Firmen-Verbund)")
_fk_b = _norm(_fn(_xb, "create or replace function public.prophos_gegenrichtung_frei_konto("))
_fk_5 = _norm(_fn(_x5, "create or replace function public.prophos_gegenrichtung_frei_konto("))
_fk_rueck = (_fk_b.replace("public.prophos_gegen_key(p_firma, p_user)", "public.prophos_gegen_key(p_firma)")
             .replace("public.prophos_gegen_firmen(p_firma, p_user)", "public.prophos_gegen_firmen(p_firma)")
             .replace("('*' = any (kset) or public.prophos_firma_key(p.master_firm) = any (kset))", "public.prophos_firma_key(p.master_firm) = any (kset)")
             .replace("select f.seit, f.konto_name, f.symbol, f.menge, f.firma_key from", "select f.seit, f.konto_name, f.symbol, f.menge from")
             .replace("(''*'' = any ($2) or f.firma_key = any ($2))", "f.firma_key = any ($2)")
             .replace(" || case when '*' = any (kset) then jsonb_build_object('hand_firma', h.firma_key) else '{}'::jsonb end;", ";")
             .replace("|| case when '*' = any (kset) then coalesce(' bei ' || h.firma_key, '') else '' end ", "")
             .replace("case when '*' = any (kset) then ' [eine Richtung je ID: ' || k || ']' when array_length(kset, 1) > 1",
                      "case when array_length(kset, 1) > 1"))
check(_fk_rueck == _fk_5, "XH10b bitgleich: Riegel frei_konto = XH5 bis auf '*' (kset ['*'] nur mit eingeschalteter '*'-Zeile)")
_gh_b = _norm(_fn(_xb, "create or replace function public.trade_plans_gegenhedge()"))
_gh_10 = _norm(_fn(_x10, "create or replace function public.trade_plans_gegenhedge()"))
_gh_rueck = (_gh_b.replace(" alle public.firmen_verbund;", "")
             .replace("alle := public.prophos_verbund_alle(new.user_id); ", "")
             .replace(" or (alle.id is not null and hart->>'art' = 'hand' and hart->>'hand_firma' is not null"
                      " and public.prophos_firma_key(hart->>'hand_firma') is distinct from k)", "")
             .replace("(k = any (array(select public.prophos_firma_key(y) from unnest(v.firmen) y)) or v.id = alle.id)",
                      "k = any (array(select public.prophos_firma_key(y) from unnest(v.firmen) y))"))
check(_gh_rueck == _gh_10, "XH10b bitgleich: Claim-Trigger = XH10a-Fix 2 bis auf vb (Hand andere Firma nur mit '*') und max_roll_min der '*'-Zeile")
_lk_b = _norm(_fn(_xb, "create or replace function public.trade_plans_gegen_verbund_lock()"))
check("v := coalesce(alle.name || ':' || new.user_id::text, public.prophos_gegen_key(new.master_firm));" in _lk_b
      and "'prophos_gegen_verbund:' || v" in _lk_b, "XH10b: Lock je ID nur mit '*', sonst Verbund-Name wie XH5")
# (2) MUSS 1–3
_dreh = _fn(_xb, "create or replace function public.prophos_plan_drehbar(", "$$;")
check(all(x in _dreh for x in ("Winning-Day-Farmer|Funded-Planer|Striking Apex", "wd_recoverer", "richtung_geschuetzt",
                                "hand_werte_at is null", "richtung_hand", "<> 'tsv2'", "p_vorrang"))
      and "!~ 'Pump Trade 2'" not in _dreh,
      "MUSS 1: eine Definition „drehbar“ — WD/Funded-Planer/Striking/Pump T2 (Zufallsrichtung) drehbar; Recoverer, Topstep, Hand, geschützt, Vorrang fest")
check(_xb.count("public.prophos_plan_drehbar(") >= 6, "MUSS 1: Trigger, Ausrichten und Tagesrichtung benutzen dieselbe Funktion")
check("create trigger trade_plans_a02_tagesrichtung_nachziehen after update of richtung, start_um, status, start_um_gestartet_at or delete" in _xb
      and "perform public.prophos_tagesrichtung_ausrichten(m.user_id, m.tag" in _xb
      and "select public.prophos_tagesrichtung_ausrichten(null, null, 'einschalten');" in _xb,
      "MUSS 2: Ausrichten beim Einschalten, nach jedem Planer-Insert und nach Richtung/Start/Status/Claim/Löschen (Review-Fund 1)")
_a02 = _fn(_xb, "create or replace function public.trade_plans_tagesrichtung_nachziehen()")
check("pg_trigger_depth() > 1" in _a02 and "t_alt is distinct from t_neu" in _a02 and "tg_op = 'DELETE'" in _a02,
      "a02: nur oberste Ebene, alter und neuer Tag, auch beim Löschen")
_a00 = _fn(_xb, "create or replace function public.trade_plans_verbund_richtung()")
_a00_alle = _a00[:_a00.index("bis hier XH10b")]
check("new.hedge_freigabe_at := null;" in _a00_alle and "hedge_freigabe_at = null," in _fn(_xb, "create or replace function public.prophos_tagesrichtung_ausrichten("),
      "Review-Fund 3: Drehung setzt die Hedge-Freigabe zurück (a00 + Ausrichten)")
check("jsonb_build_object('richtung_hand'," in _a00_alle, "Review-Fund 5: erlaubte Drehung von außen bleibt als Hand-Richtung stehen (wie XH11c)")
check("hart->>'hand_firma' is not null" in _fn(_xb, "create or replace function public.trade_plans_gegenhedge()"),
      "Review-Fund 7: Hand-Position ohne Firma zählt nicht als Verbund-Sperre")
_tri = _fn(_xb, "create or replace function public.prophos_id_tagesrichtung(")
check("fremd_positionen" in _tri and "p.status = 'open'" in _tri and "prophos_plan_gelesen" in _tri and "tag <= heute + 1" in _tri,
      "MUSS 3: Anker Stufe 1 = laufend inkl. Hand-Positionen und ungelesenem review, zur Planungszeit (Übernacht für morgen)")
check("and not (p.status = 'planned' and (p.hand_werte_at is not null or coalesce(p.mt5_baseline->'richtung_hand'->>'nach', '') = p.richtung))" in _tri,
      "Hand-Ausnahme: nur ein GEPLANTER Hand-Plan gibt dem Tag keine Richtung vor; gestartete zählen (Review-Fund 4)")
for _f in ("prophos_verbund_alle(uuid)", "prophos_gegen_firmen(text, uuid)", "prophos_gegen_key(text, uuid)", "prophos_tagesrichtung_ausrichten(uuid, date, text)"):
    check(f"revoke all on function public.{_f} from public, anon, authenticated;" in _xb, f"Rechte: {_f} nicht per RPC")


# (3) Modell der Stufen (Spiegel prophos_id_tagesrichtung) gegen die Probe-Fälle
def tagesrichtung(plaene, eigen=None, laufend=()):
    """plaene: dicts {r, t, fest, ungehedgt, hand, vorrang}; eigen = (r, t, ungehedgt) oder None; laufend: [(r, seit)]."""
    if laufend:
        return sorted(laufend, key=lambda x: -x[1])[0][0], 1
    fest = [p for p in plaene if p["fest"] and not p["hand"]]
    if fest:
        t0 = eigen[1] if eigen else 0
        return sorted(fest, key=lambda p: (not p["vorrang"], abs(p["t"] - t0), p["t"]))[0]["r"], 2
    for st in (3, 4):
        kand = [p for p in plaene if not p["fest"] and (st == 4 or p["ungehedgt"])]
        if eigen and (st == 4 or eigen[2]):
            kand = kand + [{"r": eigen[0], "t": eigen[1]}]
        if kand:
            return sorted(kand, key=lambda p: p["t"])[0]["r"], st
    return None, None


def P(r, t, fest=False, ungehedgt=False, hand=False, vorrang=False):
    return {"r": r, "t": t, "fest": fest or hand or vorrang, "ungehedgt": ungehedgt, "hand": hand, "vorrang": vorrang}


ftmo = P("buy", 600)
check(tagesrichtung([], ("buy", 600, False)) == ("buy", 4), "Modell: erster Plan des Tags bleibt (FTMO buy)")
check(tagesrichtung([ftmo], ("sell", 720, True)) == ("sell", 3), "Modell: ungehedgter Lucid sell folgt NICHT dem gehedgten FTMO")
check(tagesrichtung([P("sell", 720, ungehedgt=True)], ("buy", 600, False)) == ("sell", 3), "Modell: FTMO wird beim Ausrichten sell (ungehedgt zuerst)")
check(tagesrichtung([P("sell", 600), P("sell", 720, ungehedgt=True)], ("buy", 900, False)) == ("sell", 3), "Modell: WD-Farmer FNF buy → sell")
check(tagesrichtung([P("sell", 600), P("sell", 720, ungehedgt=True), P("buy", 1080, hand=True)], ("sell", 600, False)) == ("sell", 3),
      "Modell: Hand-Plan Apex buy zieht den Tag nicht um")
check(tagesrichtung([P("buy", 540, vorrang=True)], ("sell", 660, False)) == ("buy", 2), "Modell: Vorrang Tradeify gibt den ganzen Tag vor")
check(tagesrichtung([P("buy", 540, fest=True), P("sell", 1200, fest=True)], ("buy", 1150, False)) == ("sell", 2),
      "Modell: gemischte feste Pläne → zeitlich nächster (wie XH11b)")
check(tagesrichtung([P("buy", 600)], ("buy", 1200, False), laufend=[("sell", -10)]) == ("sell", 1), "Modell: laufende Position gibt die Richtung vor")
_probe = _sql_datei("2026-12-03_xh10b_probe.sql")
check("raise exception 'PROBE" in _probe and ":uid" in _probe and "set an = false" in _probe and "set an = true" in _probe
      and "extract(isodow from d) > 5" in _probe,
      "Probe-Datei: AUS und AN, endet mit raise (Rollback), ohne echte ID")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
