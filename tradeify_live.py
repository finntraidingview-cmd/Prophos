# ════════════════════════════════════════════════════════════════════════════
# TRADEIFY LIVE (Elite Live / „Special Program“) — eigener Planer-Weg im Funded-Planer (TR1, Finn 30.11.2026)
# Finn (Diktat, geglättet): „Tradeify Special Program wie ein Add-on, wo ich Jacob reinpacke … Wie Apex Challenge: alles hochpumpen in einem
# Trade, aber nicht alles an einem Tag riskieren, sondern auf 2 Tage. SL 2.000–2.500, TP bis zum Ziel. Ziel zwischen 4.000 und 6.000, Zufall;
# verliere ich den ersten Trade, bleibt das Ziel gleich → TP dann ~6.000–8.000 (wie beim CFD-Planer). Lots 1–2 NQ. Hedge 1.500 € auf 4,5K.“
# Reward-Regel (Tradeify Elite Accelerator): 5 Tage ≥ 250 $ im Kalendermonat + > 4.500 $ Profit am Monatsende; Trailing-DD 4.500 $ (EOD), ab
# EOD-Hoch 4.600 $ fest bei +100 $; Limits 6 minis / 40 micros (über dem Lock 12 / 120).
# Konstrukt: side-session-notes …/2026-11-30_TR1_tradeify_reward_konstrukt.md (Slave 1).
#
# Gilt NUR für Konten mit accounts.echtgeld = true (Live-Add-on, TL1) + Tradeify Futures + account_type funded. Alle Beträge hier sind PROFIT
# (0-basiert: das Konto startet bei 0 $, so zeigt es TradingView/Tradovate). Reine Rechnung (kein Supabase, kein Flask) — app.py (fdp_planen)
# liest Konten, Pläne und Regeln und ruft nur diese Funktionen; Selbsttest tools/selftest_tl1_tradeify_live.py ohne Netz.
# ════════════════════════════════════════════════════════════════════════════
import hashlib
import math

TL_STANDARD = {
    "ziel": [4000, 6000],        # Profit-Ziel je Konto × Kalendermonat, fest gewürfelt (ganze $) — gerechnet ab dem Stand am Monatsanfang
    "puffer": [25, 40],          # TP = Rest bis Ziel + Puffer (Schlupf/Gebühren am Fill, wie der CFD-Planer)
    "sl": [2000, 2500],          # SL je Pump-Trade (Zufall) — nie näher als liq_puffer an den Trailing-Boden
    "kontrakte": [1, 2],         # NQ je Trade (Zufall, ganzzahlig) — 2 NQ = 20 micros < 40 (Limit bis zum Lock)
    "symbol": "NQ",
    "dd": 4500,                  # Trailing-Drawdown (EOD)
    "lock_eod": 4600,            # ab diesem EOD-Hoch steht der Boden fest …
    "lock_boden": 100,           # … bei +100 $
    "liq_puffer": 50,            # $ zwischen SL und Boden
    "sl_min": 100,               # darunter kein Trade
    "tp_min": 100,               # kleiner TP lohnt nicht (Rest kleiner → Ziel gilt als erreicht)
    "hedge": [1500, 4500],       # Fusion-Hedge: 1.500 € auf 4.500 $ Abstand zum Boden (wie der feste Funded-Satz, € je $ Abstand)
    # Stufe (b) WD-Phase (nach dem Monatsziel): Reward braucht 5 Tage ≥ 250 $ im Kalendermonat + > 4.500 $ Profit am Monatsende
    "wd": {
        "tage": 5,               # Tage ≥ min_tag im Monat (alle Trade-Tage zählen, auch der Pump-Tag)
        "min_tag": 250,          # $ Tagesgewinn, ab dem ein Tag zählt
        "tp": [260, 320],        # TP je WD-Trade (über 250 wegen Schlupf)
        "sl": [700, 900],        # SL je WD-Trade (Zufall), gedeckelt durch schutz und den Boden
        "kontrakte": [1, 1],     # NQ je WD-Trade
        "schutz": 4500,          # ist der Profit drüber, fällt er durch den SL nie darunter …
        "schutz_puffer": 20,     # … plus Puffer
        "schutz_ab": 4620,       # ab diesem Profit greift der Schutz (= schutz + Puffer + sl_min); darunter normaler WD-SL — sonst hinge das
                                 # Konto zwischen 4.500 und 4.620 fest (kein SL ≥ 100 möglich) und sammelte keine WD-Tage mehr (Kettensimulation)
        "sicher": 4600,          # Monatsende-Profit gilt ab hier als sicher > 4.500 (Ziel darunter → WD bis hierher)
        "hedge": [200, 250],     # Fusion-Hedge: 200 € je 250 $ SL
    },
}


def _zahl(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _spanne(v, std):
    try:
        lo, hi = [float(x) for x in (v or std)[:2]]
    except (TypeError, ValueError):
        lo, hi = [float(x) for x in std[:2]]
    return (hi, lo) if hi < lo else (lo, hi)


def tl_cfg(roh):
    """tl_regeln.tradeify (dict | None) → vollständige Regel: je Schlüssel DB-Wert, sonst Standard (unbekannte Schlüssel fallen weg)."""
    r = dict(TL_STANDARD)
    r["wd"] = dict(TL_STANDARD["wd"])
    if isinstance(roh, dict):
        for k, v in roh.items():
            if k == "wd":
                if isinstance(v, dict):   # Block je Schlüssel gemischt: fehlende WD-Werte bleiben Standard
                    r["wd"].update({kk: vv for kk, vv in v.items() if kk in TL_STANDARD["wd"] and vv is not None})
            elif k in r and v is not None:
                r[k] = v
    return r


def tl_wurf(schluessel):
    """Fester Wurf 0 ≤ u < 1 aus einem Text (wie der Handels-Würfel): derselbe Schlüssel ergibt in jedem Lauf dieselbe Zahl."""
    return int(hashlib.sha256(str(schluessel).encode("utf-8")).hexdigest()[:12], 16) / float(16 ** 12)


def tl_ziel(cfg, konto_id, monat):
    """Profit-Ziel dieses Kontos im Kalendermonat monat ('JJJJ-MM'), fest gewürfelt in cfg.ziel, ganze $. Neu erst im nächsten Monat."""
    lo, hi = _spanne(cfg.get("ziel"), TL_STANDARD["ziel"])
    return float(round(lo + tl_wurf(f"tl1|{konto_id}|{monat}") * (hi - lo)))


def tl_netto(balance, start, groesse):
    """Profit (0-basiert) aus der gelesenen Balance. Das Konto zeigt 0-basiert (Start 0); steht doch eine absolute Balance da (≥ halbe Kontogröße),
    zählt Balance − Kontogröße. None ohne Lesung."""
    b = _zahl(balance)
    if b is None:
        return None
    g = _zahl(groesse) or 0.0
    if g > 0 and b >= g / 2.0:
        return round(b - g, 2)
    s = _zahl(start) or 0.0
    if g > 0 and s >= g / 2.0:   # Start-Balance als Kontogröße eingetragen (absolut) → die Lesung ist schon Profit
        s = 0.0
    return round(b - s, 2)


def tl_boden(cfg, hoch_eod):
    """Trailing-Boden (Profit-$) aus dem höchsten Tagesschluss seit Start: hoch − dd, ab hoch ≥ lock_eod fest bei lock_boden. hoch < 0 zählt als 0
    (das Konto startet bei 0)."""
    h = max(0.0, _zahl(hoch_eod) or 0.0)
    if h >= (_zahl(cfg.get("lock_eod")) or 4600.0):
        return float(_zahl(cfg.get("lock_boden")) or 100.0)
    return round(h - (_zahl(cfg.get("dd")) or 4500.0), 2)


def tl_pump(cfg, z, monat_profit, netto, boden, rnd):
    """Pump-Trade des Tages → dict: aktion 'planen' | 'ziel' | 'aus', art 'pump', tp, sl, kontrakte, rest, z, boden, luft, grund.
    z = Monatsziel, monat_profit = Profit seit Monatsanfang, netto = Profit seit Kontostart (für den Boden). TP = Rest + Puffer (nach einem
    Verlust größer, das Ziel bleibt), SL Zufall cfg.sl, höchstens Luft zum Boden − liq_puffer."""
    rest = round(z - monat_profit, 2)
    luft = round(netto - boden, 2)
    out = {"art": "pump", "z": z, "rest": rest, "boden": boden, "luft": luft, "monat_profit": round(monat_profit, 2)}
    if rest < (_zahl(cfg.get("tp_min")) or 0.0):
        return dict(out, aktion="ziel", tp=None, sl=None, grund="Monatsziel erreicht")
    if luft <= 0:
        return dict(out, aktion="aus", grund=f"Balance nicht über dem Trailing-Boden ({round(boden)} $) — geblowt?")
    p_lo, p_hi = _spanne(cfg.get("puffer"), TL_STANDARD["puffer"])
    tp = float(round(rest + rnd.uniform(p_lo, p_hi)))
    s_lo, s_hi = _spanne(cfg.get("sl"), TL_STANDARD["sl"])
    sl = float(int(min(rnd.uniform(s_lo, s_hi), luft - (_zahl(cfg.get("liq_puffer")) or 0.0))))
    if sl < (_zahl(cfg.get("sl_min")) or 0.0):
        return dict(out, aktion="aus", grund=f"zu nah am Trailing-Boden (Luft {round(luft)} $)")
    k_lo, k_hi = _spanne(cfg.get("kontrakte"), TL_STANDARD["kontrakte"])
    kt = max(1, rnd.randint(int(k_lo), int(k_hi)))
    return dict(out, aktion="planen", tp=tp, sl=sl, kontrakte=kt)


def tl_hedge_basis(cfg, luft):
    """Hedge-Basis in € = fester Satz (cfg.hedge: € auf $) × Abstand zum Boden — 1.500 € bei 4.500 $ Luft, weniger, wenn das Konto näher am
    Boden steht (wie der feste Funded-Satz). None ohne Luft."""
    ab = _zahl(luft)
    if ab is None or ab <= 0:
        return None
    eur, auf = [_zahl(x) for x in (cfg.get("hedge") or TL_STANDARD["hedge"])[:2]]
    if not (eur and eur > 0 and auf and auf > 0):
        return None
    return round(eur / auf * ab, 2)


def tl_wd_tage(tag_pl, cfg):
    """Anzahl Tage mit Tagesgewinn ≥ wd.min_tag aus {CME-Tag: $} (Profit je Tag im Monat)."""
    m = _zahl((cfg.get("wd") or {}).get("min_tag"))
    m = 250.0 if m is None else m
    return sum(1 for v in (tag_pl or {}).values() if (_zahl(v) or 0.0) >= m)


def tl_wd(cfg, netto, boden, ziel_abs, wd_tage, rnd):
    """WD-Trade des Tages, sobald das Monatsziel steht → dict: aktion 'planen' | 'ziel' | 'aus', art 'wd', tp, sl, kontrakte, soll, wd_tage, grund.
    soll = max(Monatsziel (absolut, Profit), wd.sicher). WD läuft, solange wd_tage < wd.tage ODER netto < soll; danach halten (aktion 'ziel').
    SL Zufall wd.sl, nie so groß, dass der Profit unter wd.schutz (+Puffer) fällt, sobald er drüber steht, und nie näher als liq_puffer am Boden."""
    w = cfg.get("wd") or TL_STANDARD["wd"]
    soll = max(_zahl(ziel_abs) or 0.0, _zahl(w.get("sicher")) or 4600.0)
    tage_soll = int(_zahl(w.get("tage")) or 5)
    out = {"art": "wd", "soll": round(soll, 2), "wd_tage": int(wd_tage or 0), "wd_soll": tage_soll}
    if int(wd_tage or 0) >= tage_soll and netto >= soll:
        return dict(out, aktion="ziel", tp=None, sl=None, grund=f"Monat fertig: {int(wd_tage)} Tage ≥ {round(_zahl(w.get('min_tag')) or 250)} $ und Profit {round(netto)} $ ≥ {round(soll)} $ — halten")
    luft = round(netto - boden, 2)
    if luft <= 0:
        return dict(out, aktion="aus", grund=f"Balance nicht über dem Trailing-Boden ({round(boden)} $) — geblowt?")
    t_lo, t_hi = _spanne(w.get("tp"), TL_STANDARD["wd"]["tp"])
    tp = float(round(rnd.uniform(t_lo, t_hi)))
    s_lo, s_hi = _spanne(w.get("sl"), TL_STANDARD["wd"]["sl"])
    sl = min(rnd.uniform(s_lo, s_hi), luft - (_zahl(cfg.get("liq_puffer")) or 0.0))
    schutz = _zahl(w.get("schutz")) or 4500.0
    schutz_ab = _zahl(w.get("schutz_ab"))
    if netto >= (schutz if schutz_ab is None else max(schutz, schutz_ab)):   # über der Schutzlinie: der SL drückt den Profit nie unter 4.500
        sl = min(sl, netto - schutz - (_zahl(w.get("schutz_puffer")) or 0.0))
    sl = float(int(sl))
    if sl < (_zahl(cfg.get("sl_min")) or 0.0):
        return dict(out, aktion="aus", grund=f"WD: SL zu klein ({int(sl)} $) — Profit {round(netto)} $ zu nah an {round(schutz)} $ bzw. am Boden, kein Trade")
    k_lo, k_hi = _spanne(w.get("kontrakte"), TL_STANDARD["wd"]["kontrakte"])
    kt = max(1, rnd.randint(int(k_lo), int(k_hi)))
    return dict(out, aktion="planen", tp=tp, sl=sl, kontrakte=kt, luft=luft)


def tl_wd_hedge_basis(cfg, sl):
    """Hedge-Basis in € für einen WD-Trade = wd.hedge (€ auf $) × SL — 200 € je 250 $."""
    s = _zahl(sl)
    if s is None or s <= 0:
        return None
    eur, auf = [_zahl(x) for x in ((cfg.get("wd") or {}).get("hedge") or TL_STANDARD["wd"]["hedge"])[:2]]
    if not (eur and eur > 0 and auf and auf > 0):
        return None
    return round(eur / auf * s, 2)
