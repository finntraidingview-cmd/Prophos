"""Selbsttest XH9 (03.12.2026): Handels-Würfel je FIRMA (planer_handel_wuerfel, Zeile planer 'firma:<Schlüssel>' je Unternehmen).
Finn: Blue Guardian + Tradeify CFD wieder an, „mit Pausentag 50 %“. Prüft ohne Netz (app.py importiert, DB-Leser gestubbt):
  - tw_firma_pct_von: Schlüssel nach _ap_norm(_firm_norm()), je Unternehmen, ungültige Werte → None
  - tw_pause_grund: Firmen-Zeile ersetzt den Planer-Wert nur für Konten dieser Firma; andere Firmen bitgleich; Unternehmen erbt nicht;
    Firmen-Wurf TW3 bleibt davor; Anteil über 4000 Konten ≈ Erwartung
Aufruf: python3 tools/selftest_xh9_firmen_wuerfel.py"""
import contextlib
import io
import os
import sys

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


app.tw_hand_konten = lambda tag, frisch=False: set()          # keine Hand-Marken
app.tw_ausnahmen = lambda tag, *a, **k: []                    # keine Ausnahmen
KTX = {"ok": True, "gid_von": {"uE": "gEmin"}, "zeilen": {}, "ht": frozenset({"uH"}), "memo": {}}
W = {("challenge_cfd", ""): 85, ("funded_cfd", ""): 85, ("firma_je_id", ""): 90,
     ("firma:blueguardian", ""): 50, ("firma:tradeifycfd", ""): 50,
     ("firma:blueguardian", "gEmin"): 50, ("firma:tradeifycfd", "gEmin"): 50}
TAG = "2026-12-03"

check(app.tw_firma_pct_von(W, "Blue Guardian", None) == 50.0 and app.tw_firma_pct_von(W, "Tradeify CFD", "") == 50.0
      and app.tw_firma_pct_von(W, "TradeifyCFD", "gEmin") == 50.0, "Schlüssel: Blue Guardian / Tradeify CFD (auch Schreibweise TradeifyCFD), je Unternehmen")
check(app.tw_firma_pct_von(W, "FTMO", "") is None and app.tw_firma_pct_von(W, "Tradeify", "") is None, "andere Firmen / Tradeify Futures → keine Firmen-Zeile")
check(app.tw_firma_pct_von(W, "Blue Guardian", "gAndere") is None, "Unternehmen ohne eigene Zeile erbt nicht (wie TW1)")
check(app.tw_firma_pct_von({("firma:blueguardian", ""): 150}, "Blue Guardian", "") is None and app.tw_firma_pct_von(W, "", "") is None,
      "ungültiger Wert (> 100) / leere Firma → None")
check(app.tw_firma_pct("uH", "Blue Guardian", W, {"ok": False}) is None, "Kontext nicht lesbar → None (Planer-Wert wie bisher)")


def anteil(planer, uid, firma, n=4000):
    h = 0
    for i in range(n):
        if app.tw_pause_grund(planer, {"id": f"konto-{i}", "user_id": f"{uid}", "firm": firma}, TAG, W, KTX) is None:
            h += 1
    return h / n


# HT: Firmen-Wurf TW3 90 % je ID × Firma (bei einer ID entweder ganz oder gar nicht) — deshalb über viele IDs mitteln
def anteil_ids(planer, firma, uids, n_konten=40):
    h = n = 0
    for u in uids:
        KTX["gid_von"].setdefault(u, None) if u.startswith("uE") else None
        for i in range(n_konten):
            n += 1
            if app.tw_pause_grund(planer, {"id": f"{u}-k{i}", "user_id": u, "firm": firma}, TAG, W, KTX) is None:
                h += 1
    return h / n


ht_ids = [f"uH{i}" for i in range(100)]
a_bg = anteil_ids("challenge_cfd", "Blue Guardian", ht_ids)
a_tc = anteil_ids("funded_cfd", "Tradeify CFD", ht_ids)
a_ftmo = anteil_ids("challenge_cfd", "FTMO", ht_ids)
check(0.39 < a_bg < 0.51, f"HT Blue Guardian Challenge: handelt ≈ 0,9 × 50 % = 45 % ({a_bg:.3f})")
check(0.39 < a_tc < 0.51, f"HT Tradeify CFD Funded-CFD-Planer: handelt ≈ 45 % ({a_tc:.3f})")
check(0.70 < a_ftmo < 0.83, f"HT FTMO unverändert ≈ 0,9 × 85 % = 76,5 % ({a_ftmo:.3f})")
for i in range(100):
    KTX["gid_von"][f"uE{i}"] = "gEmin"
emin_ids = [f"uE{i}" for i in range(100)]
e_bg = anteil_ids("challenge_cfd", "Blue Guardian", emin_ids)
e_ftmo = anteil_ids("challenge_cfd", "FTMO", emin_ids)
check(0.46 < e_bg < 0.54, f"Emin Blue Guardian: eigene Zeile 50 %, kein TW3 (Emin hat keine firma_je_id-Zeile) ≈ 50 % ({e_bg:.3f})")
check(e_ftmo == 1.0, f"Emin FTMO: keine Zeile → 100 % wie bisher ({e_ftmo:.3f})")
# Bitgleich: ohne Firmen-Zeilen derselbe Ausgang wie vorher für jedes Konto
W0 = {k: v for k, v in W.items() if not k[0].startswith("firma:")}
gleich = all((app.tw_pause_grund("challenge_cfd", {"id": f"k{i}", "user_id": f"uH{i % 7}", "firm": f}, TAG, W, KTX) is None)
             == (app.tw_pause_grund("challenge_cfd", {"id": f"k{i}", "user_id": f"uH{i % 7}", "firm": f}, TAG, W0, KTX) is None)
             for i in range(500) for f in ("FTMO", "FundingPips", "The5%ers", "Tradeify", "Lucid Trading"))
check(gleich, "andere Firmen: mit und ohne Firmen-Zeilen identischer Ausgang (bitgleich)")
g = app.tw_pause_grund("challenge_cfd", {"id": "x", "user_id": "uH1", "firm": "Blue Guardian"}, TAG, {("firma:blueguardian", ""): 0}, KTX)
check(bool(g) and g.startswith("Pause-Tag") and "0 %" in g, f"Firmen-Zeile 0 % → Pause-Tag mit Prozent im Grund ({g})")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
