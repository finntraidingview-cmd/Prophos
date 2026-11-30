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
    if isinstance(roh, dict):
        for k, v in roh.items():
            if k in r and v is not None:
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
