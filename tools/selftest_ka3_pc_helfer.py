#!/usr/bin/env python3
"""Selbsttest KA3 (02.12.2026): KI-Helfer Version 0 (pc-helfer/) — alles, was ohne Windows prüfbar ist.
  · Mausbahn: Start/Ziel, im Bildschirm, geschwungen, erst schnell dann langsam, Dauer wächst mit der Strecke, nie zweimal gleich
  · Skalierung Foto ↔ Bildschirm (DPI 150 %, zweiter Monitor links), SendInput-Normierung
  · Prüfung der Aktionen + Sperr-Entscheid (Not-Aus, frei/alt, Bildschirm gesperrt, Mensch, Puls, Sperrliste, Passwortfeld, Tasten)
  · Protokoll gegen die lokale Attrappe (echtes HTTP, X-Code-Token): Foto + Fenstertitel melden, frei:false → nichts klicken,
    Mensch mitten in der Bewegung → Abbruch + Meldung, Stopp-Datei → Ende, gesperrtes Fenster → verweigert, Passwortfeld → kein Tippen
NICHT prüfbar am Mac (ungeprüft auf Windows): echte Eingaben (SendInput), GDI-Foto, Haken, Fenstertitel, UI Automation, Statusfenster.
Aufruf:  python3 tools/selftest_ka3_pc_helfer.py"""
import base64
import json
import math
import os
import random
import shutil
import sys
import tempfile
import zlib

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", "pc-helfer"))
import helfer_kern as K  # noqa: E402
import ki_helfer as KH  # noqa: E402
from attrappe import Attrappe  # noqa: E402

FEHLER = []
K_MARKE = 0x4B41334B


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


BILD = {"x": 0, "y": 0, "b": 2560, "h": 1440}          # 150 % DPI auf 1707×960 logisch = 2560×1440 physisch
BILD2 = {"x": -1920, "y": 0, "b": 4480, "h": 1440}     # zweiter Monitor links


# ── 1 Mausbahn ───────────────────────────────────────────────────────────────
def t_bahn():
    r = random.Random()
    alle_ok, rand_ok, geschwungen, schnell_langsam = True, True, 0, 0
    n = 200
    for _ in range(n):
        s = (r.randint(0, 2559), r.randint(0, 1439))
        z = (r.randint(0, 2559), r.randint(0, 1439))
        if math.hypot(z[0] - s[0], z[1] - s[1]) < 300:
            z = ((s[0] + 900) % 2560, (s[1] + 500) % 1440)
        p = K.bahn_begrenzen(K.mausbahn(s, z, r), BILD)
        alle_ok &= (p[-1][0], p[-1][1]) == z and len(p) >= 6 and all(pa > 0 for _, _, pa in p)
        rand_ok &= all(0 <= x < 2560 and 0 <= y < 1440 for x, y, _ in p)
        # Abstand der Mittelpunkte zur Geraden
        dx, dy = z[0] - s[0], z[1] - s[1]
        d = math.hypot(dx, dy)
        abw = max(abs((x - s[0]) * dy - (y - s[1]) * dx) / d for x, y, _ in p)
        geschwungen += abw > 3
        # Geschwindigkeit: erstes Drittel schneller als letztes Fünftel
        zeit, weg = [0.0], [0.0]
        alt = s
        for x, y, pa in p:
            weg.append(weg[-1] + math.hypot(x - alt[0], y - alt[1]))
            zeit.append(zeit[-1] + pa)
            alt = (x, y)
        T = zeit[-1]
        i1 = next(i for i, t in enumerate(zeit) if t >= T / 3)
        i2 = next(i for i, t in enumerate(zeit) if t >= T * 0.8)
        v1 = weg[i1] / max(1e-9, zeit[i1])
        v2 = (weg[-1] - weg[i2]) / max(1e-9, T - zeit[i2])
        schnell_langsam += v1 > 1.5 * v2
    check(alle_ok, "Bahn endet genau am Ziel, ≥ 6 Punkte, jede Pause > 0")
    check(rand_ok, "Bahn bleibt im Bildschirm (auch am Rand)")
    check(geschwungen >= n * 0.9, f"Bahn leicht geschwungen, nicht schnurgerade ({geschwungen}/{n})")
    check(schnell_langsam >= n * 0.9, f"erst schneller, vor dem Ziel langsamer ({schnell_langsam}/{n})")
    a = K.mausbahn((100, 100), (1500, 900))
    b = K.mausbahn((100, 100), (1500, 900))
    check(a != b, "zwei Bahnen mit gleichem Start/Ziel sind verschieden")
    kurz = sum(sum(p for *_, p in K.mausbahn((0, 0), (60, 0))) for _ in range(40)) / 40
    lang = sum(sum(p for *_, p in K.mausbahn((0, 0), (2000, 0))) for _ in range(40)) / 40
    check(lang > kurz * 1.6 and 0.15 < kurz < 0.7 and lang < 1.6, f"Dauer wächst mit der Strecke (kurz {kurz:.2f} s, lang {lang:.2f} s)")
    st = [K.ziel_streuen(500, 500, BILD) for _ in range(300)]
    check(all(abs(x - 500) <= 3 and abs(y - 500) <= 3 for x, y in st) and len(set(st)) > 5,
          "Ziel wenige Pixel gestreut, nie exakt immer gleich")
    check(K.ziel_streuen(0, 0, BILD)[0] >= 0 and K.ziel_streuen(2559, 1439, BILD)[0] <= 2559, "Streuung bleibt am Rand im Bildschirm")
    check(len(K.mausbahn((10, 10), (10, 10))) == 1, "Null-Strecke: ein Punkt")


# ── 2 Skalierung ─────────────────────────────────────────────────────────────
def t_skalierung():
    fb, fh = K.foto_groesse(2560, 1440)
    check((fb, fh) == (1280, 720), "Foto 2560×1440 → 1280×720")
    check(K.foto_groesse(1440, 2560) == (720, 1280), "Hochformat 1440×2560 → 720×1280 (längste Kante 1280)")
    check(max(K.foto_groesse(4480, 1440)) == 1280, "Doppel-Monitor 4480×1440 → längste Kante 1280")
    fp = {"b": 720, "h": 1280}
    check(K.foto_zu_bildschirm(360, 640, fp, {"x": 0, "y": 0, "b": 1440, "h": 2560}) == (720, 1280), "Hochformat: Koordinaten skaliert")
    check(K.foto_groesse(1024, 768) == (1024, 768), "kleiner Bildschirm: Foto nicht vergrößert")
    foto = {"b": fb, "h": fh}
    check(K.foto_zu_bildschirm(0, 0, foto, BILD) == (0, 0), "Foto (0,0) → Bildschirm (0,0)")
    check(K.foto_zu_bildschirm(640, 360, foto, BILD) == (1280, 720), "Foto-Mitte → Bildschirm-Mitte (Faktor 2)")
    check(K.foto_zu_bildschirm(1280, 720, foto, BILD) == (2559, 1439), "Foto-Rand → letzter Bildschirm-Pixel")
    f2 = {"b": 1280, "h": 411}
    x, y = K.foto_zu_bildschirm(0, 0, f2, BILD2)
    check((x, y) == (-1919, 1) or (x, y) == (-1920, 0) or x <= -1918, f"zweiter Monitor links: negativer Ursprung ({x},{y})")
    try:
        K.foto_zu_bildschirm(1300, 10, foto, BILD)
        check(False, "Koordinate außerhalb des Fotos → Fehler")
    except ValueError:
        check(True, "Koordinate außerhalb des Fotos → Fehler")
    hin = K.foto_zu_bildschirm(333, 222, foto, BILD)
    zur = K.bildschirm_zu_foto(*hin, foto, BILD)
    check(abs(zur[0] - 333) <= 1 and abs(zur[1] - 222) <= 1, "Hin- und Rückweg Foto ↔ Bildschirm passt")
    check(K.norm_absolut(0, 0, BILD) == (0, 0) and K.norm_absolut(2559, 1439, BILD) == (65535, 65535), "SendInput-Normierung 0…65535")
    check(K.norm_absolut(-1920, 0, BILD2) == (0, 0), "Normierung mit negativem Ursprung")


# ── 3 Aktionen + Sperre ──────────────────────────────────────────────────────
def t_pruefen():
    foto = {"b": 1280, "h": 720}
    ok = lambda a, f=foto: K.aktion_pruefen(a, f)[0]
    check(ok({"typ": "klick", "x": 10, "y": 10}), "klick mit x/y im Foto ok")
    check(not ok({"typ": "klick", "x": 10, "y": 10}, None), "klick ohne vorheriges Foto verweigert")
    check(not ok({"typ": "klick", "x": 5000, "y": 10}), "klick außerhalb des Fotos verweigert")
    check(not ok({"typ": "loeschen"}), "unbekannte Aktion verweigert")
    check(not ok({"typ": "tippen", "text": "x" * 41}) and ok({"typ": "tippen", "text": "x" * 40}) and K.TEXT_MAX == 40,
          "W2: tippen höchstens 40 Zeichen je Schritt (Prüfer-Stopp e6aa1425)")
    check(not ok({"typ": "tippen", "text": "ab\x08c"}) and not ok({"typ": "tippen", "text": "\x1b"}) and not ok({"typ": "tippen", "text": "a\x7f"})
          and not ok({"typ": "tippen", "text": "a\x00"}) and ok({"typ": "tippen", "text": "Ä ß € @ ~"}),
          "H1: Steuerzeichen (< 0x20, 0x7f) nie im Tipp-Text — Rücktaste/Esc nur als taste-Aktion")
    check(not ok({"typ": "tippen", "text": "abc\n"}) and not ok({"typ": "tippen", "text": "a\tb"}), "S2: kein Enter/Tab im tippen-Text")
    check(not ok({"typ": "url_oeffnen", "text": "https://www.tradingview.com/chart/x"}) and not ok({"typ": "url_oeffnen", "text": "https://trader.tradovate.com/"})
          and not ok({"typ": "url_oeffnen", "text": "https://topstepx.com"}) and not ok({"typ": "url_oeffnen", "text": "https://127.0.0.1:5000/"}),
          "S3: Handels-Domains, Unter-Domains, IP/localhost nie geöffnet")
    check(ok({"typ": "url_oeffnen", "text": "https://app.fundednext.com/dashboard"}), "S3: Firmen-Dashboard erlaubt")
    check(not ok({"typ": "taste", "tasten": "F9"}), "F9 (MT5 neuer Auftrag) gesperrt")
    check(not ok({"typ": "taste", "tasten": "Umschalt+B"}), "Umschalt+B (TradingView Kaufen) gesperrt")
    check(ok({"typ": "taste", "tasten": "Strg+A"}) and ok({"typ": "taste", "tasten": "enter"}), "Strg+A / Enter erlaubt")
    check(not ok({"typ": "taste", "tasten": "Strg+V"}) and not ok({"typ": "taste", "tasten": "ctrl+v"}) and not ok({"typ": "taste", "tasten": "Umschalt+Einfg"})
          and not ok({"typ": "taste", "tasten": "ctrl+shift+v"}), "KA3c-Auflage 4: Einfügen (Strg+V, Umschalt+Einfg, Strg+Umschalt+V) ganz gesperrt")
    t = K.browser_liste_text([("ki_browser", "C:\\x\\chrome.exe", "FundedNext"), ("puls_chrome", "chrome.exe", "NQ1! 27,241")])
    check(t.startswith("Browser erkannt: ") and "puls_chrome · chrome.exe" in t and "ki_browser · chrome.exe" in t
          and K.browser_liste_text([]) == "Browser erkannt: keiner offen", "KA3c-Auflage 3b: Log-Zeile mit der Browser-Art je Fenster")
    check(not ok({"typ": "taste", "tasten": "hyper+q"}), "unbekannte Taste verweigert")
    check(not ok({"typ": "url_oeffnen", "text": "http://x.de"}) and ok({"typ": "url_oeffnen", "text": "https://example.com/a"}),
          "url_oeffnen nur https")
    check(not ok({"typ": "warten", "sekunden": 99}) and ok({"typ": "warten", "sekunden": 2}), "warten höchstens 30 s")
    check(not ok({"typ": "scrollen", "x": 1, "y": 1, "menge": 0}), "scrollen 0 verweigert")

    jetzt = 1000.0
    basis = {"frei": True, "frei_at": jetzt - 1, "not_aus": False, "gesperrt_bildschirm": False, "mensch_bis": 0, "puls_laeuft": False,
             "titel_vorn": "Google Chrome", "titel_ziel": "Google Chrome", "passwortfeld": False}
    klick = {"typ": "klick", "x": 1, "y": 1}
    e = lambda **kw: K.sperre_entscheid(dict(basis, **kw), kw.pop("_a", klick) if "_a" in kw else klick, jetzt)
    check(K.sperre_entscheid(basis, klick, jetzt)[0], "alles frei → erlaubt")
    check(e(not_aus=True)[1] == "not_aus", "Not-Aus vor allem anderen")
    check(e(frei=False)[1] == "gesperrt", "frei:false → nichts")
    check(e(frei_at=jetzt - 10)[1] == "frei_alt", "frei-Stand älter als 4 s → erst neu fragen")
    check(e(frei_at=None)[1] == "frei_alt", "kein frei-Stand → nichts")
    check(e(gesperrt_bildschirm=True)[1] == "bildschirm_gesperrt", "Bildschirm gesperrt → nichts")
    check(e(mensch_bis=jetzt + 60)[1] == "mensch", "Mensch am PC → Pause")
    check(e(puls_laeuft=True)[1] == "puls", "Puls/Echo arbeitet → nichts")
    check(e(titel_vorn="TopstepX - Trading")[1] == "handelsfenster", "TopstepX vorn → verweigert")
    check(e(titel_ziel="Order")[1] == "handelsfenster", "MT5-Orderdialog unter dem Ziel → verweigert")
    check(e(titel_ziel="Auftrag #12345")[1] == "handelsfenster", "„Auftrag #12345“ → verweigert")
    check(e(titel_ziel="Neuer Auftrag")[1] == "handelsfenster", "„Neuer Auftrag“ → verweigert")
    check(e(titel_vorn="NQ1! 27,238.75 ▼ −1.18% Nicht benannt")[1] == "handelsfenster", "TradingView-Charttitel ohne „TradingView“ → verweigert")
    check(e(titel_vorn="MNQZ6 21,540.25 ▲ +0.42% Prophos")[1] == "handelsfenster", "Charttitel mit ▲ → verweigert")
    check(e(titel_vorn="12345678 - FTMO-Demo: Demo Account - Hedge - EURUSD,H1")[1] == "handelsfenster", "MT5-Hauptfenster → verweigert")
    check(e(titel_ziel="Chart [NAS100,M5]")[1] == "handelsfenster", "MT5-Chart „[NAS100,M5]“ unter dem Ziel → verweigert")
    check(e(prozess_vorn="terminal64.exe")[1] == "handelsfenster", "Prozess terminal64.exe vorn → verweigert")
    check(e(prozess_ziel="TopstepX.exe")[1] == "handelsfenster", "Prozess TopstepX unter dem Ziel → verweigert")
    check(e(titel_vorn="", prozess_vorn="")[1] == "fenster_unbekannt", "Vordergrundfenster unbekannt → verweigert (fail-closed)")
    check(K.sperre_entscheid(dict(basis, titel_vorn="Dashboard – FundedNext – Google Chrome", prozess_vorn="chrome.exe"), klick, jetzt)[0],
          "normales Firmen-Dashboard in Chrome erlaubt")
    check(K.sperre_entscheid(dict(basis), klick, jetzt, {"sperr_titel": ["Kasse"]})[0]
          and not K.sperre_entscheid(dict(basis, titel_vorn="Kasse – Shop"), klick, jetzt, {"sperr_titel": ["Kasse"]})[0],
          "Sperrliste per Einstellung erweiterbar")
    check(K.titel_gesperrt("Orders – Google Chrome") == "", "„Orders – Google Chrome“ ist kein MT5-Orderdialog")
    tip = {"typ": "tippen", "text": "abc"}
    check(K.sperre_entscheid(dict(basis, passwortfeld=True), tip, jetzt)[1] == "passwort", "Passwortfeld im Fokus → kein Tippen")
    check(K.sperre_entscheid(dict(basis, fokus="card"), {"typ": "taste", "tasten": "ctrl+v"}, jetzt)[1] == "passwort",
          "Kartenfeld im Fokus → auch kein Einfügen per Taste")
    check(K.sperre_entscheid(dict(basis, fokus="otp"), tip, jetzt)[1] == "passwort", "Code-Feld (otp) → kein Tippen")
    check(K.sperre_entscheid(dict(basis, fokus="edit"), tip, jetzt)[0], "normales Eingabefeld → Tippen erlaubt")
    check(K.sperre_entscheid(dict(basis, passwortfeld=None), tip, jetzt)[1] == "passwort_unklar", "W1: Passwortfeld nicht prüfbar → nicht tippen (fail-closed)")
    check(K.sperre_entscheid(dict(basis, passwortfeld=None), dict(tip, kein_passwortfeld=True), jetzt)[0],
          "W1: nicht prüfbar, aber Kopf markiert kein_passwortfeld → erlaubt")
    check(K.sperre_entscheid(dict(basis, passwortfeld=None), {"typ": "taste", "tasten": "enter"}, jetzt)[0]
          and K.sperre_entscheid(dict(basis, passwortfeld=None), {"typ": "taste", "tasten": "ctrl+v"}, jetzt)[1] == "passwort_unklar",
          "Navigationstaste ohne Passwort-Prüfung, Einfügen (Strg+V) wie Tippen")
    # S2: Puls-Chrome / fremder Browser / KI-Browser
    check(e(art_vorn="puls_chrome")[1] == "handelsfenster", "S2: Puls-Chrome vorn (egal welcher Tab) → gesperrt")
    check(e(art_ziel="puls_chrome", titel_ziel="Dashboard")[1] == "handelsfenster", "S2: Puls-Chrome unter dem Ziel → gesperrt")
    check(e(art_vorn="browser_fremd")[1] == "handelsfenster" and e(art_vorn="unbekannt")[1] == "handelsfenster",
          "S2: fremdes oder unklares Browser-Profil → gesperrt (im Zweifel)")
    check(K.sperre_entscheid(dict(basis, art_vorn="ki_browser", art_ziel="ki_browser"), klick, jetzt)[0], "S2: eigenes KI-Chrome erlaubt")
    check(K.sperre_entscheid(dict(basis, prozess_vorn="notepad.exe", art_vorn="kein_browser", titel_vorn="Unbenannt - Editor",
                                  prozess_ziel="notepad.exe", art_ziel="kein_browser", titel_ziel="Unbenannt - Editor"), klick, jetzt)[0],
          "Editor (kein Browser) erlaubt")
    cl = "\"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe\" --user-data-dir=C:\\Users\\finn\\AppData\\Local\\Prophos\\"
    check(K.browser_art("chrome.exe", cl + "puls-chrome --remote-debugging-port=9333") == "puls_chrome"
          and K.browser_art("chrome.exe", "chrome.exe --remote-debugging-port=9333") == "puls_chrome"
          and K.browser_art("chrome.exe", cl + "ki-chrome --new-window") == "ki_browser"
          and K.browser_art("chrome.exe", "chrome.exe") == "browser_fremd" and K.browser_art("msedge.exe", None) == "unbekannt"
          and K.browser_art("notepad.exe", None) == "kein_browser",
          "S2: Browser-Art aus der Befehlszeile (Profil/Debug-Port), unlesbar = unbekannt")
    # S1 Puls-Grund in der Sperre
    g = K.sperre_entscheid(dict(basis, puls_laeuft=True, puls_grund="Panel: TradingView-/TopstepX-Lauf (TV_ORDER_LOCK)"), klick, jetzt)
    check(g[1] == "puls" and "TV_ORDER_LOCK" in g[2], "S1: Panel meldet TradingView-Lauf → gesperrt, Grund sichtbar")
    # KA3d agent_fenster / adresse
    check(K.agent_fenster_wert("ki_browser", "ki_browser") and not K.agent_fenster_wert("ki_browser", "puls_chrome")
          and not K.agent_fenster_wert("puls_chrome", "ki_browser") and not K.agent_fenster_wert("ki_browser", "unbekannt")
          and not K.agent_fenster_wert("ki_browser", None) and not K.agent_fenster_wert("kein_browser", "kein_browser"),
          "KA3d: agent_fenster nur True, wenn vorn UND unter dem Ziel das KI-Chrome liegt")
    check(K.adresse_bereinigen(" app.fundednext.com/dashboard ") == "app.fundednext.com/dashboard"
          and K.adresse_bereinigen("https://app.tradeify.co/x?y=1") == "https://app.tradeify.co/x?y=1"
          and K.adresse_bereinigen("fundednext login") == "" and K.adresse_bereinigen("javascript:alert(1)") == ""
          and K.adresse_bereinigen(None) == "" and K.adresse_bereinigen("x" * 2001) == "",
          "KA3d: Adresse wie angezeigt (kein erfundenes https), Suchtext/javascript:/leer → ''")
    # W3
    check(K.eingabe_von_mensch(0, K_MARKE) and K.eingabe_von_mensch(12345, K_MARKE) and not K.eingabe_von_mensch(K_MARKE, K_MARKE),
          "W3: jede Eingabe ohne unsere Marke (auch eingespeist: Parsec, Puls) = jemand anderes")
    check(K.haken_tot(10_000, 5_000) and not K.haken_tot(10_000, 9_000) and not K.haken_tot(5_000, 10_000)
          and K.haken_tot(500, 0xFFFFF000), "W3: Haken tot, wenn Windows eine Eingabe sah, die der Haken nicht sah (auch über den Tick-Überlauf)")
    check(K.sperre_entscheid(dict(basis, puls_laeuft=True), {"typ": "foto"}, jetzt)[0], "foto ist auch bei laufendem Puls erlaubt (keine Eingabe)")
    check(not K.sperre_entscheid(dict(basis, frei=False), {"typ": "foto"}, jetzt)[0], "foto nie bei frei:false")
    check(K.handlauf_frisch(100, 100 + 60) and not K.handlauf_frisch(100, 100 + 16 * 60), "Handlauf-Sperre ≤ 15 min")
    check(K.mensch_erkannt((100, 100), (110, 100)) and not K.mensch_erkannt((100, 100), (102, 101)), "Maus weggezogen = Mensch")
    nt = K.NotAusTaste()
    check(not nt.taste("f12", 0) and not nt.taste("f12", 0.5) and nt.taste("f12", 1.0), "F12 dreimal schnell = Not-Aus")
    nt2 = K.NotAusTaste()
    check(not nt2.taste("f12", 0) and not nt2.taste("x", 0.2) and not nt2.taste("f12", 0.4) and not nt2.taste("f12", 0.6),
          "andere Taste dazwischen setzt zurück")
    check(not nt2.taste("pause", 10) and not nt2.taste("pause", 11) and not nt2.taste("pause", 13.6), "zu langsam = kein Not-Aus")
    # ── KA3e: Shell/System, Tasten, Erlaubnisliste, Kürzel ──
    s_ = lambda t, p: K.fenster_sperre(t, p, {}, "kein_browser")[0]
    check(s_("Eingabeaufforderung", "cmd.exe") == "shell" and s_("Windows PowerShell", "powershell.exe") == "shell"
          and s_("Administrator: Windows PowerShell", "WindowsTerminal.exe") == "shell" and s_("Python 3.12", "python.exe") == "shell"
          and s_("Ausführen", "explorer.exe") == "shell" and s_("Run", "") == "shell" and s_("Dokumente", "explorer.exe") == "shell",
          "KA3e: cmd, PowerShell, Terminal, Python-Konsole, Ausführen-Dialog, Explorer → shell")
    check(s_("Registrierungs-Editor", "regedit.exe") == "system" and s_("Task-Manager", "Taskmgr.exe") == "system"
          and s_("Systemsteuerung", "control.exe") == "system" and s_("Einstellungen", "ApplicationFrameHost.exe") == "system"
          and s_("Settings", "") == "system" and s_("Benutzerkontensteuerung", "consent.exe") == "system"
          and s_("Suche", "SearchHost.exe") == "system" and s_("Start", "StartMenuExperienceHost.exe") == "system",
          "KA3e: Registry, Task-Manager, Systemsteuerung, Einstellungen, UAC, Startmenü/Suche → system")
    check(s_("Unbenannt - Editor", "notepad.exe") == "" and s_("Rechner", "CalculatorApp.exe") == ""
          and s_("Einstellungen für Benachrichtigungen – FundedNext", "chrome.exe") == "",
          "KA3e: Editor/Rechner frei; „Einstellungen …“ als Seitentitel ist kein System-Fenster")
    check(K.sperre_entscheid(dict(basis, titel_ziel="Task-Manager", prozess_ziel="Taskmgr.exe", art_ziel="kein_browser"), klick, jetzt)[1] == "system"
          and K.sperre_entscheid(dict(basis, titel_vorn="Eingabeaufforderung", prozess_vorn="cmd.exe", art_vorn="kein_browser"),
                                 {"typ": "tippen", "text": "dir", "kein_passwortfeld": True}, jetzt)[1] == "shell",
          "KA3e: Sperre vorn UND unter dem Ziel mit Kürzel shell/system")
    check(K.fenster_sperre("Speichern unter", "chrome.exe", {}, "ki_browser")[0] == "dateidialog"
          and K.fenster_sperre("Open", "chrome.exe", {}, "ki_browser")[0] == "dateidialog"
          and K.fenster_sperre("Datei zum Hochladen auswählen", "chrome.exe", {}, "ki_browser")[0] == "dateidialog"
          and K.fenster_sperre("FundedNext – Dashboard", "chrome.exe", {}, "ki_browser")[0] == ""
          and K.fenster_sperre("Speichern unter – Wikipedia", "chrome.exe", {}, "ki_browser")[0] == "",
          "Auflage Stufe 2: Datei-Dialoge (Speichern/Öffnen/Hochladen) im KI-Chrome → dateidialog; Seitentitel mit dem Wort frei")
    pref = K.ki_chrome_einstellungen({"profile": {"name": "KI"}, "download": {"prompt_for_download": False, "default_directory": "C:\\Users\\x\\Downloads"}})
    check(pref["profile"] == {"name": "KI"} and pref["download"]["prompt_for_download"] is True
          and pref["download"]["default_directory"].endswith("ki-downloads-gesperrt") and pref["savefile"]["default_directory"].endswith("ki-downloads-gesperrt")
          and K.ki_chrome_einstellungen(None)["download"]["prompt_for_download"] is True,
          "Auflage Stufe 2: KI-Chrome-Profil fragt vor jedem Download, Ordner gesperrt, übrige Einstellungen bleiben")
    wsrc2 = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    check("ki_chrome_einstellungen_setzen()" in wsrc2 and "HKEY" not in wsrc2 and "winreg" not in wsrc2,
          "Auflage Stufe 2: Einstellung vor jedem KI-Chrome-Start, keine Registry-Richtlinie (gälte für das Puls-Chrome mit)")
    tg = lambda t: K.taste_gesperrt(t)
    check(tg("win") and tg("win+r") and tg("super+r") and tg("Super") and tg("cmd+e") and tg("win+d"),
          "KA3e: jede Kombination mit der Windows-Taste gesperrt (auch super/cmd)")
    check(tg("alt+f4") and tg("ctrl+alt+delete") and tg("ctrl+alt+entf") and tg("ctrl+shift+esc") and tg("ctrl+esc") and tg("alt+tab")
          and tg("alt+shift+tab") and tg("alt+esc") and tg("alt+space") and tg("ctrl+shift+enter") and tg("ctrl+alt+t"),
          "KA3e: Alt+F4, Strg+Alt+Entf, Task-Manager, Startmenü, Alt+Tab-Ketten, Fenstermenü, Als-Admin gesperrt")
    check(tg("f1") and tg("F12") and tg("f2") and tg("f11") and not tg("f5"), "KA3e: Funktionstasten gesperrt außer F5")
    check(not tg("Return") and not tg("Page_Down") and not tg("BackSpace") and not tg("Escape") and not tg("ctrl+a"),
          "KA3e: Schreibweise des Kopfs (Return, Page_Down, BackSpace …) verstanden und frei")
    check(K.tasten_folge("ctrl+a Delete") == ["ctrl+a", "Delete"] and K.tasten_folge(["ctrl", "l"]) == ["ctrl+l"],
          "Abgleich ki_speicher: tasten als Folge (Text) oder Liste (eine Kombination)")
    check(not ok({"typ": "taste", "tasten": "ctrl+a super+r"}) and ok({"typ": "taste", "tasten": ["ctrl", "a"], "menge": 3})
          and not ok({"typ": "taste", "tasten": "Tab", "menge": 21}), "Abgleich: gesperrte Taste in einer Folge → ganze Aktion verweigert; menge 1–20")
    check(ok({"typ": "scrollen", "menge": -3}) and ok({"typ": "scrollen", "menge": 2}, None), "Abgleich: scrollen ohne x/y (an der Mausposition) erlaubt")
    std = {"erlaubte_aktionen": K.STANDARD_ERLAUBT}
    ae = lambda a: K.aktion_entscheid(a, foto, std)
    check(set(K.STANDARD_ERLAUBT) == {"foto", "maus_bewegen", "klick", "doppelklick", "scrollen", "warten", "url_oeffnen"},
          "KA3e: Standard-Erlaubnisliste Version 0 = foto, maus_bewegen, klick, doppelklick, scrollen, warten, url_oeffnen")
    check(ae({"typ": "tippen", "text": "x"})[1] == "aktion_nicht_erlaubt" and ae({"typ": "taste", "tasten": "enter"})[1] == "aktion_nicht_erlaubt"
          and ae({"typ": "rechtsklick", "x": 1, "y": 1})[1] == "aktion_nicht_erlaubt" and ae({"typ": "klick", "x": 1, "y": 1})[0],
          "KA3e: tippen/taste/rechtsklick im Standard verweigert (aktion_nicht_erlaubt), klick erlaubt")
    alle = {"erlaubte_aktionen": K.AKTIONEN}
    check(K.aktion_entscheid({"typ": "taste", "tasten": "win+r"}, foto, alle)[1] == "taste_gesperrt"
          and K.aktion_entscheid({"typ": "klick"}, foto, alle)[1] == "aktion_ungueltig", "KA3e: Kürzel taste_gesperrt / aktion_ungueltig")
    check(K.erlaubte_aktionen_lesen(["klick", "tippen", "loeschen"]) == ("foto", "klick", "tippen")
          and K.erlaubte_aktionen_lesen(None) == K.STANDARD_ERLAUBT and K.erlaubte_aktionen_lesen("alles") == K.STANDARD_ERLAUBT
          and K.erlaubte_aktionen_lesen([]) == K.STANDARD_ERLAUBT, "KA3e: Erlaubnisliste aus der Datei: nur bekannte Typen, foto immer, Unsinn = Standard")
    png = K.png_rgb(bytes([255, 0, 0] * 4), 2, 2)
    check(png[:8] == b"\x89PNG\r\n\x1a\n" and len(zlib.decompress(png[png.index(b"IDAT") + 4:-16])) == 2 * (1 + 6), "PNG ohne Zusatzpakete gültig")
    rgb = K.skalieren_bgra(bytes([10, 20, 30, 0]) * 16, 4, 4, 2, 2)
    check(rgb == bytes([30, 20, 10]) * 4, "BGRA → RGB verkleinert")


# ── 4 Protokoll gegen die Attrappe ───────────────────────────────────────────
class Uhr:
    def __init__(self):
        self.t = 10_000.0

    def __call__(self):
        return self.t

    def schlaf(self, s):
        self.t += max(0.0, float(s))


class FakeIO:
    def __init__(self, uhr):
        self.uhr = uhr
        self.pos = (100, 100)
        self.ereignisse, self.url_ziele, self.url_profile, self.programme, self.befehle, self.system = [], [], [], [], [], []
        self.vorn = "Google Chrome"
        self.ziel = "Google Chrome"
        self.prozess = "chrome.exe"
        self.art = "ki_browser"
        self.fokus = "edit"
        self.puls_grund = "Panel: TradingView-/TopstepX-Lauf (TV_ORDER_LOCK)"
        self.puls_ab_aufruf = None         # Puls beginnt nach n Abfragen (mitten im Schritt)
        self._puls_n = 0
        self.tot = False
        self.sperre_gehalten = []
        self.url = "app.fundednext.com/dashboard"
        self.browser = [("puls_chrome", "chrome.exe", "NQ1! 27,241.25 ▼ −1.17% Nicht benannt"), ("ki_browser", "chrome.exe", "FundedNext – Dashboard")]
        self.ziel_beim_klick = None        # Fenster wechselt zwischen Prüfung und Klick (z. B. TopstepX schiebt sich davor)
        self.gesperrt, self.puls, self.pw = False, False, False
        self._mensch_at = 0.0
        self._not = False
        self.mensch_bei_schritt = None     # nach n Mausschritten zieht ein „Mensch“ die Maus weg
        self._schritte = 0
        self.kommt_ab_schritt = None       # KB2: Puls setzt „ich komme“ ab dem n-ten Mausschritt
        self.kommt = False
        self.vorn_h = 1000
        self.vorn_h_ab_schritt = None      # KB2: Vordergrund wechselt ab dem n-ten Mausschritt
        self.sperre_ok = True

    def bildschirm(self): return dict(BILD)
    def foto(self, bild):
        f = K.foto_groesse(bild["b"], bild["h"])
        return K.png_rgb(bytes(3 * 4), 2, 2), "png", {"b": f[0], "h": f[1]}
    def titel_vorn(self): return self.vorn
    def titel_bei(self, x, y): return self.ziel
    def fenster_vorn(self): return self.vorn, self.prozess, self.art
    def fenster_bei(self, x, y): return self.ziel, self.prozess, self.art
    def fokus_art(self): return self.fokus
    def bildschirm_gesperrt(self): return self.gesperrt
    def puls_laeuft(self):
        self._puls_n += 1
        if self.puls or (self.puls_ab_aufruf and self._puls_n >= self.puls_ab_aufruf):
            return True, self.puls_grund
        return False, ""
    def wache_tot(self): return self.tot
    def adresse(self, arten=("ki_browser",)): return self.url if self.art in arten else ""   # wie windows_io.adresse_browser
    def browser_fenster(self): return list(self.browser)
    def eingabe_sperre(self):
        io = self

        class _S:
            def __enter__(s):
                io.sperre_gehalten.append(True)
                s.ok = io.sperre_ok
                return s
            def __exit__(s, *a):
                io.sperre_gehalten.append(False)
        return _S()
    def passwortfeld(self): return self.pw
    def puls_kommt(self):
        return self.kommt or bool(self.kommt_ab_schritt and self._schritte >= self.kommt_ab_schritt)
    def vorn_hwnd(self):
        return 2000 if (self.vorn_h_ab_schritt and self._schritte >= self.vorn_h_ab_schritt) else self.vorn_h
    def cursor(self): return self.pos
    def maus_auf(self, x, y, bild):
        self._schritte += 1
        if self.ziel_beim_klick:
            self.ziel = self.ziel_beim_klick
        self.pos = (x, y)
        if self.mensch_bei_schritt and self._schritte == self.mensch_bei_schritt:
            self.pos = (x + 80, y + 40)                  # echte Hand zieht weg
        self.ereignisse.append(("maus", x, y))
    def knopf(self, art, unten): self.ereignisse.append(("knopf", art, unten))
    def taste_unten_oben(self, vk, unten): self.ereignisse.append(("taste", vk, unten))
    def zeichen(self, c): self.ereignisse.append(("zeichen", c))
    def rad(self, m): self.ereignisse.append(("rad", m))
    def url_oeffnen(self, u, ziel="ki_browser", profil=""):
        self.ereignisse.append(("url", u))
        self.url_ziele.append(ziel)
        self.url_profile.append(profil)
    def programm_starten(self, befehl): self.programme.append(list(befehl))
    def befehl_ausfuehren(self, argv, ordner, sekunden, stopp, uac_pruefen=False):
        self.befehle.append(list(argv))
        if getattr(self, "puls_waehrend_befehl", False):   # Puls startet, während der Befehl läuft
            self.puls = True
        if getattr(self, "mensch_waehrend_befehl", False):   # jemand greift während des Befehls/Setups zur Maus
            self._mensch_at = self.uhr() + 1
        if stopp():
            return (None, "abgebrochen")
        return (getattr(self, "befehl_rc", 0), getattr(self, "befehl_aus", "fertig"))
    def system_befehl(self, argv): self.system.append(list(argv))
    def system_schnappschuss(self):
        folge = getattr(self, "schnapp_folge", None)
        return folge.pop(0) if folge else {"run": [], "autostart": [], "dienste": []}
    def kennung_vorn(self): return 1, ""
    def kennung_bei(self, x, y): return 1, ""
    def mensch_at(self): return self._mensch_at
    def not_aus(self): return self._not
    def konsolen_titel(self, t): pass


def helfer_bauen(att, port, ordner, io=None, alle_erlaubt=True, zonen_backend=tuple(K.ZONEN)):
    """zonen_backend: was das Backend für diesen PC freigibt (Prüfer-Empfehlung a) — Standard in den Ablauf-Tests: alle; None = Feld fehlt."""
    if zonen_backend is not None:
        alt_a = att._antwort
        _bis = (__import__("datetime").datetime.now(__import__("datetime").timezone.utc) + __import__("datetime").timedelta(hours=2)).isoformat()
        att._antwort = lambda pfad, body: (dict({"zonen_backend": list(zonen_backend), "frei_bis": _bis}, **(alt_a(pfad, body) or {}))
                                           if pfad == "/ki/helfer/abholen" else alt_a(pfad, body))
    uhr = Uhr()
    io = io or FakeIO(uhr)
    io.uhr = uhr
    netz = KH.Netz(f"http://127.0.0.1:{port}", "geheim-test")
    log_zeilen = []
    cfg = KH.cfg_lesen(ordner)
    if alle_erlaubt:                       # die Ablauf-Tests prüfen alle Typen; der Standard (Version 0) hat eigene Tests
        cfg["erlaubte_aktionen"] = K.AKTIONEN
        cfg["zonen"] = tuple(dict.fromkeys(tuple(cfg.get("zonen") or ()) + ("browser_eigen", "tippen")))
    h = KH.Helfer(io, netz, "pc-test01", cfg, log_zeilen.append, ordner, uhr=uhr, schlaf=uhr.schlaf)
    return h, io, log_zeilen


def t_protokoll():
    ordner = tempfile.mkdtemp(prefix="ka3-")
    try:
        # (a) Ablauf: Foto, Klick, Tippen, Taste — Meldungen mit Foto + Fenstertitel, Text nie im Log
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 640, "y": 360}},
                                        {"aktion": {"typ": "tippen", "text": "hallo"}}, {"aktion": {"typ": "taste", "tasten": "Strg+A"}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        h.lauf(max_takte=6)
        check(len(att.meldungen) == 4 and all(m["ok"] for m in att.meldungen), "4 Schritte abgeholt und ok gemeldet")
        m0 = att.meldungen[0]
        check(m0.get("foto_typ") == "png" and base64.b64decode(m0["foto_b64"])[:4] == b"\x89PNG" and m0["foto"] == {"b": 1280, "h": 720}
              and m0.get("fenster_titel") == "Google Chrome" and m0.get("bildschirm") == {"b": 2560, "h": 1440},
              "Meldung trägt Foto (b64), Fotogröße, Fenstertitel, Bildschirm")
        check(all(m.get("fenster") == "Google Chrome" and m.get("prozess") == "chrome.exe" and m.get("fenster_ziel") == "Google Chrome"
                  and m.get("fokus") == "edit" for m in att.meldungen), "JEDE Meldung trägt fenster, prozess, fenster_ziel, fokus (KA3b)")
        check(all(m.get("agent_fenster") is True and m.get("adresse") == "app.fundednext.com/dashboard" for m in att.meldungen),
              "KA3d: im KI-Chrome trägt jede Meldung agent_fenster True + adresse")
        check(att.abfragen[0] == {"pc_id": "pc-test01", "helfer_version": K.VERSION, "bildschirm": {"b": 2560, "h": 1440}},
              "abholen schickt pc_id, Version, Bildschirm")
        knoepfe = [e for e in io.ereignisse if e[0] == "knopf"]
        check(knoepfe == [("knopf", "links", True), ("knopf", "links", False)], "Klick = einmal runter, einmal hoch")
        letzte_maus = [e for e in io.ereignisse if e[0] == "maus"][-1]
        check(abs(letzte_maus[1] - 1281) <= 4 and abs(letzte_maus[2] - 721) <= 4, f"Klickziel skaliert (Foto 640,360 → ~1281,721: {letzte_maus[1:]})")
        check([e[1] for e in io.ereignisse if e[0] == "zeichen"] == list("hallo"), "tippen Zeichen für Zeichen")
        tasten = [e for e in io.ereignisse if e[0] == "taste"]
        check(tasten == [("taste", 0x11, True), ("taste", 0x41, True), ("taste", 0x41, False), ("taste", 0x11, False)], "Strg+A drücken/loslassen in Reihenfolge")
        check(not any("hallo" in z for z in log) and any("tippen (5 Zeichen)" in z for z in log), "getippter Text nie im Log")
        check(att.abgelehnt == 0, "X-Code-Token angenommen")
        att.stoppen()

        # (b) frei:false → nichts klicken, nichts gemeldet
        att = Attrappe("geheim-test", [{"aktion": {"typ": "klick", "x": 1, "y": 1}}], frei=False, grund="Trade läuft")
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        h.lauf(max_takte=3)
        check(not io.ereignisse and not att.meldungen and "gesperrt (Trade läuft)" in h.status, "frei:false → keine Eingabe, Status „gesperrt (Trade läuft)“")
        att.stoppen()

        # (c) Mensch zieht die Maus mitten in der Bewegung → Abbruch, kein Klick, Meldung „mensch“, Pause
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 1200, "y": 700}},
                                        {"aktion": {"typ": "klick", "x": 10, "y": 10}}])
        port = att.starten()
        io = FakeIO(None)
        io.mensch_bei_schritt = 5
        h, io, log = helfer_bauen(att, port, ordner, io)
        h.lauf(max_takte=2)                                 # 2 Takte: seit 03.12.2026 dauert die Pause nur 5–10 s, ein dritter Takt (Leerlauf 8–15 s) läge schon dahinter
        m = att.meldungen
        check(len(m) >= 2 and m[1]["ok"] is False and m[1]["code"] == "mensch" and not any(e[0] == "knopf" for e in io.ereignisse),
              "Mensch während der Bewegung → Abbruch, kein Klick, Meldung code mensch")
        check(h.mensch_bis > h.uhr() and "Mensch am PC" in h.status, "danach Pause (Status „Mensch am PC“)")
        check(len(m) == 2 or (len(m) == 3 and m[2]["code"] == "mensch"), "nächster Klick in der Pause nicht ausgeführt")
        att.stoppen()

        # (d) Sperrliste + Passwortfeld + Puls
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 5, "y": 5}},
                                        {"aktion": {"typ": "tippen", "text": "x"}}, {"aktion": {"typ": "klick", "x": 5, "y": 5}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.ziel = "TopstepX"
        h.lauf(max_takte=2)
        io.ziel = "Google Chrome"
        io.pw = True
        h.lauf(max_takte=1)
        io.pw = False
        io.puls = True
        h.lauf(max_takte=1)
        codes = [x["code"] for x in att.meldungen]
        check(codes == ["", "handelsfenster", "passwort", "puls"] and not any(e[0] in ("knopf", "zeichen") for e in io.ereignisse),
              f"TopstepX-Fenster, Passwortfeld, Puls → je verweigert und gemeldet ({codes})")
        att.stoppen()

        check(all("fenster" in m and "fokus" in m for m in att.meldungen), "auch verweigerte Schritte melden fenster + fokus")
        check(all("agent_fenster" in m and "adresse" in m for m in att.meldungen), "KA3d: auch verweigerte Schritte melden agent_fenster + adresse")
        att.stoppen()

        # (d2) KA3b: Fenster wechselt NACH der Prüfung, während die Maus fährt → direkt vor dem Klick erkannt, kein Klick
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 900, "y": 500}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.ziel_beim_klick = "NQ1! 27,241.25 ▼ −1.17% Nicht benannt"
        h.lauf(max_takte=2)
        m = att.meldungen
        check(len(m) == 2 and m[1]["code"] == "handelsfenster" and not any(e[0] == "knopf" for e in io.ereignisse)
              and m[1].get("foto_b64") and m[1].get("fenster_ziel", "").startswith("NQ1!"),
              "Handels-Fenster schiebt sich während der Bewegung unter das Ziel → kein Klick, Meldung mit Foto + fenster_ziel")
        att.stoppen()

        # (d3) Fokus wechselt in ein Kartenfeld zwischen Prüfung und erstem Zeichen → nichts getippt
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "1234"}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        aufrufe = {"n": 0}

        def fokus_wechselt():
            aufrufe["n"] += 1
            return "edit" if aufrufe["n"] <= 2 else "card"
        io.fokus_art = fokus_wechselt
        h.lauf(max_takte=2)
        check(att.meldungen[-1]["code"] == "passwort" and not any(e[0] == "zeichen" for e in io.ereignisse),
              "Fokus springt vor dem ersten Zeichen ins Kartenfeld → nichts getippt")

        att.stoppen()

        # (S1) Panel meldet mitten im Tippen einen TradingView-Lauf → Abbruch vor dem nächsten Zeichen, Meldung code puls
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "abcdefgh", "kein_passwortfeld": True}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.puls_ab_aufruf = 5                       # 1× Lage, dann je Zeichen eine Abfrage → nach 3 Zeichen kommt Puls
        h.lauf(max_takte=2)
        zeichen = [e for e in io.ereignisse if e[0] == "zeichen"]
        check(att.meldungen[-1]["code"] == "puls" and 0 < len(zeichen) < 8 and "TV_ORDER_LOCK" in att.meldungen[-1]["fehler"],
              f"S1: Puls/Panel beginnt mitten im Tippen → Abbruch vor dem nächsten Zeichen ({len(zeichen)} von 8 getippt)")
        check(io.sperre_gehalten == [True, False], "S1: Helfer hält während der Eingabe die Sperre Local\\ProphosKiEingabe (und gibt sie frei)")
        att.stoppen()

        # (S2) Puls-Chrome kommt zwischen zwei Tasten nach vorn → zweite Taste nicht gedrückt, erste losgelassen
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "taste", "tasten": "Strg+A"}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        orig = io.fenster_vorn
        n = {"x": 0}

        def vorn_wechselt():
            n["x"] += 1
            return ("NQ1! 27,241.25 ▼ −1.17% Nicht benannt", "chrome.exe", "puls_chrome") if n["x"] > 3 else orig()
        io.fenster_vorn = vorn_wechselt
        h.lauf(max_takte=2)
        tasten = [e for e in io.ereignisse if e[0] == "taste"]
        check(att.meldungen[-1]["code"] == "handelsfenster" and tasten == [("taste", 0x11, True), ("taste", 0x11, False)],
              f"S2: Puls-Chrome vor der zweiten Taste → A nie gedrückt, Strg wieder losgelassen ({tasten})")
        att.stoppen()

        # (S2) Klick auf ein Ziel im Puls-Chrome (Titel harmlos, Art puls_chrome) → kein Klick
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 100, "y": 100}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.art = "puls_chrome"
        io.vorn = io.ziel = "Prophos – Google Chrome"
        h.lauf(max_takte=2)
        check(att.meldungen[-1]["code"] == "handelsfenster" and not any(e[0] in ("knopf", "maus") for e in io.ereignisse),
              "S2: Puls-Chrome mit harmlosem Tab-Titel → gesperrt, Maus nicht einmal bewegt")
        check(all(m.get("agent_fenster") is False and m.get("adresse") == "" for m in att.meldungen),
              "KA3d: Puls-Chrome → agent_fenster False, adresse leer (Adresse wird dort nie gelesen)")
        att.stoppen()

        # (S3) url_oeffnen: Handels-Domain verweigert, erlaubte Adresse geht an das KI-Chrome (url_oeffnen der IO), nie os.startfile
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "url_oeffnen", "text": "https://www.tradingview.com/"}},
                                        {"aktion": {"typ": "url_oeffnen", "text": "https://app.fundednext.com/"}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        h.lauf(max_takte=3)
        urls = [e[1] for e in io.ereignisse if e[0] == "url"]
        check(att.meldungen[1]["code"] == "aktion_ungueltig" and urls == ["https://app.fundednext.com/"],
              "S3: tradingview.com verweigert, Firmen-Dashboard geöffnet")
        wsrc = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
        # KA5: der Startbefehl steht jetzt in helfer_kern.url_befehl (rein, eigener Test); windows_io muss ihn benutzen
        check("os.startfile" not in wsrc.replace("NIE os.startfile", "") and "K.url_befehl(" in wsrc and "ki-chrome" in wsrc
              and io.url_ziele == ["ki_browser"],
              "S3: windows_io öffnet nur im eigenen Profil ki-chrome, kein os.startfile")
        att.stoppen()

        # (W1) Passwortfeld nicht erkennbar → kein Zeichen; mit kein_passwortfeld → getippt; Fokus kippt nach 8 Zeichen → Abbruch
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "abc"}},
                                        {"aktion": {"typ": "tippen", "text": "abc", "kein_passwortfeld": True}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.pw = None
        h.lauf(max_takte=3)
        z = [e[1] for e in io.ereignisse if e[0] == "zeichen"]
        check(att.meldungen[1]["code"] == "passwort_unklar" and att.meldungen[2]["ok"] and z == list("abc"),
              "W1: unklar → verweigert; mit kein_passwortfeld vom Kopf → getippt")
        att.stoppen()
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "x" * 20}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        pw_n = {"x": 0}

        def pw_kippt():
            pw_n["x"] += 1
            return pw_n["x"] > 2                    # 1× Lage, 1× erstes Zeichen → danach Passwortfeld
        io.passwortfeld = pw_kippt
        h.lauf(max_takte=2)
        z = [e for e in io.ereignisse if e[0] == "zeichen"]
        check(att.meldungen[-1]["code"] == "passwort" and len(z) == 8, f"W1: Fokus springt ins Passwortfeld → spätestens nach 8 Zeichen Schluss ({len(z)})")
        att.stoppen()

        # (KA3d) Adresse nicht lesbar → leer; KI-Chrome vorn, unter dem Ziel ein fremdes Fenster → agent_fenster False
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)

        def kaputt():
            raise RuntimeError("UIA weg")
        io.adresse = kaputt
        h.lauf(max_takte=1)
        check(att.meldungen[-1]["agent_fenster"] is True and att.meldungen[-1]["adresse"] == "", "KA3d: Adresse nicht lesbar → '' (Kopf: braucht_finn)")
        io.fenster_bei = lambda x, y: ("Unbenannt - Editor", "notepad.exe", "kein_browser")
        att.schritte.append({"aktion": {"typ": "foto"}})
        h.lauf(max_takte=1)
        check(att.meldungen[-1]["agent_fenster"] is False and att.meldungen[-1]["adresse"] == "",
              "KA3d: unter dem Ziel kein KI-Chrome → agent_fenster False, keine Adresse")
        att.stoppen()

        # (KA3c-Auflage 3a/3b) Leerlauf: Panel arbeitet → Status „gesperrt (Puls/Panel …)“; Browser-Erkennung einmal und bei Änderung im Log
        att = Attrappe("geheim-test", [])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        h.lauf(max_takte=2)
        check(h.status == "KI-Helfer: wartet", "Leerlauf ohne Puls → wartet")
        io.puls = True
        h.lauf(max_takte=1)
        check("gesperrt (Puls/Panel: Panel: TradingView" in h.status, f"Auflage 3a: Puls-Lauf im Leerlauf sichtbar als gesperrt ({h.status})")
        io.puls = False
        h.lauf(max_takte=1)
        b_zeilen = [z for z in log if z.startswith("Browser erkannt")]
        check(len(b_zeilen) == 1 and "puls_chrome" in b_zeilen[0] and "ki_browser" in b_zeilen[0],
              "Auflage 3b: Browser-Erkennung einmal ins Log (nicht jeden Takt)")
        io.browser.append(("browser_fremd", "chrome.exe", "Gmail"))
        h.lauf(max_takte=1)
        b_zeilen = [z for z in log if z.startswith("Browser erkannt")]
        check(len(b_zeilen) == 2 and "browser_fremd" in b_zeilen[1], "Auflage 3b: neues Browser-Fenster → neue Log-Zeile")
        att.stoppen()

        # (KA3e) Standard-Erlaubnisliste: tippen/taste/rechtsklick verweigert, kein Zeichen/Knopf; Backend kann sie nicht aufweiten
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "abc", "kein_passwortfeld": True}},
                                        {"aktion": {"typ": "taste", "tasten": "Return"}}, {"aktion": {"typ": "rechtsklick", "x": 5, "y": 5}},
                                        {"aktion": {"typ": "klick", "x": 5, "y": 5}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        h.lauf(max_takte=5)
        codes = [m["code"] for m in att.meldungen]
        check(codes == ["", "aktion_nicht_erlaubt", "aktion_nicht_erlaubt", "aktion_nicht_erlaubt", ""]
              and not any(e[0] in ("zeichen", "taste") for e in io.ereignisse) and [e for e in io.ereignisse if e[0] == "knopf"] == [("knopf", "links", True), ("knopf", "links", False)],
              f"KA3e: Standard am PC → tippen/taste/rechtsklick verweigert, klick ausgeführt ({codes})")
        att.stoppen()

        # (KA3e) Shell kommt nach vorn, während die Maus fährt → kein Klick, Kürzel shell; Win+R als Taste → taste_gesperrt
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 300, "y": 300}},
                                        {"aktion": {"typ": "taste", "tasten": "super+r"}}, {"aktion": {"typ": "taste", "tasten": "ctrl+a alt+F4"}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        orig_bei = io.fenster_bei
        io.fenster_bei = lambda x, y: ("Eingabeaufforderung", "cmd.exe", "kein_browser") if io._schritte else orig_bei(x, y)
        h.lauf(max_takte=4)
        codes = [m["code"] for m in att.meldungen]
        check(codes[1] == "shell" and codes[2] == "taste_gesperrt" and codes[3] == "taste_gesperrt"
              and not any(e[0] in ("knopf", "taste") for e in io.ereignisse),
              f"KA3e: Konsole unter dem Ziel → shell, kein Klick; super+r / Folge mit alt+F4 → taste_gesperrt, keine Taste ({codes})")
        att.stoppen()

        # (Abgleich) Taste als Liste + menge, scrollen ohne x/y, pc_id in melden
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "taste", "tasten": ["ctrl", "a"], "menge": 2}},
                                        {"aktion": {"typ": "scrollen", "menge": -2}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        h.lauf(max_takte=3)
        tasten = [e for e in io.ereignisse if e[0] == "taste"]
        check(att.meldungen[1]["ok"] and tasten == [("taste", 0x11, True), ("taste", 0x41, True), ("taste", 0x41, False), ("taste", 0x11, False)] * 2,
              "Abgleich: tasten [\"ctrl\",\"a\"] mit menge 2 → zweimal Strg+A")
        check(att.meldungen[2]["ok"] and [e for e in io.ereignisse if e[0] == "rad"] == [("rad", -1), ("rad", -1)]
              and not [e for e in io.ereignisse if e[0] == "maus"], "Abgleich: scrollen ohne x/y → an der Mausposition, Maus nicht bewegt")
        check(all(m.get("pc_id") == "pc-test01" for m in att.meldungen), "Abgleich: melden schickt pc_id mit (Backend nimmt sonst den PC des Schlüssels)")
        att.stoppen()

        # (KA3e) jedes im Code benutzte Kürzel steht in helfer_kern.VERWEIGERUNG
        import re as _re
        quelle = "".join(open(os.path.join(HIER, "..", "pc-helfer", f), encoding="utf-8").read() for f in ("helfer_kern.py", "ki_helfer.py"))
        benutzt = set(_re.findall(r'Abbruch\("([a-z_]+)"', quelle)) | set(_re.findall(r'return False, "([a-z_]+)", ', quelle)) \
            | set(_re.findall(r'_melden_sicher\(sid, False, [^,]+, "([a-z_]+)"', quelle)) | {"fehler", "shell", "system", "handelsfenster"}
        fehlt = sorted(benutzt - set(K.VERWEIGERUNG_KUERZEL))
        check(not fehlt and len(K.VERWEIGERUNG_KUERZEL) == len(set(K.VERWEIGERUNG_KUERZEL)) >= 16,
              f"KA3e: alle Kürzel in VERWEIGERUNG_KUERZEL ({len(K.VERWEIGERUNG_KUERZEL)}, fehlt: {fehlt})")
        check(set(K.VERWEIGERUNG_KUERZEL) >= {"shell", "system", "taste_gesperrt", "aktion_nicht_erlaubt"}, "KA3e: neue Kürzel shell, system, taste_gesperrt, aktion_nicht_erlaubt")

        # (KB2) „ich komme“ mitten in der Bahn → Abbruch vor dem nächsten Bahnpunkt, kein Klick, Sperre frei; danach Nachlauf, dann wieder frei
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 900, "y": 500}},
                                        {"aktion": {"typ": "klick", "x": 100, "y": 100}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.kommt_ab_schritt = 4
        h.lauf(max_takte=2)
        maus = [e for e in io.ereignisse if e[0] == "maus"]
        check(att.meldungen[1]["code"] == "puls" and "Vorrang" in att.meldungen[1]["fehler"] and len(maus) == 4
              and not any(e[0] == "knopf" for e in io.ereignisse) and io.sperre_gehalten[-1] is False,
              f"KB2: „ich komme“ mitten in der Bahn → nach dem 4. Bahnpunkt Schluss, kein Klick, Sperre frei ({len(maus)} Punkte)")
        io.kommt_ab_schritt, io.kommt = None, False
        h.lauf(max_takte=1)
        check(att.meldungen[2]["code"] == "puls" and "Nachlauf" in att.meldungen[2]["fehler"] and not any(e[0] == "knopf" for e in io.ereignisse),
              "KB2: nach dem Puls-Lauf Nachlauf (20–60 s) — nächster Klick verweigert")
        h.uhr.schlaf(61)
        att.schritte.append({"aktion": {"typ": "klick", "x": 100, "y": 100}})
        h.lauf(max_takte=1)
        check(att.meldungen[-1]["ok"] and [e for e in io.ereignisse if e[0] == "knopf"] == [("knopf", "links", True), ("knopf", "links", False)],
              "KB2: nach dem Nachlauf wieder frei — Klick ausgeführt")
        att.stoppen()

        # (KB2) „ich komme“ zwischen zwei Zeichen → Rest nicht getippt
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "abcdef", "kein_passwortfeld": True}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        orig_zeichen = io.zeichen

        def zeichen_und_kommt(c):
            orig_zeichen(c)
            if len([e for e in io.ereignisse if e[0] == "zeichen"]) == 2:
                io.kommt = True
        io.zeichen = zeichen_und_kommt
        h.lauf(max_takte=2)
        z = [e for e in io.ereignisse if e[0] == "zeichen"]
        check(att.meldungen[-1]["code"] == "puls" and len(z) == 2, f"KB2: „ich komme“ nach dem 2. Zeichen → kein weiteres Zeichen ({len(z)})")
        att.stoppen()

        # (KB2) Vordergrund wechselt mitten in der Bahn (Puls holt sein Fenster) → loslassen, nichts wiederherstellen
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 900, "y": 500}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.vorn_h_ab_schritt = 3
        h.lauf(max_takte=2)
        check(att.meldungen[-1]["code"] == "vordergrund_gewechselt" and not any(e[0] == "knopf" for e in io.ereignisse)
              and len([e for e in io.ereignisse if e[0] == "maus"]) == 3,
              "KB2: Vordergrund gewechselt → sofort losgelassen, kein Klick, kein Zurückholen")
        att.stoppen()

        # (KB2) Eingabe-Sperre in 2 s nicht zu bekommen → keine Eingabe
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 10, "y": 10}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.sperre_ok = False
        h.lauf(max_takte=2)
        check(att.meldungen[-1]["code"] == "puls" and not any(e[0] in ("maus", "knopf") for e in io.ereignisse),
              "KB2: Eingabe-Sperre nicht frei → keine Bewegung, kein Klick")
        att.stoppen()
        check(K.nachlauf_lesen([30, 45]) == (30.0, 45.0) and K.nachlauf_lesen([1, 2]) == K.PULS_NACHLAUF_S
              and K.nachlauf_lesen(None) == K.PULS_NACHLAUF_S and K.nachlauf_lesen([60, 20]) == K.PULS_NACHLAUF_S,
              "KB2: Nachlauf lokal einstellbar 5–300 s, Unsinn = Standard 20–60 s")
        check("vordergrund_gewechselt" in K.VERWEIGERUNG_KUERZEL, "KB2: Kürzel vordergrund_gewechselt in VERWEIGERUNG")

        # (W3) Haken tot → Helfer stoppt
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.tot = True
        grund = h.lauf(max_takte=3)
        check(grund and "Haken" in grund and not att.abfragen, "W3: Eingabe-Haken abgehängt → Helfer stoppt, fragt nicht einmal ab")
        att.stoppen()

        # (W4) Probe nur mit Bestätigung; Probe-Schritte ohne Klick/Tippen
        bat = open(os.path.join(HIER, "..", "pc-helfer", "start-ki-helfer-probe.bat"), encoding="utf-8").read()
        probe = json.load(open(os.path.join(HIER, "..", "pc-helfer", "schritte-probe.json"), encoding="utf-8"))
        check("set /p" in bat and '"PROBE"' in bat and "exit /b 1" in bat, "W4: Probe startet nur nach eingetipptem PROBE")
        check({p["aktion"]["typ"] for p in probe} <= {"foto", "maus_bewegen", "warten"}, "W4: Probe-Schritte ohne Klick/Tippen")
        beob = open(os.path.join(HIER, "..", "pc-helfer", "start-ki-helfer-beobachten.bat"), encoding="utf-8").read()
        leer = json.load(open(os.path.join(HIER, "..", "pc-helfer", "schritte-leer.json"), encoding="utf-8"))
        check(leer == [] and "schritte-leer.json" in beob and "127.0.0.1:8799" in beob,
              "Auflage 3a: Beobachten-Modus = Attrappe ohne Schritte (keine einzige Eingabe)")
        # Hinweis 6: backend aus der Datei nur lokal
        json.dump({"backend": "https://boese.example"}, open(os.path.join(ordner, "ki_helfer_config.json"), "w"))
        check(KH.cfg_lesen(ordner)["backend"] == KH.BACKEND, "Hinweis 6: fremde Backend-Adresse aus der Einstellung wird ignoriert")
        os.remove(os.path.join(ordner, "ki_helfer_config.json"))

        # (e) frei kippt beim Melden → nächster Schritt läuft nicht ohne neue Freigabe; Stopp-Datei beendet
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}])
        att.frei_nach_melden = False
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        h.lauf(max_takte=1)
        check(h.frei is False, "melden antwortet frei:false → Helfer merkt Sperre sofort")
        open(os.path.join(ordner, KH.STOP_DATEI), "w").close()
        grund = h.lauf(max_takte=5)
        check(grund and "Stopp-Datei" in grund and "gestoppt" in h.status, "Stopp-Datei → Helfer endet sofort")
        os.remove(os.path.join(ordner, KH.STOP_DATEI))
        att.stoppen()

        # (f) falscher Schlüssel → 401, Helfer wartet länger, keine Eingabe
        att = Attrappe("anderer", [{"aktion": {"typ": "klick", "x": 1, "y": 1}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        w = h.takt()
        check(att.abgelehnt == 1 and w >= K.ABHOLEN_FEHLER_S[0] and not io.ereignisse and "nicht erreichbar" in h.status,
              "falscher Schlüssel → abgelehnt, längere Pause, nichts geklickt")
        att.stoppen()

        # (g) Schlüssel nie im Log, Netz nur https/lokal
        check(not any("geheim-test" in z for z in log), "Schlüssel steht nie im Log")
        try:
            KH.Netz("http://example.com", "x")
            check(False, "Backend über http (nicht lokal) verweigert")
        except ValueError:
            check(True, "Backend über http (nicht lokal) verweigert")
        # (h) Zugang lesen
        try:
            KH.zugang_lesen(ordner)
            check(False, "fehlender code_token.txt → Klartext-Fehler")
        except ValueError as e:
            check("code_token.txt fehlt" in str(e), "fehlender code_token.txt → Klartext-Fehler")
        open(os.path.join(ordner, "code_token.txt"), "w").write("abc\n")
        json.dump({"pc_id": "pc-abc123"}, open(os.path.join(ordner, "pc_id.json"), "w"))
        check(KH.zugang_lesen(ordner) == ("pc-abc123", "abc"), "pc_id + Schlüssel aus dem mt5-Ordner")
        json.dump({"sperr_titel": ["Kasse"], "gesperrte_tasten": ["alt+f4"]}, open(os.path.join(ordner, "ki_helfer_config.json"), "w"))
        c = KH.cfg_lesen(ordner)
        check("f9" in c["gesperrte_tasten"] and "alt+f4" in c["gesperrte_tasten"] and c["sperr_titel"] == ["Kasse"],
              "Einstellung erweitert die festen Sperren (nie verkürzt)")
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def t_ka5_browser():
    """KA5 (Finn 02.12.2026: „Zum Testen einfach alles freigeben“): normales Chrome NUR per lokaler Einstellung erlaubte_browser + chrome_profil."""
    S, F = K.STANDARD_BROWSER, ("ki_browser", "browser_fremd")
    check(K.erlaubte_browser_lesen(None) == S and K.erlaubte_browser_lesen("browser_fremd") == S and K.erlaubte_browser_lesen([]) == S
          and K.erlaubte_browser_lesen(["browser_fremd"]) == F and K.erlaubte_browser_lesen([" Browser_Fremd ", "ki_browser"]) == F,
          "KA5: erlaubte_browser — Standard nur KI-Chrome, Liste mit browser_fremd, KI-Chrome immer dabei")
    check(K.erlaubte_browser_lesen(["puls_chrome", "unbekannt", "kein_browser", "alles", "*"]) == S, "KA5: puls_chrome/unbekannt/kein_browser/„alles“ nie freigebbar")
    # Freigabe bauen: Profil Pflicht, Puls-/Reader-Profil tabu (Gegenblick 3)
    LS = {"Default": "Finn", "Profile 2": "Arbeit", "Profile 3": "TV Reader"}
    e, p_, tabu, h_ = K.browser_freigabe_bauen(["browser_fremd"], "Arbeit", {"tv_reader_profil": "TV Reader"}, LS)
    check(e == F and p_ == "profile 2" and {"default", "profile 3"} <= tabu, f"KA5: chrome_profil per Anzeigename → Verzeichnis, Default (UIA-Puls) + Reader tabu ({h_})")
    for roh, mt5, was in (("", {}, "ohne chrome_profil"), ("Finn", {"tv_chrome_profil": "Default"}, "Default als tv_chrome_profil (UIA-Puls)"), ("Profile 3", {"tv_reader_profil": "TV Reader"}, "Reader-Profil"),
                          ("Profile 2", {"tv_chrome_profil": "Arbeit"}, "Puls-Profil"), ("Gibtsnicht", {}, "unbekanntes Profil"), (["Profile 2"], {}, "falscher Typ")):
        e, p_, tabu, h_ = K.browser_freigabe_bauen(["browser_fremd"], roh, mt5, LS)
        check(e == S and p_ == "" and "NICHT" in h_, f"KA5: {was} → normales Chrome nicht freigegeben")
    e, p_, tabu, h_ = K.browser_freigabe_bauen(["browser_fremd"], "Default", {"tv_chrome_profil": "Profile 3"}, LS)
    check(e == F and p_ == "default", "KA5: Default frei, wenn tv_chrome_profil ein anderes Profil nennt")
    ordner = tempfile.mkdtemp(prefix="ka5-")
    try:
        pfad = os.path.join(ordner, "ki_helfer_config.json")
        check(KH.cfg_lesen(ordner)["erlaubte_browser"] == S, "KA5: ohne Datei → Standard")
        for roh in ("{kaputt", "[1,2", "", "null", '{"erlaubte_browser": "browser_fremd", "chrome_profil": "Profile 2"}',
                    '{"erlaubte_browser": {"browser_fremd": true}}', '{"erlaubte_browser": ["browser_fremd"]}'):
            with open(pfad, "w", encoding="utf-8") as f:
                f.write(roh)
            check(KH.cfg_lesen(ordner)["erlaubte_browser"] == S, f"KA5: kaputte/unvollständige Datei {roh[:40]!r} → Standard")
        with open(pfad, "w", encoding="utf-8") as f:
            f.write('{"erlaubte_browser": ["browser_fremd", "puls_chrome"], "chrome_profil": "Profile 2"}')
        c_ = KH.cfg_lesen(ordner)
        check(c_["erlaubte_browser"] == F and c_["chrome_profil"] == "profile 2", "KA5: Datei mit browser_fremd + chrome_profil → frei, nur dieses Profil")
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
    check(K.browser_freigegeben("ki_browser", "chrome.exe", S) and not K.browser_freigegeben("browser_fremd", "chrome.exe", S)
          and K.browser_freigegeben("browser_fremd", r"C:\Program Files\Google\Chrome\Application\chrome.exe", F)
          and not K.browser_freigegeben("browser_fremd", "msedge.exe", F) and not K.browser_freigegeben("puls_chrome", "chrome.exe", F)
          and not K.browser_freigegeben("unbekannt", "chrome.exe", F), "KA5: Freigabe nur KI-Chrome bzw. (Einstellung) chrome.exe — nie Puls/unbekannt/Edge")
    # Sperr-Entscheidung (rein)
    def lage(art_v="browser_fremd", art_z="browser_fremd", adresse="app.tradeify.co/dashboard", titel="Tradeify – Google Chrome", prozess="chrome.exe",
             hv=11, hz=11, profil="Profile 2"):
        return {"frei": True, "frei_at": 100.0, "titel_vorn": titel, "prozess_vorn": prozess, "art_vorn": art_v, "titel_ziel": titel,
                "prozess_ziel": prozess, "art_ziel": art_z, "adresse_vorn": adresse, "hwnd_vorn": hv, "hwnd_ziel": hz, "profil_vorn": profil}
    kl = {"typ": "klick", "x": 5, "y": 5}
    std = {"erlaubte_browser": S}
    ED = ("tradeify.co", "fundednext.com")
    frei_ = {"erlaubte_browser": F, "chrome_profil": "profile 2", "chrome_tabu": {"default", "profile 3"}, "erlaubte_domains": ED}
    check(K.sperre_entscheid(lage(), kl, 101.0, std)[1] == "handelsfenster" and K.sperre_entscheid(lage(), kl, 101.0, {})[1] == "handelsfenster",
          "KA5: Standard (auch ohne Einstellung) → normales Chrome gesperrt wie bisher")
    check(K.sperre_entscheid(lage(), kl, 101.0, frei_)[0] is True, "KA5: mit Einstellung → Klick im normalen Chrome (eigenes Profil, dasselbe Fenster) erlaubt")
    for was, l_ in (("Puls-Chrome vorn", lage(art_v="puls_chrome", art_z="puls_chrome")), ("Puls-Chrome unter dem Ziel", lage(art_z="puls_chrome")),
                    ("unklarer Browser", lage(art_v="unbekannt", art_z="unbekannt")), ("KI-Chrome vorn, normales unter dem Ziel", lage(art_v="ki_browser")),
                    ("Ziel anderes Fenster (Gegenblick 2)", lage(hz=12)), ("Ziel-Fenster unlesbar", lage(hz=None)),
                    ("anderes Profil", lage(profil="Profile 4")), ("Puls-/Default-Profil", lage(profil="Default")), ("Profil unlesbar", lage(profil="")),
                    ("TopstepX-Titel", lage(titel="TopstepX – Google Chrome")), ("Edge", lage(prozess="msedge.exe"))):
        check(K.sperre_entscheid(l_, kl, 101.0, frei_)[1] == "handelsfenster", f"KA5: mit Einstellung, {was} → gesperrt")
    check(K.sperre_entscheid(lage(), kl, 101.0, dict(frei_, chrome_profil=""))[1] == "handelsfenster", "KA5: ohne eingestelltes Profil → gesperrt")
    for adr in ("www.tradingview.com/chart/abc", "https://trader.tradovate.com/", "topstepx.com", "", "javascript:alert(1)", "suche nach etwas",
                "chrome://settings/passwords", "chrome-extension://abc/options.html", "devtools://devtools/x", "view-source:https://a.co", "about:blank",
                "localhost:5000", "127.0.0.1:8790/x", "http://192.168.1.4/", "web-production-bec81.up.railway.app/pc", "tradeify", "TRADINGVIEW.COM.",
                "app.tradeify.co/checkout/plan", "app.tradeify.co/account/reset", "app.fundednext.com/payouts", "app.tradeify.co/signup",
                "app.tradeify.co/forgot-password", "app.tradeify.co/2fa", "passwords.google.com/"):
        check(K.sperre_entscheid(lage(adresse=adr), kl, 101.0, frei_)[1] in ("handelsfenster", "domain_nicht_erlaubt"), f"KA5: Adresse {adr!r} → gesperrt")
    check(K.fremd_adresse_sperre("app.tradeify.co/dashboard", ED) == "" and K.fremd_adresse_sperre("https://app.fundednext.com/accounts?id=3", ED) == "",
          "KA5: Dashboard-Adressen der erlaubten Domains frei")
    check(K.sperre_entscheid(lage(), {"typ": "tippen", "text": "a", "kein_passwortfeld": True}, 101.0, frei_)[0] is True
          and K.aktion_entscheid({"typ": "tippen", "text": "a"}, {"b": 10, "h": 10}, frei_)[1] == "aktion_nicht_erlaubt",
          "KA5: Tippen bleibt Standard aus (Erlaubnisliste), die Browser-Freigabe ändert daran nichts")
    check(K.chrome_profil_aus_befehl('"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --profile-directory="Profile 2"') == "Profile 2"
          and K.chrome_profil_aus_befehl("chrome.exe --profile-directory=Default") == "Default" and K.chrome_profil_aus_befehl("chrome.exe") == "",
          "KA5: Profil aus dem Relaunch-Befehl")
    # Startbefehl url_oeffnen
    kp = r"C:\Users\x\AppData\Local\Prophos\ki-chrome"
    b_ki, b_fr = K.url_befehl("chrome.exe", "https://a.co/", "ki_browser", kp), K.url_befehl("chrome.exe", "https://a.co/", "browser_fremd", kp, "Profile 2")
    check(b_ki == ["chrome.exe", "--user-data-dir=" + kp, "--no-first-run", "--new-window", "https://a.co/"]
          and b_fr == ["chrome.exe", "--profile-directory=Profile 2", "https://a.co/"] and not any("user-data-dir" in x or "debugging" in x for x in b_fr),
          "KA5: url_oeffnen — KI-Chrome eigenes Profil; normales Chrome nur im eingestellten Profil, kein Debug-Port")
    for z, prof, cp in (("ki_browser", r"C:\Users\x\AppData\Local\Prophos\puls-chrome", ""), ("puls_chrome", kp, ""), ("", kp, ""),
                        ("browser_fremd", kp, ""), ("browser_fremd", kp, "Default --remote-debugging-port=9333")):
        try:
            K.url_befehl("chrome.exe", "https://a.co/", z, prof, cp)
            ok_ = False
        except ValueError:
            ok_ = True
        check(ok_, f"KA5: url_befehl verweigert Ziel {z!r} / Profil {cp!r} / Puls-Profil")
    check(K.url_ziel(S) == "ki_browser" and K.url_ziel(F) == "browser_fremd", "KA5: url_oeffnen-Ziel folgt nur der lokalen Einstellung")
    # Ablauf mit echtem Helfer + Attrappe
    ordner = tempfile.mkdtemp(prefix="ka5b-")
    try:
        schritte = [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 300, "y": 300, "erlaubte_browser": ["browser_fremd"]}},
                    {"aktion": {"typ": "url_oeffnen", "text": "https://app.tradeify.co/"}}]

        def io_fremd(io, url="app.tradeify.co/dashboard", profil="Profile 2", hz=7):
            io.art, io.url = "browser_fremd", url
            io.kennung_vorn = lambda: (7, profil)
            io.kennung_bei = lambda x, y: (hz, profil)
        # (a) Standard + Backend schickt erlaubte_browser/chrome_profil in jeder Antwort → bleibt gesperrt
        att = Attrappe("geheim-test", list(schritte))
        alt_antwort = att._antwort
        att._antwort = lambda pfad, body: dict(alt_antwort(pfad, body) or {}, erlaubte_browser=["browser_fremd"], erlaubte_domains=["tradeify.co"],
                                               cfg={"erlaubte_browser": ["browser_fremd"], "chrome_profil": "Profile 2", "erlaubte_domains": ["tradeify.co"]},
                                               chrome_profil="Profile 2")
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io_fremd(io)
        h.lauf(max_takte=3)
        codes = [m["code"] for m in att.meldungen]
        check(codes == ["", "handelsfenster", "handelsfenster"] and not any(e[0] == "knopf" for e in io.ereignisse) and h.cfg["erlaubte_browser"] == S
              and not h.cfg.get("chrome_profil") and not h.cfg.get("erlaubte_domains") and all(m.get("browser_erlaubt") is False and m.get("adresse") == "" for m in att.meldungen) and io.url_ziele == [],
              f"KA5: Standard — normales Chrome gesperrt (Klick, url_oeffnen), Backend kann nicht aufweiten ({codes})")
        att.stoppen()
        # (b) lokale Einstellung → Klick im normalen Chrome, Meldung browser_erlaubt + adresse, url_oeffnen dort im eingestellten Profil
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            f.write('{"erlaubte_browser": ["browser_fremd"], "chrome_profil": "Profile 2", "erlaubte_domains": ["tradeify.co"]}')
        att = Attrappe("geheim-test", list(schritte))
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io_fremd(io)
        h.lauf(max_takte=3)
        codes = [m["code"] for m in att.meldungen]
        check(codes == ["", "", ""] and any(e[0] == "knopf" for e in io.ereignisse) and io.url_ziele == ["browser_fremd"] and io.url_profile == ["profile 2"]
              and all(m.get("fenster_art") == "browser_fremd" and m.get("browser_erlaubt") is True and m.get("agent_fenster") is False
                      and m.get("adresse") == "app.tradeify.co/dashboard" for m in att.meldungen),
              f"KA5: mit Einstellung — Klick im normalen Chrome, Meldung browser_erlaubt + adresse, url_oeffnen im Profil ({codes})")
        att.stoppen()
        # (c) mit Einstellung, aber Puls-Chrome / TradingView-Tab / anderes Profil / anderes Fenster unter dem Ziel → nichts
        for was, art_, kw in (("Puls-Chrome", "puls_chrome", {}), ("TradingView-Tab", "browser_fremd", {"url": "de.tradingview.com/chart/x"}),
                              ("Reader-Profil", "browser_fremd", {"profil": "Default"}), ("anderes Fenster", "browser_fremd", {"hz": 8})):
            att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 300, "y": 300}}])
            port = att.starten()
            h, io, log = helfer_bauen(att, port, ordner)
            io_fremd(io, **kw)
            io.art = art_
            h.lauf(max_takte=2)
            check(att.meldungen[1]["code"] == "handelsfenster" and not any(e[0] == "knopf" for e in io.ereignisse)
                  and att.meldungen[1].get("browser_erlaubt") is False, f"KA5: mit Einstellung, {was} → kein Klick, browser_erlaubt False")
            att.stoppen()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def t_pruefer_ka5():
    """Prüfer-Stopp 2fd022e2: S1 Prophos/lokal hart gesperrt · S2 Domain-Erlaubnisliste im normalen Chrome · S3 Ziel = Vordergrund."""
    F = ("ki_browser", "browser_fremd")
    ED = K.erlaubte_domains_lesen(["https://www.Tradeify.co/dashboard", "fundednext.com", "localhost", "127.0.0.1", "prophos.pages.dev",
                                   "web-production-bec81.up.railway.app", "x.supabase.co", "tradingview.com", "foo", "1.2.3.4"])
    check(ED == ("tradeify.co", "fundednext.com"), f"S2: erlaubte_domains normalisiert; Prophos/lokal/Handel/Unsinn fallen heraus ({ED})")
    check(K.erlaubte_domains_lesen(None) == () and K.erlaubte_domains_lesen("tradeify.co") == (), "S2: Standard leer = im normalen Chrome nichts erlaubt")
    frei_ = {"erlaubte_browser": F, "chrome_profil": "profile 2", "chrome_tabu": {"default"}, "erlaubte_domains": ED}

    def lage(adresse="app.tradeify.co/dashboard", titel="Tradeify – Google Chrome", art="browser_fremd", hz=11):
        return {"frei": True, "frei_at": 100.0, "titel_vorn": titel, "prozess_vorn": "chrome.exe", "art_vorn": art, "titel_ziel": titel,
                "prozess_ziel": "chrome.exe", "art_ziel": art, "adresse_vorn": adresse, "hwnd_vorn": 11, "hwnd_ziel": hz, "profil_vorn": "Profile 2"}
    kl = {"typ": "klick", "x": 5, "y": 5}
    check(K.sperre_entscheid(lage(), kl, 101.0, frei_)[0] is True, "S2: erlaubte Domain (Unter-Domain app.tradeify.co) → Klick frei")
    # S1: hart — auch wenn jemand die Domains direkt in die Liste schreibt
    hart = dict(frei_, erlaubte_domains=ED + ("localhost", "127.0.0.1", "prophos.pages.dev", "railway.app", "up.railway.app", "supabase.co"))
    for adr in ("localhost:5000", "http://localhost:5000/pc", "127.0.0.1:5000", "http://[::1]:5000/", "prophos.pages.dev/pc", "https://prophos.pages.dev",
                "web-production-bec81.up.railway.app/ki", "abc.supabase.co/rest/v1", "LOCALHOST:5000", "10.0.0.5:8790"):
        r_ = K.sperre_entscheid(lage(adresse=adr), kl, 101.0, hart)
        check(r_[0] is False and r_[1] == "domain_nicht_erlaubt", f"S1: {adr} → domain_nicht_erlaubt, auch wenn in der Liste")
    for titel, art in (("Prophos – Google Chrome", "browser_fremd"), ("Prophos · PC Finn", "ki_browser"), ("Prophos", "kein_browser")):
        r_ = K.sperre_entscheid(dict(lage(titel=titel, art=art), prozess_vorn="chrome.exe" if art != "kein_browser" else "notepad.exe"), kl, 101.0, hart)
        check(r_[1] == "domain_nicht_erlaubt", f"S1: Fenstertitel „{titel}“ ({art}) → domain_nicht_erlaubt")
    for u, z_, cfg_ in (("https://prophos.pages.dev/", "ki_browser", {}), ("https://web-production-bec81.up.railway.app/", "ki_browser", {}),
                        ("https://localhost:5000/", "browser_fremd", hart)):
        check(K.url_ziel_pruefen(u, z_, cfg_.get("erlaubte_domains"))[0] == "domain_nicht_erlaubt", f"S1: url_oeffnen {u} ({z_}) → nie")
    # S2: Mail, Bank, Google-Konto, fremde Domain, Domain-Attrappe, unlesbar
    # AT3 (Finn 03.12.2026: „Atlas darf alles“): keine lokale Erlaubnisliste mehr — fremde Domains gehen, Unlesbares bleibt gesperrt
    for adr in ("mail.google.com/mail/u/0", "app.wio.io/dashboard", "tradeify.co.evil.com"):
        check(K.sperre_entscheid(lage(adresse=adr), kl, 101.0, frei_)[0] is True, f"AT3: {adr!r} ohne Liste erlaubt")
    for adr in ("", "tradeify", "app.wio.io/wallet", "app.x.com/checkout"):
        r_ = K.sperre_entscheid(lage(adresse=adr), kl, 101.0, frei_)
        check(r_[0] is False and r_[1] == "domain_nicht_erlaubt", f"S2: {adr!r} unlesbar/Geld-Pfad → domain_nicht_erlaubt")
    check(K.sperre_entscheid(lage(), kl, 101.0, dict(frei_, erlaubte_domains=()))[0] is True, "AT3: leere Liste → Tradeify trotzdem erlaubt")
    check(K.url_ziel_pruefen("https://mail.google.com/", "browser_fremd", ED) == ("", "")
          and K.url_ziel_pruefen("https://www.tradingview.com/chart/", "browser_fremd", ED)[0] == "domain_nicht_erlaubt"
          and K.url_ziel_pruefen("chrome://password-manager", "browser_fremd", ED)[0] == "domain_nicht_erlaubt",
          "AT3: url_oeffnen im normalen Chrome jede Web-Domain, Handel/chrome:// nie")
    check(K.sperre_entscheid(lage(adresse="newtab"), {"typ": "url_oeffnen", "text": "https://mail.google.com/"}, 101.0, frei_)[0] is True,
          "AT3: url_oeffnen auf fremde Domain im normalen Chrome erlaubt")
    # S3: Ziel ≠ Vordergrund
    check(K.sperre_entscheid(lage(hz=12), kl, 101.0, frei_)[1] == "handelsfenster" and K.sperre_entscheid(lage(hz=None), kl, 101.0, frei_)[1] == "handelsfenster",
          "S3: Ziel-Fenster ≠ Vordergrund (Adresse nur vorn gelesen) bzw. unlesbar → verweigert")
    check("domain_nicht_erlaubt" in K.VERWEIGERUNG_KUERZEL, "Neues Kürzel domain_nicht_erlaubt in VERWEIGERUNG")
    # Ablauf: echter Helfer, url_oeffnen auf Mail im normalen Chrome → verweigert, auf Tradeify → geöffnet
    ordner = tempfile.mkdtemp(prefix="ka5p-")
    try:
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            f.write('{"erlaubte_browser": ["browser_fremd"], "chrome_profil": "Profile 2", "erlaubte_domains": ["tradeify.co", "localhost"]}')
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "url_oeffnen", "text": "https://mail.google.com/"}},
                                        {"aktion": {"typ": "url_oeffnen", "text": "https://app.tradeify.co/"}}, {"aktion": {"typ": "klick", "x": 300, "y": 300}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.art, io.url = "browser_fremd", "localhost:5000/pc"
        io.kennung_vorn = lambda: (7, "Profile 2")
        io.kennung_bei = lambda x, y: (7, "Profile 2")
        h.lauf(max_takte=4)
        codes = [m["code"] for m in att.meldungen]
        check(h.cfg["erlaubte_domains"] == ("tradeify.co",) and codes == ["", "", "", "domain_nicht_erlaubt"]
              and [e[1] for e in io.ereignisse if e[0] == "url"] == ["https://mail.google.com/", "https://app.tradeify.co/"]
              and not any(e[0] == "knopf" for e in io.ereignisse),
              f"AT3 Ablauf: Mail + Tradeify geöffnet, Klick auf dem Prophos-Tab (localhost) verweigert ({codes})")
        att.stoppen()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)




def t_ka5c_default():
    """KA5c (pc-2zc2we: Finns Chrome hat nur „Default“, Puls läuft im eigenen Puls-Chrome): Default bedingt frei, fail-closed."""
    LS = {"Default": "Mein Chrome"}
    e, p_, tabu, h_ = K.browser_freigabe_bauen(["browser_fremd"], "Mein Chrome", {}, LS)
    check(e == ("ki_browser", "browser_fremd") and p_ == "default" and "default" not in tabu and "nur Profil default" in h_
          and K.puls_bedingung(p_, {}, LS), "KA5c: Default ohne tv_chrome_profil → bedingt frei (Nachweis Puls im eigenen Chrome nötig)")
    for mt5, was in (({"tv_chrome_profil": "Default"}, "config.json nennt Default"), ([{}, {"tv_chrome_profil": "Mein Chrome"}], "config-*.json nennt Default"),
                     ({"tv_reader_profil": "Default"}, "Reader nutzt Default")):
        e, p_, tabu, h_ = K.browser_freigabe_bauen(["browser_fremd"], "Default", mt5, LS)
        check(e == K.STANDARD_BROWSER and p_ == "", f"KA5c: {was} → nie frei")
    e, p_, tabu, h_ = K.browser_freigabe_bauen(["browser_fremd"], "Default", {"tv_chrome_profil": "Profile 3"}, {"Default": "x", "Profile 3": "y"})
    check(p_ == "default" and not K.puls_bedingung(p_, {"tv_chrome_profil": "Profile 3"}, {}), "KA5c: UIA-Puls nennt ein anderes Profil → Default frei ohne Bedingung")
    check(K.puls_eigen_erkannt([("ki_browser", "chrome.exe", "x"), ("puls_chrome", "chrome.exe", "TradingView")]) and not K.puls_eigen_erkannt([("browser_fremd", "chrome.exe", "x")])
          and not K.puls_eigen_erkannt(None) and not K.puls_eigen_erkannt([("unbekannt", "chrome.exe", "x")]), "KA5c: Puls-Chrome im eigenen Datenordner erkannt (nur puls_chrome)")
    cfg = {"erlaubte_browser": ("ki_browser", "browser_fremd"), "chrome_profil": "default", "chrome_tabu": set(), "erlaubte_domains": ("tradeify.co",), "puls_eigen_noetig": True}
    lage = {"art_vorn": "browser_fremd", "art_ziel": "browser_fremd", "hwnd_vorn": 3, "hwnd_ziel": 3, "profil_vorn": "Default", "adresse_vorn": "app.tradeify.co/dashboard"}
    check(K.fremd_fenster_pruefen(dict(lage, puls_eigen=False), cfg)[0] == "handelsfenster" and K.fremd_fenster_pruefen(lage, cfg)[0] == "handelsfenster"
          and K.fremd_fenster_pruefen(dict(lage, puls_eigen=True), cfg) == ("", "") and K.fremd_fenster_pruefen(lage, dict(cfg, puls_im_eigenen_chrome=True)) == ("", ""),
          "KA5c: Default — ohne Nachweis gesperrt; frei mit erkanntem Puls-Chrome oder Bestätigung am PC")
    check(K.fremd_fenster_pruefen(dict(lage, puls_eigen=True, adresse_vorn="www.tradingview.com/chart/x"), cfg)[0] == "handelsfenster",
          "KA5c: auch mit Nachweis bleibt ein TradingView-Tab im normalen Chrome gesperrt")
    # Ablauf am echten Helfer: Bot-Configs im mt5_ordner (config.json fehlt, config-*.json ohne tv_chrome_profil), Puls-Chrome läuft / läuft nicht
    ordner, mt5 = tempfile.mkdtemp(prefix="ka5c-"), tempfile.mkdtemp(prefix="ka5cm-")
    try:
        with open(os.path.join(mt5, "config-1.json"), "w") as f:
            json.dump({"tv_reader_profil": "Profile 9"}, f)
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w") as f:
            json.dump({"erlaubte_browser": ["browser_fremd"], "chrome_profil": "Default", "erlaubte_domains": ["tradeify.co"], "mt5_ordner": mt5}, f)
        for puls_laeuft, soll in ((False, "handelsfenster"), (True, "")):
            att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 300, "y": 300}},
                                            {"aktion": {"typ": "url_oeffnen", "text": "https://app.tradeify.co/"}}])
            port = att.starten()
            h, io, log = helfer_bauen(att, port, ordner)
            io.art, io.url = "browser_fremd", "app.tradeify.co/dashboard"
            io.kennung_vorn = lambda: (7, "Default")
            io.kennung_bei = lambda x, y: (7, "Default")
            io.browser = [("puls_chrome", "chrome.exe", "NQ1!")] if puls_laeuft else [("browser_fremd", "chrome.exe", "Tradeify")]
            h.lauf(max_takte=3)
            codes = [m["code"] for m in att.meldungen]
            check(h.cfg["chrome_profil"] == "default" and h.cfg["puls_eigen_noetig"] is True and codes == ["", soll, soll]
                  and bool([e for e in io.ereignisse if e[0] == "knopf"]) == (soll == "") and len(io.url_ziele) == (1 if soll == "" else 0)
                  and att.meldungen[1].get("browser_erlaubt") is (soll == ""),
                  f"KA5c Ablauf: Puls-Chrome {'läuft' if puls_laeuft else 'nicht erkannt'} → {'Klick + Adresse' if soll == '' else 'gesperrt'} ({codes})")
            att.stoppen()
        with open(os.path.join(mt5, "config-2.json"), "w") as f:
            json.dump({"tv_chrome_profil": "Default"}, f)
        check(KH.cfg_lesen(ordner)["chrome_profil"] == "" and KH.cfg_lesen(ordner)["erlaubte_browser"] == K.STANDARD_BROWSER,
              "KA5c: eine Instanz-Config nennt Default als tv_chrome_profil → normales Chrome gesperrt")
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
        shutil.rmtree(mt5, ignore_errors=True)
def t_kb3_zone1():
    """KB3 Zone 1 (tippen, programme, dateien): Standard zu · offen nur per lokaler Datei · Sperren gewinnen immer."""
    import ntpath
    import zipfile
    # Zonen lesen
    check(K.zonen_lesen(None) == K.STANDARD_ZONEN and K.zonen_lesen("alles") == K.STANDARD_ZONEN and K.zonen_lesen([]) == K.STANDARD_ZONEN,
          "KB3: zonen fehlt/kaputt → Standard eng (nur browser_eigen)")
    check(K.zonen_lesen({"tippen": True, "programme": "ja", "dateien": 1, "shell": True, "system": True, "installer": True, "quatsch": True})
          == ("browser_eigen", "tippen", "shell", "system", "installer"), "KB3: nur echtes true zählt; Unsinn fällt heraus")
    check(K.zonen_lesen(["programme", "dateien", "tippen"]) == ("browser_eigen", "programme", "dateien", "tippen"), "KB3: zonen als Liste")
    akt, br = K.zonen_anwenden(("browser_eigen",), ("foto", "klick", "programm_starten", "datei"), None)
    check("programm_starten" not in akt and "datei" not in akt and br is None, "KB3: programm_starten/datei gibt es nur über ihre Zone, nicht über erlaubte_aktionen")
    akt, br = K.zonen_anwenden(("browser_eigen", "tippen", "programme", "dateien", "browser_normal"), K.STANDARD_ERLAUBT, None)
    check({"tippen", "taste", "programm_starten", "datei"} <= set(akt) and br == ["browser_fremd"], "KB3: offene Zonen erweitern Aktionen/Browser")
    # Programme
    pr = K.programme_lesen({"Notizen": r"C:\Tools\np++.exe", "shell": r"C:\Windows\System32\cmd.exe", "ps": r"C:\x\pwsh.exe", "bat": r"C:\x\a.bat",
                            "lnk": r"C:\x\a.lnk", "mt5": r"C:\MT5\terminal64.exe", "explorer": r"C:\Windows\explorer.exe", "chrome": r"C:\c\chrome.exe",
                            "msi": r"C:\Windows\System32\msiexec.exe", "Böse Name": r"C:\x\a.exe", "inj": 'C:\\x\\a.exe" /c calc'})
    check(pr == {"editor": K.PROGRAMME_STANDARD["editor"]}, f"KB3 programme: nur Programme aus der Code-Erlaubnisliste — Notepad++/Shell/System/… nie ({sorted(pr)})")
    pr2 = K.programme_lesen({"pdf": r"C:\Program Files\SumatraPDF\SumatraPDF.exe", "rel": "notepad.exe", "malen": r"C:\Windows\System32\mspaint.exe",
                             "kurz": r"C:\PROGRA~1\x\notepad.exe", "unc": r"\\srv\x\notepad.exe"})
    check(pr2 == {"editor": K.PROGRAMME_STANDARD["editor"], "malen": r"C:\Windows\System32\mspaint.exe"},   # Sumatra seit (b) nicht mehr
          f"KB3-Gegenblick 6: nur absolute Pfade, keine Kurznamen/UNC, Programme aus PROGRAMME_FREIGEBBAR ({sorted(pr2)})")
    W_ = K.datei_wurzeln_lesen([r"C:\Prophos-Setup", r"C:\Windows\Temp", "C:\\", r"C:\Users\fp\AppData\Local\x", r"C:\Program Files\x", r"C:\mt5-copier\pc-helfer",
                                r"C:\Users\fp\.ssh", "relativ\\x", r"\\server\share", r"C:\ProgramData\y", r"D:\Downloads"], ntpath)
    check(W_ == (r"c:\prophos-setup", r"d:\downloads"), f"KB3 dateien: Wurzeln ohne Laufwerk/Windows/Programme/AppData/.ssh/Helfer/UNC/relativ ({W_})")
    for pf, soll in ((r"C:\Prophos-Setup\a.txt", True), (r"c:\prophos-setup\sub\b.zip", True), (r"C:\Prophos-Setup\..\Windows\x", False),
                     (r"C:\Prophos-SetupX\a", False), (r"C:\Prophos-Setup\a.txt:geheim", False), (r"\\server\x", False), ("a.txt", False),
                     (r"C:\Prophos-Setup\pc-helfer\ki_helfer_config.json", False), (r"C:\Prophos-Setup\code_token.txt", False)):
        check(K.pfad_erlaubt(pf, W_, ntpath)[0] is soll, f"KB3 dateien: {pf} → {'frei' if soll else 'gesperrt'}")
    for a_, soll in (({"op": "kopieren", "quelle": r"D:\Downloads\a.pdf", "ziel": r"C:\Prophos-Setup\a.pdf"}, True),
                     ({"op": "kopieren", "quelle": r"D:\Downloads\a.exe", "ziel": r"C:\Prophos-Setup\a.exe"}, False),
                     ({"op": "kopieren", "quelle": r"D:\Downloads\a.txt", "ziel": r"C:\Prophos-Setup\start.bat"}, False),
                     ({"op": "kopieren", "quelle": r"C:\Windows\win.ini", "ziel": r"C:\Prophos-Setup\w.ini"}, False),
                     ({"op": "entpacken", "quelle": r"D:\Downloads\p.zip", "ziel": r"C:\Prophos-Setup\p"}, True),
                     ({"op": "entpacken", "quelle": r"D:\Downloads\p.rar", "ziel": r"C:\Prophos-Setup\p"}, False),
                     ({"op": "loeschen", "quelle": r"D:\Downloads\p.zip"}, False), ({"op": "auflisten", "quelle": r"D:\Downloads"}, True)):
        check(K.datei_pruefen(a_, W_, ntpath)[0] is soll, f"KB3 dateien: {a_['op']} {str(a_.get('quelle'))[-12:]} → {'frei' if soll else 'gesperrt'}")
    for namen, soll in ((["a/b.txt", "c.pdf"], True), (["../x.txt"], False), (["/abs.txt"], False), (["C:/w.txt"], False), (["ok/../../x"], False),
                        (["tool/setup.exe"], False), (["s/run.ps1"], False)):
        check(K.zip_mitglieder_ok(namen, r"C:\Prophos-Setup\p", W_, ntpath)[0] is soll, f"KB3 entpacken: {namen} → {'frei' if soll else 'gesperrt'}")
    try:
        K.programm_befehl("editor", r"C:\Windows\win.ini", pr, W_, ntpath)
        ok_ = False
    except ValueError:
        ok_ = True
    check(ok_ and K.programm_befehl("editor", r"C:\Prophos-Setup\a.txt", pr, W_, ntpath) == [pr["editor"], r"C:\Prophos-Setup\a.txt"]
          and K.programm_befehl("editor", None, pr, W_, ntpath) == [pr["editor"]], "KB3 programme: Datei-Argument nur aus freigegebenem Ordner")
    # Ablauf mit echtem Helfer (lokale Datei), Dateien in echten Temp-Ordnern
    ordner = os.path.realpath(tempfile.mkdtemp(prefix="kb3-"))
    wurzel = os.path.realpath(tempfile.mkdtemp(prefix="kb3w-"))
    try:
        with open(os.path.join(wurzel, "a.txt"), "w") as f:
            f.write("x")
        with open(os.path.join(wurzel, "b.bat"), "w") as f:
            f.write("x")
        with zipfile.ZipFile(os.path.join(wurzel, "gut.zip"), "w") as zf:
            zf.writestr("ordner/info.txt", "x")
        with zipfile.ZipFile(os.path.join(wurzel, "slip.zip"), "w") as zf:
            zf.writestr("../../raus.txt", "x")
        with zipfile.ZipFile(os.path.join(wurzel, "prog.zip"), "w") as zf:
            zf.writestr("setup.exe", "x")
        schritte = [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "programm_starten", "name": "editor"}},
                    {"aktion": {"typ": "datei", "op": "ordner_anlegen", "ziel": os.path.join(wurzel, "neu")}},
                    {"aktion": {"typ": "datei", "op": "kopieren", "quelle": os.path.join(wurzel, "a.txt"), "ziel": os.path.join(wurzel, "neu")}},
                    {"aktion": {"typ": "datei", "op": "kopieren", "quelle": os.path.join(wurzel, "a.txt"), "ziel": os.path.join(wurzel, "neu")}},
                    {"aktion": {"typ": "datei", "op": "kopieren", "quelle": os.path.join(wurzel, "b.bat"), "ziel": os.path.join(wurzel, "neu")}},
                    {"aktion": {"typ": "datei", "op": "entpacken", "quelle": os.path.join(wurzel, "gut.zip"), "ziel": os.path.join(wurzel, "gut")}},
                    {"aktion": {"typ": "datei", "op": "entpacken", "quelle": os.path.join(wurzel, "slip.zip"), "ziel": os.path.join(wurzel, "s")}},
                    {"aktion": {"typ": "datei", "op": "entpacken", "quelle": os.path.join(wurzel, "prog.zip"), "ziel": os.path.join(wurzel, "p")}},
                    {"aktion": {"typ": "datei", "op": "auflisten", "quelle": os.path.join(wurzel, "neu")}},
                    {"aktion": {"typ": "datei", "op": "auflisten", "quelle": ordner}},
                    {"aktion": {"typ": "programm_starten", "name": "cmd"}}]
        # (a) Standard (keine Datei) → alles Neue verweigert, Backend kann nicht aufweiten
        att = Attrappe("geheim-test", [dict(s) for s in schritte[:3]])
        alt_antwort = att._antwort
        att._antwort = lambda pfad, body: dict(alt_antwort(pfad, body) or {}, zonen=["programme", "dateien", "tippen"],
                                               cfg={"zonen": {"programme": True}}, datei_wurzeln=[wurzel])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        h.lauf(max_takte=3)
        codes = [m["code"] for m in att.meldungen]
        check(codes == ["", "aktion_nicht_erlaubt", "aktion_nicht_erlaubt"] and io.programme == [] and not os.path.exists(os.path.join(wurzel, "neu"))
              and h.cfg["zonen"] == K.STANDARD_ZONEN and att.meldungen[0].get("zonen") == ["browser_eigen"],
              f"KB3: Standard — programm_starten/datei verweigert, Backend kann Zonen nicht aufweiten ({codes})")
        att.stoppen()
        # (b) lokale Datei öffnet programme + dateien (Wurzel = Temp-Ordner)
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            json.dump({"zonen": {"programme": True, "dateien": True}, "datei_wurzeln": [wurzel]}, f)
        att = Attrappe("geheim-test", [dict(s) for s in schritte])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        h.lauf(max_takte=len(schritte))
        codes = [m["code"] for m in att.meldungen]
        soll = ["", "", "", "", "aktion_ungueltig", "aktion_ungueltig", "", "aktion_ungueltig", "aktion_ungueltig", "", "aktion_ungueltig", "aktion_ungueltig"]
        check(codes == soll, f"KB3: Zone programme+dateien — Abfolge der Antworten ({codes})")
        check(io.programme == [[K.PROGRAMME_STANDARD["editor"]]], "KB3: Editor gestartet (feste Befehlszeile), cmd nicht")
        check(os.path.isfile(os.path.join(wurzel, "neu", "a.txt")) and not os.path.exists(os.path.join(wurzel, "neu", "b.bat"))
              and os.path.isfile(os.path.join(wurzel, "gut", "ordner", "info.txt")) and not os.path.exists(os.path.join(os.path.dirname(wurzel), "raus.txt"))
              and not os.path.exists(os.path.join(wurzel, "p", "setup.exe")),
              "KB3: kopiert/entpackt nur Erlaubtes — nie überschreiben, kein .bat, kein Zip-Slip, kein .exe aus dem Zip")
        check(att.meldungen[9].get("ergebnis_text") == "a.txt" and not att.meldungen[9].get("text") and att.meldungen[0].get("zonen") == ["browser_eigen", "programme", "dateien"]
              and att.meldungen[0].get("programme") == ["editor"] and att.meldungen[0].get("programm_prozesse") == ["notepad.exe"],
              "KB3: Meldung trägt offene Zonen, Programm-Namen, Ergebnis von auflisten")
        att.stoppen()
        # (c) Zone tippen: Sperren gewinnen — Puls-Chrome, Explorer, Passwortfeld
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            json.dump({"zonen": ["tippen"]}, f)
        for was, art_, vorn, prozess, pw, code_soll in (("Puls-Chrome", "puls_chrome", "Google Chrome", "chrome.exe", False, "handelsfenster"),
                                                       ("Explorer", "kein_browser", "Downloads", "explorer.exe", False, "shell"),
                                                       ("Passwortfeld", "kein_browser", "Unbenannt - Editor", "notepad.exe", True, "passwort"),
                                                       ("Editor", "kein_browser", "Unbenannt - Editor", "notepad.exe", False, "")):
            att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "hallo"}}])
            port = att.starten()
            h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
            io.art, io.vorn, io.ziel, io.prozess, io.pw = art_, vorn, vorn, prozess, pw
            h.lauf(max_takte=2)
            zeichen = [e for e in io.ereignisse if e[0] == "zeichen"]
            check(att.meldungen[1]["code"] == code_soll and (bool(zeichen) == (code_soll == "")),
                  f"KB3 Zone tippen: {was} → {code_soll or 'getippt'} ({att.meldungen[1]['code']})")
            att.stoppen()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
        shutil.rmtree(wurzel, ignore_errors=True)


def t_kb3_zone1_haerte():
    """KB3-Gegenblick zu 612df9aa: Punkt/Leerzeichen am Ende, Endungs-Erlaubnisliste, Kurznamen/Benutzerprofil/mt5-copier, echte Pfade (Links),
    exklusives Schreiben, Zip-Links, Druck-/Datei-Dialoge, Drucken/Öffnen per Taste."""
    import ntpath
    import zipfile
    W_ = K.datei_wurzeln_lesen([r"D:\Setup", r"C:\Users", r"C:\Users\fp", r"C:\Users\fp\Desktop\Arbeit", r"C:\mt5-copier\downloads", r"C:\PROGRA~1\x",
                                r"D:\Bot"], ntpath, (r"D:\Bot",))
    check(W_ == (r"d:\setup", r"c:\users\fp\desktop\arbeit"), f"Härte 2/5: C:\\Users, Benutzerprofil, mt5-copier, mt5_ordner, Kurzname nie als Wurzel ({W_})")
    for a_, was in (({"op": "kopieren", "quelle": r"D:\Setup\a.txt", "ziel": r"D:\Setup\run.bat."}, "Ziel run.bat."),
                    ({"op": "kopieren", "quelle": r"D:\Setup\a.txt", "ziel": r"D:\Setup\run.bat "}, "Ziel mit Leerzeichen am Ende"),
                    ({"op": "kopieren", "quelle": r"D:\Setup\a.txt", "ziel": r"D:\Setup\x.ex5"}, "Ziel .ex5 (MT5)"),
                    ({"op": "kopieren", "quelle": r"D:\Setup\x.pth", "ziel": r"D:\Setup\neu"}, "Quelle .pth"),
                    ({"op": "kopieren", "quelle": r"D:\Setup\a.chm", "ziel": r"D:\Setup\neu"}, "Quelle .chm"),
                    ({"op": "kopieren", "quelle": r"D:\Setup\a.txt", "ziel": r"D:\Setup\x.settingcontent-ms"}, "Ziel .settingcontent-ms"),
                    ({"op": "kopieren", "quelle": r"D:\Setup\a.txt", "ziel": r"C:\Users\fp\Desktop\Arbeit\..\..\Start Menu\Programs\Startup\a.txt"}, "Autostart über .."),
                    ({"op": "kopieren", "quelle": r"D:\Setup\PULS-C~1\Default\Cookies", "ziel": r"D:\Setup\neu"}, "Kurzname PULS-C~1"),
                    ({"op": "kopieren", "quelle": r"C:\Users\fp\Desktop\Arbeit\..\..\Local Settings\a.txt", "ziel": r"D:\Setup\neu"}, "Local Settings"),
                    ({"op": "entpacken", "quelle": r"D:\Setup\a.zip.", "ziel": r"D:\Setup\neu"}, "Zip mit Punkt am Ende"),
                    ({"op": "ordner_anlegen", "ziel": r"D:\Setup\x.bat"}, "Ordner mit Punkt im Namen"),
                    ({"op": "kopieren", "quelle": "D:a.txt", "ziel": r"D:\Setup\neu"}, "Laufwerk ohne Backslash")):
        check(K.datei_pruefen(a_, W_, ntpath)[0] is False, f"Härte 1/2/4: {was} → gesperrt")
    check(K.datei_pruefen({"op": "kopieren", "quelle": r"D:\Setup\a.txt", "ziel": r"D:\Setup\neu"}, W_, ntpath)[0] is True
          and K.datei_pruefen({"op": "kopieren", "quelle": r"D:\Setup\b.pdf", "ziel": r"D:\Setup\neu\b.pdf"}, W_, ntpath)[0] is True,
          "Härte: harmlose Dateien in Ordner bzw. gleichnamige harmlose Datei bleiben möglich")
    for namen, was in ((["run.bat."], "Punkt am Ende"), (["a.bat "], "Leerzeichen am Ende"), (["x.pth"], ".pth"), (["a.txt:ads"], "Datenstrom")):
        check(K.zip_mitglieder_ok(namen, r"D:\Setup\z", W_, ntpath)[0] is False, f"Härte 1: Zip-Eintrag {was} → gesperrt")
    try:
        K.programm_befehl("editor", r"D:\Setup\x.bat", K.programme_lesen(None), W_, ntpath)
        ok_ = False
    except ValueError:
        ok_ = True
    check(ok_, "Härte 9: Datei-Argument nur mit harmloser Endung")
    check(K.dateidialog("Druckausgabe speichern unter") and K.dateidialog("Save Print Output As") and K.dateidialog("Drucken") and K.dateidialog("Exportieren")
          and K.dateidialog("[Datei-Dialog] irgendwas") and not K.dateidialog("a.txt - Editor"), "Härte 3: Druck-/Export-/Datei-Dialoge erkannt (Titel und Klassen-Kennung)")
    for k_ in ("ctrl+p", "ctrl+o", "ctrl+shift+s", "Strg+P"):
        check(bool(K.taste_sperrgrund(k_, K.GESPERRTE_TASTEN_FEST)), f"Härte 3: {k_} gesperrt (öffnet Datei-/Druck-Dialog)")
    check(K.fenster_sperre("[Datei-Dialog] Drucken", "notepad.exe", {}, "kein_browser")[0] == "dateidialog", "Härte 3: Dialog im Editor-Prozess → dateidialog")
    wsrc = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    check("#32770" in wsrc and "SHELLDLL_DefView" in wsrc and "[Datei-Dialog] " in wsrc, "Härte 3: windows_io erkennt Shell-Dialoge an der Fensterklasse")
    # Echte Pfade und exklusives Schreiben (auf dem Mac: Symlink statt Junction)
    w = os.path.realpath(tempfile.mkdtemp(prefix="kb3h-"))
    draussen = os.path.realpath(tempfile.mkdtemp(prefix="kb3d-"))
    wurzeln = (w,)
    try:
        with open(os.path.join(w, "a.txt"), "w") as f:
            f.write("x")
        with open(os.path.join(draussen, "geheim.txt"), "w") as f:
            f.write("token")
        os.symlink(draussen, os.path.join(w, "link"))
        os.symlink(os.path.join(draussen, "neu.txt"), os.path.join(w, "tot.txt"))
        os.makedirs(os.path.join(w, "ziel"))
        for a_, was in (({"op": "auflisten", "quelle": os.path.join(w, "link")}, "auflisten über Link"),
                        ({"op": "kopieren", "quelle": os.path.join(w, "link", "geheim.txt"), "ziel": os.path.join(w, "ziel")}, "kopieren aus Link"),
                        ({"op": "kopieren", "quelle": os.path.join(w, "a.txt"), "ziel": os.path.join(w, "link")}, "kopieren in Link"),
                        ({"op": "kopieren", "quelle": os.path.join(w, "a.txt"), "ziel": os.path.join(w, "tot.txt")}, "toter Link am Ziel")):
            try:
                KH.datei_ausfuehren(a_, wurzeln)
                ok_ = False
            except KH.Abbruch as e:
                ok_ = e.code == "aktion_ungueltig"
            check(ok_ and not os.path.exists(os.path.join(draussen, "neu.txt")) and not os.path.exists(os.path.join(draussen, "a.txt")),
                  f"Härte 2/8: {was} → verweigert (echter Pfad/Link geprüft)")
        with zipfile.ZipFile(os.path.join(w, "links.zip"), "w") as zf:
            zi = zipfile.ZipInfo("lnk.txt")
            zi.external_attr = (0o120777 << 16)
            zf.writestr(zi, draussen)
        try:
            KH.datei_ausfuehren({"op": "entpacken", "quelle": os.path.join(w, "links.zip"), "ziel": os.path.join(w, "z")}, wurzeln)
            ok_ = False
        except KH.Abbruch:
            ok_ = True
        check(ok_, "Härte 8: Zip mit Link-Eintrag → verweigert")
        check(KH.datei_ausfuehren({"op": "kopieren", "quelle": os.path.join(w, "a.txt"), "ziel": os.path.join(w, "ziel")}, wurzeln) == "kopiert: a.txt"
              and open(os.path.join(w, "ziel", "a.txt")).read() == "x", "Härte: normales Kopieren geht weiter")
    finally:
        shutil.rmtree(w, ignore_errors=True)
        shutil.rmtree(draussen, ignore_errors=True)


def t_kb3_aufl1():
    """Prüfer-Auflagen zu a461e195 (Helfer): SOLL 2 Fokus Adressleiste / Tasten · KANN Programmpfad, makedirs erst nach Prüfung."""
    import ntpath
    ok_, code, _ = K.passwort_entscheid(False, "adressleiste", {"typ": "tippen", "text": "127.0.0.1:8770"})
    check(not ok_ and code == "domain_nicht_erlaubt", "SOLL 2: Fokus in der Adressleiste → Tippen verweigert (domain_nicht_erlaubt)")
    for k_ in ("ctrl+l", "alt+d", "ctrl+k", "ctrl+e", "ctrl+t", "ctrl+n", "f6"):
        check(bool(K.taste_sperrgrund(k_, K.GESPERRTE_TASTEN_FEST)), f"SOLL 2 / Bing: {k_} gesperrt")
    pr = K.programme_lesen({"np": r"D:\Tools\notepad.exe", "np2": r"C:\Users\fp\notepad.exe", "sum": r"C:\Program Files\Paint\mspaint.exe",
                            "sum86": r"C:\Program Files (x86)\Paint\mspaint.exe", "pdf": r"C:\Program Files\SumatraPDF\SumatraPDF.exe"})
    check(sorted(pr) == ["editor", "sum", "sum86"], f"KANN: Programme nur aus Windows-/Programme-Ordner, umbenannte .exe anderswo nie ({sorted(pr)})")
    ordner = tempfile.mkdtemp(prefix="kb3a-")
    try:
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            json.dump({"zonen": {"tippen": True}}, f)
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "127.0.0.1:8770", "kein_passwortfeld": True}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.fokus = "adressleiste"
        h.lauf(max_takte=2)
        check(att.meldungen[1]["code"] == "domain_nicht_erlaubt" and not [e for e in io.ereignisse if e[0] == "zeichen"],
              "SOLL 2 (Probe-Fall): „127.0.0.1:8770“ in die Adressleiste → kein Zeichen getippt")
        att.stoppen()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
    w = os.path.realpath(tempfile.mkdtemp(prefix="kb3m-"))
    draussen = os.path.realpath(tempfile.mkdtemp(prefix="kb3n-"))
    try:
        os.symlink(draussen, os.path.join(w, "link"))
        try:
            KH.datei_ausfuehren({"op": "ordner_anlegen", "ziel": os.path.join(w, "link", "neu", "tief")}, (w,))
            ok_ = False
        except KH.Abbruch:
            ok_ = True
        check(ok_ and not os.path.exists(os.path.join(draussen, "neu")), "KANN: ordner_anlegen hinter einem Link legt draußen nichts an (Prüfung vor makedirs)")
    finally:
        shutil.rmtree(w, ignore_errors=True)
        shutil.rmtree(draussen, ignore_errors=True)
def t_kb3_zone2():
    """KB3 Zone 2 (shell = benannte Befehle, shell_frei, system): Standard zu · offen nur per lokaler Datei · shell_frei/system nur mit Backend-Ruhe."""
    B = K.befehle_lesen({"prophos_einrichten": {"programm": r"C:\Prophos-Setup\einrichten.bat", "argumente": ["--still"], "sekunden": 600},
                         "ps": {"programm": r"C:\Prophos-Setup\pruefen.ps1"}, "exe": {"programm": r"C:\Tools\tool.exe", "sekunden": 99999},
                         "cmd": {"programm": r"C:\Windows\System32\cmd.exe"}, "pwsh": {"programm": r"C:\Program Files\PowerShell\7\pwsh.exe"},
                         "fmt": {"programm": r"C:\Windows\System32\format.com"}, "regist": {"programm": r"C:\Windows\reg.exe"},
                         "rel": {"programm": "einrichten.bat"}, "unc": {"programm": r"\\srv\x\a.bat"}, "kurz": {"programm": r"C:\PROGRA~1\a.bat"},
                         "vbs": {"programm": r"C:\x\a.vbs"}, "arg1": {"programm": r"C:\x\a.bat", "argumente": ["a & calc"]},
                         "arg2": {"programm": r"C:\x\a.bat", "argumente": ["%PATH%"]}, "arg3": {"programm": r"C:\x\a.bat", "argumente": ["a\nb"]},
                         "Böse": {"programm": r"C:\x\a.bat"}, "kaputt": "C:\\x\\a.bat"})
    check(sorted(B) == ["exe", "prophos_einrichten", "ps"] and B["exe"]["sekunden"] == K.BEFEHL_SEKUNDEN_MAX,
          f"KB3 shell: Befehls-Liste nur absolute .exe/.bat/.cmd/.ps1, keine Shell/System/Lösch-Werkzeuge, keine Sonderzeichen in Argumenten ({sorted(B)})")
    check(K.befehle_lesen(None) == {} and K.befehle_lesen("x") == {}, "KB3 shell: kaputte Liste → leer")
    a1, o1, s1 = K.befehl_argv("prophos_einrichten", B)
    a2, _, _ = K.befehl_argv("ps", B)
    check(a1 == [K.CMD_EXE, "/d", "/c", r"C:\Prophos-Setup\einrichten.bat", "--still"] and s1 == 600 and K.CMD_EXE.lower().endswith(r"\system32\cmd.exe")
          and a2[:6] == [K.POWERSHELL_EXE, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File"] and a2[6] == r"C:\Prophos-Setup\pruefen.ps1",
          "KB3 shell: feste Befehlszeile je Name (cmd /d /c für .bat, PowerShell -File für .ps1)")
    try:
        K.befehl_argv("dir", B)
        ok_ = False
    except ValueError:
        ok_ = True
    check(ok_, "KB3 shell: unbekannter Name → verweigert")
    check(K.system_befehl("pc_neustart")[:4] == [K.SHUTDOWN_EXE, "/r", "/t", "60"] and K.system_befehl("pc_herunterfahren")[:4] == [K.SHUTDOWN_EXE, "/s", "/t", "60"],
          "KB3 system: shutdown mit 60 s Vorlauf")
    check(K.ruhe_zone_offen("system", ("system",), True) and not K.ruhe_zone_offen("system", ("system",), None) and not K.ruhe_zone_offen("system", ("system",), "true")
          and not K.ruhe_zone_offen("system", (), True) and K.ruhe_zone_offen("shell", ("shell",), None), "KB3: system/shell_frei nur mit Zone UND echtem neustart_erlaubt")
    akt, _ = K.zonen_anwenden(("browser_eigen",), K.AKTIONEN, None)
    check(not {"befehl_ausfuehren", "pc_neustart", "pc_herunterfahren"} & set(akt), "KB3: befehl_ausfuehren/pc_neustart nur über ihre Zone, nicht über erlaubte_aktionen")
    # Ablauf am echten Helfer
    ordner = os.path.realpath(tempfile.mkdtemp(prefix="kb3z2-"))
    try:
        schritte = [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "befehl_ausfuehren", "name": "prophos_einrichten"}},
                    {"aktion": {"typ": "befehl_ausfuehren", "name": "dir"}}, {"aktion": {"typ": "pc_neustart"}}]
        # (a) Standard: nichts davon; Backend kann nicht aufweiten (auch nicht mit neustart_erlaubt)
        att = Attrappe("geheim-test", [dict(s) for s in schritte])
        alt_antwort = att._antwort
        att._antwort = lambda pfad, body: dict(alt_antwort(pfad, body) or {}, neustart_erlaubt=True, zonen=["shell", "system"],
                                               befehle={"x": {"programm": r"C:\x.bat"}})
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        h.lauf(max_takte=4)
        codes = [m["code"] for m in att.meldungen]
        check(codes == ["", "aktion_nicht_erlaubt", "aktion_nicht_erlaubt", "aktion_nicht_erlaubt"] and io.befehle == [] and io.system == [] and h.cfg["befehle"] == {},
              f"KB3 Zone 2: Standard — Befehle/Neustart verweigert, Backend kann nicht aufweiten ({codes})")
        att.stoppen()
        # (b) Zonen shell + system lokal offen, Backend meldet KEINE Ruhe → Befehl ja, Neustart nein
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            json.dump({"zonen": {"shell": True, "system": True}, "befehle": {"prophos_einrichten": {"programm": r"C:\Prophos-Setup\einrichten.bat"}}}, f)
        att = Attrappe("geheim-test", [dict(s) for s in schritte])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        h.lauf(max_takte=4)
        codes = [m["code"] for m in att.meldungen]
        check(codes == ["", "", "aktion_ungueltig", "keine_ruhe"] and io.befehle == [[K.CMD_EXE, "/d", "/c", r"C:\Prophos-Setup\einrichten.bat"]] and io.system == []
              and "Rückgabe 0" in (att.meldungen[1].get("ergebnis_text") or "") and att.meldungen[0].get("befehle") == ["prophos_einrichten"]
              and att.meldungen[0].get("neustart_erlaubt") is False,
              f"KB3 Zone 2: benannter Befehl läuft (Ausgabe als ergebnis_text), unbekannter nicht, Neustart ohne Backend-Ruhe gesperrt ({codes})")
        att.stoppen()
        # (c) Backend meldet Ruhe → Neustart geht (shutdown /r /t 60)
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "pc_neustart"}}])
        alt_antwort = att._antwort
        att._antwort = lambda pfad, body: dict(alt_antwort(pfad, body) or {}, neustart_erlaubt=True)
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        h.lauf(max_takte=2)
        check([m["code"] for m in att.meldungen] == ["", ""] and len(io.system) == 1 and io.system[0][:2] == [K.SHUTDOWN_EXE, "/r"]
              and att.meldungen[0].get("neustart_erlaubt") is True, "KB3 Zone 2: mit Zone system + Backend-Ruhe → Neustart in 60 s")
        att.stoppen()
        # (d) Befehl bricht bei Not-Aus ab
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "befehl_ausfuehren", "name": "prophos_einrichten"}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        io.befehl_rc = None
        h.lauf(max_takte=2)
        check(att.meldungen[1]["code"] in ("fehler", "not_aus"), "KB3 Zone 2: abgebrochener Befehl wird als Fehler gemeldet")
        att.stoppen()
        # (e) shell_frei: Konsole nur mit Zone UND Backend-Ruhe; System-Werkzeuge und Win-Tasten bleiben zu
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            json.dump({"zonen": {"shell_frei": True, "tippen": True}}, f)
        for ruhe, vorn, prozess, aktion, soll in ((False, "Eingabeaufforderung", "cmd.exe", {"typ": "tippen", "text": "dir", "kein_passwortfeld": True}, "shell"),
                                                  (True, "Eingabeaufforderung", "cmd.exe", {"typ": "tippen", "text": "dir", "kein_passwortfeld": True}, "shell"),
                                                  (True, "Registrierungs-Editor", "regedit.exe", {"typ": "klick", "x": 300, "y": 300}, "system"),
                                                  (True, "TopstepX", "chrome.exe", {"typ": "klick", "x": 300, "y": 300}, "handelsfenster"),
                                                  (True, "Eingabeaufforderung", "cmd.exe", {"typ": "taste", "tasten": "super+r"}, "taste_gesperrt")):
            att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": aktion}])
            alt_antwort = att._antwort
            att._antwort = (lambda alt, r_: (lambda pfad, body: dict(alt(pfad, body) or {}, neustart_erlaubt=r_)))(alt_antwort, ruhe)
            port = att.starten()
            h, io, log = helfer_bauen(att, port, ordner)
            io.art, io.vorn, io.ziel, io.prozess = "kein_browser" if prozess != "chrome.exe" else "ki_browser", vorn, vorn, prozess
            h.lauf(max_takte=2)
            check(att.meldungen[1]["code"] == soll, f"KB3 shell_frei: {prozess} „{vorn}“ {aktion['typ']} mit Ruhe={ruhe} → {soll or 'erlaubt'} ({att.meldungen[1]['code']})")
            att.stoppen()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def t_kb3_zone2_haerte():
    """Gegenblick zu Zone 2: shell_frei nicht gebaut, Pfad-/Argument-Zeichen, Befehle nicht aus KI-beschreibbaren Ordnern, Abbruch bei Puls,
    Ruhe nur mit frischem Feld."""
    import ntpath
    check("shell_frei" not in K.ZONEN_GEBAUT and K.zonen_lesen({"shell_frei": True}) == K.STANDARD_ZONEN, "Stopp 2: shell_frei nicht gebaut (fällt heraus)")
    check(K.fenster_sperre("Eingabeaufforderung", "cmd.exe", {"shell_offen": True}, "kein_browser")[0] == "shell", "Stopp 3: Shell bleibt gesperrt, egal was in der cfg steht")
    W_ = (ntpath.normcase(r"D:\Setup"),)
    B = K.befehle_lesen({"ok": {"programm": r"C:\Prophos\einrichten.bat", "argumente": ["--still", "a=b"]}, "amp": {"programm": r"C:\A&B\x.bat"},
                         "klammer": {"programm": r"C:\A(1)\x.bat"}, "proz": {"programm": r"C:\A%P%\x.bat"},
                         "leer_arg": {"programm": r"C:\Prophos\a.bat", "argumente": ["a b"]}, "in_wurzel": {"programm": r"D:\Setup\a.bat"},
                         "ordner_wurzel": {"programm": r"C:\Prophos\a.bat", "ordner": r"D:\Setup\x"}, "wurzel_drin": {"programm": r"C:\Prophos\b.bat", "ordner": "D:\\"}}, W_)
    check(sorted(B) == ["ok"], f"Klein 7/8: keine & ( ) % im Pfad, keine Leerzeichen in Argumenten, Skript/Ordner nie im KI-beschreibbaren Ordner ({sorted(B)})")
    ordner = os.path.realpath(tempfile.mkdtemp(prefix="kb3z2h-"))
    try:
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            json.dump({"zonen": {"shell": True, "system": True}, "befehle": {"einrichten": {"programm": r"C:\Prophos\einrichten.bat"}}}, f)
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "befehl_ausfuehren", "name": "einrichten"}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        io.puls_waehrend_befehl = True
        h.lauf(max_takte=2)
        check(len(io.befehle) == 1 and True not in io.sperre_gehalten, "Wichtig 4: Befehl läuft ohne Eingabe-Sperre (keine Eingaben)")
        check(att.meldungen[1]["code"] == "fehler", f"Wichtig 4: Abbruch gemeldet ({att.meldungen[1]['code']})")
        att.stoppen()
        # Ruhe nur mit frischem Feld: erst neustart_erlaubt, dann eine Antwort OHNE Feld → Neustart gesperrt
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "pc_neustart"}}])
        alt_antwort = att._antwort
        zaehler = {"n": 0}

        def antwort(pfad, body):
            r_ = alt_antwort(pfad, body) or {}
            zaehler["n"] += 1
            return dict(r_, neustart_erlaubt=True) if zaehler["n"] == 1 else r_
        att._antwort = antwort
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        h.lauf(max_takte=2)
        check(att.meldungen[1]["code"] == "keine_ruhe" and io.system == [], "Klein 10: erst Ruhe, dann Antwort ohne Feld → Neustart gesperrt")
        att.stoppen()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def t_s1_editor_tabs():
    """Prüfer-Stopp b32c0172 S1: wiederhergestellte Editor-Tabs (Config, Skripte, fremde Dateien) nie bedienen — nur leere Sitzung oder selbst geöffnete Datei."""
    P_ = K.programm_titel_sperre
    for titel, geo, frei in (("Unbenannt - Editor", (), True), ("*Unbenannt - Editor", (), True), ("Untitled - Notepad", (), True), ("Unbenannt - Paint", (), True),
                             ("ki_helfer_config.json - Editor", (), False), ("*ki_helfer_config.json - Editor", ("ki_helfer_config.json",), False),
                             ("config.json - Editor", (), False), ("config-2.json - Editor", (), False), ("einrichten.bat - Editor", (), False),
                             ("start.ps1 - Editor", (), False), ("notizen.txt - Editor", (), False), ("notizen.txt - Editor", ("notizen.txt",), True),
                             ("*notizen.txt - Editor", ("notizen.txt",), True), ("bericht.pdf - SumatraPDF", ("bericht.pdf",), True)):
        g = P_(titel, r"C:\Windows\System32\notepad.exe" if "Sumatra" not in titel else r"C:\Program Files\SumatraPDF\SumatraPDF.exe", geo)
        check((g == "") is frei, f"S1: „{titel}“ (geöffnet {geo}) → {'frei' if frei else 'gesperrt'}")
    check(P_("ki_helfer_config.json - Editor", "chrome.exe", ()) == "", "S1: Regel gilt nur für Fenster freigegebener Programme")
    check(K.fenster_sperre("ki_helfer_config.json - Editor", "notepad.exe", {}, "kein_browser")[0] == "datei_geschuetzt"
          and "datei_geschuetzt" in K.VERWEIGERUNG_KUERZEL, "S1: Kürzel datei_geschuetzt")
    ordner = os.path.realpath(tempfile.mkdtemp(prefix="s1-"))
    wurzel = os.path.realpath(tempfile.mkdtemp(prefix="s1w-"))
    try:
        with open(os.path.join(wurzel, "notizen.txt"), "w") as f:
            f.write("x")
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            json.dump({"zonen": {"tippen": True, "programme": True}, "datei_wurzeln": [wurzel]}, f)
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "zonen", "kein_passwortfeld": True}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        io.art, io.prozess = "kein_browser", "notepad.exe"
        io.vorn = io.ziel = "*ki_helfer_config.json - Editor"
        h.lauf(max_takte=2)
        check(att.meldungen[1]["code"] == "datei_geschuetzt" and not [e for e in io.ereignisse if e[0] == "zeichen"],
              "S1 Ablauf: wiederhergestellter Config-Tab im Editor → nichts getippt (datei_geschuetzt)")
        att.stoppen()
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "programm_starten", "name": "editor", "datei": os.path.join(wurzel, "notizen.txt")}},
                                        {"aktion": {"typ": "tippen", "text": "hallo", "kein_passwortfeld": True}},
                                        {"aktion": {"typ": "tippen", "text": "boese", "kein_passwortfeld": True}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
        io.art, io.prozess = "kein_browser", "notepad.exe"
        io.vorn = io.ziel = "Unbenannt - Editor"
        orig = io.programm_starten

        def start(b_):
            orig(b_)
            io.vorn = io.ziel = "notizen.txt - Editor"
        io.programm_starten = start
        orig_z = io.zeichen

        def zeichen(c):
            orig_z(c)
            if c == "o":   # nach „hallo“ wechselt jemand auf einen wiederhergestellten Tab
                io.vorn = io.ziel = "andere.txt - Editor"
        io.zeichen = zeichen
        h.lauf(max_takte=4)
        codes = [m["code"] for m in att.meldungen]
        z = "".join(e[1] for e in io.ereignisse if e[0] == "zeichen")
        check(codes == ["", "", "", "datei_geschuetzt"] and z == "hallo",
              f"S1 Ablauf: selbst geöffnete notizen.txt → getippt; danach fremder Tab → nichts mehr ({codes}, {z!r})")
        att.stoppen()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
        shutil.rmtree(wurzel, ignore_errors=True)


def t_z2_pruefer():
    """Prüfer-Stopp b32c0172 (Zone 2): BEFEHL_NIE/Argumente · S2 Prozessbaum · W1 Restzeit · W2 Schwärzen · W3 Neustart-Wache mit Panel/shutdown /a."""
    from datetime import datetime, timedelta, timezone
    B = K.befehle_lesen({"ok": {"programm": r"C:\Prophos\einrichten.bat"}, "msi": {"programm": r"C:\Windows\System32\msiexec.exe"},
                         "curl": {"programm": r"C:\Windows\System32\curl.exe"}, "url": {"programm": r"C:\Prophos\a.bat", "argumente": ["https://x.y/a.msi"]},
                         "enc": {"programm": r"C:\Prophos\a.ps1", "argumente": ["-enc", "SQBFAFgA"]}, "unc": {"programm": r"C:\Prophos\a.bat", "argumente": ["//srv/x"]},
                         "cache": {"programm": r"C:\Prophos\a.bat", "argumente": ["-urlcache"]}})
    check(sorted(B) == ["ok"], f"BEFEHL_NIE: msiexec/curl nie, keine URL/-enc/-urlcache in Argumenten ({sorted(B)})")
    jetzt = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
    check(K.rest_sekunden(None, jetzt) is None and K.rest_sekunden("2026-12-02T12:05:00+00:00", jetzt) == 300
          and K.rest_sekunden("2026-12-02T12:05:00Z", jetzt) == 300 and K.rest_sekunden("kaputt", jetzt) == 0.0, "W1: Restzeit aus frei_bis")
    s = K.ausgabe_schwaerzen("ok\nPassword: Geheim123\ntoken=abcdefghijklmnopqrstuvwxyz0123\nKonto 12345678 IBAN DE89370400440532013000\napi_key: x")
    check("Geheim123" not in s and "abcdefghijklmnopqrstuvwxyz0123" not in s and "12345678" not in s and "…5678" in s and "DE8937" not in s and s.startswith("ok"),
          f"W2: Ausgabe geschwärzt ({s!r})")
    check(len(K.ausgabe_schwaerzen("ab cd " * 2000, 2000)) == 2000, "W2: Ausgabe gekürzt (letzte 2000 Zeichen)")
    wsrc = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    check("0x2000" in wsrc and "AssignProcessToJobObject" in wsrc and "taskkill.exe" in wsrc and "/T" in wsrc, "S2: Prozessbaum über Job-Objekt (KILL_ON_JOB_CLOSE) bzw. taskkill /T")
    ordner = os.path.realpath(tempfile.mkdtemp(prefix="z2p-"))
    try:
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            json.dump({"zonen": {"shell": True, "system": True}, "befehle": {"einrichten": {"programm": r"C:\Prophos\einrichten.bat", "sekunden": 600}}}, f)

        def lauf(schritte, extra, vorbereiten=None):
            att = Attrappe("geheim-test", schritte)
            alt_antwort = att._antwort
            att._antwort = lambda pfad, body: dict(alt_antwort(pfad, body) or {}, **extra)
            port = att.starten()
            h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
            if vorbereiten:
                vorbereiten(io)
            h.lauf(max_takte=len(schritte))
            att.stoppen()
            return [m["code"] for m in att.meldungen], io, att
        bald = (datetime.now(timezone.utc) + timedelta(seconds=120)).isoformat()
        spaet = (datetime.now(timezone.utc) + timedelta(seconds=3600)).isoformat()
        b_ = [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "befehl_ausfuehren", "name": "einrichten"}}]
        codes, io, att = lauf(b_, {"frei_bis": bald})
        check(codes[1] == "gesperrt" and io.befehle == [], f"W1: Befehl (600 s) bei 120 s Rest im Fenster → nicht gestartet ({codes})")
        codes, io, att = lauf(b_, {"frei_bis": spaet}, lambda io: setattr(io, "befehl_aus", "Password: X1\nfertig"))
        check(codes[1] == "" and len(io.befehle) == 1, f"W1: genug Rest → Befehl läuft ({codes})")
        n_ = [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "pc_neustart"}}]
        codes, io, att = lauf(n_, {"neustart_erlaubt": True})
        check(codes[1] == "" and len(io.system) == 1 and io.system[0][1] == "/r", f"W3: ruhig → Neustart ausgelöst, Wache ohne Abbruch ({codes})")
        codes, io, att = lauf(n_, {"neustart_erlaubt": True}, lambda io: setattr(io, "puls", True))
        check(codes[1] == "puls" and io.system == [], f"W3: Panel/Puls arbeitet unmittelbar vorher → kein Neustart ({codes})")

        def mensch_im_vorlauf(io):
            orig = io.system_befehl

            def sb(argv):
                orig(argv)
                if argv[1] in ("/r", "/s"):
                    io._mensch_at = io.uhr() + 5   # jemand greift während der 60 s zur Maus
            io.system_befehl = sb
        codes, io, att = lauf(n_, {"neustart_erlaubt": True}, mensch_im_vorlauf)
        check(codes[1] in ("puls", "not_aus") and [a[1] for a in io.system] == ["/r", "/a"], f"W3: Mensch im Vorlauf → shutdown /a ({codes}, {io.system})")
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def t_zonen_backend():
    """Prüfer-Empfehlung (a) zu 3c5b6adb: wirksam = lokale Datei ∩ zonen_backend; Feld fehlt/Backend weg → nur browser_eigen; Probe nur gegen Attrappe."""
    Z = ("browser_eigen", "tippen", "programme", "dateien", "shell")
    check(K.zonen_effektiv(Z, ["programme", "system"], False) == ("browser_eigen", "programme"), "(a) Schnittmenge lokal ∩ Backend")
    check(K.zonen_effektiv(Z, None, False) == ("browser_eigen",) and K.zonen_effektiv(Z, "alles", False) == ("browser_eigen",),
          "(a) Feld fehlt/kaputt → nur browser_eigen")
    check(K.zonen_effektiv(Z, None, True) == ("browser_eigen", "tippen") and K.zonen_effektiv(Z, [], True) == ("browser_eigen",),
          "(a) Probe ohne Backend → höchstens browser_eigen + tippen; eine Backend-Liste (auch leer) gewinnt")
    c_ = K.cfg_effektiv({"zonen": Z + ("browser_normal",), "erlaubte_aktionen": K.AKTIONEN, "erlaubte_browser": ("ki_browser", "browser_fremd")}, ["tippen"], False)
    check("programm_starten" not in c_["erlaubte_aktionen"] and "datei" not in c_["erlaubte_aktionen"] and "tippen" in c_["erlaubte_aktionen"]
          and c_["erlaubte_browser"] == ("ki_browser",), "(a) Aktionen/normales Chrome nur bei wirksamer Zone")
    ordner = os.path.realpath(tempfile.mkdtemp(prefix="zb-"))
    try:
        def lauf(cfg_datei, zb):
            with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
                json.dump(cfg_datei, f)
            att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "programm_starten", "name": "editor"}},
                                            {"aktion": {"typ": "tippen", "text": "a", "kein_passwortfeld": True}}])
            port = att.starten()
            h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False, zonen_backend=zb)
            io.art, io.prozess, io.vorn, io.ziel = "kein_browser", "notepad.exe", "Unbenannt - Editor", "Unbenannt - Editor"
            h.lauf(max_takte=3)
            att.stoppen()
            return [m["code"] for m in att.meldungen], att.meldungen[0].get("zonen_wirksam")   # „zonen“ = lokale Liste (KC1)
        lok = {"zonen": {"programme": True, "tippen": True}}
        codes, z = lauf(lok, ("programme", "tippen"))
        check(codes == ["", "", ""] and z == ["browser_eigen", "programme", "tippen"], f"(a) Backend erlaubt beide → beides geht ({codes}, {z})")
        codes, z = lauf(lok, ("tippen",))
        check(codes == ["", "aktion_nicht_erlaubt", ""] and z == ["browser_eigen", "tippen"], f"(a) Backend ohne programme → programm_starten verweigert ({codes})")
        codes, z = lauf(lok, None)
        check(codes == ["", "aktion_nicht_erlaubt", "aktion_nicht_erlaubt"] and z == ["browser_eigen"], f"(a) Feld fehlt → nur browser_eigen ({codes})")
        codes, z = lauf(dict(lok, probe_ohne_backend=True, backend="http://127.0.0.1:8799"), None)
        check(codes == ["", "aktion_nicht_erlaubt", ""] and z == ["browser_eigen", "tippen"], f"(a) Probe gegen Attrappe → nur tippen dazu ({codes})")
        codes, z = lauf(dict(lok, probe_ohne_backend=True), None)
        check(codes == ["", "aktion_nicht_erlaubt", "aktion_nicht_erlaubt"], f"(a) Probe-Schalter ohne lokales Backend → wirkungslos ({codes})")
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def t_z2_nachtrag():
    """Prüfer zu fced2bfc: (1) Neustart nur ohne Mensch in den letzten 60 s (nicht „je berührt“) · (3) ohne frei_bis kein Befehl · Beispiel-Befehl gültig."""
    ordner = os.path.realpath(tempfile.mkdtemp(prefix="z2n-"))
    try:
        with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
            json.dump({"zonen": {"shell": True, "system": True}, "befehle": {"x": {"programm": r"C:\Prophos-KI\befehle\copier_version.bat", "sekunden": 30}}}, f)

        def lauf(schritte, extra, vor=None):
            att = Attrappe("geheim-test", schritte)
            alt_antwort = att._antwort
            att._antwort = lambda pfad, body: dict(alt_antwort(pfad, body) or {}, **extra)
            port = att.starten()
            h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
            if vor:
                vor(io)
            h.lauf(max_takte=len(schritte))
            att.stoppen()
            return [m["code"] for m in att.meldungen], io
        n_ = [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "pc_neustart"}}]
        codes, io = lauf(n_, {"neustart_erlaubt": True}, lambda io: setattr(io, "_mensch_at", io.uhr() - 600))
        check(codes[1] == "" and len(io.system) == 1, f"(1) Mensch vor 10 min am PC → Neustart trotzdem möglich ({codes})")
        codes, io = lauf(n_, {"neustart_erlaubt": True}, lambda io: setattr(io, "_mensch_at", io.uhr() - 10))
        check(codes[1] in ("puls", "mensch") and io.system == [], f"(1) Mensch vor 10 s am PC → kein Neustart ({codes})")
        b_ = [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "befehl_ausfuehren", "name": "x"}}]
        codes, io = lauf(b_, {"frei_bis": None})
        check(codes[1] == "gesperrt" and io.befehle == [], f"(3) frei_bis fehlt → Befehl nicht gestartet ({codes})")
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
    pdir = os.path.join(HIER, "..", "pc-helfer", "beispiele")
    bsp = json.load(open(os.path.join(pdir, "befehle_beispiel.json"), encoding="utf-8"))
    B = K.befehle_lesen(bsp["befehle"], (r"c:\prophos-setup",))
    bat = open(os.path.join(pdir, "copier_version.bat"), encoding="utf-8").read().lower()
    check(list(B) == ["copier_version"] and B["copier_version"]["sekunden"] == 30 and not any(w in bat for w in ("start ", "del ", "copy ", "move ", "python", "curl", "http")),
          "Beispiel copier_version: gültiger Eintrag, Skript nur lesend (ver, type, dir)")
def t_kb3_zone3():
    """KB3 Zone 3 (installer) + Profile, mit Gegenblick-Befunden: Kopie im eigenen Ordner, Hash der Kopie, nie aus Datei-Wurzeln, NIE-Listen, msi nur
    PROPERTY=WERT, Rückgaben 0/3010/1603/1625, UAC-Erkennung, Mensch bricht Setup nicht ab, keine_ruhe."""
    import hashlib
    import ntpath
    sha = "a" * 64
    W_ = (ntpath.normcase(r"C:\Prophos-Setup"),)
    L = K.installer_lesen({"mt5": {"datei": r"C:\Prophos-Installer\mt5setup.exe", "sha256": sha, "argumente": ["/auto"]},
                           "msi": {"datei": r"C:\Prophos-Installer\tool.msi", "sha256": sha.upper(), "argumente": ["INSTALLLEVEL=100", "ALLUSERS=1"]},
                           "in_wurzel": {"datei": r"C:\Prophos-Setup\setup.exe", "sha256": sha}, "ohne_sha": {"datei": r"C:\x\a.exe"},
                           "bat": {"datei": r"C:\x\a.bat", "sha256": sha}, "cmd": {"datei": r"C:\Windows\System32\cmd.exe", "sha256": sha},
                           "msiexec": {"datei": r"C:\Windows\System32\msiexec.exe", "sha256": sha}, "curl": {"datei": r"C:\Windows\System32\curl.exe", "sha256": sha},
                           "trans": {"datei": r"C:\x\t.msi", "sha256": sha, "argumente": ["TRANSFORMS=evil.mst"]},
                           "schalter": {"datei": r"C:\x\t.msi", "sha256": sha, "argumente": ["/a"]},
                           "url": {"datei": r"C:\x\a.exe", "sha256": sha, "argumente": ["https://x.y/a"]}}, W_)
    check(sorted(L) == ["msi", "mt5"], f"Zone 3: nur außerhalb der Datei-Wurzeln, mit SHA-256, keine Shell/Downloader, msi nur PROPERTY=WERT ({sorted(L)})")
    a_, d_, s_, sek_ = K.installer_argv("msi", L)
    check(a_[:5] == [K.MSIEXEC_EXE, "/i", r"C:\Prophos-Installer\tool.msi", "/qn", "/norestart"], "Zone 3: .msi über msiexec /i /qn /norestart (voller Pfad)")
    R = K.installer_rc_code
    check(R(0, True)[0] == "" and R(3010, True) == ("", "ok, Neustart nötig") and R(1603, True)[0] == "uac" and R(1625, True)[0] == "uac"
          and R(1618, True)[0] == "fehler" and R(-740, False)[0] == "uac" and R(2, False)[0] == "fehler" and R(None, False)[0] == "fehler",
          "Zone 3: Rückgaben 0/3010 ok, 1603/1625/740 → uac, sonst Fehler")
    check({"uac", "keine_ruhe"} <= set(K.VERWEIGERUNG_KUERZEL), "Zone 3: Kürzel uac und keine_ruhe")
    ordner = os.path.realpath(tempfile.mkdtemp(prefix="kb3z3-"))
    quelle = os.path.realpath(tempfile.mkdtemp(prefix="kb3z3q-"))
    try:
        echt = os.path.join(quelle, "setup.exe")
        with open(echt, "wb") as f:
            f.write(b"MZ-setup")
        fp = hashlib.sha256(b"MZ-setup").hexdigest()
        alt_kopieren = KH.installer_kopieren
        kopien = []

        def kopieren(p_):   # Windows-Pfad aus der Liste → echte Datei im Temp-Ordner (auf dem Mac gibt es C:\ nicht)
            k_ = alt_kopieren(echt)
            kopien.append(k_)
            return k_
        KH.installer_kopieren = kopieren
        z = {"zonen": {"installer": True}, "installer": {"setup": {"datei": "C:\\Prophos-Installer\\setup.exe", "sha256": fp}}}

        def lauf(cfg, ruhe, rc=0, vor=None):
            with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
                json.dump(cfg, f)
            att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "installer_starten", "name": "setup"}}])
            alt_antwort = att._antwort
            if ruhe:
                att._antwort = lambda pfad, body: dict(alt_antwort(pfad, body) or {}, neustart_erlaubt=True)
            port = att.starten()
            h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
            io.befehl_rc = rc
            if vor:
                vor(io)
            h.lauf(max_takte=2)
            att.stoppen()
            return att.meldungen[1]["code"], io.befehle, att.meldungen[0]
        try:
            code, bef, m0 = lauf({}, True)
            check(code == "aktion_nicht_erlaubt" and bef == [], f"Zone 3: Standard (keine Zone) → verweigert ({code})")
            code, bef, m0 = lauf(z, False)
            check(code == "keine_ruhe" and bef == [] and m0.get("installer") == ["setup"], f"Zone 3: keine Backend-Ruhe → keine_ruhe ({code})")
            code, bef, m0 = lauf(z, True)
            check(code == "" and len(bef) == 1 and bef[0][0] == kopien[-1] and bef[0][0] != "C:\\Prophos-Installer\\setup.exe"
                  and not os.path.exists(os.path.dirname(kopien[-1])), f"Zone 3: Kopie im eigenen Ordner gehasht und gestartet, danach aufgeräumt ({code})")
            code, bef, m0 = lauf(z, True, rc=-740)
            check(code == "uac", f"Zone 3: UAC (740 bzw. consent.exe erkannt) → uac ({code})")
            code, bef, m0 = lauf(z, True, vor=lambda io: setattr(io, "mensch_waehrend_befehl", True))
            check(code == "" and len(bef) == 1, f"Zone 3: Mensch am PC bricht ein Setup NICHT ab (Finn bestätigt evtl. selbst) ({code})")
            with open(echt, "wb") as f:
                f.write(b"MZ-ausgetauscht")
            code, bef, m0 = lauf(z, True)
            check(code == "aktion_ungueltig" and bef == [], f"Zone 3: ausgetauschte Datei (Fingerabdruck der Kopie falsch) → nie gestartet ({code})")
        finally:
            KH.installer_kopieren = alt_kopieren
        check(KH.installer_kopieren(os.path.join(quelle, "fehlt.exe")) == "", "Zone 3: fehlende Quelle → keine Kopie")
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
        shutil.rmtree(quelle, ignore_errors=True)
    wsrc = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    check("consent.exe" in wsrc and "uac_pruefen" in wsrc and "winerror" in wsrc, "Zone 3: windows_io erkennt UAC (740 und laufende consent.exe)")
    # Fertige Profile
    pdir = os.path.join(HIER, "..", "pc-helfer", "profile")
    for name, zonen_soll in (("profil_eng.json", K.STANDARD_ZONEN), ("profil_dashboards.json", ("browser_eigen", "browser_normal")),
                             ("profil_voll_ohne_trades.json", ("browser_eigen", "tippen", "programme", "dateien", "shell", "system", "installer"))):
        o_ = tempfile.mkdtemp(prefix="kb3p-")
        try:
            shutil.copy(os.path.join(pdir, name), os.path.join(o_, "ki_helfer_config.json"))
            c_ = KH.cfg_lesen(o_)
            check(tuple(c_["cfg_lokal_zonen"] if "cfg_lokal_zonen" in c_ else c_["zonen"]) == zonen_soll and "shell_frei" not in c_["zonen"],
                  f"Profil {name}: Zonen {c_['zonen']}")
            roh = json.load(open(os.path.join(pdir, name), encoding="utf-8"))
            check(not any("autostart" in json.dumps(v).lower() or "start-alles" in json.dumps(v).lower() for v in (roh.get("befehle") or {}).values()),
                  f"Profil {name}: kein Handels-Autostart als Befehl")
        finally:
            shutil.rmtree(o_, ignore_errors=True)


def t_z3_auflagen():
    """Prüfer zu 50b8fa0b: Vorher/Nachher-Protokoll eines Setups, Schnappschuss-Modul nur lesend, Profil dashboards mit Warnhinweis."""
    D = K.schnappschuss_diff({"run": ["HKCU\\Run\\a=x"], "autostart": [], "dienste": ["Spooler"]},
                             {"run": ["HKCU\\Run\\a=x", "HKLM\\Run\\neu=c:\\x.exe"], "autostart": ["C:\\...\\Startup\\x.lnk"], "dienste": []})
    check("+ Run-Eintrag: HKLM\\Run\\neu=c:\\x.exe" in D and "+ Autostart: C:\\...\\Startup\\x.lnk" in D and "- Dienst: Spooler" in D
          and K.schnappschuss_diff({}, {}).startswith("keine Änderung"), "KANN: Vorher/Nachher von Run-Schlüsseln, Autostart, Diensten")
    src = open(os.path.join(HIER, "..", "pc-helfer", "schnappschuss.py"), encoding="utf-8").read()
    check(not any(w in src for w in ("SetValue", "CreateKey", "DeleteKey", "DeleteValue", "SaveKey", "open(", "remove(", "rmtree")),
          "KANN: Schnappschuss-Modul liest nur (keine schreibende Registry-/Datei-Funktion)")
    ordner = os.path.realpath(tempfile.mkdtemp(prefix="z3a-"))
    quelle = os.path.realpath(tempfile.mkdtemp(prefix="z3aq-"))
    try:
        import hashlib
        echt = os.path.join(quelle, "setup.exe")
        with open(echt, "wb") as f:
            f.write(b"MZ")
        alt_k = KH.installer_kopieren
        KH.installer_kopieren = lambda p_: alt_k(echt)
        try:
            with open(os.path.join(ordner, "ki_helfer_config.json"), "w", encoding="utf-8") as f:
                json.dump({"zonen": {"installer": True}, "installer": {"s": {"datei": "C:\\Prophos-Installer\\s.exe", "sha256": hashlib.sha256(b"MZ").hexdigest()}}}, f)
            att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "installer_starten", "name": "s"}}])
            alt_a = att._antwort
            att._antwort = lambda pfad, body: dict(alt_a(pfad, body) or {}, neustart_erlaubt=True)
            port = att.starten()
            h, io, log = helfer_bauen(att, port, ordner, alle_erlaubt=False)
            io.schnapp_folge = [{"run": [], "autostart": [], "dienste": ["A"]}, {"run": ["HKLM\\Run\\tool=x"], "autostart": [], "dienste": ["A", "NeuDienst"]}]
            h.lauf(max_takte=2)
            att.stoppen()
            et = att.meldungen[1].get("ergebnis_text") or ""
            check(att.meldungen[1]["code"] == "" and "+ Run-Eintrag: HKLM\\Run\\tool=x" in et and "+ Dienst: NeuDienst" in et,
                  "KANN: Setup-Ergebnis nennt neue Run-Schlüssel und Dienste")
        finally:
            KH.installer_kopieren = alt_k
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
        shutil.rmtree(quelle, ignore_errors=True)
    d = json.load(open(os.path.join(HIER, "..", "pc-helfer", "profile", "profil_dashboards.json"), encoding="utf-8"))
    anl = open(os.path.join(HIER, "..", "pc-helfer", "ANLEITUNG.md"), encoding="utf-8").read()
    check("KB2b" in d.get("_achtung", "") and "nicht an handels-pcs" in d["_achtung"].lower() and "bis zum KB2b-Fix nicht an Handels-PCs" in anl,
          "Auflage (1): Profil dashboards und ANLEITUNG warnen — bis zum KB2b-Fix nicht an Handels-PCs")


def t_kl1_login():
    """KL1 (03.12.2026, Finn: „Ja, umbauen“): Anmeldeseite der erlaubten Domains im normalen Chrome — nur Klick/Maus/Scrollen/Schauen; nie tippen,
    Tasten, Registrieren, Passwort vergessen, 2FA, Passwort-Manager. Autovorschlag-Popup gehört zum Fenster vorn."""
    ED = ("tradeify.co", "fundednext.com", "google.com")
    F = ("ki_browser", "browser_fremd")
    frei_ = {"erlaubte_browser": F, "chrome_profil": "profile 2", "chrome_tabu": {"default"}, "erlaubte_domains": ED}

    def lage(adresse, hz=11, popup=None):
        return {"frei": True, "frei_at": 100.0, "titel_vorn": "Login – Google Chrome", "prozess_vorn": "chrome.exe", "art_vorn": "browser_fremd",
                "titel_ziel": "", "prozess_ziel": "chrome.exe", "art_ziel": "browser_fremd", "adresse_vorn": adresse, "hwnd_vorn": 11, "hwnd_ziel": hz,
                "profil_vorn": "Profile 2", "popup_besitzer": popup, "fokus": "edit", "passwortfeld": False,
                "passwort_nahe": False}   # ATC1/Prüfer-Folgepunkt: UIA hat kein Passwortfeld am Klickpunkt gefunden
    LOG = "app.fundednext.com/login"
    ok_ = lambda a, l=None: K.sperre_entscheid(l or lage(LOG), a, 101.0, frei_)
    check(ok_({"typ": "klick", "x": 5, "y": 5})[0] is True and ok_({"typ": "maus_bewegen", "x": 5, "y": 5})[0] is True
          and ok_({"typ": "scrollen", "x": 5, "y": 5, "menge": -2})[0] is True,
          "KL1: Anmeldeseite einer erlaubten Domain — Klick, Maus, Scrollen erlaubt")
    check(ok_({"typ": "tippen", "text": "finn"}, dict(lage(LOG), fokus="edit"))[1] == "domain_nicht_erlaubt"
          and ok_({"typ": "taste", "tasten": "enter"})[1] == "domain_nicht_erlaubt" and ok_({"typ": "doppelklick", "x": 5, "y": 5})[1] == "domain_nicht_erlaubt"
          and K.fremd_adresse_pruefen(LOG, ED, None)[0] == "domain_nicht_erlaubt",
          "KL1: Anmeldeseite — tippen, Tasten, Doppelklick und unbekannter Typ gesperrt (nie E-Mail/Passwort tippen)")
    for adr in ("app.fundednext.com/signup", "app.fundednext.com/register", "app.fundednext.com/forgot-password", "app.fundednext.com/reset-password",
                "app.fundednext.com/2fa", "app.fundednext.com/verify", "app.fundednext.com/otp", "passwords.google.com/", "passwords.google.com/options"):
        check(ok_({"typ": "klick", "x": 5, "y": 5}, lage(adr))[1] == "domain_nicht_erlaubt", f"KL1: {adr} → auch Klick gesperrt")
    check(K.url_ziel_pruefen("https://passwords.google.com", "browser_fremd", ED)[0] == "domain_nicht_erlaubt"
          and K.url_ziel_pruefen("https://passwords.google.com", "ki_browser", ())[0] == "domain_nicht_erlaubt"
          and K.url_ziel_pruefen("https://app.fundednext.com/login", "browser_fremd", ED)[0] == "",
          "KL1: Passwort-Manager nie öffnen (auch mit google.com erlaubt, auch im KI-Chrome); Anmeldeseite öffnen geht")
    check(ok_({"typ": "klick", "x": 5, "y": 5}, lage(LOG, hz=99, popup=11))[0] is True
          and ok_({"typ": "klick", "x": 5, "y": 5}, lage(LOG, hz=99, popup=None))[1] == "handelsfenster"
          and ok_({"typ": "klick", "x": 5, "y": 5}, lage(LOG, hz=99, popup=42))[1] == "handelsfenster",
          "KL1: Klick auf den Autovorschlag (titelloses Popup, gehört dem Fenster vorn) erlaubt — fremdes Fenster weiter gesperrt")
    check(ok_({"typ": "klick", "x": 5, "y": 5}, lage("app.fundednext.com/dashboard", hz=99, popup=11))[1] == "handelsfenster"
          and ok_({"typ": "maus_bewegen", "x": 5, "y": 5}, lage(LOG, hz=99, popup=11))[1] == "handelsfenster"
          and ok_({"typ": "klick", "x": 5, "y": 5}, lage("app.fundednext.com/settings/security", hz=99, popup=11))[1] in ("handelsfenster", "domain_nicht_erlaubt"),
          "Gegenblick KL1: Popup-Ausnahme NUR für einen Klick auf einer Anmeldeseite (nicht Downloads/Erweiterungen/„Starkes Passwort“ anderswo)")
    check(ok_({"typ": "klick", "x": 5, "y": 5}, lage("app.fundednext.com/oauth/authorize"))[1] == "domain_nicht_erlaubt"
          and ok_({"typ": "klick", "x": 5, "y": 5}, lage("app.fundednext.com/auth/consent"))[1] == "domain_nicht_erlaubt",
          "Gegenblick KL1: OAuth-/Zustimmungs-Pfade bleiben gesperrt (nur /login, /signin, /anmelden …)")
    check(ok_({"typ": "klick", "x": 5, "y": 5}, lage("app.fundednext.com/checkout"))[1] == "domain_nicht_erlaubt"
          and ok_({"typ": "klick", "x": 5, "y": 5}, lage("app.fundednext.com/payouts"))[1] == "domain_nicht_erlaubt",
          "KL1: Kasse/Auszahlung bleiben gesperrt")
    q = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    pb = q[q.index("def popup_besitzer_bei"):q.index("def vorn_hwnd")]
    check('_klasse(r) != "Chrome_WidgetWin_1"' in pb and "_titel(r).strip()" in pb and "pr.value == po.value" in pb and "GetAncestor(r, 3)" in pb,
          "KL1 windows_io: Popup-Besitzer nur für titellose Chrome-Popups desselben Prozesses")


def t_kh1_weiter():
    """KH1 (03.12.2026, Finn: „oben rechts so ein Feld: ‚Mensch am PC, deswegen pausiert. Hier klicken, um weiterzumachen‘“)."""
    a = K.anzeige_zustand("mensch")
    p_ = K.anzeige_zustand("gesperrt", grund="Puls/Panel: Plan läuft")
    w_ = K.anzeige_zustand("arbeitet", {"typ": "tippen", "text": "geheim123"})
    c_ = K.anzeige_zustand(None, weiter_in=3.2)
    p14 = K.anzeige_zustand("gesperrt", grund="Puls/Panel: Nachlauf nach Puls-Lauf (noch 14 s)")
    check(K.anzeige_zustand("mensch", noch_s=41.2)["text"] == "pausiert — Mensch am PC (noch 42 s)" and p14["text"] == "pausiert — Puls arbeitet (noch 14 s)"
          and p14["punkt"] == "gelb" and w_["punkt"] == "gruen" and K.anzeige_zustand("wartet") == {"punkt": "grau", "text": "wartet auf Auftrag",
          "unter": "", "knopf": False, "farbe": "grau"} and K.anzeige_zustand("fehler", grund="x")["punkt"] == "rot"
          and "braucht dich" in K.anzeige_zustand("fehler")["text"] and K.anzeige_zustand("aus")["text"].startswith("aus"),
          "Zusatz 03.12.: Punkt + kurzes Wort wie die Atlas-Pille — arbeitet grün, pausiert gelb mit Restsekunden (Puls/Mensch), wartet grau, braucht dich rot, aus")
    lm = {"frei": True, "frei_at": 100.0, "mensch_bis": 500.0, "titel_vorn": "Editor", "prozess_vorn": "notepad.exe", "art_vorn": ""}
    check(K.sperre_entscheid(lm, {"typ": "foto"}, 101.0, {})[0] is True and K.sperre_entscheid(lm, {"typ": "warten", "sekunden": 2}, 101.0, {})[0] is True
          and K.sperre_entscheid(lm, {"typ": "klick", "x": 1, "y": 1}, 101.0, {})[1] == "mensch",
          "Master/Slave 1 03.12.: Foto/Warten auch während der Mensch-Pause — nur Maus/Tastatur pausieren")
    check(a["knopf"] is True and a["text"] == "pausiert — Mensch am PC" and "weiterzumachen" in a["unter"]
          and p_["knopf"] is False and p_["text"] == "pausiert — Puls arbeitet"
          and w_["text"] == "arbeitet — tippt (9 Zeichen)" and "geheim" not in str(w_) and c_["text"] == "pausiert — gleich weiter (noch 4 s)"
          and c_["knopf"] is False and K.anzeige_zustand("aus", grund="Not-Aus-Taste")["text"] == "aus — Not-Aus-Taste" and K.schritt_klartext({"typ": "klick", "x": 5, "y": 6}) == "klickt",
          "KH1: Anzeige — Mensch-Pause mit Knopf, Puls-Pause ohne Knopf, Arbeitet in Klartext (nie getippter Text), Countdown nach Weiter")
    q = open(os.path.join(HIER, "..", "pc-helfer", "ki_helfer.py"), encoding="utf-8").read()
    sf = q[q.index("def statusfenster(helfer, faden):"):q.index("def main(")]
    check('"-topmost", True' in sf and "command=helfer.weiter_ereignis.set" in sf and "0x08000000" in sf and "helfer.anzeige_jetzt()" in sf
          and "SendInput" not in sf and "class StatusFenster" not in open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read(),
          "KH1: EIN Statusfenster (das bestehende) mit Weiter-Knopf, nimmt keinen Fokus (WS_EX_NOACTIVATE), Knopf setzt nur ein Ereignis")
    ordner = tempfile.mkdtemp(prefix="kh1-")
    try:
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 640, "y": 360}}])
        port = att.starten()

        h, io, log = helfer_bauen(att, port, ordner)
        # Mensch am PC → Pause (Takt 1 holt keinen Schritt, weil mensch_bis gilt)
        io._mensch_at = io.uhr()
        h._mensch_nachziehen()
        pause_bis = h.mensch_bis
        check(pause_bis - io.uhr() >= K.MENSCH_PAUSE_S[0], "KH1: Mensch am PC → lange Pause (Ausgangslage)")
        # Weiter ohne Pause wird ignoriert
        h2 = KH.Helfer(io, h.netz, "pc-test01", dict(h.cfg_lokal), log.append, ordner, uhr=io.uhr, schlaf=io.uhr.schlaf)
        h2.weiter_ereignis.set()
        check(h2._weiter_pruefen() is False and not h2.weiter_ereignis.is_set(), "KH1: „Weiter“ ohne Mensch-Pause → ignoriert")
        # Weiter gedrückt: Frist 3–5 s, Klick + Maus-Wegnehmen in der Frist zählen nicht, dann Abholen mit mensch_weiter, Schritt läuft
        h._status("mensch")
        check(h.anzeige_jetzt()["knopf"] is True, "KH1: Fenster zeigt bei Mensch-Pause den Weiter-Knopf")
        h.weiter_ereignis.set()
        t_klick = io.uhr()
        ok_w = h._weiter_pruefen()
        frist = h._weiter_bis - t_klick
        io._mensch_at = io.uhr() + 1.0                     # Finn nimmt die Maus weg (innerhalb der Frist)
        io.uhr.t += 1.5
        h._mensch_nachziehen()
        cd_ = h.anzeige_jetzt()
        check(ok_w and K.WEITER_FRIST_S[0] <= frist <= K.WEITER_FRIST_S[1] and h.mensch_bis == h._weiter_bis and cd_["text"].startswith("pausiert — gleich weiter")
              and cd_["knopf"] is False,
              f"KH1: Weiter → Frist {frist:.1f} s; Mausbewegung in der Frist verlängert die Pause nicht")
        io.uhr.t = h._weiter_bis + 0.01
        h.lauf(max_takte=3)
        abf = [x for x in att.abfragen]
        check(any(x.get("mensch_weiter") is True for x in abf) and len(att.meldungen) == 2 and all(m["ok"] for m in att.meldungen)
              and [e for e in io.ereignisse if e[0] == "knopf"] == [("knopf", "links", True), ("knopf", "links", False)],
              f"KH1: nach der Frist meldet der Helfer mensch_weiter beim Abholen und arbeitet weiter ({[sorted(x) for x in abf]})")
        check(sum(1 for x in abf if x.get("mensch_weiter")) == 1, "KH1: mensch_weiter genau einmal gemeldet")
        # Nach der Frist zählt ein Mensch wieder voll
        io._mensch_at = io.uhr() + 0.5
        io.uhr.t += 1.0
        h._mensch_nachziehen()
        check(h.mensch_bis > io.uhr() + K.MENSCH_PAUSE_S[0] - 2, "KH1: nach der Frist gilt die Mensch-Erkennung wieder voll")
        h._status("mensch")
        check(h.anzeige_jetzt()["knopf"] is True and "gleich weiter" not in h.anzeige_jetzt()["text"],
              "KH1: nach der Frist kein hängender Countdown — erneute Mensch-Pause zeigt wieder den Knopf")
        h._status("arbeitet", auftrag="s9 · klick", aktion={"typ": "klick", "x": 1, "y": 1})
        check(h.anzeige_jetzt()["text"] == "arbeitet — klickt", "KH1: Fenster zeigt „arbeitet — …“ beim Schritt")
        # Leerlauf: Puls arbeitet UND Mensch-Pause → Puls hat Vorrang, kein Knopf
        h.mensch_bis = io.uhr() + 100
        h._puls_laeuft = lambda: (True, "Plan läuft")
        h.takt()
        check(h.anzeige_jetzt()["text"].startswith("pausiert — Puls arbeitet") and h.anzeige_jetzt()["knopf"] is False,
              "KH1: Puls arbeitet + Mensch-Pause → „Pausiert — Puls arbeitet“ ohne Knopf")
        att.stoppen()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def t_kt1_wie_puls():
    """KT1 (03.12.2026, Finn: „genau wie ein Puls, genau gleich“): Takte = Formeln aus order_bot.py, Tastenplan wie eine echte Tastatur,
    Helfer tippt mit Haltezeit je Zeichen und klickt mit Zögern/Haltezeit der Hand."""
    sys.path.insert(0, os.path.join(HIER, "..", "mt5-copier"))
    try:
        import order_bot as OB
    except Exception as e:   # noqa: BLE001
        OB = None
        check(False, f"KT1: order_bot.py als Vorlage nicht ladbar ({type(e).__name__})")
    if OB:
        gleich = True
        for s in range(40):
            h = OB.maus_hand(random.Random(1000 + s))
            gleich &= K.hand_wuerfeln(random.Random(1000 + s)) == h
            gleich &= K.tipp_takt(12, random.Random(s), h) == OB.tipp_takt(12, random.Random(s), h)
            gleich &= K.tasten_takt(5, random.Random(s), h) == OB.tasten_takt(5, random.Random(s), h)
            gleich &= K.klick_haltezeit(random.Random(s), h) == OB.klick_haltezeit(random.Random(s), h)
            gleich &= K.doppelklick_abstand(random.Random(s), h) == OB.doppelklick_abstand(random.Random(s), h)
            r1, r2 = random.Random(s), random.Random(s)
            mi, st = OB.klick_zoegern(r1, h)
            gleich &= abs(K.klick_zoegern(r2, h) - (mi + r1.uniform(0.0, st))) < 1e-12
        check(gleich, "KT1: Hand, Tipp-Takt, Tasten-Takt, Klick-Haltezeit, Doppelklick-Abstand, Zögern — bit-gleich mit order_bot.py (40 Würfe)")
    S, C, A = K.VK_LSHIFT, K.VK_LCONTROL, K.VK_RMENU
    check(K.zeichen_plan(0x0041) == (0x41, []) and K.zeichen_plan(0x0141) == (0x41, [S]) and K.zeichen_plan(0x0651) is None
          and K.zeichen_plan(0x00DC, tote_taste=True) is None and C and A
          and K.zeichen_plan(-1) is None and K.zeichen_plan(0x0241) is None and K.zeichen_plan(0x0441) is None and K.zeichen_plan(0x0841) is None
          and K.zeichen_plan(0x0041, caps_an=True, ist_buchstabe=True) == (0x41, [S]) and K.zeichen_plan(0x0141, caps_an=True, ist_buchstabe=True) == (0x41, [])
          and K.zeichen_plan(0x0031, caps_an=True, ist_buchstabe=False) == (0x31, []) and K.zeichen_plan("x") is None,
          "KT1: Tastenplan wie Tastatur — a, Shift+A; AltGr (@ deutsch), tote Taste (^), keine Taste → None (Unicode, Strg+Alt-Sperre bleibt); Strg/Alt allein nie; Feststelltaste")
    q = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    z = q[q.index("def zeichen(c, halte=None, mod_abstand=None):"):q.index("def knopf(")]
    check("plan = zeichen_plan(c)" in z and "finally:" in z and "_taste_ev(gv, False)" in z and z.index("if plan:") < z.index("K_UNICODE")
          and "time.sleep(h)" in z and "MapVirtualKeyExW(vk, 0, hkl if hkl is not None else _hkl_vorn())" in q and "K_EXT if vk in _VK_ERWEITERT" in q
          and "ord(c) > 0xFFFF" in q and "& 0x80000000" in q and "len(c.upper()) == 1" in q,
          "KT1 windows_io: Zeichen über Tastencode+Scancode mit Haltezeit, Umschalter im finally gelöst, Unicode nur als Rückfall")
    # Ablauf: Tippen/Klicken/Doppelklick mit den Takten der Hand; neue Hand je Auftrag
    ordner = tempfile.mkdtemp(prefix="kt1-")
    try:
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}, "auftrag_id": "A1"}, {"aktion": {"typ": "tippen", "text": "Hallo@1"}, "auftrag_id": "A1"},
                                        {"aktion": {"typ": "klick", "x": 640, "y": 360}, "auftrag_id": "A1"},
                                        {"aktion": {"typ": "doppelklick", "x": 600, "y": 300}, "auftrag_id": "A2"}])
        port = att.starten()

        class IOT(FakeIO):
            def zeichen(self, c, halte=None, mod_abstand=None):
                self.ereignisse.append(("zeichen", c, halte, mod_abstand, self.uhr()))
            def knopf(self, art, unten):
                self.ereignisse.append(("knopf", art, unten, self.uhr()))
        io = IOT(Uhr())
        h, io, log = helfer_bauen(att, port, ordner, io=io)
        schlaefe = []
        alt_s = h.schlaf
        h.schlaf = lambda s_: (schlaefe.append(float(s_)), alt_s(s_))[1]
        haende = []
        alt_hf = h._hand_fuer
        h._hand_fuer = lambda sch: (alt_hf(sch), haende.append(dict(h.hand)))[0]
        h.lauf(max_takte=6)
        zch = [e for e in io.ereignisse if e[0] == "zeichen"]
        hd = haende[1] if len(haende) > 1 else {"tempo": 1.0}
        check(len(att.meldungen) == 4 and all(m["ok"] for m in att.meldungen) and "".join(e[1] for e in zch) == "Hallo@1"
              and all(e[2] is not None and 0.03 * 0.75 - 1e-9 <= e[2] <= 0.11 * 1.35 + 1e-9 for e in zch)
              and all(e[3] is not None and 0.02 * 0.6 - 1e-9 <= e[3] <= 0.09 * 1.3 * 1.35 + 0.3 + 1e-9 for e in zch),
              f"KT1: tippen je Zeichen mit Haltezeit/Umschalter-Abstand der Hand ({[round(e[2] or 0, 3) for e in zch]})")
        abst = [b[4] - a[4] for a, b in zip(zch, zch[1:])]
        check(abst and all(0.05 * 0.7 * 0.75 - 1e-9 <= d <= 0.2 * 1.4 * 1.35 + 0.45 + 1e-6 for d in abst),
              f"KT1: Abstand zwischen Zeichen im Tipp-Takt von Puls (50–200 ms × Tempo, Stocker) ({[round(d, 3) for d in abst]})")
        kn = [e for e in io.ereignisse if e[0] == "knopf"]
        halte_k = [kn[i + 1][3] - kn[i][3] for i in range(0, len(kn), 2)]
        check(len(kn) == 6 and all(0.04 * 0.75 - 1e-9 <= d <= 0.1 * 1.35 + 0.09 + 1e-9 for d in halte_k)
              and 0.07 * 0.75 - 1e-9 <= kn[4][3] - kn[3][3] <= 0.25 + 1e-9,
              f"KT1: Klick-Haltezeit und Doppelklick-Abstand wie Puls ({[round(d, 3) for d in halte_k]}, {round(kn[4][3] - kn[3][3], 3)})")
        check(K.tipp_dauer_vorab([0.1, 0.2], [(0.05, 0.02), (0.04, 0.03)]) == 0.1 + 0.2 + 0.07 + 0.07 + 0.1,
              "Prüfer-Stopp (b): Vorab-Rechnung = Σ tipp_takt + Σ tasten_takt + 0,05 s je Zeichen")
        check(len(haende) == 4 and haende[0] == haende[1] == haende[2] and haende[3] != haende[2],
              "KT1: eine Hand je Auftrag (A1 gleich, A2 neu gewürfelt)")
        h0 = dict(h.hand)
        h._hand_fuer({})
        gleich_kurz = h.hand == h0
        io.uhr.t += K.HAND_NEU_NACH_S + 1
        h._hand_fuer({})
        check(gleich_kurz and h.hand != h0, "KT1: ohne Auftrags-ID (heutiges Backend) neue Hand erst nach HAND_NEU_NACH_S Pause")
        att.stoppen()
        # (b) Vorab-Rechnung: Freigabe fast verbraucht → Abbruch „frei_alt“ VOR dem ersten Zeichen (nie halb getippter Text)
        att2 = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "tippen", "text": "x" * 40}}])
        port2 = att2.starten()
        h3, io3, _l3 = helfer_bauen(att2, port2, ordner)
        alt_frei = h3._frei_merken
        h3._frei_merken = lambda a_: (alt_frei(a_), setattr(h3, "frei_at", h3.uhr() - (K.FREI_TIPPEN_MAX_S - 3.0)))[0]
        h3.lauf(max_takte=2)
        check(att2.meldungen[-1]["code"] == "frei_alt" and not [e for e in io3.ereignisse if e[0] == "zeichen"],
              f"Prüfer-Stopp (b): 40 Zeichen bei nur noch 3 s Freigabe → frei_alt vor dem ersten Zeichen ({att2.meldungen[-1]['code']})")
        att2.stoppen()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def t_kb2d_helfer():
    """KB2d: ohne ki_vorrang.json {"vorrang": true} (Puls sähe den Helfer nicht) macht der Helfer keine einzige Eingabe."""
    ordner = tempfile.mkdtemp(prefix="kb2d-")
    try:
        att = Attrappe("geheim-test", [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "klick", "x": 640, "y": 360}}])
        port = att.starten()
        h, io, log = helfer_bauen(att, port, ordner)
        io.puls = False
        io.vorrang_an = lambda: False
        h.lauf(max_takte=4)
        m = [x for x in att.meldungen if x.get("schritt_id") == "s2"]
        check(not [e for e in io.ereignisse if e[0] in ("knopf", "taste", "zeichen", "maus", "rad")] and m and not m[0]["ok"]
              and m[0].get("code") == "puls", f"Vorrang aus: Klick verweigert (code puls), keine Eingabe ({[x.get('code') for x in att.meldungen]})")
        h2, io2, _ = helfer_bauen(Attrappe("geheim-test", [{"aktion": {"typ": "klick", "x": 640, "y": 360}}]), att.starten(), ordner)
        io2.puls = False
        io2.vorrang_an = lambda: (_ for _ in ()).throw(OSError("kaputt"))
        check(h2._puls_laeuft()[0] is True, "Vorrang-Prüfung wirft → gilt als aus")
        io2.vorrang_an = lambda: True
        check(h2._puls_laeuft()[0] is False, "Vorrang an → wie bisher")
        q = open(os.path.join(os.path.dirname(HIER), "pc-helfer", "windows_io.py"), encoding="utf-8").read()
        i = q.index("_VORRANG = {")
        ns = {"os": os}
        exec(q[i:q.index("\n\n\n", q.index("def vorrang_an("))], ns)
        d = tempfile.mkdtemp(prefix="kb2d-w-")
        a1 = ns["vorrang_an"](d, 1.0)
        json.dump({"vorrang": True}, open(os.path.join(d, "ki_vorrang.json"), "w"))
        a2, a3 = ns["vorrang_an"](d, 10.0), ns["vorrang_an"](d, 31.5)
        json.dump({"vorrang": "true"}, open(os.path.join(d, "ki_vorrang.json"), "w"))
        a4 = ns["vorrang_an"](d, 62.0)
        check(a1 is False and a2 is False and a3 is True and a4 is False, "windows_io.vorrang_an: fehlt = aus, höchstens alle 30 s gelesen, nur echtes true")
        shutil.rmtree(d, ignore_errors=True)
        k = open(os.path.join(os.path.dirname(HIER), "pc-helfer", "ki_helfer.py"), encoding="utf-8").read()
        check("def vorrang_an(self): return self.W.vorrang_an(self.mt5_ordner)" in k, "WindowsIO hat vorrang_an (kein stilles Fehlen am echten PC)")
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


if __name__ == "__main__":
    t_bahn()
    t_skalierung()
    t_pruefen()
    t_protokoll()
    t_ka5_browser()
    t_pruefer_ka5()
    t_ka5c_default()
    t_kb3_zone1()
    t_kb3_zone1_haerte()
    t_kb3_aufl1()
    t_s1_editor_tabs()
    t_kb3_zone2()
    t_kb3_zone2_haerte()
    t_z2_pruefer()
    t_zonen_backend()
    t_z2_nachtrag()
    t_kb3_zone3()
    t_z3_auflagen()
    t_kb2d_helfer()
    t_kt1_wie_puls()
    t_kh1_weiter()
    t_kl1_login()
    print()
    print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} ROT: " + " | ".join(FEHLER))
    sys.exit(1 if FEHLER else 0)
