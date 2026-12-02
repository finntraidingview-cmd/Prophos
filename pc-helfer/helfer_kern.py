"""KI-Helfer Version 0 — der rechnende Kern (KA3, 02.12.2026).

Alles hier ist REIN RECHNEND und ohne Windows testbar (Selbsttest am Mac): Mausbahn, Skalierung Foto ↔ Bildschirm, Prüfung einer
Aktion, Sperr-Entscheid vor jeder Aktion, Tasten-Namen, PNG ohne Zusatzpakete. Die Windows-Teile (Bildschirmfoto, echte Maus und
Tastatur, Fenstertitel, Haken für „Mensch am PC“) liegen in windows_io.py, die Schleife in ki_helfer.py.

Der Helfer denkt nicht und kennt keine Firmen: er führt genau einen Schritt aus, den der Kopf über das Prophos-Backend schickt,
und meldet Foto + Fenstertitel zurück. Sicherheit doppelt: der Kopf entscheidet, der Helfer verweigert hart, was auf der Sperrliste
steht (zweite Linie).
"""
import math
import random
import re
import struct
import zlib

VERSION = "0.2.0"

# ── Zeiten (Jitter-Regel: nie fest, immer gewürfelt) ─────────────────────────
ABHOLEN_LEERLAUF_S = (8.0, 15.0)        # ohne Auftrag: so oft fragen
ABHOLEN_NACH_SCHRITT_S = (0.3, 0.9)     # nach einer Meldung gleich wieder fragen
ABHOLEN_FEHLER_S = (20.0, 60.0)         # Backend nicht erreichbar → länger warten
NACH_AKTION_S = (0.4, 1.2)              # nach jeder Aktion kurz warten, dann Foto
FREI_MAX_ALTER_S = 4.0                  # frei-Stand vom Backend höchstens so alt
MENSCH_PAUSE_S = (180.0, 300.0)         # Mensch am PC → so lange nichts tun
HANDLAUF_SPERRE_S = 15 * 60.0           # wie order_bot.HANDLAUF_SPERRE_S

FOTO_MAX_BREITE = 1280                  # Foto für den Kopf: höchstens so breit
FOTO_MAX_BYTES = 600 * 1024
TEXT_MAX = 500                          # tippen: höchstens so viele Zeichen je Schritt
WARTEN_MAX_S = 30.0
SCROLL_MAX = 15

AKTIONEN = ("foto", "maus_bewegen", "klick", "doppelklick", "rechtsklick", "tippen", "taste", "scrollen", "url_oeffnen", "warten")
MIT_KOORDINATEN = ("maus_bewegen", "klick", "doppelklick", "rechtsklick", "scrollen")

# Harte Sperrliste (zweite Linie neben dem Kopf, in ki_helfer_config.json erweiterbar, nie verkürzbar): Fenstertitel, in denen der
# Helfer nichts klickt und nichts tippt — TopstepX (Klickverbot) und die Order-/Handelsdialoge von MetaTrader 5.
SPERR_TITEL_FEST = (
    "topstepx", "topstep x",
    "neuer auftrag", "new order", "order ändern", "modify order", "position ändern", "modify position", "auftrag ändern",
    "one click trading", "one-click trading", "market watch: trade", "handelsfenster",
)
# Muster (Regex, ohne Groß/klein) — KA3b: dieselben Handels-Fenster wie der Kopf (ki_kopf.RE_ORDERFENSTER) plus TradingView-Charttitel:
#  · MT5-Orderdialog „Order“/„Auftrag“ (auch „#123“), MT5-Hauptfenster („12345678 - FTMO-Demo: Demo Account - Hedge - …“, „[EURUSD,H1]“)
#  · TradingView/TopstepX im Titel, und der Charttitel OHNE das Wort TradingView („NQ1! 27,238.75 ▼ −1.18% Nicht benannt“ — so heißt der Puls-Tab)
SPERR_TITEL_MUSTER_FEST = (
    r"^\s*(order|auftrag)(\s*#?\s*\d+)?\s*$",
    r"topstep\s*x|tradingview|trading\s*view|metatrader|\bmt[45]\b|terminal64|order\s*(maske|ticket|entry|fenster|window)|new order|neue order|"
    r"place order|trading\s*panel|demo account|real account|- (hedge|netting) -|\[[a-z0-9.#_]+,\s*(m|h|d|w|mn)\d*\]",
    r"^\S{1,24}\s+[\d.,]+\s*[▲▼△▽]\s*[−+\-]?[\d.,]+\s*%",
)
# Prozesse, in deren Fenstern der Helfer nie klickt/tippt (wie ki_kopf.GESPERRTE_PROZESSE)
SPERR_PROZESSE_FEST = ("terminal64", "terminal.exe", "metatrader", "metaeditor", "topstepx", "tradingview")
# Fokus-Arten, in die nie getippt wird (wie ki_kopf.GEHEIM_FOKUS)
GEHEIM_FOKUS = ("password", "passwort", "kennwort", "kreditkarte", "card", "cc", "otp", "code")

# Tasten, die der Helfer nie drückt: Handels-Kürzel (MT5 F9 = neuer Auftrag; TradingView Umschalt+B/S, Alt+B/S = Kaufen/Verkaufen)
GESPERRTE_TASTEN_FEST = ("f9", "shift+b", "shift+s", "alt+b", "alt+s", "ctrl+b", "ctrl+s")

VK = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "backspace": 0x08, "delete": 0x2E, "entf": 0x2E,
    "space": 0x20, "leer": 0x20, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "hoch": 0x26, "runter": 0x28, "links": 0x25,
    "rechts": 0x27, "home": 0x24, "pos1": 0x24, "end": 0x23, "ende": 0x23, "pageup": 0x21, "pagedown": 0x22, "bildauf": 0x21,
    "bildab": 0x22, "ctrl": 0x11, "strg": 0x11, "alt": 0x12, "shift": 0x10, "umschalt": 0x10, "win": 0x5B,
}
for _i in range(1, 13):
    VK[f"f{_i}"] = 0x6F + _i
for _c in "abcdefghijklmnopqrstuvwxyz0123456789":
    VK[_c] = ord(_c.upper())
MODIFIKATOREN = {"ctrl", "strg", "alt", "shift", "umschalt", "win"}
_KANON = {"strg": "ctrl", "umschalt": "shift", "return": "enter", "escape": "esc", "entf": "delete", "leer": "space", "hoch": "up",
          "runter": "down", "links": "left", "rechts": "right", "pos1": "home", "ende": "end", "bildauf": "pageup", "bildab": "pagedown"}


def gestreut(spanne, rnd=None):
    """Zufallswert in [a, b] (Jitter-Regel)."""
    r = rnd or random
    a, b = spanne
    return r.uniform(float(a), float(b))


# ── Skalierung Foto ↔ Bildschirm ─────────────────────────────────────────────
def foto_groesse(bild_b, bild_h, max_kante=FOTO_MAX_BREITE):
    """REIN RECHNEND: Größe des Fotos für den Kopf — längste Kante höchstens max_kante (KA3b: auch Hochformat/Doppel-Monitor),
    nie größer als der Bildschirm, Seitenverhältnis bleibt."""
    b, h = int(bild_b), int(bild_h)
    if b <= 0 or h <= 0:
        raise ValueError("Bildschirmgröße unbekannt")
    f = min(1.0, float(max_kante) / max(b, h))
    return max(1, min(int(max_kante), round(b * f))), max(1, min(int(max_kante), round(h * f)))


def foto_zu_bildschirm(x, y, foto, bild):
    """REIN RECHNEND: Pixel im zuletzt gelieferten Foto → physische Bildschirm-Pixel.
    foto = {b, h}; bild = {x, y, b, h} (virtueller Bildschirm in physischen Pixeln, der Helfer läuft DPI-bewusst — die Windows-
    Skalierung 125/150 % steckt damit schon in b/h). → (bx, by), auf den Bildschirm begrenzt. ValueError bei Unsinn."""
    fb, fh = int(foto["b"]), int(foto["h"])
    bx0, by0, bb, bh = int(bild.get("x", 0)), int(bild.get("y", 0)), int(bild["b"]), int(bild["h"])
    if fb <= 0 or fh <= 0 or bb <= 0 or bh <= 0:
        raise ValueError("Foto- oder Bildschirmgröße fehlt")
    fx, fy = float(x), float(y)
    if not (math.isfinite(fx) and math.isfinite(fy)):
        raise ValueError("Koordinate keine Zahl")
    if fx < 0 or fy < 0 or fx > fb or fy > fh:
        raise ValueError(f"Koordinate ({fx:g}, {fy:g}) außerhalb des Fotos {fb}×{fh}")
    sx, sy = bb / fb, bh / fh
    px = bx0 + min(bb - 1, int(round(fx * sx + (sx - 1) / 2)))     # Mitte des Foto-Pixels
    py = by0 + min(bh - 1, int(round(fy * sy + (sy - 1) / 2)))
    return px, py


def bildschirm_zu_foto(px, py, foto, bild):
    """REIN RECHNEND: Umkehrung (für Protokoll/Test): physische Pixel → Foto-Pixel."""
    fb, fh = int(foto["b"]), int(foto["h"])
    bb, bh = int(bild["b"]), int(bild["h"])
    return (int((px - int(bild.get("x", 0))) * fb / bb), int((py - int(bild.get("y", 0))) * fh / bh))


def norm_absolut(px, py, bild):
    """REIN RECHNEND: physische Pixel → SendInput-Absolutwerte 0…65535 über den virtuellen Bildschirm (MOUSEEVENTF_VIRTUALDESK)."""
    bx0, by0, bb, bh = int(bild.get("x", 0)), int(bild.get("y", 0)), int(bild["b"]), int(bild["h"])
    nx = round((px - bx0) * 65535 / max(1, bb - 1))
    ny = round((py - by0) * 65535 / max(1, bh - 1))
    return max(0, min(65535, nx)), max(0, min(65535, ny))


# ── Mausbahn ────────────────────────────────────────────────────────────────
def ziel_streuen(px, py, bild, rnd=None, max_px=3):
    """REIN RECHNEND: Ziel nicht exakt auf die Knopfmitte — wenige Pixel gestreut (näher an der Mitte häufiger), im Bildschirm."""
    r = rnd or random
    w = r.uniform(0, 2 * math.pi)
    d = min(max_px, abs(r.gauss(0, max_px / 2.0)))
    x = int(round(px + d * math.cos(w)))
    y = int(round(py + d * math.sin(w)))
    bx0, by0 = int(bild.get("x", 0)), int(bild.get("y", 0))
    return max(bx0, min(bx0 + int(bild["b"]) - 1, x)), max(by0, min(by0 + int(bild["h"]) - 1, y))


def bahn_dauer(strecke, rnd=None):
    """REIN RECHNEND: Dauer einer Bewegung in s — wächst mit der Strecke (Fitts-ähnlich), gestreut."""
    r = rnd or random
    d = max(0.0, float(strecke))
    return (0.18 + 0.11 * math.log2(1 + d / 30.0)) * r.uniform(0.85, 1.25)


def _glatt(t, k):
    """Weg-Anteil zur Zeit t (0…1): erst schnell, vor dem Ziel langsamer (ease-out mit Stärke k)."""
    return 1 - (1 - t) ** k


def mausbahn(start, ziel, rnd=None, takt_s=0.011):
    """REIN RECHNEND: Punkte einer menschlich ruhigen Bewegung von start nach ziel (ganze Pixel).
    → [(x, y, pause_s), …]; der letzte Punkt ist genau ziel. Leicht geschwungene Bahn (kubische Bézierkurve mit seitlich gewürfelten
    Stützpunkten), erst schneller, vor dem Ziel langsamer, gelegentlich ein kleiner Stopp, Dauer nach Strecke — nie zweimal gleich."""
    r = rnd or random
    (x0, y0), (x1, y1) = (float(start[0]), float(start[1])), (float(ziel[0]), float(ziel[1]))
    dx, dy = x1 - x0, y1 - y0
    d = math.hypot(dx, dy)
    if d < 1.0:
        return [(int(x1), int(y1), r.uniform(0.01, 0.03))]
    nx, ny = -dy / d, dx / d                                          # Senkrechte zur Strecke
    bogen = d * r.uniform(0.04, 0.16) * r.choice((-1, 1))
    c1 = (x0 + dx * r.uniform(0.2, 0.4) + nx * bogen * r.uniform(0.6, 1.2), y0 + dy * r.uniform(0.2, 0.4) + ny * bogen * r.uniform(0.6, 1.2))
    c2 = (x0 + dx * r.uniform(0.6, 0.8) + nx * bogen * r.uniform(0.2, 0.7), y0 + dy * r.uniform(0.6, 0.8) + ny * bogen * r.uniform(0.2, 0.7))
    dauer = bahn_dauer(d, r)
    n = max(6, int(dauer / takt_s))
    k = r.uniform(2.2, 3.2)
    stopp_bei = r.uniform(0.35, 0.75) if (d > 250 and r.random() < 0.35) else None
    punkte = []
    letzt = None
    for i in range(1, n + 1):
        t = _glatt(i / n, k)
        u = 1 - t
        bx = u ** 3 * x0 + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * x1
        by = u ** 3 * y0 + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * y1
        p = (int(round(bx)), int(round(by)))
        pause = takt_s * r.uniform(0.8, 1.3)
        if stopp_bei is not None and i / n >= stopp_bei:
            pause += r.uniform(0.03, 0.09)
            stopp_bei = None
        if p == letzt:
            if punkte:
                punkte[-1] = (punkte[-1][0], punkte[-1][1], punkte[-1][2] + pause)
            continue
        punkte.append((p[0], p[1], pause))
        letzt = p
    if (punkte[-1][0], punkte[-1][1]) != (int(x1), int(y1)):
        punkte.append((int(x1), int(y1), takt_s))
    return punkte


def bahn_begrenzen(punkte, bild):
    """REIN RECHNEND: jeden Punkt in den virtuellen Bildschirm ziehen (die Bézierkurve darf am Rand nicht hinausschießen)."""
    bx0, by0 = int(bild.get("x", 0)), int(bild.get("y", 0))
    bx1, by1 = bx0 + int(bild["b"]) - 1, by0 + int(bild["h"]) - 1
    return [(max(bx0, min(bx1, x)), max(by0, min(by1, y)), p) for x, y, p in punkte]


# ── Aktion prüfen ───────────────────────────────────────────────────────────
def taste_zerlegen(tasten):
    """REIN RECHNEND: 'ctrl+a' / 'Strg+Umschalt+Tab' / 'enter' → (modifikatoren [kanonisch], haupttaste [kanonisch]). ValueError."""
    teile = [t.strip().lower() for t in str(tasten or "").replace(" ", "").split("+") if t.strip()]
    if not teile:
        raise ValueError("tasten fehlt")
    if len(teile) > 4:
        raise ValueError("zu viele Tasten auf einmal")
    for t in teile:
        if t not in VK:
            raise ValueError(f"unbekannte Taste {t!r}")
    kanon = [_KANON.get(t, t) for t in teile]
    *mods, haupt = kanon
    if any(m not in {"ctrl", "alt", "shift", "win"} for m in mods):
        raise ValueError("Modifikator nur vor der Haupttaste (ctrl/alt/shift/win)")
    return sorted(set(mods)), haupt


def taste_gesperrt(tasten, gesperrt=GESPERRTE_TASTEN_FEST):
    """REIN RECHNEND: ist diese Tastenkombination gesperrt (Handels-Kürzel)?"""
    mods, haupt = taste_zerlegen(tasten)
    kombi = "+".join(mods + [haupt])
    for g in gesperrt:
        gm, gh = taste_zerlegen(g)
        if "+".join(gm + [gh]) == kombi:
            return True
    return False


def aktion_pruefen(aktion, foto, gesperrte_tasten=GESPERRTE_TASTEN_FEST):
    """REIN RECHNEND: Form einer Aktion vom Kopf prüfen (nicht die Sperre — die prüft sperre_entscheid). → (ok, grund)."""
    if not isinstance(aktion, dict):
        return False, "aktion ist kein Objekt"
    typ = aktion.get("typ")
    if typ not in AKTIONEN:
        return False, f"unbekannte Aktion {typ!r}"
    if typ in MIT_KOORDINATEN:
        if not foto:
            return False, "noch kein Foto — Koordinaten haben keinen Bezug (erst typ foto)"
        try:
            x, y = float(aktion.get("x")), float(aktion.get("y"))
        except (TypeError, ValueError):
            return False, "x/y fehlen"
        if not (0 <= x <= int(foto["b"]) and 0 <= y <= int(foto["h"])):
            return False, f"x/y außerhalb des Fotos {foto['b']}×{foto['h']}"
    if typ == "tippen":
        t = aktion.get("text")
        if not isinstance(t, str) or not t:
            return False, "text fehlt"
        if len(t) > TEXT_MAX:
            return False, f"text länger als {TEXT_MAX} Zeichen"
    if typ == "taste":
        try:
            if taste_gesperrt(aktion.get("tasten"), gesperrte_tasten):
                return False, f"Taste {aktion.get('tasten')!r} ist gesperrt (Handels-Kürzel)"
        except ValueError as e:
            return False, str(e)
    if typ == "url_oeffnen":
        u = str(aktion.get("text") or aktion.get("url") or "")
        if not re.fullmatch(r"https://[^\s\"'<>]{4,500}", u):
            return False, "url_oeffnen nur mit https://-Adresse"
    if typ == "warten":
        try:
            s = float(aktion.get("sekunden"))
        except (TypeError, ValueError):
            return False, "sekunden fehlt"
        if not (0 < s <= WARTEN_MAX_S):
            return False, f"warten nur 0–{WARTEN_MAX_S:g} s"
    if typ == "scrollen":
        try:
            m = int(aktion.get("menge", -3))
        except (TypeError, ValueError):
            return False, "menge keine Zahl"
        if m == 0 or abs(m) > SCROLL_MAX:
            return False, f"menge 1–{SCROLL_MAX} (negativ = nach unten)"
    return True, ""


# ── Sperre vor jeder Aktion ─────────────────────────────────────────────────
def titel_gesperrt(titel, extra_titel=(), extra_muster=()):
    """REIN RECHNEND: steht dieser Fenstertitel auf der Sperrliste? → passender Eintrag oder ''."""
    t = str(titel or "").strip().lower()
    if not t:
        return ""
    for s in tuple(SPERR_TITEL_FEST) + tuple(str(x).lower() for x in extra_titel if str(x).strip()):
        if s in t:
            return s
    for m in tuple(SPERR_TITEL_MUSTER_FEST) + tuple(extra_muster):
        try:
            if re.search(m, t, re.I):
                return m
        except re.error:
            continue
    return ""


def prozess_gesperrt(prozess, extra=()):
    """REIN RECHNEND: Prozessname (z. B. 'terminal64.exe') auf der Sperrliste? → Eintrag oder ''."""
    p = str(prozess or "").strip().lower()
    if not p:
        return ""
    for s in tuple(SPERR_PROZESSE_FEST) + tuple(str(x).lower() for x in extra if str(x).strip()):
        if s in p:
            return s
    return ""


def handels_fenster(titel, prozess, cfg=None):
    """REIN RECHNEND: liegt hier ein Handels-Fenster (Titel oder Prozess)? → Grund oder ''."""
    cfg = cfg or {}
    g = titel_gesperrt(titel, cfg.get("sperr_titel") or (), cfg.get("sperr_muster") or ())
    if g:
        return f"Fenster „{str(titel)[:60]}“ ({g[:40]})"
    g = prozess_gesperrt(prozess, cfg.get("sperr_prozesse") or ())
    return f"Prozess {str(prozess)[:40]} ({g})" if g else ""


def handlauf_frisch(mtime, jetzt):
    """REIN RECHNEND: Puls-Handlauf-Sperre (puls_handlauf.lock neben dem Bot) gilt ≤ 15 min — wie order_bot.handlauf_sperre_frisch."""
    try:
        alt = float(jetzt) - float(mtime)
    except (TypeError, ValueError):
        return False
    return 0 <= alt <= HANDLAUF_SPERRE_S


def sperre_entscheid(lage, aktion, jetzt, cfg=None):
    """REIN RECHNEND: darf diese Aktion JETZT laufen? lage = Momentaufnahme des PCs:
      frei (bool vom Backend), frei_at (Zeitpunkt der Antwort), not_aus (bool), gesperrt_bildschirm (bool), mensch_bis (Zeitpunkt),
      puls_laeuft (bool: Handlauf-Sperre frisch oder Echo-Tipp-Sperre belegt), titel_vorn, titel_ziel (Fenster unter dem Zielpunkt),
      passwortfeld (True/False/None = nicht prüfbar).
    → (ok, code, grund). Reihenfolge: Not-Aus, Sperre Backend, Bildschirm gesperrt, Mensch, Puls, Sperrliste, Passwort."""
    cfg = cfg or {}
    typ = (aktion or {}).get("typ")
    if lage.get("not_aus"):
        return False, "not_aus", "Not-Aus gedrückt bzw. Stopp-Datei da"
    fa = lage.get("frei_at")
    if lage.get("frei") is not True:
        return False, "gesperrt", "Prophos sperrt den PC (" + str(lage.get("frei_grund") or "frei: false") + ")"
    if fa is None or not (0 <= jetzt - float(fa) <= FREI_MAX_ALTER_S):
        return False, "frei_alt", f"frei-Stand älter als {FREI_MAX_ALTER_S:g} s — erst neu fragen"
    if lage.get("gesperrt_bildschirm"):
        return False, "bildschirm_gesperrt", "Bildschirm gesperrt bzw. Windows-Sicherheitsdialog vorn"
    if (lage.get("mensch_bis") or 0) > jetzt:
        return False, "mensch", "Mensch am PC — Pause"
    if typ in ("foto", "warten"):
        return True, "", ""                                          # nur schauen/warten: keine Eingabe am PC
    if lage.get("puls_laeuft"):
        return False, "puls", "Puls/Echo arbeitet gerade auf diesem PC"
    if not str(lage.get("titel_vorn") or "").strip() and not str(lage.get("prozess_vorn") or "").strip():
        return False, "fenster_unbekannt", "Vordergrundfenster nicht feststellbar — ohne das wird nicht geklickt/getippt"
    for t, p in (("titel_vorn", "prozess_vorn"), ("titel_ziel", "prozess_ziel")):
        g = handels_fenster(lage.get(t), lage.get(p), cfg)
        if g:
            return False, "handelsfenster", g + " — Handels-Fenster, dort klickt nur Puls oder Finn"
    if typ in ("tippen", "taste"):
        if lage.get("passwortfeld") is True or str(lage.get("fokus") or "").lower() in GEHEIM_FOKUS:
            return False, "passwort", "Passwort-/Code-/Kartenfeld hat den Fokus — Version 0 tippt dort nicht"
    return True, "", ""


def mensch_erkannt(soll, ist, toleranz=4):
    """REIN RECHNEND: weicht die Mausposition nach unserem Schritt ab? (zweiter Weg neben dem Eingabe-Haken: Fernsteuerung wie
    Parsec kann als „eingespeist“ markiert ankommen)."""
    if soll is None or ist is None:
        return False
    return abs(int(soll[0]) - int(ist[0])) > toleranz or abs(int(soll[1]) - int(ist[1])) > toleranz


class NotAusTaste:
    """REIN RECHNEND: Not-Aus = dieselbe Taste (Pause oder F12) dreimal innerhalb von fenster_s, nur echte (nicht eingespeiste) Tasten."""

    def __init__(self, fenster_s=2.5, n=3):
        self.fenster_s, self.n, self.zeiten = fenster_s, n, {}

    def taste(self, name, t):
        if name not in ("pause", "f12"):
            self.zeiten.clear()
            return False
        z = [x for x in self.zeiten.get(name, []) if t - x <= self.fenster_s] + [t]
        self.zeiten = {name: z}
        return len(z) >= self.n


# ── Status-Zeile ─────────────────────────────────────────────────────────────
def status_zeile(zustand, auftrag=None, grund=None):
    """REIN RECHNEND: eine Zeile für Finn (Statusfenster + Log)."""
    if zustand == "arbeitet":
        return "KI-Helfer: arbeitet an Auftrag " + str(auftrag or "…")[:60]
    if zustand == "gesperrt":
        return "KI-Helfer: gesperrt (" + str(grund or "Trade")[:60] + ")"
    if zustand == "mensch":
        return "KI-Helfer: Pause — Mensch am PC"
    if zustand == "aus":
        return "KI-Helfer: gestoppt (" + str(grund or "Not-Aus")[:60] + ")"
    if zustand == "fehler":
        return "KI-Helfer: Backend nicht erreichbar — " + str(grund or "")[:60]
    return "KI-Helfer: wartet"


# ── PNG ohne Zusatzpakete (wie order_bot.fehlerfoto_png) ─────────────────────
def skalieren_bgra(bgra, w, h, ziel_w, ziel_h):
    """REIN RECHNEND: BGRA (oben→unten) → RGB in Zielgröße, nächster Nachbar."""
    import operator
    tw, th = max(1, int(ziel_w)), max(1, int(ziel_h))
    spalten = [min(w - 1, int(x * w / tw)) for x in range(tw)]
    hole = operator.itemgetter(*spalten) if tw > 1 else (lambda s: (s[spalten[0]],))
    mv, out = memoryview(bgra), bytearray(tw * th * 3)
    for y in range(th):
        sy = min(h - 1, int(y * h / th))
        zeile = bytes(mv[sy * w * 4:(sy + 1) * w * 4])
        o = y * tw * 3
        out[o + 2:o + tw * 3:3] = bytes(hole(zeile[0::4]))
        out[o + 1:o + tw * 3:3] = bytes(hole(zeile[1::4]))
        out[o:o + tw * 3:3] = bytes(hole(zeile[2::4]))
    return bytes(out)


def png_rgb(rgb, w, h):
    """REIN RECHNEND: PNG (8 Bit RGB, ohne Zeilenfilter) aus RGB-Bytes."""
    if len(rgb) != w * h * 3:
        raise ValueError("Datenlänge passt nicht zu Breite × Höhe")

    def stueck(typ, inhalt):
        return struct.pack(">I", len(inhalt)) + typ + inhalt + struct.pack(">I", zlib.crc32(typ + inhalt) & 0xFFFFFFFF)
    roh = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    return (b"\x89PNG\r\n\x1a\n" + stueck(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + stueck(b"IDAT", zlib.compress(roh, 6)) + stueck(b"IEND", b""))


def foto_kodieren(rgb, w, h):
    """RGB → (bytes, 'jpg' | 'png'). JPEG über Pillow, wenn auf dem PC vorhanden (Schnittstelle: jpg); sonst PNG aus der
    Standardbibliothek (kein pip auf schwachen PCs) — das Feld foto_typ sagt dem Backend, was kommt."""
    try:
        from PIL import Image  # noqa: F401 — optional
        import io
        bild = Image.frombytes("RGB", (w, h), rgb)
        for q in (70, 55, 40):
            puf = io.BytesIO()
            bild.save(puf, "JPEG", quality=q, optimize=True)
            if puf.tell() <= FOTO_MAX_BYTES:
                return puf.getvalue(), "jpg"
        return puf.getvalue(), "jpg"
    except ImportError:
        return png_rgb(rgb, w, h), "png"
