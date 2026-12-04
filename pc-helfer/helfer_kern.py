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
import os
import re
import struct
import zlib

VERSION = "0.9.43"   # 0.9.43 Badge pulsiert den ganzen Auftrag durch, auch in Pausen (gelb pulsierend statt ruhig) (Finn 04.12.2026);0.9.42 Badge zeigt den Auftrag als Ganzes: grün pulsiert = arbeitet, gelb ruhig = Auftrag läuft, wartet gerade (Puls/Mensch), rot = braucht dich, grau = kein Auftrag — Stand aus abholen.auftrag_stand (Finn 04.12.2026);0.9.41 Mausbahn an Finns Aufnahme 32ffdec5 angeglichen: Ziehen 400–1000 px/s, Bogen 2–40 %, zweite Tempo-Welle + gröberes Schwanken beim Ziehen (Finn 04.12.2026); 0.9.40 Mausbahn: Bogen 2–30 % statt 2–6 %, Zittern mit mehr Variation (Finn 04.12.2026); 0.9.39 WindowsIO reicht zwischenablage_text durch (0.9.38 warf AttributeError, Test Tradeify 1229002, 03.12.2026); 0.9.38 neue Aktion „zwischenablage“: Text der Zwischenablage lesen (nach Strg+C) und als Ergebnis melden — Passwörter buchstabengenau statt vom Foto (Vorfall Tradeify CFD 1229002/1228501, Finn 03.12.2026); 0.9.37 Ruhe-Warten höchstens 1,2–1,8 s statt ~3 s (Finn 03.12.2026, Tempo); 0.9.36 Ruhe-Vergleich nach Bildzeilen statt Bytes (Badge/Uhr hielten den Bildschirm nie „gleich“ → jeder Klick wartete ~3 s), ohne lesbares PNG kein Ruhe-Warten (Finn 03.12.2026); 0.9.35 Topstep-Dashboard ist kein Handelsfenster mehr — gesperrt bleibt TopstepX (Finn 03.12.2026); 0.9.34 Tempo: nach einer Aktion wartet der Helfer selbst, bis der Bildschirm ruhig ist (zwei gleiche Fotos, höchstens ~3 s) — spart die „warten“-Züge der KI (Finn 03.12.2026); 0.9.33 Atlas-Profil darf „Default“ sein (PC von Chris: „Atlas V1“ = Default, galt als Puls-Profil → Atlas landete im leeren KI-Chrome), bedingt wie KA5c (Finn 03.12.2026); 0.9.32 Tempo: schneller abholen (0,15–0,4 s), kürzer vor dem Foto warten (0,3–0,7 s, nach foto/warten gar nicht), Leerlauf 4–8 s, Zeiten je Schritt im Log (Finn 03.12.2026: „dauert sehr, sehr lange“); 0.9.31 Chrome-Profil „Atlas V1“ geht vor „Atlas“ (PC von Chris: Atlas lief im leeren Profil ohne Anmeldungen — Finn 03.12.2026); 0.9.30 Handelsfenster nur vorn hält Atlas nicht mehr auf — gesperrt bleibt nur die Eingabe INS Handelsfenster (Finn 03.12.2026); 0.9.29 jede Mausbewegung wie Finns Striche: kleiner Bogen, Tempo-Wellen, Zittern — nicht nur beim Ziehen; Zittern etwas stärker (03.12.2026); 0.9.28 Statusfenster als rundes Badge zum Hinziehen (Symbol je Phase, Ring in Zustandsfarbe, Fahne beim Drüberfahren) (Finn 03.12.2026); 0.9.27 Ziehen zittriger (grobes Schwanken + feines Zittern) (Finn 03.12.2026); 0.9.26 Ziehen fährt wie Finns gezeichnete Striche: ~230–460 px/s, wechselndes Tempo, leichtes Zittern (03.12.2026); 0.9.25 Statusfenster als schmale Ein-Zeilen-Leiste oben mittig, verschiebbar, Platz gemerkt (Finn 03.12.2026: „überdeckt immer was“); 0.9.24 Atlas startet Editor/Paint selbst (Zone programme immer offen, feste Liste; Paint auch als Store-App) (Finn 03.12.2026); 0.9.23 Fenster zeigt die Phase: Atlas macht ein Foto · KI wertet aus · Atlas führt aus (Finn 03.12.2026); 0.9.22 Statusfenster cleaner (weiß, Punkt, Knopf rechts) + Sekunden live aus der letzten Eingabe (Finn 03.12.2026); 0.9.21 Mausbahn nach Finns eigener Aufnahme: schneller auf langen Wegen, Anfahr-Phase, Krümmung 4–9 % (03.12.2026); 0.9.20 Maus-Aufnahme: auf Knopfdruck 60 s die echte Mausbahn des Menschen mitlesen und hochladen (Finn 03.12.2026); 0.9.19 Freigabe darf 15 s alt sein statt 4 s (frei_alt-Schleife auf langsamen Seiten, Tab ließ sich nicht schließen); 0.9.18 Puls-Chrome-Hinweis nur, wenn das Ziel selbst im Puls-Chrome liegt (Taskleiste bleibt klickbar); 0.9.17 neue Aktion „ziehen“ (Maus gedrückt halten, echte Mausbahn zum Endpunkt — Finn 03.12.2026, Paint-Probe); 0.9.16 Puls-Chrome im Leerlauf vorn = keine Pause mehr, sondern Hinweis „Atlas-Chrome holen“ (Auftrag b0453ee6); 0.9.15 Puls-Vorrang: Handelsfenster vorn/unter dem Ziel → keine Eingabe, Atlas wartet (Vorfall 03.12.2026 04:05); 0.9.14 Adresse öffnen = neuer Tab im Atlas-Chrome (Strg+T), echter Profilname, Fenster zeigt „arbeitet“ solange ein Auftrag läuft (Finn 03.12.2026); 0.9.13 immer im Chrome-Profil „Atlas“ (neuer Tab statt KI-Chrome), auch ohne lokale Freigabe (Finn 03.12.2026); 0.9.12 ATLAS_FREI: alle Fenster-/Adress-/Tasten-Sperren aus, nur Puls-Vorrang bleibt (Finn 03.12.2026); 0.9.11 Prophos/lokal nicht mehr gesperrt (Finn 03.12.2026: „Atlas darf überall alles bedienen“); 0.9.10 Adresse öffnen trotz Prophos-Fenster vorn, Fenstertitel „Atlas-Helfer“ (Finn 03.12.2026); 0.9.9 Puls-Nachlauf 2–4 s statt 20–60 s (Finn 03.12.2026); 0.9.8 Mensch-Pause 5–10 s statt 3–5 min (Finn 03.12.2026); 0.9.7 AT3 keine lokale Adressliste mehr (Atlas darf alles, 03.12.2026); 0.9.6 ATC1b Seitenleiste (MetaMask) sperrt Tippen; 0.9.5 ATC1 Atlas-Chrome-Profil „Atlas“ (03.12.2026); 0.9.4 KL1 Anmeldung über gespeicherte Zugangsdaten (03.12.2026); 0.9.3 KT1 + KH1

# ── Zeiten (Jitter-Regel: nie fest, immer gewürfelt) ─────────────────────────
ABHOLEN_LEERLAUF_S = (4.0, 8.0)         # ohne Auftrag: so oft fragen — vorher 8–15 s, das war die halbe Anlaufzeit eines Auftrags (Finn 03.12.2026 („Foto machen, Analyse, Ausführung … dauert aktuell sehr, sehr lange“; gemessen Auftrag 0292ae24 am PC von Chris: ~7 s je Schritt, ~16 s Anlauf))
ABHOLEN_NACH_SCHRITT_S = (0.15, 0.4)    # nach einer Meldung gleich wieder fragen (vorher 0,3–0,9 s — der fertige Schritt lag im Schnitt 0,3 s ungeholt)
ABHOLEN_FEHLER_S = (20.0, 60.0)         # Backend nicht erreichbar → länger warten
RUHE_TAKT_S = (0.2, 0.35)               # Tempo 03.12.2026: Abstand der Vergleichsfotos nach einer Aktion (Bildschirm ruhig = zwei gleiche Fotos)
RUHE_MAX_S = (1.2, 1.8)                 # … und so lange höchstens auf Ruhe warten, dann das letzte Foto melden (vorher 2,6–3,4 s — Auftrag fabb9e4a: die Neuer-Tab-Seite wird nie ruhig, der Klick aufs Plus kostete 4,5 s)
NACH_AKTION_S = (0.25, 0.45)            # nach jeder Aktion kurz warten, dann Foto (vorher 0,4–1,2 s); nach „foto“/„warten“ gar nicht (ki_helfer._melden)
# 0.9.19 (Auftrag 219faa52, 03.12.2026): mit 4 s scheiterte auf der Lucid-Seite jeder Klick mit „frei_alt“ (4× hintereinander, Tab blieb offen) —
# das Lesen der Fenster-Lage vor dem Klick dauert dort allein länger. Ob Puls arbeitet, prüft der Helfer ohnehin lokal direkt vor JEDER Eingabe.
FREI_MAX_ALTER_S = 15.0                 # frei-Stand vom Backend höchstens so alt
FREI_TIPPEN_MAX_S = 20.0                # W2: ein tippen-Schritt endet spätestens so lange nach der Freigabe
MENSCH_PAUSE_S = (5.0, 10.0)            # Mensch am PC → so lange nach der LETZTEN Eingabe nichts tun (Finn 03.12.2026: „nur 5 oder 10 Sekunden“, vorher 3–5 min — Atlas stand ewig)
PULS_NACHLAUF_S = (2.0, 4.0)            # Finn 03.12.2026: „sobald Puls fertig ist: zack, wieder Atlas“ (vorher 20–60 s) — KB2: nach einem Puls-/Echo-Lauf (Vorrang-Signal oder Panel belegt) so lange nichts tun (lokal einstellbar)
HANDLAUF_SPERRE_S = 15 * 60.0           # wie order_bot.HANDLAUF_SPERRE_S

FOTO_MAX_BREITE = 1280                  # Foto für den Kopf: höchstens so breit
FOTO_MAX_BYTES = 600 * 1024
TEXT_MAX = 40                           # tippen: höchstens so viele Zeichen je Schritt (W2: kurze Schritte, frei bleibt frisch; Prüfer-Stopp e6aa1425: 60 → 40, Puls-Takt ist langsamer)
WARTEN_MAX_S = 60.0                     # wie ki_speicher.KI_WARTEN_MAX_S
SCROLL_MAX = 15

AKTIONEN = ("foto", "maus_bewegen", "klick", "doppelklick", "rechtsklick", "ziehen", "tippen", "taste", "scrollen", "url_oeffnen", "warten",
            "programm_starten", "datei",   # KB3 Zone 1: Programme aus einer lokalen Liste starten, Datei-Aktionen in freigegebenen Ordnern
            "befehl_ausfuehren", "pc_neustart", "pc_herunterfahren",   # KB3 Zone 2: benannte Befehle (shell), Neustart/Herunterfahren (system)
            "installer_starten",   # KB3 Zone 3 …
            "zwischenablage")   # 0.9.38: Zwischenablage nur LESEN (Zone tippen) — KB3 Zone 3: Setup-Programme aus der lokalen Liste mit festem SHA-256
MIT_KOORDINATEN = ("maus_bewegen", "klick", "doppelklick", "rechtsklick", "ziehen", "scrollen")
PFLICHT_KOORDINATEN = ("maus_bewegen", "klick", "doppelklick", "rechtsklick", "ziehen")      # scrollen ohne x/y = an der Mausposition (wie ki_speicher)
# KA3e: LOKALE Erlaubnisliste der Aktions-Typen — Standard Version 0/Probe. Nur in ki_helfer_config.json am PC änderbar (erlaubte_aktionen),
# nie vom Backend: der Helfer liest dafür nichts aus den Antworten.
STANDARD_ERLAUBT = ("foto", "maus_bewegen", "klick", "doppelklick", "scrollen", "warten", "url_oeffnen")
# KA5 (Finn 02.12.2026 bei der Vorführung: „Kannst du bitte alles freigeben? … Warum ist denn gerade so ein Chrome gesperrt?“): LOKALE Erlaubnis
# der Browser-Arten, nur in ki_helfer_config.json am PC (erlaubte_browser), nie vom Backend. Standard nur das eigene KI-Chrome. Mit "browser_fremd"
# auch das normale Chrome des Benutzers (dort sind die Firmen angemeldet) — NUR chrome.exe, nie Puls-Chrome (Profil/Port 9333), nie „unbekannt“.
STANDARD_BROWSER = ("ki_browser",)
FREIGEBBARE_BROWSER = ("ki_browser", "browser_fremd")
NORMAL_CHROME_PROZESS = "chrome.exe"
# ATC1 (Finn 03.12.2026, Atlas-Reiter „Braucht dich“: „Handels-/Order-Fenster (NQ1! … - Google Chrome)“ — ein TradingView-Tab vorn sperrte das ganze
# Fenster): Finn hat ein eigenes Chrome-Profil „Atlas“ angelegt — „hier darf er alles bedienen“. Erkannt am Profil (Verzeichnis aus dem Relaunch-Befehl
# des Fensters, Anzeigename aus Chrome „Local State“), NIE am Tab-Titel. Dort gilt: Chrome-Oberfläche (Tab-Leiste, Lesezeichen-Leiste, Knöpfe) und
# die Tab-Tasten frei; der INHALT des aktiven Tabs nur, wenn dessen Adresse nicht gesperrt ist (Handel/Chart, Prophos/lokal, chrome://…, Erweiterungen,
# Geld-/Kassen-Seiten). Erlaubnisliste der Domains gilt dort nicht. Puls-Chrome (Port 9333) bleibt ganz tabu (eigene Art puls_chrome).
ATLAS_PROFIL_NAME = "atlas"
# Finn 03.12.2026 (PC von Chris pc-c19p2l: „Du bist gerade im falschen Browser … Atlas V1 ist jetzt das Richtige“): dort gab es zwei Profile — ein
# leeres „Atlas“ (bei der Einrichtung angelegt, keine Anmeldungen, keine Favoriten) und Finns echtes. Heißt GENAU eines „Atlas V1“, gewinnt das.
ATLAS_PROFIL_VORRANG = ("atlas v1",)
ATLAS_TASTEN = ("ctrl+t", "ctrl+tab", "ctrl+shift+tab")      # neuer Tab / Tab wechseln — Chrome fängt sie vor der Seite ab (keine Seite sieht sie)
ATLAS_UI_TYPEN = ("klick", "doppelklick", "rechtsklick", "maus_bewegen", "scrollen")
# ATC1: Geld bewegen — nie (auch im Atlas-Profil, zusätzlich zu FREMD_PFAD_SPERRE und dem Kopf)
GELD_HOSTS = ("paypal.com", "stripe.com", "checkout.com", "paddle.com", "fastspring.com", "2checkout.com", "wise.com", "revolut.com",
              "pay.google.com", "payments.google.com", "coinbase.com", "binance.com", "kraken.com", "bybit.com", "crypto.com", "metamask.io",
              "phantom.app", "rabby.io", "nowpayments.io", "coinpayments.net", "rise.works", "riseworks.io", "deel.com",
              # Gegenblick ATC1 4: Börsen/DeFi (Sperrliste bleibt lückenhaft — der Kopf prüft Kauf/Payout zusätzlich an der Begründung)
              "okx.com", "kucoin.com", "bitget.com", "gate.io", "gate.com", "uniswap.org", "bitpanda.com", "bitstamp.net", "gemini.com", "bitfinex.com",
              "htx.com", "mexc.com", "skrill.com", "neteller.com", "payoneer.com", "moonpay.com", "ramp.network", "transak.com")
RE_GELD_HOST_TEIL = re.compile(r"^(checkout|pay|payment|payments|billing|wallet)\.", re.I)
# ATC1: Krypto-Wallet-Erweiterungen (eigene Fenster/Popups) — Fenstertitel, überall gesperrt
RE_WALLET_TITEL = re.compile(r"metamask|phantom|rabby|coinbase wallet|trust wallet|\bwallet\b|krypto-?wallet", re.I)

# Harte Sperrliste (zweite Linie neben dem Kopf, in ki_helfer_config.json erweiterbar, nie verkürzbar): Fenstertitel, in denen der
# Helfer nichts klickt und nichts tippt — TopstepX (Klickverbot) und die Order-/Handelsdialoge von MetaTrader 5.
# Finn 03.12.2026 (PC von Chris, Aufträge d50de094/984c85f5: Tab „Topstep Dashboard“ vorn → jeder Klick im Atlas-Chrome verweigert; „Wir sind hier
# gerade in Topstep einfach drin … Warum können wir nicht weitermachen?“): das bloße Wort „topstep“ sperrte auch das Konto-Portal dashboard.topstep.com.
# Gesperrt ist nur die Handelsplattform TopstepX (Titel „topstepx“/„topstep x“, Prozess, Adresse topstepx.com) — so hält es der Kopf schon (RE_ORDERFENSTER).
SPERR_TITEL_FEST = (
    "topstepx", "topstep x", "tradovate", "tradingview", "metatrader", "fusion markets", "fusionmarkets",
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
# KA3e: Shell- und System-Werkzeuge (zweite Linie neben dem Kopf) — vorn UND unter dem Ziel gesperrt, Kürzel shell bzw. system.
# explorer.exe zählt zur Shell (Ausführen-Dialog, Adresszeile führt Befehle aus, Desktop-Doppelklick startet Programme).
SHELL_PROZESSE = ("cmd.exe", "powershell.exe", "powershell_ise.exe", "pwsh.exe", "windowsterminal.exe", "wt.exe", "conhost.exe", "openconsole.exe",
                  "python.exe", "pythonw.exe", "py.exe", "pyw.exe", "wscript.exe", "cscript.exe", "mshta.exe", "bash.exe", "wsl.exe", "wslhost.exe",
                  "mintty.exe", "git-bash.exe", "rundll32.exe", "explorer.exe")
SYSTEM_PROZESSE = ("regedit.exe", "regedt32.exe", "taskmgr.exe", "mmc.exe", "control.exe", "systemsettings.exe", "consent.exe", "msconfig.exe",
                   "resmon.exe", "perfmon.exe", "eventvwr.exe", "gpedit.exe", "secpol.exe", "services.exe", "netplwiz.exe", "optionalfeatures.exe",
                   "sechealthui.exe", "msiexec.exe", "startmenuexperiencehost.exe", "searchhost.exe", "searchapp.exe", "shellexperiencehost.exe",
                   "lockapp.exe", "useraccountcontrolsettings.exe", "taskschd.exe", "compmgmt.exe", "devmgmt.exe", "sysdm.exe")
SHELL_TITEL_MUSTER = (r"eingabeaufforderung|command prompt|windows powershell|powershell|windows terminal|^administrator:|cmd\.exe|"
                      r"^python( \d[\d.]*)?$|^py\.exe|^(ausführen|run)$",)
SYSTEM_TITEL_MUSTER = (r"registrierungs-editor|registry editor|task-manager|task manager|systemsteuerung|control panel|^einstellungen$|^settings$|"
                       r"windows-sicherheit|windows security|benutzerkontensteuerung|user account control|gruppenrichtlinie|group policy|"
                       r"^dienste$|^services$|computerverwaltung|computer management|geräte-manager|device manager|systemkonfiguration|"
                       r"system configuration|aufgabenplanung|task scheduler|ereignisanzeige|event viewer|systemeigenschaften|system properties",)
# Browser: deren Fenster sind nur im eigenen KI-Profil erlaubt (S2) — das Puls-Chrome und jedes andere Profil sind gesperrt
BROWSER_PROZESSE = ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe")
PULS_CHROME_KENNUNG = ("prophos\\puls-chrome", "prophos/puls-chrome", "remote-debugging-port=9333")
KI_CHROME_KENNUNG = ("prophos\\ki-chrome", "prophos/ki-chrome")
# S3: Handels-Adressen öffnet der Helfer nie (auch nicht im KI-Profil)
GESPERRTE_HOSTS = ("tradingview.com", "topstepx.com", "tradovate.com", "fusionmarkets.com", "metatrader5.com", "metaquotes.net",
                   "projectx.com", "rithmic.com", "ninjatrader.com")
# Fokus-Arten, in die nie getippt wird (wie ki_kopf.GEHEIM_FOKUS)
GEHEIM_FOKUS = ("password", "passwort", "kennwort", "kreditkarte", "card", "cc", "otp", "code")

# Tasten, die der Helfer nie drückt: Handels-Kürzel (MT5 F9 = neuer Auftrag; TradingView Umschalt+B/S, Alt+B/S = Kaufen/Verkaufen)
# KA3c-Auflage 4: Einfügen (Strg+V, Umschalt+Einfg) ganz gesperrt — die Zwischenablage kann Zugangsdaten enthalten
GESPERRTE_TASTEN_FEST = ("f9", "shift+b", "shift+s", "alt+b", "alt+s", "ctrl+b", "ctrl+s", "ctrl+v", "shift+insert", "ctrl+shift+v",
                         # KA3e: Fenster schließen/wechseln, Task-Manager, Startmenü, Fenstermenü, „als Admin starten“
                         "alt+f4", "ctrl+f4", "alt+tab", "alt+shift+tab", "ctrl+alt+tab", "alt+esc", "ctrl+esc", "ctrl+shift+esc", "alt+space",
                         "ctrl+shift+enter",
                         # KB3-Gegenblick 3: Drucken/Öffnen/Speichern unter öffnen Shell-Datei-Dialoge (Adresszeile = Befehl) — nie per Taste
                         "ctrl+p", "ctrl+o", "ctrl+shift+s", "ctrl+shift+p",
                         # Prüfer-Auflage SOLL 2 (a461e195): nie per Taste in die Adressleiste/einen neuen Tab (Navigation nur über url_oeffnen);
                         # Strg+E = Bing-Suche im Win11-Editor (öffnet Edge)
                         "ctrl+l", "alt+d", "ctrl+k", "ctrl+e", "ctrl+t", "ctrl+n", "ctrl+shift+n")
ERLAUBTE_F_TASTEN = ("f5",)            # KA3e: Funktionstasten starten Programme/Hilfe/Entwicklerwerkzeuge — nur Neu laden bleibt

VK = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "backspace": 0x08, "delete": 0x2E, "entf": 0x2E,
    "space": 0x20, "leer": 0x20, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "hoch": 0x26, "runter": 0x28, "links": 0x25,
    "rechts": 0x27, "home": 0x24, "pos1": 0x24, "end": 0x23, "ende": 0x23, "pageup": 0x21, "pagedown": 0x22, "bildauf": 0x21,
    "bildab": 0x22, "insert": 0x2D, "einfg": 0x2D, "ins": 0x2D, "ctrl": 0x11, "strg": 0x11, "alt": 0x12, "shift": 0x10, "umschalt": 0x10, "win": 0x5B,
}
for _i in range(1, 13):
    VK[f"f{_i}"] = 0x6F + _i
for _c in "abcdefghijklmnopqrstuvwxyz0123456789":
    VK[_c] = ord(_c.upper())
MODIFIKATOREN = {"ctrl", "strg", "alt", "shift", "umschalt", "win"}
for _n in ("kp_enter", "page_down", "page_up", "next", "prior", "control", "super", "cmd", "meta", "windows", "del", "arrowup", "arrowdown",
           "arrowleft", "arrowright"):
    VK.setdefault(_n, 0)               # Name bekannt (die echte VK kommt über _KANON aus der kanonischen Taste)
_KANON = {"strg": "ctrl", "umschalt": "shift", "return": "enter", "escape": "esc", "entf": "delete", "leer": "space", "hoch": "up",
          "runter": "down", "links": "left", "rechts": "right", "pos1": "home", "ende": "end", "bildauf": "pageup", "bildab": "pagedown",
          "einfg": "insert", "ins": "insert",
          # KA3e: Schreibweise des Kopfs (Computer-Use/xdotool): Return, BackSpace, Escape, Page_Down, super, control …
          "kp_enter": "enter", "pagedown": "pagedown", "page_down": "pagedown", "page_up": "pageup", "next": "pagedown", "prior": "pageup",
          "control": "ctrl", "super": "win", "cmd": "win", "meta": "win", "windows": "win", "del": "delete", "arrowup": "up", "arrowdown": "down",
          "arrowleft": "left", "arrowright": "right"}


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


# ── KT1 (03.12.2026, Finn: „genau den gleichen Weg … wie echt getippt werden, genau wie ein Puls, genau gleich“): Hand + Takte wie Puls ──
# Dieselben Formeln wie mt5-copier/order_bot.py (maus_hand, tipp_takt, tasten_takt, klick_haltezeit, doppelklick_abstand, klick_zoegern) — hier
# als eigene Kopie, weil der Helfer order_bot.py nicht lädt. Eine Hand je Auftrag (bzw. nach HAND_NEU_NACH_S Pause neu gewürfelt).
HAND_NEU_NACH_S = 600
TIPP_VORAB_JE_ZEICHEN_S = 0.05          # Prüfer-Stopp e6aa1425 (b): Zuschlag je Zeichen für Prüfungen in der Vorab-Rechnung


def tipp_dauer_vorab(abst, halt):
    """REIN RECHNEND (Prüfer-Stopp e6aa1425 b): geschätzte Dauer eines tippen-Schritts = Σ tipp_takt + Σ tasten_takt (Haltezeit + Abstand)
    + 0,05 s je Zeichen. Der Helfer bricht VOR dem ersten Zeichen ab, wenn das die Rest-Frist (FREI_TIPPEN_MAX_S − vergangen) überschreitet."""
    return float(sum(abst)) + float(sum(h + a for h, a in halt)) + TIPP_VORAB_JE_ZEICHEN_S * len(abst)


def hand_wuerfeln(rnd=None):
    """REIN RECHNEND (wie order_bot.maus_hand): tempo 0,75–1,35, zug_x/zug_y −0,3…0,3, streu 0,6–1,4, kurve 0,5–1,6, pause 0,8–1,5,
    zoegern 0,08–0,3, ueber 0,2–0,45, zittern 0,6–1,5."""
    r = rnd or random
    return {"tempo": r.uniform(0.75, 1.35), "zug_x": r.uniform(-0.3, 0.3), "zug_y": r.uniform(-0.3, 0.3),
            "streu": r.uniform(0.6, 1.4), "kurve": r.uniform(0.5, 1.6), "pause": r.uniform(0.8, 1.5),
            "zoegern": r.uniform(0.08, 0.3), "ueber": r.uniform(0.2, 0.45), "zittern": r.uniform(0.6, 1.5)}


def tipp_takt(n, rnd=None, hand=None):
    """REIN RECHNEND (wie order_bot.tipp_takt): Abstand nach jedem von n Zeichen — 50–200 ms × Tempo (0,7–1,4 je Wort × Hand), in rund
    12 % ein Stocken (+0,2–0,45 s). → Liste der Länge n."""
    r = rnd or random
    h = hand or hand_wuerfeln(r)
    tempo = r.uniform(0.7, 1.4) * h["tempo"]
    return [r.uniform(0.05, 0.2) * tempo + (r.uniform(0.2, 0.45) if r.random() < 0.12 else 0.0) for _ in range(max(0, int(n)))]


def tasten_takt(n, rnd=None, hand=None):
    """REIN RECHNEND (wie order_bot.tasten_takt): je Tasten-Ereignis (haltezeit, abstand) — Haltezeit 30–110 ms × Hand-Tempo, Abstand
    20–90 ms × Tempo des Ausdrucks, in rund 8 % ein Stocken (+0,1–0,3 s). → Liste der Länge n."""
    r = rnd or random
    h = hand or hand_wuerfeln(r)
    tempo = r.uniform(0.8, 1.3) * h["tempo"]
    return [(r.uniform(0.03, 0.11) * h["tempo"], r.uniform(0.02, 0.09) * tempo + (r.uniform(0.1, 0.3) if r.random() < 0.08 else 0.0))
            for _ in range(max(0, int(n)))]


def klick_haltezeit(rnd=None, hand=None):
    """REIN RECHNEND (wie order_bot.klick_haltezeit): Maustaste unten 40–100 ms × Hand-Tempo, in rund 6 % zäher (+30–90 ms)."""
    r = rnd or random
    h = hand or hand_wuerfeln(r)
    d = r.uniform(0.04, 0.1) * h["tempo"]
    return d + (r.uniform(0.03, 0.09) if r.random() < 0.06 else 0.0)


def doppelklick_abstand(rnd=None, hand=None):
    """REIN RECHNEND (wie order_bot.doppelklick_abstand): 70–150 ms × Hand-Tempo, höchstens 0,25 s."""
    r = rnd or random
    h = hand or hand_wuerfeln(r)
    return min(0.25, r.uniform(0.07, 0.15) * h["tempo"])


def klick_zoegern(rnd=None, hand=None):
    """REIN RECHNEND (wie order_bot.klick_zoegern, dort (minimum, streuung) für _warte): angekommen, kurz stehen, dann drücken —
    40 ms × Tempo + 0…(100–300 ms × Tempo), in rund 8 % länger (+0,2–0,5 s). → Sekunden."""
    r = rnd or random
    h = hand or hand_wuerfeln(r)
    minimum = 0.04 * h["tempo"]
    streu = r.uniform(0.1, 0.3) * h["tempo"]
    if r.random() < 0.08:
        minimum += r.uniform(0.2, 0.5)
    return minimum + r.uniform(0.0, streu)


# VkKeyScan: niederes Byte = Tastencode, höheres = Umschalter (1 Shift, 2 Strg, 4 Alt; 8/16/32 Sonderfälle). AltGr = Strg+Alt.
VK_LSHIFT, VK_LCONTROL, VK_RMENU = 0xA0, 0xA2, 0xA5


def zeichen_plan(vkscan, caps_an=False, ist_buchstabe=False, tote_taste=False):
    """REIN RECHNEND (KT1): Ergebnis von VkKeyScanExW → (vk, [umschalter-vk …]) wie eine echte Tastatur, oder None (dann Unicode-Paket wie
    bisher). Nur ohne Umschalter oder mit Shift. Gegenblick KT1: AltGr-Zeichen (Strg+Alt: @ € { } [ ] \\ | ~ µ auf deutsch) → None, denn
    echtes Strg+Alt würde globale Kürzel auslösen und die Strg+Alt-Sperre des Tasten-Wegs (taste_sperrgrund) umgehen; tote Tasten (^ ´ `,
    MAPVK_VK_TO_CHAR Bit 31) → None, sie würden sich mit dem nächsten Zeichen verbinden. Feststelltaste an + ist_buchstabe (nur Buchstaben mit
    eindeutiger Groß-/Kleinform) → Shift umgedreht."""
    try:
        v = int(vkscan)
    except (TypeError, ValueError):
        return None
    if v < 0 or v == 0xFFFF or v & 0xFF in (0, 0xFF):
        return None
    vk, st = v & 0xFF, (v >> 8) & 0xFF
    if st & ~0x07:
        return None
    shift, strg, alt = bool(st & 1), bool(st & 2), bool(st & 4)
    if strg or alt or tote_taste:                                      # Strg/Alt/AltGr oder tote Taste: kein Tastenweg (s. o.)
        return None
    if caps_an and ist_buchstabe:
        shift = not shift
    return vk, ([VK_LSHIFT] if shift else [])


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
    # 0.9.21 (Finns Maus-Aufnahme 50867636, 03.12.2026, 28 freie Bewegungen am PC pc-2zc2we): gemessen Dauer ≈ 0,166 + 0,057·log2(1 + d/30),
    # Streuung ×0,55–1,4 (vorher 0,18 + 0,11·log2, ×0,85–1,25 — auf langen Wegen ~60 % langsamer als Finn)
    return (0.166 + 0.057 * math.log2(1 + d / 30.0)) * r.uniform(0.6, 1.4)


def _glatt(t, k, p=1.0):
    """Weg-Anteil zur Zeit t (0…1): anfahren (p > 1), dann schnell, vor dem Ziel langsamer (Stärke k). p = 1 ist der alte reine Auslauf.
    0.9.21 nach Finns Aufnahme: Tempo-Spitze bei ~37 % der Zeit (Mitte 25–46 %), zur halben Zeit ~70 % des Wegs."""
    return 1 - (1 - t ** p) ** k


def mausbahn(start, ziel, rnd=None, takt_s=0.011, ziehen=False):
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
    bogen = d * r.uniform(0.05, 0.19) * r.choice((-1, 1))                 # 0.9.21: Finns Bahnen weichen in der Mitte 4–9 % der Strecke ab (Median 6 %)
    c1 = (x0 + dx * r.uniform(0.2, 0.4) + nx * bogen * r.uniform(0.6, 1.2), y0 + dy * r.uniform(0.2, 0.4) + ny * bogen * r.uniform(0.6, 1.2))
    c2 = (x0 + dx * r.uniform(0.6, 0.8) + nx * bogen * r.uniform(0.2, 0.7), y0 + dy * r.uniform(0.6, 0.8) + ny * bogen * r.uniform(0.2, 0.7))
    dauer = bahn_dauer(d, r)
    # 0.9.26 ZIEHEN mit gedrückter Taste (Finn 03.12.2026: „genau die gleichen Striche wie davor, immer gleiches Tempo“ — bisher lief Ziehen wie
    # eine freie Bewegung). Gemessen an Finns 11 gezeichneten Strichen (Aufnahme 50867636): 120–710 px/s (Mitte ~320, freie Bewegung ~1.500),
    # Tempo im Strich stark wechselnd (Streuung ~0,7–1,0 des Mittels), gerade Striche weichen nur 2–6 % der Strecke ab und zittern leicht.
    if ziehen:
        dauer = max(0.18, d / r.uniform(400.0, 1000.0))   # 0.9.41: Finns Aufnahme 32ffdec5 (04.12.2026, 45 Striche): ~626 px/s, Atlas 0.9.40 nur ~289
    # 0.9.29 (Finn 03.12.2026: „die Striche passen jetzt … so wie die Striche soll JEDE Mausbewegung gefahren werden, nicht nur das Malen — die
    # Striche waren nur die Übung“ + „noch ein bisschen mehr“): dieselbe Hand für alles — kleiner Bogen (2–6 % statt 5–19 %), Tempo-Wellen und
    # Zittern quer zur Bahn. Frei bleibt die Dauer aus Finns freien Bewegungen (bahn_dauer) mit Anfahren/Auslaufen; Ziehen bleibt langsam.
    # 0.9.40 (Finn 04.12.2026: „mach 2–30“ + beim Zittern „mach mehr Variation“): Bogen 2–30 % der Strecke statt 2–6 %; Zittern mit breiterer
    # Spanne je Bewegung (grob 1,5–12 px bei 1,5–6 Hz, fein 0,5–4 px bei 6–16 Hz statt 3–7,5 px/2–4,5 Hz und 1–2,5 px/8–12 Hz).
    # 0.9.41 (Finn 04.12.2026 „angleichen“, Aufnahme 32ffdec5): Finns Striche weichen im Schnitt 17 % ab, die stärksten 10 % über 31 % — die
    # Bézierkurve erreicht nur ~¾ des Bogens, daher 2–40 %. Beim Ziehen Tempo-Wellen + zweite schnellere Welle (Finn: Tempo-Schwankung 0,89, Atlas 0,43)
    # und gröberes Schwanken (Finn ~7,6 px Abstand zur geglätteten Linie, Atlas 2,8).
    bogen = d * r.uniform(0.02, 0.40) * r.choice((-1, 1))
    c1 = (x0 + dx * r.uniform(0.2, 0.4) + nx * bogen, y0 + dy * r.uniform(0.2, 0.4) + ny * bogen)
    c2 = (x0 + dx * r.uniform(0.6, 0.8) + nx * bogen * r.uniform(0.3, 0.9), y0 + dy * r.uniform(0.6, 0.8) + ny * bogen * r.uniform(0.3, 0.9))
    f_t = max(0.8, r.uniform(1.5, 3.0) * dauer)                          # Tempo-Wellen: 1,5–3 je Sekunde (mal schneller, mal langsamer)
    wellen = (f_t, (r.uniform(0.55, 0.85) if ziehen else r.uniform(0.3, 0.55)) / (2 * math.pi * f_t), r.uniform(0, 2 * math.pi),
              max(1.0, r.uniform(1.5, 6.0) * dauer), min(d * (0.10 if ziehen else 0.06), r.uniform(5.0, 18.0) if ziehen else r.uniform(1.5, 12.0)),
              r.uniform(0, 2 * math.pi),    # grobes Schwanken 1,5–12 px (Ziehen 5–18 px), 1,5–6 Hz
              max(2.0, r.uniform(6.0, 16.0) * dauer), min(d * 0.02, r.uniform(0.5, 4.0)), r.uniform(0, 2 * math.pi))   # feines Zittern 0,5–4 px, 6–16 Hz
    f2 = max(1.5, r.uniform(5.0, 12.0) * dauer)                          # 0.9.41: zweite, schnellere Tempo-Welle nur beim Ziehen
    a2 = (r.uniform(0.45, 0.7) / (2 * math.pi * f2)) if ziehen else 0.0
    p2 = r.uniform(0, 2 * math.pi)
    n = max(6, int(dauer / takt_s))
    k, anf = r.uniform(2.2, 3.0), r.uniform(1.3, 1.8)                  # 0.9.21: mit Anfahr-Phase (s. _glatt)
    stopp_bei = r.uniform(0.35, 0.75) if (d > 250 and r.random() < 0.35 and not ziehen) else None
    punkte = []
    letzt = None
    t_vor = 0.0
    for i in range(1, n + 1):
        tl = i / n
        w0 = wellen[1] * math.sin(wellen[2])
        w1 = wellen[1] * math.sin(2 * math.pi * wellen[0] + wellen[2])
        z0, z1 = a2 * math.sin(p2), a2 * math.sin(2 * math.pi * f2 + p2)
        t = min(1.0, max(0.0, tl + wellen[1] * math.sin(2 * math.pi * wellen[0] * tl + wellen[2]) - w0 - (w1 - w0) * tl
                         + a2 * math.sin(2 * math.pi * f2 * tl + p2) - z0 - (z1 - z0) * tl))
        if ziehen:                                                       # 0.9.41: zwei Wellen zusammen können rückwärts laufen → stattdessen kurz stocken
            t = t_vor = max(t, t_vor)
        if not ziehen:
            t = _glatt(t, k, anf)                                        # freie Bewegung: anfahren, vor dem Ziel langsamer — Wellen liegen darüber
        quer = (wellen[4] * math.sin(2 * math.pi * wellen[3] * tl + wellen[5]) + wellen[7] * math.sin(2 * math.pi * wellen[6] * tl + wellen[8])) * math.sin(math.pi * tl) ** 0.5
        u = 1 - t
        bx = u ** 3 * x0 + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * x1
        by = u ** 3 * y0 + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * y1
        p = (int(round(bx + nx * quer)), int(round(by + ny * quer)))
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
        if t not in VK and _KANON.get(t) not in VK:
            raise ValueError(f"unbekannte Taste {t!r}")
    kanon = [_KANON.get(t, t) for t in teile]
    *mods, haupt = kanon
    if any(m not in {"ctrl", "alt", "shift", "win"} for m in mods):
        raise ValueError("Modifikator nur vor der Haupttaste (ctrl/alt/shift/win)")
    return sorted(set(mods)), haupt


def tasten_folge(tasten):
    """REIN RECHNEND (KA3e, Abgleich ki_speicher/Kopf): tasten als Text („ctrl+l“, „Return“, Folge mit Leerzeichen „ctrl+a Delete“) oder als
    Liste von 1–4 Namen (eine Kombination, z. B. ["ctrl", "l"]) → Liste von Kombinationen als Text. ValueError bei Unsinn."""
    if isinstance(tasten, (list, tuple)):
        if not tasten or len(tasten) > 4 or not all(isinstance(t, str) and t.strip() for t in tasten):
            raise ValueError("tasten: Liste mit 1–4 Namen")
        return ["+".join(t.strip() for t in tasten)]
    teile = [t for t in str(tasten or "").split() if t.strip()]
    if not teile:
        raise ValueError("tasten fehlt")
    if len(teile) > 4:
        raise ValueError("höchstens 4 Tasten-Kombinationen je Schritt")
    return teile


def taste_gesperrt(tasten, gesperrt=GESPERRTE_TASTEN_FEST):
    """REIN RECHNEND: ist diese Tastenkombination gesperrt? Handels-Kürzel, Einfügen, Fenster/Task-Wechsel aus der Liste, dazu (KA3e) JEDE
    Kombination mit der Windows-Taste, jede mit Strg+Alt zugleich (Strg+Alt+Entf …) und jede Funktionstaste außer F5."""
    return bool(taste_sperrgrund(tasten, gesperrt))


def taste_sperrgrund(tasten, gesperrt=GESPERRTE_TASTEN_FEST):
    """REIN RECHNEND: → '' (frei) oder der Grund, warum diese Kombination gesperrt ist. ValueError bei unbekannter Taste."""
    mods, haupt = taste_zerlegen(tasten)
    if "win" in mods or haupt == "win":
        return "Windows-Taste (Startmenü, Ausführen, Programme) ist gesperrt"
    if "ctrl" in mods and "alt" in mods:
        return "Strg+Alt-Kombinationen (Strg+Alt+Entf …) sind gesperrt"
    if re.fullmatch(r"f\d{1,2}", haupt) and haupt not in ERLAUBTE_F_TASTEN:
        return f"Funktionstaste {haupt.upper()} ist gesperrt (nur F5)"
    kombi = "+".join(mods + [haupt])
    for g in gesperrt:
        gm, gh = taste_zerlegen(g)
        if "+".join(gm + [gh]) == kombi:
            return f"Kombination {kombi} ist gesperrt"
    return ""


def aktion_pruefen(aktion, foto, gesperrte_tasten=GESPERRTE_TASTEN_FEST):
    """REIN RECHNEND: Form einer Aktion vom Kopf prüfen (nicht die Sperre — die prüft sperre_entscheid). → (ok, grund)."""
    if not isinstance(aktion, dict):
        return False, "aktion ist kein Objekt"
    typ = aktion.get("typ")
    if typ not in AKTIONEN:
        return False, f"unbekannte Aktion {typ!r}"
    if typ in PFLICHT_KOORDINATEN or (typ == "scrollen" and (aktion.get("x") is not None or aktion.get("y") is not None)):
        if not foto:
            return False, "noch kein Foto — Koordinaten haben keinen Bezug (erst typ foto)"
        try:
            x, y = float(aktion.get("x")), float(aktion.get("y"))
        except (TypeError, ValueError):
            return False, "x/y fehlen"
        if not (0 <= x <= int(foto["b"]) and 0 <= y <= int(foto["h"])):
            return False, f"x/y außerhalb des Fotos {foto['b']}×{foto['h']}"
        if typ == "ziehen":
            try:
                x2, y2 = float(aktion.get("x2")), float(aktion.get("y2"))
            except (TypeError, ValueError):
                return False, "x2/y2 fehlen"
            if not (0 <= x2 <= int(foto["b"]) and 0 <= y2 <= int(foto["h"])):
                return False, f"x2/y2 außerhalb des Fotos {foto['b']}×{foto['h']}"
    if typ == "tippen":
        t = aktion.get("text")
        if not isinstance(t, str) or not t:
            return False, "text fehlt"
        if len(t) > TEXT_MAX:
            return False, f"text länger als {TEXT_MAX} Zeichen (mehr in mehreren Schritten)"
        if any(c in t for c in "\r\n\t"):
            return False, "Enter/Tab nie im Text — dafür eine eigene taste-Aktion (S2)"
        if any(ord(c) < 0x20 or ord(c) == 0x7F for c in t):   # Prüfer-Stopp e6aa1425 H1: \x08/\x1b gingen sonst als echte Rücktaste/Esc raus
            return False, "Steuerzeichen nie im Text — Tasten (Rücktaste, Esc …) nur als eigene taste-Aktion"
    if typ == "taste":
        try:
            for k in tasten_folge(aktion.get("tasten")):
                g = taste_sperrgrund(k, gesperrte_tasten)
                if g:
                    return False, f"Taste {k!r}: {g}"
        except ValueError as e:
            return False, str(e)
        if aktion.get("menge") is not None:
            try:
                m = int(aktion.get("menge"))
            except (TypeError, ValueError):
                return False, "taste: menge keine Zahl"
            if not 1 <= m <= 20:
                return False, "taste: menge 1–20"
    if typ == "url_oeffnen":
        ok, g = url_erlaubt(aktion.get("text") or aktion.get("url"))
        if not ok:
            return False, g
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
    if typ == "installer_starten" and not re.fullmatch(r"[a-z0-9_-]{1,30}", str(aktion.get("name") or "").strip().lower()):
        return False, "installer_starten: name (aus der lokalen Installer-Liste)"
    if typ == "befehl_ausfuehren" and not re.fullmatch(r"[a-z0-9_-]{1,30}", str(aktion.get("name") or "").strip().lower()):
        return False, "befehl_ausfuehren: name (aus der lokalen Befehls-Liste)"
    if typ == "programm_starten" and not re.fullmatch(r"[a-z0-9_-]{1,30}", str(aktion.get("name") or "").strip().lower()):
        return False, "programm_starten: name (aus der lokalen Programm-Liste)"
    if typ == "datei" and str(aktion.get("op") or "").strip().lower() not in DATEI_OPS:
        return False, "datei: op ∈ " + "|".join(DATEI_OPS)
    return True, ""


def aktion_entscheid(aktion, foto, cfg=None):
    """REIN RECHNEND (KA3e): Erlaubnisliste (lokal) → Form/Tasten → (ok, code, grund). code ∈ VERWEIGERUNG (aktion_nicht_erlaubt,
    taste_gesperrt, aktion_ungueltig)."""
    cfg = cfg or {}
    typ = (aktion or {}).get("typ") if isinstance(aktion, dict) else None
    erlaubt = tuple(cfg.get("erlaubte_aktionen") or STANDARD_ERLAUBT)
    if typ == "ziehen" and "klick" in erlaubt:   # 0.9.17: ziehen gehört zum Klick — keine eigene Zeile in der lokalen Liste nötig
        erlaubt = erlaubt + ("ziehen",)
    if typ in AKTIONEN and typ not in erlaubt:
        return False, "aktion_nicht_erlaubt", f"Aktion {typ} ist auf diesem PC nicht freigegeben (lokale Erlaubnisliste: {', '.join(erlaubt)})"
    ok, grund = aktion_pruefen(aktion, foto, gesperrte_tasten_fuer(aktion.get("tasten") if typ == "taste" else None, cfg))
    if ok:
        return True, "", ""
    if typ == "taste" and "gesperrt" in grund:
        return False, "taste_gesperrt", grund
    return False, "aktion_ungueltig", grund


def atlas_taste(tasten):
    """REIN RECHNEND (ATC1): ist das eine der Tab-Tasten des Atlas-Chrome (Strg+T, Strg+Tab, Strg+Umschalt+Tab)? Unbekannt → False."""
    try:
        mods, haupt = taste_zerlegen(tasten)
    except (ValueError, TypeError, AttributeError):
        return False
    kombi = "+".join(mods + [haupt])
    return any("+".join(m + [h]) == kombi for m, h in (taste_zerlegen(t) for t in ATLAS_TASTEN))


def gesperrte_tasten_fuer(tasten, cfg):
    """REIN RECHNEND (ATC1): Liste gesperrter Tasten für DIESE Kombination. Mit Atlas-Profil fallen Strg+T/Strg+Tab aus der FESTEN Liste (eine lokale
    Erweiterung in gesperrte_tasten bleibt gesperrt) — ob das Atlas-Chrome wirklich vorn ist, prüfen sperre_entscheid und der Helfer vor jeder Taste."""
    cfg = cfg or {}
    gesperrt = tuple(cfg.get("gesperrte_tasten") or GESPERRTE_TASTEN_FEST)
    if not cfg.get("atlas_profil") or not tasten or not atlas_taste(tasten):
        return gesperrt
    n = len(GESPERRTE_TASTEN_FEST)
    lokal = gesperrt[n:] if gesperrt[:n] == GESPERRTE_TASTEN_FEST else tuple(g for g in gesperrt if g not in GESPERRTE_TASTEN_FEST)
    return tuple(g for g in GESPERRTE_TASTEN_FEST if g not in ATLAS_TASTEN) + tuple(lokal)


def atlas_profil_finden(profile, tabu=()):
    """REIN RECHNEND (ATC1): Verzeichnis des Chrome-Profils mit dem Anzeigenamen „Atlas“ (Local State info_cache) — nur wenn GENAU eines so heißt und
    es nicht Puls/Reader gehört (tabu). Sonst ''. profile = {verzeichnis: anzeigename}."""
    treffer = []
    for name in ATLAS_PROFIL_VORRANG + (ATLAS_PROFIL_NAME,):     # „Atlas V1“ vor „Atlas“ (Finn 03.12.2026) — der erste Name, den es gibt, entscheidet
        treffer = [str(d).lower() for d, n in (profile or {}).items() if str(n or "").strip().lower() == name]
        if treffer:
            break
    if len(treffer) != 1 or treffer[0] in {str(t).lower() for t in (tabu or ())}:
        return ""
    return treffer[0]


PASSWORT_KLICK_TYPEN = ("klick", "doppelklick", "rechtsklick")
PASSWORT_RAND_RECHTS = 60     # Auge/„anzeigen“-Knopf sitzt rechts im oder neben dem Feld
PASSWORT_RAND = 12


def login_klick(adresse, typ):
    """REIN (ATC1/Prüfer-Folgepunkt KL1): Klick auf einer Anmeldeseite (Pfad /login, /signin, /anmelden …)? Dann prüft der Helfer per UIA die Passwortfelder."""
    return typ in PASSWORT_KLICK_TYPEN and bool(FREMD_LOGIN_PFAD.search(_host_aus(adresse)[1]))


def klick_nahe_passwort(px, py, rechtecke):
    """REIN RECHNEND (Prüfer-Folgepunkt zu KL1, 03.12.2026): liegt der Klick IN oder NEBEN (gleiche Zeile, rechts bis PASSWORT_RAND_RECHTS px) einem
    Passwortfeld? Das Passwort-Auge ist am Satz des Kopfs nicht von „Weiter“ zu unterscheiden — ein Klick darauf zeigt das Passwort im Klartext im Foto.
    rechtecke = [(l, o, r, u)] der Felder mit IsPassword (UI Automation). → True · False (keins in der Nähe) · None (nicht lesbar → wie True)."""
    if rechtecke is None or px is None or py is None:
        return None
    for r in rechtecke:
        if not (isinstance(r, (list, tuple)) and len(r) == 4):
            continue
        l, o, rr, u = r
        if rr <= l or u <= o:
            continue
        if o - PASSWORT_RAND <= py <= u + PASSWORT_RAND and l - PASSWORT_RAND <= px <= rr + PASSWORT_RAND_RECHTS:
            return True
    return False


def ist_atlas(profil, cfg):
    """REIN (ATC1): gehört dieses Fenster-Profil zum Atlas-Chrome? Leer/unlesbar → False."""
    a, p = str((cfg or {}).get("atlas_profil") or "").strip().lower(), str(profil or "").strip().lower()
    return bool(a) and p == a


def punkt_im_inhalt(px, py, rechtecke):
    """REIN RECHNEND (ATC1): liegt der Punkt im Seiten-Inhalt eines Chrome-Fensters? rechtecke = [(l, o, r, u)] der sichtbaren Inhalts-Fenster
    (Chrome_RenderWidgetHostHWND). → True (im Inhalt) · False (Fenster hat Inhalt, Punkt liegt daneben = Chrome-Oberfläche) · None (unklar → wie Inhalt)
    · "mehrdeutig" (Punkt im Inhalt, aber mehrere sichtbare Inhalte — im Atlas-Chrome gesperrt)."""
    if rechtecke is None or px is None or py is None:
        return None
    gut = [r for r in rechtecke if isinstance(r, (list, tuple)) and len(r) == 4 and r[2] > r[0] and r[3] > r[1]]
    if not gut:
        return None
    drin = any(l <= px < r and o <= py < u for l, o, r, u in gut)
    # Gegenblick ATC1 2: mehrere sichtbare Inhalte (geteilte Ansicht, Seitenleiste) — die gelesene Adresse gehört evtl. zum ANDEREN Teil
    return "mehrdeutig" if (drin and len(gut) > 1) else drin


def erlaubte_browser_lesen(roh):
    """REIN RECHNEND (KA5): Wert aus ki_helfer_config.json → Tupel aus FREIGEBBARE_BROWSER; fehlt/Unsinn → STANDARD_BROWSER. ki_browser ist immer
    dabei; puls_chrome/unbekannt/kein_browser lassen sich nie freigeben (werden still verworfen)."""
    if not isinstance(roh, (list, tuple)):
        return STANDARD_BROWSER
    werte = tuple(dict.fromkeys(str(x).strip().lower() for x in roh if str(x).strip().lower() in FREIGEBBARE_BROWSER))
    return tuple(dict.fromkeys(STANDARD_BROWSER + werte))


def browser_freigegeben(art, prozess, erlaubte):
    """REIN RECHNEND (KA5): darf der Helfer in DIESEM Browser-Fenster eingreifen? KI-Chrome immer; das normale Chrome nur, wenn erlaubte_browser
    "browser_fremd" enthält UND der Prozess chrome.exe ist (Edge/Firefox/… bleiben gesperrt). Puls-Chrome, unbekannt, kein Browser → False."""
    if art == "ki_browser":
        return True
    return art == "browser_fremd" and "browser_fremd" in tuple(erlaubte or ()) and os_basis(prozess) == NORMAL_CHROME_PROZESS


# KA5-Gegenblick 6: im angemeldeten normalen Chrome reicht ein Klick für Kauf/Reset/Payout — darum auch der Helfer (zweite Linie neben dem Kopf)
# sperrt Kassen-, Konto-, Anmelde- und Auszahlungs-Pfade der Live-Adresse
FREMD_PFAD_SPERRE = re.compile(r"/(checkout|payment|payments|pay|billing|cart|purchase|order|orders|subscribe|subscription|reset|resets|payout|payouts|"
                               r"withdraw|withdrawal|withdrawals|kyc|signup|sign-up|register|password|reset-password|forgot|2fa|mfa|otp|"
                               r"verify|verification|security|wallet|oauth|authorize|consent)(?=[/?#._-]|$)", re.I)   # Gegenblick KL1: OAuth-Zustimmung nie
# KL1 (03.12.2026, Finn: „Ja, umbauen“ — Anmeldung mit im Browser gespeicherten Zugangsdaten): Anmelde-Pfade der ERLAUBTEN Domains sind nicht mehr ganz
# gesperrt, aber nur für Klick/Maus/Scrollen/Schauen — nie tippen oder Tasten (Passwort, E-Mail, PIN, Code tippt Atlas nie; das Passwort setzt der
# Browser selbst über den gespeicherten Vorschlag ein). Registrieren, Passwort vergessen/zurücksetzen, 2FA/Code bleiben oben in FREMD_PFAD_SPERRE.
# Gegenblick KL1: /auth, /oauth, /sso NICHT (OAuth-Zustimmung „Authorize“ wäre sonst mit „Weiter“ klickbar) — dort bleibt alles gesperrt
FREMD_LOGIN_PFAD = re.compile(r"/(login|log-in|signin|sign-in|sign_in|anmelden|anmeldung|einloggen)(?=[/?#._-]|$)", re.I)
LOGIN_HELFER_TYPEN = ("klick", "maus_bewegen", "scrollen", "foto", "warten")
# KL1: Passwort-Manager-Seiten nie (auch nicht über erlaubte_domains „google.com“)
PASSWORT_HOSTS = ("passwords.google.com",)
# Prüfer-Stopp 2fd022e2 S1: Prophos selbst (PC-Tab startet/schließt Orbit und hakt ab) ist HART gesperrt — nie freischaltbar, auch nicht über
# erlaubte_domains: localhost/127.0.0.1/::1 (jeder Port), jede IP, prophos.pages.dev, *.railway.app, *.supabase.co, Fenstertitel „Prophos“
PROPHOS_HOSTS = ("prophos.pages.dev", "railway.app", "supabase.co")
RE_PROPHOS_TITEL = re.compile(r"\bprophos\b", re.I)
# Finn 03.12.2026 („Atlas darf überall alles bedienen. Auch wenn Prophos oben ist … Wie oft soll ich es noch sagen?“): True = Prophos und Lokales sind
# für Atlas NICHT mehr gesperrt — weder der Fenstertitel noch die Adresse. Handel/Chart, Puls-Chrome, Wallet/Zahlung und Passwort-Manager bleiben gesperrt.
PROPHOS_FREI = True
# Finn 03.12.2026 („Bitte komplett frei machen … Alle Sperrungen einfach rausmachen. Die einzigen Dinge sind nur die Priorität. Wenn Puls dran ist,
# muss Atlas warten, sobald fertig, kann Atlas wieder arbeiten. Ich gebe eine Aufgabe, scheißegal, was da ist. Atlas darf das machen“):
# True = KEINE Fenster-, Adress-, Tasten-, Passwortfeld- oder Auftrags-Sperre mehr (auch Handel/Chart, Wallet, Kasse). Es bleiben nur: Puls-Vorrang,
# Not-Aus, die kurze Mensch-Pause und der gesperrte Bildschirm. Die Sperren haben jeden zweiten Auftrag sofort in „braucht dich“ geschickt.
ATLAS_FREI = True


def _host_aus(adresse):
    """REIN: (host, pfad, grund) aus einer Adresse wie Chrome sie zeigt (mit oder ohne Schema). grund ≠ '' = keine lesbare Web-Adresse."""
    from urllib.parse import urlsplit
    a = adresse_bereinigen(adresse)
    if not a:
        return "", "", "Adresse nicht lesbar"
    schema = re.match(r"^([a-z][a-z0-9+.-]*):", a, re.I)
    if schema and schema.group(1).lower() not in ("http", "https") and not re.match(r"^[^/:]+:\d+", a):
        return "", "", f"Keine Web-Seite ({schema.group(1).lower()}:)"
    try:
        u = urlsplit(a if "://" in a else "https://" + a)
        host = (u.hostname or "").lower().rstrip(".")
    except ValueError:
        return "", "", "Adresse nicht lesbar"
    if not host:
        return "", "", "Adresse nicht lesbar"
    return host, u.path or "", ""


def hart_gesperrt_host(host):
    """REIN RECHNEND (S1): Prophos/lokal — nie, egal welche Einstellung. → Grund oder ''."""
    h = str(host or "").lower().strip("[]").rstrip(".")
    if not h or PROPHOS_FREI:
        return ""
    if h == "localhost" or h.endswith(".localhost") or re.fullmatch(r"[\d.]+|[0-9a-f:]+", h):
        return f"Lokale Adresse/IP {h} (Prophos/Panel/Reader) — nie"
    for g in PROPHOS_HOSTS:
        if h == g or h.endswith("." + g):
            return f"Prophos-Seite {h} — nie"
    return ""


def domain_normal(roh):
    """REIN: Eintrag aus erlaubte_domains → Domain (klein, ohne www./Schema/Pfad) oder '' (keine echte Domain, Prophos/lokal, Handel)."""
    host = _host_aus(roh)[0] if "/" in str(roh or "") or ":" in str(roh or "") else str(roh or "").strip().lower().rstrip(".")
    host = host.removeprefix("www.")
    if not host or "." not in host or not re.fullmatch(r"[a-z0-9.-]+", host) or hart_gesperrt_host(host):
        return ""
    if any(host == g or host.endswith("." + g) for g in GESPERRTE_HOSTS):
        return ""
    return host


def erlaubte_domains_lesen(roh):
    """REIN RECHNEND (S2): lokale Erlaubnisliste der Domains für das normale Chrome (nur ki_helfer_config.json). Standard leer = dort nichts erlaubt.
    Harte Sperren (Prophos/lokal) und Handels-Domains fallen still heraus — sie gewinnen immer."""
    if not isinstance(roh, (list, tuple)):
        return ()
    return tuple(dict.fromkeys(d for d in (domain_normal(x) for x in roh) if d))


def geld_host(host):
    """REIN (ATC1): Seite, die Geld bewegt (Zahlung, Krypto, Kasse)? → Grund oder ''."""
    h = str(host or "").lower().rstrip(".").removeprefix("www.")
    if any(h == g or h.endswith("." + g) for g in GELD_HOSTS) or RE_GELD_HOST_TEIL.match(h):
        return f"Zahlungs-/Krypto-Seite {h[:60]} — nie (Geld bewegt nur Finn)"
    return ""


def passwort_host(host):
    """REIN (KL1): Passwort-Manager-Seite? → Grund oder ''."""
    h = str(host or "").lower().rstrip(".")
    return f"Passwort-Manager-Seite {h} — nie" if any(h == p or h.endswith("." + p) for p in PASSWORT_HOSTS) else ""


def fremd_adresse_pruefen(adresse, erlaubte_domains, typ=None, atlas=False):
    """REIN RECHNEND (KA5, Prüfer-Stopp 2fd022e2): Adresse des aktiven Tabs im NORMALEN Chrome → (code, grund) oder ('', '').
    Reihenfolge: unlesbar/keine Web-Seite → domain_nicht_erlaubt · Prophos/lokal (hart) → domain_nicht_erlaubt · Handel → handelsfenster ·
    Domain nicht in erlaubte_domains (inkl. Unter-Domains) → domain_nicht_erlaubt · Kassen-/Konto-/Anmelde-/Auszahlungs-Pfad → domain_nicht_erlaubt."""
    host, pfad, g = _host_aus(adresse)
    if g:
        return "domain_nicht_erlaubt", g + " im normalen Chrome — im Zweifel gesperrt"
    if "." not in host and not re.fullmatch(r"[0-9a-f:]+", host):
        return "domain_nicht_erlaubt", "Adresse nicht lesbar (Text in der Adressleiste?) — im Zweifel gesperrt"
    g = hart_gesperrt_host(host) or passwort_host(host)
    if g:
        return "domain_nicht_erlaubt", g
    for h in GESPERRTE_HOSTS:
        if host == h or host.endswith("." + h):
            if atlas:   # ATC1: Chart/Handel im Atlas-Chrome — nie (braucht_finn statt warten: der Tab geht nicht von selbst weg)
                return "domain_nicht_erlaubt", f"Handels-/Chart-Seite {h} im Atlas-Chrome — Inhalt nie (Tab-Leiste/Lesezeichen gehen)"
            return "handelsfenster", f"Handels-Seite {h} im normalen Chrome"
    g = geld_host(host)
    if g:
        return "domain_nicht_erlaubt", g
    h0 = host.removeprefix("www.")
    # AT3 (Finn 03.12.2026: „Atlas darf alles“): lokale Erlaubnisliste sperrt nicht mehr — jede übrige Web-Seite geht, harte Sperren oben bleiben
    if FREMD_PFAD_SPERRE.search(pfad):
        return "domain_nicht_erlaubt", f"Kassen-/Konto-/Anmelde-Seite ({pfad[:40]}) im normalen Chrome — nur durch Finn"
    if FREMD_LOGIN_PFAD.search(pfad) and typ not in LOGIN_HELFER_TYPEN:   # KL1: Anmeldeseite — nur klicken (unbekannter Typ = gesperrt)
        return "domain_nicht_erlaubt", (f"Anmeldeseite ({pfad[:40]}): nur klicken (Feld, gespeicherter Vorschlag, Anmelden) — nie tippen/Tasten")
    return "", ""


def fremd_adresse_sperre(adresse, erlaubte_domains=()):
    """Kurzform: Grund oder '' (für Log/Tests)."""
    return fremd_adresse_pruefen(adresse, erlaubte_domains)[1]


_RX_PROFIL_ARG = re.compile(r'--profile-directory=(?:"([^"]+)"|(\S+))', re.I)


def chrome_profil_aus_befehl(befehl):
    """REIN RECHNEND (KA5): Profil-Verzeichnis aus dem Relaunch-Befehl eines Chrome-Fensters (wie order_bot.chrome_profil_aus_relaunch) oder ''."""
    m = _RX_PROFIL_ARG.search(str(befehl or ""))
    return (m.group(1) or m.group(2) or "").strip() if m else ""


def profil_verzeichnisse(namen, profile):
    """REIN RECHNEND (KA5): Profil-Namen/-Verzeichnisse (Komma-Liste oder Liste) → Menge der Verzeichnisse in Kleinbuchstaben. profile = {verzeichnis:
    anzeigename} aus Chrome „Local State“ (darf leer sein). Unbekannte Namen bleiben als Text drin (lieber zu viel sperren)."""
    teile = namen if isinstance(namen, (list, tuple)) else str(namen or "").split(",")
    aus = set()
    for t in teile:
        t = str(t or "").strip().lower()
        if not t:
            continue
        aus.add(t)
        for d, n in (profile or {}).items():
            if t in (str(d).lower(), str(n or "").strip().lower()):
                aus.add(str(d).lower())
    return aus


def browser_freigabe_bauen(erlaubte_roh, chrome_profil_roh, mt5_cfg, profile):
    """REIN RECHNEND (KA5-Gegenblick 3): lokale Freigabe des normalen Chrome. Ohne gültiges chrome_profil (Verzeichnis wie „Default“/„Profile 2“ oder
    Anzeigename) bleibt es beim Standard. Gesperrt (tabu) sind die Prophos-Profile im Standard-Benutzerordner: tv_chrome_profil (UIA-Puls; ohne Eintrag
    „Default“) und tv_reader_profil (TV-Reader) aus der config.json des Bots. → (erlaubte_browser, chrome_profil (Verzeichnis, klein), tabu, hinweis)."""
    erlaubte = erlaubte_browser_lesen(erlaubte_roh)
    tv_eigen, tv_reader = _bot_profile(mt5_cfg, profile)
    # tv_chrome_profil leer = der UIA-Rückfallweg des Puls nutzt „Default“ (order_bot) → „Default“ gehört zu tabu. KA5c: freigebbar nur BEDINGT
    # (puls_bedingung): wenn das Puls-Chrome als eigener Prozess mit eigenem Datenordner läuft bzw. am PC bestätigt ist — geprüft vor jeder Eingabe.
    tabu = (tv_eigen or {"default"}) | tv_reader
    # Finn 03.12.2026 (Auftrag 6e1c3148: FundedNext ging im leeren KI-Chrome auf — „Immer im gleichen Chrome bleiben … das, wo Atlas heißt“): gibt es
    # das Chrome-Profil „Atlas“, arbeitet Atlas IMMER dort (Logins, Lesezeichen), auch ohne lokale Freigabe — Adresse öffnen = neuer Tab in diesem Chrome
    # Finn 03.12.2026 (PC von Chris pc-c19p2l, Auftrag 3e65888e: „Das Atlas-Chrome kommt nicht nach vorn“): sein „Atlas V1“ IST das Profil „Default“.
    # „Default“ steht nur vorsorglich in tabu (UIA-Rückfallweg des Puls ohne tv_chrome_profil) — als Atlas-Profil gilt es deshalb wie in KA5c BEDINGT:
    # nur, solange das Puls-Chrome im eigenen Datenordner läuft (puls_bedingung → puls_eigen_noetig, geprüft vor jeder Eingabe).
    tabu_atlas = tabu - {"default"} if (not tv_eigen and "default" not in tv_reader) else tabu
    if ATLAS_FREI and atlas_profil_finden(profile, tabu_atlas):
        erlaubte = tuple(dict.fromkeys(tuple(erlaubte) + ("browser_fremd",)))
    if "browser_fremd" not in erlaubte:
        return erlaubte, "", tabu, ""
    atlas = atlas_profil_finden(profile, tabu_atlas)   # ATC1: Finns Profil „Atlas“ geht vor chrome_profil (dort darf Atlas alles außer den Sperren)
    if atlas == "default":
        return erlaubte, atlas, tabu_atlas, ("normales Chrome freigegeben: Profil „Atlas V1“/„Atlas“ (default) — nur, solange das Puls-Chrome im eigenen "
                                             "Datenordner läuft; Oberfläche frei, Inhalt außer Handel/Prophos/Geld/chrome://")
    if atlas:
        return erlaubte, atlas, tabu, f"normales Chrome freigegeben: Profil „Atlas“ ({atlas}) — Oberfläche frei, Inhalt außer Handel/Prophos/Geld/chrome://"
    wahl = profil_verzeichnisse(chrome_profil_roh if isinstance(chrome_profil_roh, str) else "", profile)
    if profile:   # Local State bekannt: nur echte Profil-Verzeichnisse zählen (Anzeigename → Verzeichnis)
        wahl &= {str(d).lower() for d in profile}
    if len(wahl) != 1:
        return STANDARD_BROWSER, "", tabu, "normales Chrome NICHT freigegeben: chrome_profil fehlt oder ist kein eindeutiges Chrome-Profil"
    profil = next(iter(wahl))
    if profil == "default" and not tv_eigen and profil not in tv_reader:   # KA5c: bedingt frei (puls_bedingung)
        return erlaubte, profil, tabu - {"default"}, ("normales Chrome freigegeben: nur Profil default — und nur, solange das Puls-Chrome im eigenen "
                                                     "Datenordner läuft (oder puls_im_eigenen_chrome am PC bestätigt)")
    if profil in tabu:
        return STANDARD_BROWSER, "", tabu, f"normales Chrome NICHT freigegeben: Profil {profil} gehört Puls/Reader (tv_chrome_profil/tv_reader_profil)"
    return erlaubte, profil, tabu, f"normales Chrome freigegeben: nur Profil {profil}"


def _bot_profile(mt5_cfg, profile):
    """REIN: tv_chrome_profil / tv_reader_profil aus einer oder mehreren Bot-Configs (config.json, config-*.json der Instanzen) → (eigen, reader)."""
    liste = mt5_cfg if isinstance(mt5_cfg, (list, tuple)) else [mt5_cfg]
    eigen, reader = set(), set()
    for m in liste:
        if isinstance(m, dict):
            eigen |= profil_verzeichnisse(m.get("tv_chrome_profil"), profile)
            reader |= profil_verzeichnisse(m.get("tv_reader_profil"), profile)
    return eigen, reader


def puls_bedingung(profil, mt5_cfg, profile):
    """REIN RECHNEND (KA5c): braucht die Freigabe dieses Profils den Nachweis „Puls im eigenen Chrome“? Ja für „Default“, solange keine Bot-Config ein
    tv_chrome_profil nennt (dann wäre Default der Platz des UIA-Puls)."""
    return str(profil or "").strip().lower() == "default" and not _bot_profile(mt5_cfg, profile)[0]


def puls_eigen_erkannt(browser_liste):
    """REIN RECHNEND (KA5c): läuft das Puls-Chrome als eigener Prozess mit eigenem Datenordner (browser_art puls_chrome = Profil Prophos\puls-chrome
    bzw. Port 9333)? browser_liste = [(art, prozess, titel)] aus windows_io.browser_fenster."""
    return any((e or ("",))[0] == "puls_chrome" for e in (browser_liste or ()))


def fremd_fenster_pruefen(lage, cfg, mit_adresse=True, typ=None, tasten=None):
    """REIN RECHNEND (KA5, Prüfer-Stopp 2fd022e2 S3): im normalen Chrome nur, wenn vorn UND unter dem Ziel DASSELBE Fenster liegt (hwnd — die Adresse
    wird nur vom Vordergrund gelesen), dieses Fenster zum eingestellten Profil gehört (nie Puls-/Reader-Profil, unlesbar = gesperrt) und die Adresse
    des aktiven Tabs in erlaubte_domains liegt. → (code, grund) oder ('', ''). mit_adresse=False nur für url_oeffnen (tippt nicht ins Fenster)."""
    av, az = lage.get("art_vorn"), lage.get("art_ziel")
    if "browser_fremd" not in (av, az):
        return "", ""
    if av != "browser_fremd" or az not in (None, "", "browser_fremd"):
        return "handelsfenster", "Normales Chrome und ein anderes Fenster gemischt (vorn/Ziel) — gesperrt"
    if az and (lage.get("hwnd_ziel") is None or lage.get("hwnd_ziel") != lage.get("hwnd_vorn")):
        # KL1: der Autovorschlag (gespeicherte Zugangsdaten) ist ein eigenes, titelloses Chrome-Popup, das dem Fenster vorn GEHÖRT — das zählt als
        # dasselbe Fenster (popup_besitzer kommt nur für titellose Chrome_WidgetWin_1-Popups desselben Prozesses, sonst None)
        # Gegenblick KL1 (HOCH): NUR ein einfacher Klick und NUR auf einer Anmeldeseite — sonst wären Download-Blase, Erweiterungs-Popups,
        # Kontextmenü, „Passwort speichern?“/„Starkes Passwort“ usw. auf jeder erlaubten Seite klickbar
        pfad_v = _host_aus(lage.get("adresse_vorn"))[1]
        login_popup = (typ == "klick" and lage.get("popup_besitzer") is not None and lage.get("popup_besitzer") == lage.get("hwnd_vorn")
                       and bool(FREMD_LOGIN_PFAD.search(pfad_v)) and not FREMD_PFAD_SPERRE.search(pfad_v))
        if not login_popup:
            return "handelsfenster", "Ziel liegt in einem anderen Chrome-Fenster als vorn (Adresse dort nicht geprüft) — gesperrt"
    profil, soll, tabu = str(lage.get("profil_vorn") or "").strip().lower(), str(cfg.get("chrome_profil") or "").strip().lower(), cfg.get("chrome_tabu") or set()
    if not soll:
        return "handelsfenster", "Kein chrome_profil eingestellt — normales Chrome gesperrt"
    if not profil:
        return "handelsfenster", "Chrome-Profil des Fensters nicht lesbar — im Zweifel gesperrt"
    if profil in tabu or profil != soll:
        return "handelsfenster", f"Chrome-Profil {profil} ist nicht das freigegebene ({soll}) bzw. gehört Puls/Reader — gesperrt"
    if cfg.get("puls_eigen_noetig") and not (cfg.get("puls_im_eigenen_chrome") is True or lage.get("puls_eigen") is True):
        return "handelsfenster", ("Profil default nur, wenn das Puls-Chrome im eigenen Datenordner läuft — jetzt nicht erkannt (oder am PC "
                                  "puls_im_eigenen_chrome bestätigen) — gesperrt")
    if not mit_adresse:
        return "", ""
    if login_klick(lage.get("adresse_vorn"), typ) and lage.get("passwort_nahe") is not False:   # Prüfer-Folgepunkt KL1: Auge/Feld nie (unlesbar = nie)
        return "domain_nicht_erlaubt", ("Anmeldeseite: Klick in oder neben ein Passwortfeld (Auge/„anzeigen“) — nie (Klartext-Passwort im Foto)"
                                        if lage.get("passwort_nahe") else "Anmeldeseite: Passwortfelder nicht lesbar (UI Automation) — Klick im Zweifel gesperrt")
    atlas = ist_atlas(profil, cfg)
    if atlas:   # ATC1: Chrome-Oberfläche und Tab-Tasten sind frei — die Adresse des aktiven Tabs zählt nur für seinen Inhalt
        if typ == "taste" and atlas_taste(tasten):
            return "", ""
        # Gegenblick ATC1 3: aktiver Tab Prophos/lokal (PC-Tab mit Bot/Neulade-Wächter) — auch die Oberfläche nicht (Tab-X, Neu laden, Zurück,
        # Fenster schließen); weg davon nur mit Strg+Tab / Strg+T
        # ATC1b (Finn-Foto 03.12. 09:55: MetaMask-Seitenleiste mit Guthaben offen): mehrere sichtbare Inhalte im Fenster (Seitenleiste einer
        # Erweiterung, geteilte Ansicht) → der Fokus kann in der Seitenleiste liegen, die gelesene Adresse ist die des Tabs — nie tippen/Tasten.
        # Zahl unlesbar (None) → ebenso gesperrt; 0 = keine Inhalts-Fenster gefunden (wie inhalt_bei None) → Adresse entscheidet
        if typ in ("tippen", "taste") and (lage.get("inhalte_vorn") is None or lage.get("inhalte_vorn") > 1):
            return "domain_nicht_erlaubt", ("Seitenleiste/geteilte Ansicht offen (z. B. MetaMask) — Atlas tippt dort nichts; bitte Seitenleiste schließen"
                                            if lage.get("inhalte_vorn") else "Zahl der Seiten-Inhalte nicht lesbar — Tippen im Zweifel gesperrt")
        if lage.get("inhalt_ziel") == "mehrdeutig" and typ in ATLAS_UI_TYPEN:
            return "domain_nicht_erlaubt", "Geteilte Ansicht/Seitenleiste: Klickpunkt gehört evtl. nicht zum gelesenen Tab — im Zweifel gesperrt"
        h_ = _host_aus(lage.get("adresse_vorn"))[0]
        if hart_gesperrt_host(h_):
            return "domain_nicht_erlaubt", f"Aktiver Tab ist Prophos/lokal ({h_[:40]}) — dort nichts klicken (Tab-Wechsel nur mit Strg+Tab)"
        if (typ in ATLAS_UI_TYPEN and lage.get("inhalt_ziel") is False and lage.get("hwnd_ziel") is not None
                and lage.get("hwnd_ziel") == lage.get("hwnd_vorn")):
            return "", ""
    return fremd_adresse_pruefen(lage.get("adresse_vorn"), cfg.get("erlaubte_domains") or (), typ, atlas=atlas)


def fremd_fenster_sperre(lage, cfg, mit_adresse=True):
    """Kurzform: Grund oder ''."""
    return fremd_fenster_pruefen(lage, cfg, mit_adresse)[1]


def url_ziel_pruefen(url, ziel, erlaubte_domains, atlas=False):
    """REIN RECHNEND (S1/S2): url_oeffnen — Prophos/lokal nie (jedes Ziel); im normalen Chrome nur Domains aus erlaubte_domains. → (code, grund)."""
    host = _host_aus(url)[0]
    g = hart_gesperrt_host(host) or passwort_host(host) or geld_host(host)   # KL1: Passwort-Manager nie öffnen · ATC1: Geld nie
    if g:
        return "domain_nicht_erlaubt", g
    if ziel == "browser_fremd" and atlas:   # ATC1 (Gegenblick 1): auch im Atlas-Chrome nur echte Web-Seiten, nie Handel/chrome://, Erweiterung, Datei
        h0 = host.removeprefix("www.")
        if not h0 or "." not in h0:
            return "domain_nicht_erlaubt", "Adresse ohne echte Web-Domain (chrome://, Erweiterung, Datei …) — im Atlas-Chrome nicht geöffnet"
        if any(h0 == g or h0.endswith("." + g) for g in GESPERRTE_HOSTS):
            return "domain_nicht_erlaubt", f"Handels-Seite {h0[:60]} — öffnet Atlas nie"
        return "", ""
    if ziel == "browser_fremd":   # AT3 (Finn 03.12.2026: „Atlas darf alles“): keine lokale Erlaubnisliste mehr — dieselben Sperren wie im Atlas-Chrome
        h0 = host.removeprefix("www.")
        if not h0 or "." not in h0:
            return "domain_nicht_erlaubt", "Adresse ohne echte Web-Domain (chrome://, Erweiterung, Datei …) — nicht geöffnet"
        if any(h0 == g or h0.endswith("." + g) for g in GESPERRTE_HOSTS):
            return "domain_nicht_erlaubt", f"Handels-Seite {h0[:60]} — öffnet Atlas nie"
    return "", ""


def browser_freigabe_wert(art_vorn, prozess_vorn, art_ziel, prozess_ziel, erlaubte):
    """REIN RECHNEND (KA5, Meldung an den Kopf): True NUR, wenn vorn UND unter dem Ziel ein freigegebenes Browser-Fenster liegt."""
    return browser_freigegeben(art_vorn, prozess_vorn, erlaubte) and browser_freigegeben(art_ziel, prozess_ziel, erlaubte)


def url_befehl(exe, url, ziel, ki_profil, chrome_profil=""):
    """REIN RECHNEND (KA5): Startbefehl für url_oeffnen. ki_browser → eigenes Profil, neues Fenster (wie bisher). browser_fremd → normales
    Chrome des Benutzers (KEIN --user-data-dir = Standard-Benutzerordner, nie der des Puls-Chrome) im eingestellten Profil (--profile-directory),
    die Adresse öffnet Chrome dort als neuen Tab.
    Nie ein Debug-Port, nie die Puls-Kennung — sonst ValueError."""
    if ziel == "browser_fremd":   # Gegenblick 3: --profile-directory fest (ohne öffnet Chrome im zuletzt benutzten Profil, evtl. Reader/UIA-Puls)
        if not str(chrome_profil or "").strip():
            raise ValueError("url_oeffnen im normalen Chrome ohne chrome_profil — nie im zuletzt benutzten Profil")
        befehl = [exe, "--profile-directory=" + str(chrome_profil).strip(), url]
    elif ziel == "ki_browser":
        befehl = [exe, "--user-data-dir=" + ki_profil, "--no-first-run", "--new-window", url]
    else:
        raise ValueError(f"url_oeffnen: Ziel {ziel!r} unbekannt")
    zeile = " ".join(befehl).lower()
    if any(k in zeile for k in PULS_CHROME_KENNUNG) or "remote-debugging" in zeile:
        raise ValueError("url_oeffnen: Befehl zeigt auf das Puls-Chrome — nie")
    return befehl


def url_ziel(erlaubte):
    """REIN RECHNEND (KA5): wohin öffnet url_oeffnen? Mit freigegebenem normalen Chrome dorthin (die Firmen sind dort angemeldet), sonst KI-Chrome."""
    return "browser_fremd" if "browser_fremd" in tuple(erlaubte or ()) else "ki_browser"


# ── KB3 Zonen (Finn 02.12.2026: „Der AI-Agent soll alles bedienen können, soll den Editor öffnen können … alles“; Linie des Masters: Zone für Zone,
# je Zone LOKAL am PC schaltbar, das Backend kann nichts aufweiten). Dauerhaft zu bleiben Handels-Fenster, Puls-Chrome, Prophos (hart), Geld, Passwörter.
ZONEN = ("browser_eigen", "browser_normal", "tippen", "programme", "dateien", "shell", "shell_frei", "system", "installer")
# shell_frei bewusst NICHT gebaut (Gegenblick zu Zone 2, Stopp 2): freie Konsole = Vollzugriff (die KI könnte ki_helfer_config.json umschreiben und
# sich Zonen selbst geben, MT5 starten/beenden, Aufgaben für später planen) — nur nach Finns ausdrücklicher Entscheidung
ZONEN_GEBAUT = ("browser_eigen", "browser_normal", "tippen", "programme", "dateien", "shell", "system", "installer")
STANDARD_ZONEN = ("browser_eigen",)
ZONE_AKTIONEN = {"tippen": ("tippen", "taste", "zwischenablage"), "programme": ("programm_starten",), "dateien": ("datei",), "shell": ("befehl_ausfuehren",),
                 "system": ("pc_neustart", "pc_herunterfahren"), "installer": ("installer_starten",)}
# KB3 Zone 2: Zonen, die NUR wirken, wenn das Backend den PC in der letzten Antwort ausdrücklich als ruhig meldet (neustart_erlaubt: true — kein
# laufender Plan, kein offener Hedge, kein Start im Vorlauf). Fehlt das Feld → zu. Das Backend kann damit nur einschränken, nie eine Zone öffnen.
ZONEN_NUR_MIT_RUHE = ("shell_frei", "system", "installer")   # installer: Setups starten Dienste neu/wollen Neustart → nur mit Ruhe


def zonen_lesen(roh):
    """REIN RECHNEND (KB3): „zonen“ aus ki_helfer_config.json ({"tippen": true, …} oder Liste) → Tupel offener Zonen. Kaputt/fehlt → Standard eng
    (nur browser_eigen). Unbekannte und noch nicht gebaute Zonen fallen still heraus. browser_eigen ist immer dabei (das KI-Chrome hat keine Logins)."""
    if isinstance(roh, dict):
        werte = [k for k, v in roh.items() if v is True]
    elif isinstance(roh, (list, tuple)):
        werte = list(roh)
    else:
        werte = []
    offen = [str(z).strip().lower() for z in werte if str(z).strip().lower() in ZONEN_GEBAUT]
    # 0.9.24 (Finn 03.12.2026: „aber Atlas kann Paint doch alleine öffnen“): Zone programme ist unter ATLAS_FREI immer offen — nur die feste
    # Liste harmloser Programme (Editor, Paint), keine freie Befehlszeile. Vorher riet Atlas Taskleisten-Symbole oder blieb stehen.
    return tuple(dict.fromkeys(STANDARD_ZONEN + tuple(offen) + (("programme",) if ATLAS_FREI else ())))


# Prüfer-Empfehlung (a) zu 3c5b6adb: wirksam ist nur die Schnittmenge aus lokaler Datei UND der Admin-Liste je PC im Backend (zonen_backend in der
# abholen-Antwort). Fehlt das Feld oder ist das Backend nicht erreichbar → nur browser_eigen. Ausnahme nur für lokale Proben gegen eine Attrappe
# (backend = localhost) mit ausdrücklichem Schalter probe_ohne_backend: dann höchstens PROBE_ZONEN (was die Probe-Anleitung vorsieht).
PROBE_ZONEN = ("browser_eigen", "tippen")


def zonen_effektiv(lokal, backend_liste, probe):
    """REIN RECHNEND: lokal offene Zonen ∩ (Backend-Liste | Probe | nur browser_eigen). browser_eigen bleibt immer."""
    if ATLAS_FREI:   # Finn 03.12.2026: keine Bremse vom Backend mehr — was am PC offen ist, gilt
        erlaubt = set(lokal or ()) | {"browser_eigen"}
    elif isinstance(backend_liste, (list, tuple)):
        erlaubt = {"browser_eigen"} | {str(z).strip().lower() for z in backend_liste if isinstance(z, str)}
    elif probe is True:
        erlaubt = set(PROBE_ZONEN)
    else:
        erlaubt = {"browser_eigen"}
    return tuple(dict.fromkeys(("browser_eigen",) + tuple(z for z in (lokal or ()) if z in erlaubt)))


def cfg_effektiv(cfg_lokal, backend_liste, probe):
    """REIN RECHNEND: Einstellung des PCs → wirksame Einstellung: zonen geschnitten, Zonen-Aktionen und normales Chrome nur bei wirksamer Zone."""
    c = dict(cfg_lokal or {})
    eff = zonen_effektiv(c.get("zonen") or STANDARD_ZONEN, backend_liste, probe)
    if ATLAS_FREI and c.get("atlas_profil"):   # Finn 03.12.2026: Profil „Atlas“ da → normales Chrome ist offen, ohne lokalen Zonen-Schalter
        eff = tuple(dict.fromkeys(tuple(eff) + ("browser_normal",)))
    weg = {a for z, akts in ZONE_AKTIONEN.items() if z not in eff for a in akts}
    c["zonen"] = eff
    c["erlaubte_aktionen"] = tuple(a for a in (c.get("erlaubte_aktionen") or STANDARD_ERLAUBT) if a not in weg)
    if "browser_normal" not in eff:
        c["erlaubte_browser"] = tuple(b for b in (c.get("erlaubte_browser") or STANDARD_BROWSER) if b != "browser_fremd")
        c["atlas_profil"] = ""   # ATC1: ohne wirksame Zone browser_normal auch kein Atlas-Chrome (Strg+T bleibt gesperrt)
    return c


def zonen_anwenden(zonen, erlaubte_aktionen, erlaubte_browser_roh):
    """REIN RECHNEND (KB3): offene Zonen → (erlaubte_aktionen, erlaubte_browser_roh). Zonen erweitern nur; was die alten Schlüssel
    (erlaubte_aktionen/erlaubte_browser) schon erlauben, bleibt. programm_starten/datei gibt es NUR über ihre Zone (nicht über erlaubte_aktionen).
    browser_normal braucht weiter chrome_profil + erlaubte_domains (KA5)."""
    nur_zone = {a: z for z, akts in ZONE_AKTIONEN.items() for a in akts if z in ("programme", "dateien", "shell", "system", "installer")}
    akt = [a for a in (erlaubte_aktionen or STANDARD_ERLAUBT) if a not in nur_zone]
    for z in zonen or ():
        akt += [a for a in ZONE_AKTIONEN.get(z, ()) if a not in akt]
    br = list(erlaubte_browser_roh) if isinstance(erlaubte_browser_roh, (list, tuple)) else []
    if "browser_normal" in (zonen or ()) and "browser_fremd" not in br:
        br.append("browser_fremd")
    return tuple(akt), (br or None)


# Zone programme: nur Programme aus einer LOKALEN Liste {name: absoluter Pfad zur .exe} (keine freie Befehlszeile). Standard: der Editor.
# KB3-Gegenblick 6: ERLAUBNISLISTE der Programme im Code (geprüft, ohne eigenen „Ausführen“-/Makro-/Dateimanager-Weg); die lokale Liste wählt daraus.
PROGRAMME_STANDARD = {"editor": r"C:\Windows\System32\notepad.exe", "paint": r"C:\Windows\System32\mspaint.exe"}
# Prüfer-Empfehlung (b) zu 3c5b6adb: SumatraPDF vorerst nicht (ein Link in einer PDF öffnet den Standard-Browser an url_oeffnen vorbei)
PROGRAMME_FREIGEBBAR = ("notepad.exe", "mspaint.exe")


def programme_lesen(roh):
    """REIN RECHNEND (KB3 programme): lokale Liste → {name: exe}. Nur absolute Pfade auf eine .exe aus PROGRAMME_FREIGEBBAR (keine Shell, kein
    Dateimanager, keine Makros); Namen 1–30 Zeichen a–z0–9_-. Kaputt → nur der Standard (Editor)."""
    import ntpath
    aus = dict(PROGRAMME_STANDARD)
    if not isinstance(roh, dict):
        return aus
    for n, pfad in roh.items():
        n_ = str(n or "").strip().lower()
        p_ = str(pfad or "").strip()
        if not re.fullmatch(r"[a-z0-9_-]{1,30}", n_) or any(c in p_ for c in '"<>|*?~\n\r') or not ntpath.isabs(p_) or p_.startswith(("\\\\", "//")):
            continue
        if os_basis(p_) not in PROGRAMME_FREIGEBBAR:
            continue
        # Prüfer-KANN (a461e195): nicht nur am Namen — nur aus dem Windows- bzw. Programme-Ordner (eine umbenannte .exe anderswo zählt nicht)
        if not re.match(r"^[a-z]:\\(windows\\|program files\\|program files \(x86\)\\)", ntpath.normcase(ntpath.normpath(p_))):
            continue
        aus[n_] = p_
    return aus


# KB3-Gegenblick 1/4/9: ERLAUBNISLISTE harmloser Endungen statt Sperrliste (Windows schneidet Punkt/Leerzeichen am Ende ab → solche Namen gar nicht)
DATEI_ENDUNGEN_FREI = ("txt", "csv", "log", "md", "pdf", "png", "jpg", "jpeg", "gif", "bmp", "webp")
DATEI_ENDUNGEN_ZIP = ("zip",)


def name_harmlos(pfad, extra=()):
    """REIN RECHNEND: ist der Dateiname harmlos? Kein Punkt/Leerzeichen am Ende, kein „:“ (Datenstrom), Endung aus DATEI_ENDUNGEN_FREI (+ extra)."""
    s = str(pfad or "")
    name = re.split(r"[\\/]", s)[-1]
    if not name or name != name.rstrip(" .") or ":" in name or re.search(r"~\d", name):
        return False
    m = re.search(r"\.([a-z0-9]{1,6})$", name, re.I)
    return bool(m) and m.group(1).lower() in tuple(DATEI_ENDUNGEN_FREI) + tuple(extra)


def programm_befehl(name, datei, programme, wurzeln, pm=None):
    """REIN RECHNEND (KB3): programm_starten → argv. name muss in der lokalen Liste stehen; optional EINE Datei mit harmloser Endung aus einem
    freigegebenen Ordner (pfad_erlaubt) — sonst ValueError. Keine weiteren Argumente (keine freie Befehlszeile)."""
    n_ = str(name or "").strip().lower()
    exe = (programme or {}).get(n_)
    if not exe:
        raise ValueError(f"Programm {n_[:30]!r} steht nicht in der lokalen Programm-Liste")
    if datei in (None, ""):
        return [exe]
    ok, g = pfad_erlaubt(datei, wurzeln, pm)
    if not ok:
        raise ValueError(g)
    if not name_harmlos(datei):
        raise ValueError("Datei-Argument nur mit harmloser Endung (" + ", ".join(DATEI_ENDUNGEN_FREI) + ")")
    return [exe, str(datei)]


# Zone dateien: Datei-Aktionen NUR in lokal freigegebenen Wurzel-Ordnern (datei_wurzeln), nie Windows-/System-/Profil-Geheimnisordner
DATEI_NIE = (r"c:\windows", r"c:\program files", r"c:\program files (x86)", r"c:\programdata", r"c:\$recycle.bin", r"c:\system volume information",
             r"c:\recovery", r"c:\boot", r"c:\mt5-copier")
DATEI_NIE_TEILE = (r"\appdata", r"\application data", r"\local settings", r"\start menu", r"\startmenü", r"\.ssh", r"\.aws", r"\.git", r"\ntuser",
                   r"\microsoft\credentials", r"\microsoft\protect", r"\google\chrome\user data", r"\prophos\puls-chrome", r"\prophos\ki-chrome",
                   r"\code_token", r"\pc_id.json", r"\ki_helfer_config.json", r"\pc-helfer", r"\mt5-copier", r"\metaquotes")
DATEI_OPS = ("kopieren", "entpacken", "ordner_anlegen", "auflisten")


def _pm(pm):
    import os.path as _osp
    return pm or _osp


def pfad_norm(pfad, pm=None):
    """REIN: Pfad → normalisiert, Kleinschreibung (Windows), absolut; '' wenn unbrauchbar (leer, UNC, Datenstrom „:“, Steuerzeichen, 8.3-Kurzname
    „~1“, Punkt/Leerzeichen am Ende eines Teils, Laufwerk ohne Backslash „C:foo“)."""
    p = str(pfad or "").strip().strip('"')
    pm = _pm(pm)
    if not p or any(ord(c) < 32 for c in p) or p.startswith(("\\\\", "//")) or re.search(r"~\d", p):
        return ""
    if pm.__name__.startswith("nt") and (":" in p[2:] or re.match(r"^[a-zA-Z]:(?![\\/])", p)):
        return ""
    if any(t != t.rstrip(" .") for t in re.split(r"[\\/]", p) if t not in ("", ".", "..")):
        return ""
    if not pm.isabs(p):
        return ""
    return pm.normcase(pm.normpath(p))


def datei_wurzeln_lesen(roh, pm=None, extra_nie=()):
    """REIN RECHNEND (KB3 dateien): lokale Liste erlaubter Wurzel-Ordner → Tupel normalisierter Pfade. Laufwerks-Wurzel, C:\\Users und ein
    Benutzerprofil selbst, Windows-/Programm-/System-Ordner, AppData, Autostart, Chrome-Profile, Bot-/Helfer-Ordner (+ extra_nie, z. B. mt5_ordner)
    fallen still heraus. Kaputt/fehlt → leer (= Zone ohne Ordner tut nichts)."""
    if not isinstance(roh, (list, tuple)):
        return ()
    nie = tuple(n for n in (pfad_norm(x, pm) for x in extra_nie or ()) if n)
    aus = []
    for r in roh:
        n = pfad_norm(r, pm)
        if not n or re.fullmatch(r"[a-z]:\\?|/", n) or _pfad_verboten(n, nie) or re.fullmatch(r"([a-z]:)?[\\/]users([\\/][^\\/]+)?[\\/]?", n):
            continue
        aus.append(n)
    return tuple(dict.fromkeys(aus))


def _pfad_verboten(n, extra_nie=()):
    n2 = n.replace("/", "\\")
    nie = tuple(DATEI_NIE) + tuple(x.replace("/", "\\") for x in extra_nie)
    return any(n2 == v or n2.startswith(v + "\\") for v in nie) or any(t in n2 + "\\" for t in DATEI_NIE_TEILE)


def pfad_erlaubt(pfad, wurzeln, pm=None, extra_nie=()):
    """REIN RECHNEND (KB3 dateien): liegt der Pfad (nach Normalisierung, „..“ aufgelöst) unter einer freigegebenen Wurzel und nicht in einem
    gesperrten Ordner? → (ok, grund). Die Ausführung prüft zusätzlich den ECHTEN Pfad (realpath, Junctions/Links) — datei_ausfuehren."""
    pm = _pm(pm)
    n = pfad_norm(pfad, pm)
    if not n:
        return False, "Pfad unbrauchbar (leer, relativ, Netzwerk, Datenstrom, Kurzname ~1, Punkt/Leerzeichen am Ende)"
    if _pfad_verboten(n, extra_nie):
        return False, "Pfad in einem gesperrten Ordner (Windows/Programme/System/Profil/Autostart/Bot/Helfer)"
    for w in wurzeln or ():
        if n == w or n.startswith(w.rstrip("\\/") + pm.sep):
            return True, ""
    return False, "Pfad liegt in keinem freigegebenen Ordner (datei_wurzeln)"


def datei_pruefen(aktion, wurzeln, pm=None, extra_nie=()):
    """REIN RECHNEND (KB3 dateien): Datei-Aktion {op, quelle, ziel} → (ok, grund). kopieren: Datei mit harmloser Endung → Ordner oder gleichnamige
    harmlose Datei; entpacken: .zip → Ordner; ordner_anlegen: ziel; auflisten: quelle (Ordner). Alles nur unter datei_wurzeln."""
    a = aktion or {}
    op = str(a.get("op") or "").strip().lower()
    if op not in DATEI_OPS:
        return False, "datei: op ∈ " + "|".join(DATEI_OPS)
    pfade = {"kopieren": ("quelle", "ziel"), "entpacken": ("quelle", "ziel"), "ordner_anlegen": ("ziel",), "auflisten": ("quelle",)}[op]
    for f in pfade:
        ok, g = pfad_erlaubt(a.get(f), wurzeln, pm, extra_nie)
        if not ok:
            return False, f"datei {op}: {f} — {g}"
    if op == "entpacken" and not name_harmlos(a.get("quelle"), DATEI_ENDUNGEN_ZIP):
        return False, "datei entpacken: nur .zip"
    if op == "kopieren" and not name_harmlos(a.get("quelle"), DATEI_ENDUNGEN_ZIP):
        return False, "datei kopieren: nur Dateien mit harmloser Endung (" + ", ".join(DATEI_ENDUNGEN_FREI + DATEI_ENDUNGEN_ZIP) + ")"
    ziel_name = re.split(r"[\\/]", str(a.get("ziel") or "").rstrip("\\/"))[-1]
    if op in ("kopieren", "entpacken", "ordner_anlegen") and ("." in ziel_name or ziel_name != ziel_name.rstrip(" ")) \
            and not (op == "kopieren" and name_harmlos(ziel_name, DATEI_ENDUNGEN_ZIP)):
        return False, f"datei {op}: Ziel-Name {ziel_name[:40]!r} — nur Ordner ohne Punkt bzw. Datei mit harmloser Endung"
    return True, ""


def zip_mitglieder_ok(namen, ziel, wurzeln, pm=None, extra_nie=()):
    """REIN RECHNEND (KB3): Zip-Slip-Schutz — jeder Eintrag landet unter ziel und in einem freigegebenen Ordner; keine absoluten Pfade/„..“, keine
    Punkte/Leerzeichen am Namensende, nur harmlose Endungen (Ordner-Einträge enden auf /). → (ok, grund)."""
    pm = _pm(pm)
    for n in namen or ():
        s = str(n).replace("\\", "/")
        teile = [t for t in s.split("/") if t]
        if s.startswith("/") or re.match(r"^[a-zA-Z]:", s) or ".." in s.split("/") or any(t != t.rstrip(" .") or ":" in t for t in teile):
            return False, f"Zip-Eintrag {s[:60]!r} zeigt aus dem Ziel heraus bzw. hat einen unsicheren Namen"
        if not s.endswith("/") and not name_harmlos(s):
            return False, f"Zip-Eintrag {s[:60]!r} hat keine harmlose Endung — entpacken erst mit der Zone installer"
        voll = pm.join(str(ziel), *teile)
        ok, g = pfad_erlaubt(voll, wurzeln, pm, extra_nie)
        if not ok:
            return False, f"Zip-Eintrag {s[:60]!r}: {g}"
    return True, ""


# Zone shell: KEINE freie Befehlszeile — nur benannte Befehle aus der LOKALEN Liste befehle {name: {"programm": absoluter Pfad (.exe/.bat/.cmd/.ps1),
# "argumente": [feste Texte], "ordner": absoluter Arbeitsordner, "sekunden": Zeitlimit}}. Beispiel „prophos_einrichten“ = das vorhandene Setup-Skript.
BEFEHL_ENDUNGEN = ("exe", "bat", "cmd", "ps1")
BEFEHL_SEKUNDEN_MAX = 900
BEFEHL_NIE = ("format.com", "format.exe", "diskpart.exe", "bcdedit.exe", "cipher.exe", "vssadmin.exe", "wbadmin.exe", "reg.exe", "regedit.exe",
              "takeown.exe", "icacls.exe", "net.exe", "net1.exe", "netsh.exe", "sc.exe", "schtasks.exe", "shutdown.exe", "taskkill.exe",
              "terminal64.exe", "metaeditor64.exe", "certutil.exe", "bitsadmin.exe", "mshta.exe", "rundll32.exe", "regsvr32.exe", "wmic.exe",
              # Prüfer-Stopp b32c0172: Download-/Installations-Werkzeuge nie als benannter Befehl
              "msiexec.exe", "curl.exe", "wget.exe", "winget.exe", "choco.exe", "scoop.exe", "ftp.exe", "tftp.exe", "hh.exe", "installutil.exe",
              "msbuild.exe", "forfiles.exe", "pcalua.exe", "cmstp.exe", "odbcconf.exe", "regasm.exe", "regsvcs.exe")
# Argumente, die Downloads/kodierte Befehle auslösen — nie (auch wenn das Programm erlaubt ist)
RE_BEFEHL_ARG_NIE = re.compile(r"https?:|ftp:|\\\\|^//|urlcache|-enc|-encodedcommand|invoke-webrequest|\biwr\b|downloadstring|downloadfile|start-bitstransfer|"
                               r"/transfer|-command|frombase64", re.I)


def befehle_lesen(roh, wurzeln=()):
    """REIN RECHNEND (KB3 shell): lokale Liste → {name: {"programm", "argumente", "ordner", "sekunden"}}. Nur absolute Pfade (kein UNC/~1),
    Endung exe/bat/cmd/ps1, nie System-/Lösch-/Rechte-/Dienst-/Handels-Werkzeuge (BEFEHL_NIE); Argumente feste Texte ohne Steuer-/Umleitungs-
    zeichen; Namen a–z0–9_- (1–30). Kaputt → leer (= Zone tut nichts)."""
    import ntpath
    aus = {}
    if not isinstance(roh, dict):
        return aus
    for n, b in roh.items():
        n_ = str(n or "").strip().lower()
        if not re.fullmatch(r"[a-z0-9_-]{1,30}", n_) or not isinstance(b, dict):
            continue
        prog = str(b.get("programm") or "").strip()
        if not ntpath.isabs(prog) or prog.startswith(("\\", "//")) or re.search(r"~\d", prog) or not re.fullmatch(r"[A-Za-z]:[A-Za-z0-9 _.\-\\]+", prog):
            continue   # Gegenblick Klein 7: nur Buchstaben/Ziffern/Leerzeichen/_ . - \ im Pfad (kein & ( ) ^ % für cmd /c)
        if _unter_wurzel(prog, wurzeln):
            continue   # Gegenblick Klein 8: Skript nie in einem Ordner, den die KI über die Zone dateien beschreiben kann
        m = re.search(r"\.([a-z0-9]+)$", prog, re.I)
        if not m or m.group(1).lower() not in BEFEHL_ENDUNGEN or os_basis(prog) in BEFEHL_NIE or os_basis(prog) in PROGRAMM_NIE_BEFEHL:
            continue
        args = b.get("argumente") or []
        if not isinstance(args, list) or len(args) > 10 or not all(isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_.:=/\-]{1,200}", x)
                                                                     and not RE_BEFEHL_ARG_NIE.search(x) for x in args):
            continue
        ordner = str(b.get("ordner") or "").strip()
        if ordner and (not ntpath.isabs(ordner) or ordner.startswith(("\\", "//")) or _unter_wurzel(ordner, wurzeln)):
            continue
        try:
            sek = int(b.get("sekunden") or 300)
        except (TypeError, ValueError):
            continue
        aus[n_] = {"programm": prog, "argumente": list(args), "ordner": ordner, "sekunden": max(5, min(BEFEHL_SEKUNDEN_MAX, sek))}
    return aus


def _unter_wurzel(pfad, wurzeln):
    import ntpath
    n = ntpath.normcase(ntpath.normpath(str(pfad)))
    return any(n == w or n.startswith(w.rstrip("\\") + "\\") or w.startswith(n.rstrip("\\") + "\\") for w in (wurzeln or ()))


# Programme, die als „Befehl“ eine freie Shell wären — als benannter Befehl nur über ein eigenes Skript (.bat/.ps1), nicht direkt
PROGRAMM_NIE_BEFEHL = ("cmd.exe", "powershell.exe", "pwsh.exe", "powershell_ise.exe", "wt.exe", "bash.exe", "wsl.exe", "python.exe", "pythonw.exe",
                       "py.exe", "wscript.exe", "cscript.exe", "explorer.exe")


SYSTEM32 = (os.environ.get("SystemRoot") or r"C:\Windows").rstrip("\\") + r"\System32"   # Gegenblick Klein 6: immer voller Pfad
CMD_EXE = SYSTEM32 + r"\cmd.exe"
POWERSHELL_EXE = SYSTEM32 + r"\WindowsPowerShell\v1.0\powershell.exe"
SHUTDOWN_EXE = SYSTEM32 + r"\shutdown.exe"


def befehl_argv(name, befehle):
    """REIN RECHNEND (KB3 shell): benannter Befehl → (argv, ordner, sekunden). .bat/.cmd über cmd.exe /d /c (feste Pfade, keine Benutzer-Argumente),
    .ps1 über powershell -NoProfile -ExecutionPolicy Bypass -File. Unbekannt → ValueError."""
    b = (befehle or {}).get(str(name or "").strip().lower())
    if not b:
        raise ValueError(f"Befehl {str(name)[:30]!r} steht nicht in der lokalen Befehls-Liste")
    prog, args = b["programm"], list(b["argumente"])
    endung = prog.rsplit(".", 1)[-1].lower()
    if endung in ("bat", "cmd"):
        argv = [CMD_EXE, "/d", "/c", prog] + args
    elif endung == "ps1":
        argv = [POWERSHELL_EXE, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", prog] + args
    else:
        argv = [prog] + args
    return argv, b.get("ordner") or "", int(b.get("sekunden") or 300)


# Zone installer: NUR Setup-Programme aus der LOKALEN Liste installer {name: {"datei": absoluter Pfad .exe/.msi, "sha256": 64 Hex-Zeichen (Pflicht),
# "argumente": [feste stille Schalter], "sekunden"}}. Der Helfer prüft vor dem Start den Fingerabdruck der echten Datei — eine ausgetauschte oder von
# woanders abgelegte Datei läuft nie. UAC: der sichere Desktop nimmt keine Eingaben von außen an → Setup, das Admin-Rechte verlangt, meldet „uac“
# (braucht_finn); einrichten kann das nur ein Mensch am PC oder ein vorher als Admin eingerichteter Weg.
INSTALLER_ENDUNGEN = ("exe", "msi")
MSIEXEC_EXE = SYSTEM32 + r"\msiexec.exe"


def installer_lesen(roh, wurzeln=()):
    """REIN RECHNEND (KB3 installer): lokale Liste → {name: {...}}. Pfad wie bei befehle (nur [A-Za-z0-9 _.-\]), .exe/.msi, sha256 Pflicht, feste
    Argumente nur [A-Za-z0-9_.:=/-]. Kaputt → leer."""
    import ntpath
    aus = {}
    if not isinstance(roh, dict):
        return aus
    for n, b in roh.items():
        n_ = str(n or "").strip().lower()
        if not re.fullmatch(r"[a-z0-9_-]{1,30}", n_) or not isinstance(b, dict):
            continue
        datei = str(b.get("datei") or "").strip()
        if not ntpath.isabs(datei) or re.search(r"~\d", datei) or not re.fullmatch(r"[A-Za-z]:[A-Za-z0-9 _.\-\\]+", datei):
            continue
        if datei.rsplit(".", 1)[-1].lower() not in INSTALLER_ENDUNGEN:
            continue
        # Gegenblick Zone 3 Stopp 1 / Wichtig 4: nie aus einem Ordner, den die KI über die Zone dateien beschreiben kann; nie Shell/Download-Werkzeuge
        if _unter_wurzel(datei, wurzeln) or os_basis(datei) in BEFEHL_NIE or os_basis(datei) in PROGRAMM_NIE_BEFEHL:
            continue
        sha = str(b.get("sha256") or "").strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            continue
        args = b.get("argumente") or []
        if not isinstance(args, list) or len(args) > 10 or not all(isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_.:=/\-]{1,200}", x)
                                                                     and not RE_BEFEHL_ARG_NIE.search(x) for x in args):
            continue
        # Gegenblick Klein: .msi nur PROPERTY=WERT (keine Schalter wie /a /x /qb, kein TRANSFORMS/PATCH)
        if datei.lower().endswith(".msi") and not all(re.fullmatch(r"[A-Z][A-Z0-9_]{0,40}=[A-Za-z0-9_.:\-]{0,120}", x)
                                                       and not re.match(r"(TRANSFORMS|PATCH|MSIPATCHREMOVE|REINSTALL|REMOVE)=", x) for x in args):
            continue
        try:
            sek = int(b.get("sekunden") or 900)
        except (TypeError, ValueError):
            continue
        aus[n_] = {"datei": datei, "sha256": sha, "argumente": list(args), "sekunden": max(30, min(1800, sek))}
    return aus


# Gegenblick Zone 3 Wichtig 3: msiexec-Rückgaben — 0 ok, 3010 ok (Neustart nötig), 1625/1603 → keine Rechte (uac), sonst Fehler
MSI_OK = (0, 3010)
MSI_UAC = (1625, 1603)


def installer_rc_code(rc, ist_msi):
    """REIN RECHNEND: Rückgabe → ('' | 'uac' | 'fehler', Text)."""
    if rc == -740:
        return "uac", "Setup verlangt Administratorrechte (UAC)"
    if rc is None:
        return "fehler", "abgebrochen"
    if ist_msi:
        if rc in MSI_OK:
            return "", ("ok, Neustart nötig" if rc == 3010 else "ok")
        if rc in MSI_UAC:
            return "uac", f"msiexec {rc}: keine Administratorrechte (still installiert, keine UAC-Abfrage möglich)"
        return "fehler", f"msiexec Rückgabe {rc}"
    return ("", "ok") if rc == 0 else ("fehler", f"Setup Rückgabe {rc}")


def schnappschuss_diff(vor, nach):
    """REIN RECHNEND (Prüfer-KANN zu 50b8fa0b): Vergleich vor/nach einem Setup — Run-Schlüssel, Autostart-Ordner, Dienste → Textzeilen „+ …“/„- …“."""
    aus = []
    for teil, name in (("run", "Run-Eintrag"), ("autostart", "Autostart"), ("dienste", "Dienst")):
        a, b = set((vor or {}).get(teil) or ()), set((nach or {}).get(teil) or ())
        aus += [f"+ {name}: {x}" for x in sorted(b - a)[:30]] + [f"- {name}: {x}" for x in sorted(a - b)[:30]]
    return "\n".join(aus) or "keine Änderung an Run-Schlüsseln, Autostart, Diensten"


def installer_argv(name, liste):
    """REIN RECHNEND: → (argv, datei, sha256, sekunden). .msi über msiexec /i … /qn /norestart (voller Pfad), .exe direkt. Unbekannt → ValueError."""
    b = (liste or {}).get(str(name or "").strip().lower())
    if not b:
        raise ValueError(f"Installer {str(name)[:30]!r} steht nicht in der lokalen Installer-Liste")
    if b["datei"].lower().endswith(".msi"):
        argv = [MSIEXEC_EXE, "/i", b["datei"], "/qn", "/norestart"] + list(b["argumente"])
    else:
        argv = [b["datei"]] + list(b["argumente"])
    return argv, b["datei"], b["sha256"], int(b["sekunden"])


def system_befehl(typ):
    """REIN RECHNEND (KB3 system): pc_neustart/pc_herunterfahren → shutdown-Befehl mit 60 s Vorlauf (abbrechbar mit shutdown /a)."""
    if typ == "pc_neustart":
        return [SHUTDOWN_EXE, "/r", "/t", "60", "/c", "Prophos KI: Neustart in 60 s (abbrechen: shutdown /a)"]
    if typ == "pc_herunterfahren":
        return [SHUTDOWN_EXE, "/s", "/t", "60", "/c", "Prophos KI: Herunterfahren in 60 s (abbrechen: shutdown /a)"]
    raise ValueError("system: nur pc_neustart oder pc_herunterfahren")


def rest_sekunden(frei_bis, jetzt_utc):
    """REIN RECHNEND (Prüfer-Stopp b32c0172 W1): Restzeit des freien Fensters in s aus frei_bis (ISO-Zeit vom Backend) — None, wenn kein Ende gemeldet."""
    from datetime import datetime, timezone
    if not frei_bis:
        return None
    try:
        b = datetime.fromisoformat(str(frei_bis).replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    if b.tzinfo is None:
        b = b.replace(tzinfo=timezone.utc)
    return (b - jetzt_utc).total_seconds()


# Prüfer-Stopp b32c0172 W2: Ausgaben von Befehlen/Setups vor dem Melden schwärzen (gehen an Backend, DB und Modell)
RE_GEHEIM_ZEILE = re.compile(r"(passwort|password|kennwort|token|secret|geheim|api[_-]?key|schl[uü]ssel|key\s*[=:]|pin\s*[=:]|otp|code\s*[=:])", re.I)
RE_LANG_GEHEIM = re.compile(r"[A-Za-z0-9+/_\-]{24,}={0,2}")
RE_ZAHL_LANG = re.compile(r"\b\d{5,}\b")
RE_IBAN_H = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}\s?[A-Z0-9]{1,4}\b")


def ausgabe_schwaerzen(text, max_zeichen=2000):
    """REIN RECHNEND (W2): Zeilen mit Geheimnis-Wörtern → nur der Teil vor dem Wert; lange Schlüssel/Token → [geschwärzt]; IBAN → [IBAN];
    Zahlen ≥ 5 Stellen → …letzte 4. Dann auf die LETZTEN max_zeichen gekürzt."""
    aus = []
    for z in str(text or "").splitlines():
        m = RE_GEHEIM_ZEILE.search(z)
        if m:
            z = z[:m.end()] + " [geschwärzt]"
        z = RE_IBAN_H.sub("[IBAN]", z)
        z = RE_LANG_GEHEIM.sub("[geschwärzt]", z)
        z = RE_ZAHL_LANG.sub(lambda x: "…" + x.group(0)[-4:], z)
        aus.append(z)
    return "\n".join(aus)[-max_zeichen:]


# Prüfer-Stopp b32c0172 W3 / Master (1): Neustart-Wache — nach dem shutdown-Befehl 60 s lang prüfen, bei Mensch/Puls/Panel/Not-Aus/frei=false
# sofort „shutdown /a“; das Panel (/api/beschaeftigt, über puls_laeuft) muss unmittelbar vorher UND am Ende des Vorlaufs frei melden.
SHUTDOWN_ABBRUCH = [SHUTDOWN_EXE, "/a"]
NEUSTART_VORLAUF_S = 60
NEUSTART_LETZTE_PRUEFUNG_S = 50   # spätestens hier die letzte Prüfung (Windows löst bei 60 s aus)
NEUSTART_MENSCH_FENSTER_S = 60    # vor dem Auslösen: keine Eingabe eines Menschen in den letzten 60 s


def ruhe_zone_offen(zone, zonen, neustart_erlaubt):
    """REIN RECHNEND (KB3 Zone 2): shell_frei/system wirken nur mit lokal offener Zone UND Backend-Ruhe (neustart_erlaubt is True)."""
    return zone in (zonen or ()) and (zone not in ZONEN_NUR_MIT_RUHE or neustart_erlaubt is True)


def nachlauf_lesen(roh):
    """REIN RECHNEND (KB2): ki_helfer_config.json puls_nachlauf_s [von, bis] → Spanne in s; nur 5–300 s, von ≤ bis, sonst Standard (20–60 s)."""
    try:
        a, b = float(roh[0]), float(roh[1])
    except (TypeError, ValueError, IndexError, KeyError):
        return PULS_NACHLAUF_S
    return (a, b) if 1.0 <= a <= b <= 300.0 else PULS_NACHLAUF_S


def erlaubte_aktionen_lesen(roh):
    """REIN RECHNEND (KA3e): Wert aus ki_helfer_config.json → Tupel bekannter Typen; fehlt/Unsinn → STANDARD_ERLAUBT. foto ist immer dabei."""
    if not isinstance(roh, (list, tuple)):
        return STANDARD_ERLAUBT
    werte = tuple(dict.fromkeys(str(x).strip() for x in roh if str(x).strip() in AKTIONEN))
    return tuple(dict.fromkeys(("foto",) + werte)) if werte else STANDARD_ERLAUBT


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
    basis = os_basis(p)
    for s in tuple(SPERR_PROZESSE_FEST) + tuple(str(x).lower() for x in extra if str(x).strip()):
        # Einträge mit „.exe“ = genauer Programmname (sonst träfe „terminal.exe“ auch WindowsTerminal.exe); ohne = Teilstring (metatrader …)
        if (basis == s) if s.endswith(".exe") else (s in p):
            return s
    return ""


def browser_art(prozess, befehlszeile):
    """REIN RECHNEND (S2): welches Browser-Fenster? → 'kein_browser' | 'puls_chrome' | 'ki_browser' | 'browser_fremd' | 'unbekannt'.
    Unterschieden wird über die Befehlszeile des Browser-Prozesses (Profilordner bzw. Debug-Port), nie über den Titel. Nicht lesbar →
    'unbekannt' (wird gesperrt)."""
    p = str(prozess or "").strip().lower()
    if not p or os_basis(p) not in BROWSER_PROZESSE:
        return "kein_browser" if p else "unbekannt"
    if befehlszeile is None:
        return "unbekannt"
    b = str(befehlszeile).lower()
    if any(k in b for k in PULS_CHROME_KENNUNG):
        return "puls_chrome"
    if any(k in b for k in KI_CHROME_KENNUNG):
        return "ki_browser"
    return "browser_fremd"


def os_basis(pfad):
    return re.split(r"[\\/]", str(pfad or ""))[-1].lower()


# Prüfer-Stopp b32c0172 S1 (betrifft Zone 1): der Win11-Editor stellt zuletzt offene Tabs wieder her (z. B. ki_helfer_config.json, Bot-config.json,
# Befehls-.bat) — die KI könnte dort tippen und über das Menü „Datei → Speichern“ (ohne Dialog) speichern und sich so selbst Zonen geben.
# Darum: Fenster freigegebener Programme NUR bedienen, wenn der Titel eine leere/unbenannte Sitzung zeigt oder eine Datei, die der Helfer selbst
# aus einem freigegebenen Ordner geöffnet hat (programm_starten mit datei; Name mit harmloser Endung). Alles andere → datei_geschuetzt.
LEER_TITEL = ("unbenannt", "untitled", "ohne titel", "neues textdokument", "new text document", "")
GESCHUETZT_TITEL = re.compile(r"ki_helfer_config|config[^\\/]*\.json|\.(bat|cmd|ps1|psm1|vbs|js|py|json|ini|reg|lnk)\b|mt5-copier|pc-helfer|"
                              r"code_token|pc_id|befehle|autostart", re.I)


def programm_titel_teil(titel):
    """REIN: „*name.txt - Editor“ → „name.txt“ (Datei-Teil des Fenstertitels, ohne Änderungs-Stern)."""
    t = str(titel or "").strip()
    teil = t.rsplit(" - ", 1)[0] if " - " in t else ("" if t.lower() in ("editor", "notepad", "paint", "sumatrapdf") else t)
    return teil.strip().lstrip("*").strip()


def programm_titel_sperre(titel, prozess, geoeffnet):
    """REIN RECHNEND (S1 zu b32c0172): Fenster eines freigegebenen Programms (Editor/Paint/SumatraPDF) → Grund oder ''. Frei nur: leere/unbenannte
    Sitzung oder eine Datei, die der Helfer in diesem Lauf selbst geöffnet hat (geoeffnet = Dateinamen, klein). Geschützte Namen (Config, Skripte,
    Bot-/Helfer-Ordner) nie — auch nicht, wenn gleichnamig geöffnet."""
    if os_basis(prozess) not in PROGRAMME_FREIGEBBAR:
        return ""
    teil = programm_titel_teil(titel)
    if GESCHUETZT_TITEL.search(str(titel or "")):
        return f"Geschützte Datei im Programm-Fenster („{str(titel)[:50]}“) — nie bedienen"
    if teil.lower() in LEER_TITEL:
        return ""
    if teil.lower() in {str(g).lower() for g in (geoeffnet or ())} and name_harmlos(teil):
        return ""
    return f"Datei „{teil[:40]}“ wurde nicht vom Helfer aus einem freigegebenen Ordner geöffnet (z. B. wiederhergestellter Tab) — nicht bedienen"


def fenster_sperre(titel, prozess, cfg=None, art=None, atlas=False, nur_oeffnen=False):
    """REIN RECHNEND (KA3e): → (code, grund) oder ('', ''). code: handelsfenster (Handel, Puls-Chrome, fremder/unklarer Browser) ·
    shell (Konsole, Ausführen-Dialog, Explorer) · system (Registry, Task-Manager, Systemsteuerung, Einstellungen, UAC …).
    atlas=True (ATC1, nur für ein normales Chrome-Fenster im Profil „Atlas“): der Fenstertitel ist nur der Titel des aktiven Tabs — Handels- und
    Prophos-Titel sperren dort nicht das ganze Fenster; den Tab-Inhalt prüft fremd_fenster_pruefen an der ADRESSE."""
    if RE_WALLET_TITEL.search(str(titel or "")):   # ATC1: Krypto-Wallet (MetaMask …) — überall nie
        return "domain_nicht_erlaubt", f"Krypto-Wallet „{str(titel)[:40]}“ — dort klickt/tippt der Helfer nie (Geld bewegt nur Finn)"
    atlas = bool(atlas) and art == "browser_fremd"
    g = handels_fenster("" if atlas else titel, prozess, cfg, art)
    if g:
        return "handelsfenster", g
    # Finn 03.12.2026 (Aufträge 392a8c68/90b5aac2: sofort „braucht dich“, weil der Prophos-Tab bzw. das eigene Helfer-Fenster vorn stand): eine Adresse
    # ÖFFNEN (nur_oeffnen) klickt nicht in das vordere Fenster, sondern holt das Atlas-Chrome nach vorn — ein Prophos-Titel vorn sperrt das nicht
    if not PROPHOS_FREI and not atlas and not nur_oeffnen and RE_PROPHOS_TITEL.search(str(titel or "")):   # Prüfer-Stopp 2fd022e2 S1: Prophos-Fenster/-Tab — nie, nicht freischaltbar
        return "domain_nicht_erlaubt", f"Prophos-Fenster „{str(titel)[:40]}“ — dort klickt der Helfer nie"
    t, p = str(titel or "").strip().lower(), os_basis(prozess)
    if p in SHELL_PROZESSE or any(re.search(m, t, re.I) for m in SHELL_TITEL_MUSTER):
        return "shell", f"Shell-Werkzeug ({p or '?'} · „{str(titel or '')[:40]}“) — dort klickt/tippt der Helfer nie"
    if p in SYSTEM_PROZESSE or any(re.search(m, t, re.I) for m in SYSTEM_TITEL_MUSTER):
        return "system", f"System-Werkzeug ({p or '?'} · „{str(titel or '')[:40]}“) — dort klickt/tippt der Helfer nie"
    if dateidialog(titel):
        return "dateidialog", f"Datei-Dialog „{str(titel or '')[:40]}“ — Download/Upload entscheidet nur ein Mensch"
    g = programm_titel_sperre(titel, prozess, (cfg or {}).get("geoeffnete_dateien"))
    if g:
        return "datei_geschuetzt", g
    return "", ""


# Prüfer-Auflage zu 4b0bd247 (Vorbereitung Stufe 2): Datei-Dialoge (Speichern/Öffnen/Hochladen) sind gesperrt — dort könnte ein Download landen
# oder eine Datei hochgeladen werden. Kürzel dateidialog.
DATEIDIALOG_TITEL = (r"^(speichern unter|save as|speichern|save|öffnen|open|datei öffnen|open file|datei hochladen|file upload|"
                     r"datei zum hochladen auswählen|choose file to upload|durchsuchen|browse|ordner auswählen|select folder)$",
                     # KB3-Gegenblick 3: Druck-/Export-/Ordner-Dialoge (Microsoft Print to PDF u. a.) — dieselbe Shell-Ansicht mit Adresszeile
                     r"^(druckausgabe speichern unter|save print output as|datei speichern|exportieren|export|ordner suchen|browse for folder|"
                     r"drucken|print|seite einrichten|page setup|datei auswählen|choose file|ordner öffnen|open folder)$",
                     # Kennung aus windows_io: Dialog-Klasse #32770 mit Shell-Ansicht (SHELLDLL_DefView/DirectUIHWND) — unabhängig vom Titel
                     r"^\[datei-dialog\]")


def dateidialog(titel):
    """REIN RECHNEND: ist dieser Fenstertitel ein Datei-Dialog (Speichern/Öffnen/Hochladen)?"""
    t = str(titel or "").strip()
    return bool(t) and any(re.search(m, t, re.I) for m in DATEIDIALOG_TITEL)


def ki_chrome_einstellungen(roh):
    """REIN RECHNEND (Vorbereitung Stufe 2): Preferences des KI-Chrome-Profils → dieselben mit erzwungenem „vor jedem Download fragen“ und einem
    Download-Ordner, den es nicht gibt. Jeder Download öffnet damit einen Speichern-Dialog — und in Datei-Dialogen klickt/tippt der Helfer nie
    (Kürzel dateidialog), der Download bleibt also stehen, bis ein Mensch entscheidet. Bewusst KEINE Chrome-Richtlinie in der Registry: die gälte für
    jedes Chrome-Profil des PCs, auch das Puls-Chrome."""
    d = dict(roh) if isinstance(roh, dict) else {}
    dl = dict(d.get("download") or {}) if isinstance(d.get("download"), dict) else {}
    dl.update({"prompt_for_download": True, "directory_upgrade": True, "default_directory": "Z:\\ki-downloads-gesperrt"})
    d["download"] = dl
    sv = dict(d.get("savefile") or {}) if isinstance(d.get("savefile"), dict) else {}
    sv["default_directory"] = "Z:\\ki-downloads-gesperrt"
    d["savefile"] = sv
    return d


def handel_vorrang(titel, prozess, cfg=None, art=None):
    """REIN RECHNEND (Finn 03.12.2026: „Puls Prio 1 … dass sie sich nicht in die Quere kommen“): echtes Handelsfenster — Puls-Chrome, MT5/Orderfenster/
    Chart am Titel oder Handels-Prozess → Grund, sonst ''. Anders als handels_fenster KEIN Stopp für fremde/unklare Browser (Atlas ist dort frei)."""
    cfg = cfg or {}
    # 0.9.16 (Auftrag b0453ee6, 03.12.2026 04:39 UTC): das Puls-Chrome stand mit dem Prophos-Tab im LEERLAUF vorn — „Puls-Chrome vorn“ hielt Atlas
    # minutenlang in der Pause, obwohl Puls nichts tat. Vorrang hat nur ein echtes Handelsfenster (Titel/Prozess); ob Puls arbeitet, sagt das Panel.
    g = titel_gesperrt(titel, cfg.get("sperr_titel") or (), cfg.get("sperr_muster") or ())
    if g:
        return f"Handelsfenster „{str(titel)[:50]}“ vorn"
    g = prozess_gesperrt(prozess, cfg.get("sperr_prozesse") or ())
    return f"Handels-Prozess {str(prozess)[:30]} vorn" if g else ""


FALSCHES_CHROME_TEXT = ("Vorn ist das Puls-Chrome, nicht dein Atlas-Chrome — dort nicht klicken. Hole das Atlas-Chrome nach vorn: "
                        "url_oeffnen mit https://www.google.com, dann dort Plus und das Lesezeichen anklicken.")


def falsches_chrome(art):
    """REIN: Eingabe ginge ins Puls-Chrome (Leerlauf) → Hinweis ans Modell statt Pause; '' sonst."""
    return FALSCHES_CHROME_TEXT if art == "puls_chrome" else ""


def handels_fenster(titel, prozess, cfg=None, art=None):
    """REIN RECHNEND: liegt hier ein Handels-Fenster (Titel, Prozess oder Browser außerhalb des KI-Profils)? → Grund oder ''.
    art = browser_art(…) des Fensters; None = alte Aufrufer ohne Kennung (dann nur Titel/Prozess)."""
    cfg = cfg or {}
    if art == "puls_chrome":
        return "Puls-Chrome (ganzes Fenster gesperrt)"
    if art == "browser_fremd" and not browser_freigegeben(art, prozess, cfg.get("erlaubte_browser") or STANDARD_BROWSER):
        return f"Browser {os_basis(prozess)} außerhalb des KI-Profils (nur das KI-Chrome ist erlaubt; normales Chrome nur per lokaler Einstellung)"
    if art == "unbekannt":
        return f"Fenster/Prozess {os_basis(prozess) or '?'} nicht sicher zuzuordnen (Browser-Profil bzw. Prozess unlesbar) — im Zweifel gesperrt"
    g = titel_gesperrt(titel, cfg.get("sperr_titel") or (), cfg.get("sperr_muster") or ())
    if g:
        return f"Fenster „{str(titel)[:60]}“ ({g[:40]})"
    g = prozess_gesperrt(prozess, cfg.get("sperr_prozesse") or ())
    return f"Prozess {str(prozess)[:40]} ({g})" if g else ""


def agent_fenster_wert(art_vorn, art_ziel):
    """REIN RECHNEND (KA3d, Pflichtfeld des Kopfs): True NUR, wenn das Fenster vorn UND das Fenster unter dem Ziel das eigene KI-Chrome sind
    (Befehlszeilen-Erkennung). Alles andere — Puls-Chrome, fremder Browser, unklar, kein Browser — False."""
    return art_vorn == "ki_browser" and art_ziel == "ki_browser"


def adresse_bereinigen(roh):
    """REIN RECHNEND (KA3d): Text der Adressleiste → Adresse, wie Chrome sie zeigt (oft ohne „https://“ — wird NICHT ergänzt, der Kopf
    liest den Host auch ohne Schema), oder '' wenn es keine Adresse ist (leer, Leerzeichen = gerade getippter Suchtext, zu lang,
    javascript:/data:/file:)."""
    t = str(roh or "").strip()
    if not t or len(t) > 2000 or any(c.isspace() for c in t):
        return ""
    if re.match(r"^(javascript|data|file|vbscript):", t, re.I):
        return ""
    return t


def url_erlaubt(url):
    """REIN RECHNEND (S3): nur https, kein Handels-Host (auch keine Unter-Domain), kein localhost/IP. → (ok, grund)."""
    from urllib.parse import urlsplit
    u = str(url or "")
    if not re.fullmatch(r"https://[^\s\"'<>]{4,500}", u):
        return False, "url_oeffnen nur mit https://-Adresse"
    try:
        host = (urlsplit(u).hostname or "").lower().rstrip(".")
    except ValueError:
        return False, "Adresse nicht lesbar"
    if not host or "." not in host or re.fullmatch(r"[\d.]+|\[?[0-9a-f:]+\]?", host) or host == "localhost":
        return False, "nur echte Domains (kein localhost, keine IP)"
    for g in GESPERRTE_HOSTS:
        if host == g or host.endswith("." + g):
            return False, f"{g} ist eine Handels-Adresse — öffnet der Helfer nie"
    return True, ""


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
      passwortfeld (True/False/None = nicht prüfbar), fokus, art_vorn/art_ziel (browser_art), puls_laeuft (Datei-Sperre, Echo-Mutex
      oder Panel meldet Arbeit über /api/beschaeftigt — nicht erreichbar zählt als Arbeit).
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
    if typ in ("foto", "warten", "zwischenablage"):                  # nur schauen/warten/Zwischenablage lesen: keine Eingabe am PC — Master/Slave 1 03.12.2026: auch
        return True, "", ""                                          # während der Mensch-Pause (sonst endete schon das erste Foto mit „mensch“)
    if (lage.get("mensch_bis") or 0) > jetzt:
        return False, "mensch", "Mensch am PC — Pause"
    if lage.get("puls_laeuft"):
        return False, "puls", "Puls/Panel arbeitet gerade auf diesem PC" + (f" ({str(lage.get('puls_grund'))[:120]})" if lage.get("puls_grund") else "")
    if ATLAS_FREI:
        # Vorfall 03.12.2026 04:04:58 UTC (Plan f1ce094e): Echo hatte das MT5 für den Start vorn, Atlas klickte das Chrome nach vorn. Vorrang heißt
        # auch: steht ein Handelsfenster (MT5, Orderfenster, Chart, Puls-Chrome) vorn oder unter dem Ziel, gibt Atlas dort KEINE Eingabe — er wartet.
        # Nur „Adresse öffnen“ bleibt möglich (klickt nicht hinein; ob Puls gerade arbeitet, ist oben schon geprüft).
        # 0.9.30 (Finn 03.12.2026, Auftrag 565658c9: TradingView-Chart stand 6 min VOR dem nächsten Start nur vorn, Atlas durfte nicht einmal Paint
        # starten — „Atlas arbeitet, bis Puls WIRKLICH startet“): ein Handelsfenster, das nur vorn steht, hält Atlas nicht mehr auf. Gesperrt bleibt
        # jede Eingabe INS Handelsfenster: mit Koordinate zählt das Fenster unter dem Ziel, ohne Koordinate (Tippen/Tasten/Rad) das Fenster vorn.
        # Programm starten/Adresse öffnen geben keine Eingabe hinein. Arbeitet Puls wirklich, greift oben puls_laeuft bzw. die Freigabe des Backends.
        if typ not in ("url_oeffnen", "programm_starten"):
            mit_ziel = typ in MIT_KOORDINATEN and lage.get("titel_ziel") is not None
            for t, p, a in ((("titel_ziel", "prozess_ziel", "art_ziel"),) if mit_ziel else (("titel_vorn", "prozess_vorn", "art_vorn"),)):
                g = handel_vorrang(lage.get(t), lage.get(p), cfg, lage.get(a))
                if g:
                    return False, "puls", g.replace(" vorn", "") + " ist das Ziel — dort gibt Atlas nichts ein (Puls/Echo-Fenster)"
            # 0.9.18: mit Koordinate zählt nur das Fenster UNTER dem Ziel (Taskleiste/anderes Programm anklicken bleibt möglich), ohne Koordinate das vorn
            if typ not in ("foto", "warten") and falsches_chrome(lage.get("art_ziel") if (typ in MIT_KOORDINATEN and lage.get("titel_ziel") is not None) else lage.get("art_vorn")):
                return False, "falsches_chrome", FALSCHES_CHROME_TEXT
        return True, "", ""
    if not str(lage.get("titel_vorn") or "").strip() and not str(lage.get("prozess_vorn") or "").strip():
        return False, "fenster_unbekannt", "Vordergrundfenster nicht feststellbar — ohne das wird nicht geklickt/getippt"
    atlas_vorn = lage.get("art_vorn") == "browser_fremd" and ist_atlas(lage.get("profil_vorn"), cfg)   # ATC1: Profil, nie Titel
    atlas_ziel = atlas_vorn and lage.get("art_ziel") == "browser_fremd" and lage.get("hwnd_ziel") is not None and lage.get("hwnd_ziel") == lage.get("hwnd_vorn")
    for t, p, a, at in (("titel_vorn", "prozess_vorn", "art_vorn", atlas_vorn), ("titel_ziel", "prozess_ziel", "art_ziel", atlas_ziel)):
        code, g = fenster_sperre(lage.get(t), lage.get(p), cfg, lage.get(a), atlas=at, nur_oeffnen=typ == "url_oeffnen")
        if code:
            return False, code, g + (" — Handels-Fenster, dort klickt nur Puls oder Finn" if code == "handelsfenster" else "")
    tasten = (aktion or {}).get("tasten")
    if typ == "taste" and atlas_taste(tasten) and taste_gesperrt(tasten) and not atlas_vorn:   # ATC1: Strg+T/Strg+Tab nur im Atlas-Chrome
        return False, "taste_gesperrt", f"Kombination {tasten} nur im Chrome-Profil „Atlas“ — hier gesperrt"
    # KA5: im freigegebenen normalen Chrome zusätzlich: dasselbe Fenster vorn/Ziel, eingestelltes Profil, Adresse in erlaubte_domains
    code, g = fremd_fenster_pruefen(lage, cfg, mit_adresse=typ != "url_oeffnen", typ=typ, tasten=tasten)
    if code:
        return False, code, g
    if typ == "url_oeffnen":   # S1/S2: Ziel-Adresse — Prophos/lokal nie, im normalen Chrome nur erlaubte Domains (ATC1: im Atlas-Chrome alle außer Sperren)
        ziel = url_ziel(cfg.get("erlaubte_browser"))
        code, g = url_ziel_pruefen((aktion or {}).get("text") or (aktion or {}).get("url"), ziel, cfg.get("erlaubte_domains"),
                                   atlas=ziel == "browser_fremd" and bool(cfg.get("atlas_profil")) and cfg.get("chrome_profil") == cfg.get("atlas_profil"))
        if code:
            return False, code, g
    if typ in ("tippen", "taste") and taste_schreibt(aktion):
        ok, code, grund = passwort_entscheid(lage.get("passwortfeld"), lage.get("fokus"), aktion)
        if not ok:
            return False, code, grund
    return True, "", ""


def taste_schreibt(aktion):
    """REIN RECHNEND: erzeugt diese Aktion Text im fokussierten Feld? tippen immer; taste bei Buchstabe/Ziffer/Leertaste ohne Strg/Alt/Win
    oder Strg+V/Umschalt+Einfg (Einfügen). Navigation (Enter, Tab, Pfeile, Esc, Strg+A …) nicht."""
    if (aktion or {}).get("typ") == "tippen":
        return True
    try:
        mods, haupt = taste_zerlegen((aktion or {}).get("tasten"))
    except ValueError:
        return True
    if "ctrl" in mods and haupt == "v":
        return True
    if any(m in mods for m in ("ctrl", "alt", "win")):
        return False
    return len(haupt) == 1 or haupt == "space"


FOKUS_ADRESSLEISTE = ("adressleiste",)


def passwort_entscheid(passwortfeld, fokus, aktion):
    """REIN RECHNEND (W1, fail-closed): darf in das fokussierte Feld geschrieben werden?
      · Passwort-/Code-/Kartenfeld (UI Automation oder Name des Felds) → nie
      · nicht erkennbar (None, z. B. Chrome ohne UI Automation) → nur, wenn der Kopf den Schritt ausdrücklich mit kein_passwortfeld: true
        markiert (er sieht das Foto und sagt damit: kein Passwortfeld sichtbar)
      · erkennbar kein Passwortfeld → ja. → (ok, code, grund)"""
    if str(fokus or "").lower() in FOKUS_ADRESSLEISTE:   # Prüfer-Auflage SOLL 2: getippte Adresse + Enter umginge die Domain-Prüfung
        return False, "domain_nicht_erlaubt", "Fokus in der Adressleiste — Adressen nur über url_oeffnen (Domain-Prüfung), nie getippt"
    if passwortfeld is True or str(fokus or "").lower() in GEHEIM_FOKUS:
        return False, "passwort", "Passwort-/Code-/Kartenfeld hat den Fokus — Version 0 schreibt dort nicht"
    if passwortfeld is None:
        if (aktion or {}).get("kein_passwortfeld") is True:
            return True, "", ""
        return False, "passwort_unklar", ("Nicht erkennbar, ob ein Passwortfeld den Fokus hat — nur mit kein_passwortfeld: true vom Kopf "
                                          "(Foto zeigt kein Passwortfeld)")
    return True, "", ""


def eingabe_von_mensch(extra, marke):
    """REIN RECHNEND (W3): jede Eingabe, die NICHT unsere Marke trägt, zählt als „jemand anderes am PC“ — auch eingespeiste (Parsec,
    Fernsteuerung, Puls selbst). Lieber zu oft Pause als ein Klick zwischen fremde Eingaben."""
    return int(extra or 0) != int(marke)


def haken_tot(letzte_eingabe_ms, haken_ms, toleranz_ms=1500):
    """REIN RECHNEND (W3): Windows meldet eine Eingabe (GetLastInputInfo), die der Haken nicht gesehen hat → Haken abgehängt.
    Werte in ms des Windows-Tick-Zählers (32 Bit, Überlauf nach ~49 Tagen beachten)."""
    if letzte_eingabe_ms is None or haken_ms is None:
        return False
    d = (int(letzte_eingabe_ms) - int(haken_ms)) & 0xFFFFFFFF
    return toleranz_ms < d < 0x7FFFFFFF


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


def browser_liste_text(fenster):
    """REIN RECHNEND (KA3c-Auflage 3): Log-Zeile, welches Browser-Fenster der Helfer wofür hält — [(art, prozess, titel)] → Text."""
    if not fenster:
        return "Browser erkannt: keiner offen"
    teile = [f"{a or '?'} · {os_basis(p) or '?'} · „{str(t or '')[:40]}“" for a, p, t in sorted(fenster, key=lambda x: (str(x[0]), str(x[2])))]
    return "Browser erkannt: " + " | ".join(teile)


# ── Status-Zeile ─────────────────────────────────────────────────────────────
def status_zeile(zustand, auftrag=None, grund=None):
    """REIN RECHNEND: eine Zeile für Finn (Statusfenster + Log)."""
    if zustand in ("arbeitet", "denkt"):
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


# ── KH1 (03.12.2026, Finn: „oben rechts so ein Feld: ‚Mensch am PC, deswegen pausiert. Hier klicken, um weiterzumachen‘“) ──
WEITER_FRIST_S = (3.0, 5.0)             # nach „Weiter“: so lange Zeit, die Maus wegzunehmen (gestreut), Bewegungen darin zählen nicht


def schritt_klartext(aktion):
    """REIN RECHNEND: Schritt für Finn in Klartext — nie getippter Text, nie Koordinaten."""
    a = aktion if isinstance(aktion, dict) else {}
    t = str(a.get("typ") or "")
    namen = {"klick": "klickt", "doppelklick": "doppelklickt", "rechtsklick": "Rechtsklick", "maus_bewegen": "bewegt die Maus",
             "scrollen": "scrollt", "foto": "schaut auf den Bildschirm", "warten": "wartet kurz", "url_oeffnen": "öffnet eine Seite",
             "programm_starten": "startet ein Programm", "datei": "Datei-Aktion", "befehl_ausfuehren": "führt einen Befehl aus",
             "installer_starten": "startet ein Setup", "pc_neustart": "Neustart", "pc_herunterfahren": "fährt herunter"}
    if t == "tippen":
        return f"tippt ({len(str(a.get('text') or ''))} Zeichen)"
    if t == "taste":
        return "drückt " + str(a.get("tasten") or "eine Taste")[:30]
    return namen.get(t, t or "…")


def anzeige_zustand(zustand, aktion=None, grund=None, weiter_in=None, noch_s=None):
    """REIN RECHNEND (KH1 + Zusatz Master 03.12.2026: „dieselben Zustände wie die Atlas-Pille in Prophos“): was das Fenster oben rechts zeigt →
    {punkt, text, unter, knopf, farbe}. punkt = Farbe des Punkts vorn (gruen arbeitet · gelb pausiert · grau wartet/aus · rot braucht dich),
    text = kurzes Wort + Detail. knopf nur bei Pause wegen Mensch am PC (Puls hat Vorrang — dort KEIN Knopf). Nur Anzeige, keine Logik."""
    def rest(s):
        return f" (noch {int(s + 0.999)} s)" if s is not None and s > 0 else ""
    g = str(grund or "")
    if weiter_in is not None and weiter_in > 0:
        return {"punkt": "gelb", "text": "pausiert — gleich weiter" + rest(weiter_in), "unter": "Maus bitte jetzt wegnehmen", "knopf": False, "farbe": "gelb"}
    if zustand == "mensch" and noch_s is not None and noch_s <= 0:   # 0.9.22: Pause abgelaufen, nächster Takt holt gleich ab — kein Knopf mehr nötig
        return {"punkt": "gelb", "text": "pausiert — macht gleich weiter", "unter": "", "knopf": False, "farbe": "gelb"}
    if zustand == "mensch":
        return {"punkt": "gelb", "text": "pausiert — Mensch am PC" + rest(noch_s), "unter": "", "knopf": True, "farbe": "gelb"}
    if zustand == "gesperrt" and re.search(r"puls|panel", g, re.I):
        m = re.search(r"\(noch [^)]*\)", g)
        return {"punkt": "gelb", "text": "pausiert — Puls arbeitet" + (" " + m.group(0) if m else ""), "unter": "Puls hat Vorrang",
                "knopf": False, "farbe": "gelb"}
    if zustand == "gesperrt":
        return {"punkt": "gelb", "text": "pausiert — " + (g[:50] or "gesperrt"), "unter": "", "knopf": False, "farbe": "gelb"}
    if zustand == "denkt":   # 0.9.23 (Finn 03.12.2026: „was macht Atlas gerade?“): Foto ist bei der KI, der PC wartet auf den nächsten Schritt
        return {"punkt": "gruen", "text": "arbeitet — KI wertet aus", "unter": "entscheidet den nächsten Schritt", "knopf": False, "farbe": "gruen"}
    if zustand == "arbeitet":
        t_ = str((aktion if isinstance(aktion, dict) else {}).get("typ") or "")
        if t_ == "foto":
            return {"punkt": "gruen", "text": "arbeitet — Atlas macht ein Foto", "unter": "geht danach an die KI", "knopf": False, "farbe": "gruen"}
        return {"punkt": "gruen", "text": "arbeitet — " + (("Atlas führt aus: " + schritt_klartext(aktion)) if t_ else schritt_klartext(aktion)),
                "unter": "", "knopf": False, "farbe": "gruen"}
    if zustand == "aus":
        return {"punkt": "grau", "text": "aus — " + (g[:50] or "Not-Aus"), "unter": "", "knopf": False, "farbe": "grau"}
    if zustand == "fehler":
        return {"punkt": "rot", "text": "braucht dich — Backend nicht erreichbar", "unter": g[:60], "knopf": False, "farbe": "rot"}
    return {"punkt": "grau", "text": "wartet auf Auftrag", "unter": "", "knopf": False, "farbe": "grau"}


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


RUHE_ZEILEN_ANTEIL = 0.08   # so viele Bildzeilen dürfen sich zwischen zwei Fotos unterscheiden und der Bildschirm gilt trotzdem als ruhig


def foto_zeilen(daten):
    """REIN RECHNEND: Bildzeilen eines PNG aus png_rgb (8 Bit RGB, ohne Filter) → Liste von Zeilen-Bytes; alles andere (JPEG, fremdes PNG) → None."""
    try:
        if not daten.startswith(b"\x89PNG\r\n\x1a\n") or daten[12:16] != b"IHDR":
            return None
        w, h, tiefe, art = struct.unpack(">IIBB", daten[16:26])
        if tiefe != 8 or art != 2:
            return None
        pos, idat = 8, []
        while pos + 8 <= len(daten):
            n, typ = struct.unpack(">I", daten[pos:pos + 4])[0], daten[pos + 4:pos + 8]
            if typ == b"IDAT":
                idat.append(daten[pos + 8:pos + 8 + n])
            pos += 12 + n
        roh, z = zlib.decompress(b"".join(idat)), 1 + w * 3
        return [roh[i:i + z] for i in range(0, h * z, z)] if len(roh) == h * z else None
    except Exception:
        return None


def foto_ruhig(alt, neu, anteil=RUHE_ZEILEN_ANTEIL):
    """REIN RECHNEND (Tempo, Finn 03.12.2026 — Auftrag d3d8d131 am PC von Chris: der Bytes-Vergleich war NIE gleich, weil das eigene Badge pulsiert und die
    Uhr läuft → jeder Klick wartete die vollen ~3 s): zwei Fotos gelten als ruhig, wenn sich höchstens `anteil` der Bildzeilen unterscheidet (Badge ≈ 5 %,
    Uhr/Schreibmarke ≈ 2 %). alt/neu = Zeilenlisten aus foto_zeilen; nicht lesbar oder andere Größe → nicht ruhig."""
    if not alt or not neu or len(alt) != len(neu):
        return False
    return sum(1 for a, b in zip(alt, neu) if a != b) <= anteil * len(neu)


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


# ── KA3e: alle Kürzel, mit denen der Helfer einen Schritt verweigert oder abbricht (Feld code in /ki/helfer/melden) ──
# Eine Konstante für den Kopf-Test (ki_kopf) zum Gegenprüfen; der Selbsttest sorgt dafür, dass jedes im Code benutzte Kürzel hier steht.
VERWEIGERUNG = {
    "aktion_nicht_erlaubt": "Aktions-Typ steht nicht in der lokalen Erlaubnisliste dieses PCs",
    "aktion_ungueltig": "Aktion falsch geformt (Koordinaten, Text zu lang, Enter im Text, URL gesperrt …)",
    "taste_gesperrt": "Tastenkombination gesperrt (Windows-Taste, Strg+Alt, F-Tasten außer F5, Alt+F4, Alt+Tab, Einfügen, Handels-Kürzel)",
    "not_aus": "Not-Aus (Taste, Stopp-Datei, Statusfenster zu) oder Eingabe-Haken abgehängt",
    "gesperrt": "Backend meldet frei: false",
    "frei_alt": "Freigabe vom Backend zu alt (vor der Aktion > 15 s, beim Tippen > 20 s)",
    "bildschirm_gesperrt": "Bildschirm gesperrt bzw. Sicherheits-Desktop vorn",
    "mensch": "jemand anderes macht Eingaben (Maus/Tastatur, Parsec, Puls)",
    "puls": "Puls/Panel arbeitet (Panel-Tür, Handlauf-Sperre, Echo-Tipp-Sperre)",
    "fenster_unbekannt": "Vordergrundfenster nicht feststellbar",
    "handelsfenster": "Handels-Fenster, Puls-Chrome oder fremder/unklarer Browser vorn oder unter dem Ziel",
    "shell": "Konsole/Shell (cmd, PowerShell, Terminal, Python, Ausführen-Dialog, Explorer) vorn oder unter dem Ziel",
    "system": "System-Werkzeug (Registry, Task-Manager, Systemsteuerung, Einstellungen, UAC …) vorn oder unter dem Ziel",
    "dateidialog": "Datei-Dialog (Speichern unter, Öffnen, Hochladen) vorn oder unter dem Ziel",
    "domain_nicht_erlaubt": "normales Chrome: Adresse unlesbar, nicht in erlaubte_domains oder Prophos/lokal (hart) — auch Prophos-Fenstertitel",
    "datei_geschuetzt": "Programm-Fenster zeigt eine geschützte oder nicht vom Helfer geöffnete Datei (z. B. wiederhergestellter Editor-Tab mit der Config)",
    "passwort": "Passwort-/Code-/Kartenfeld hat den Fokus",
    "passwort_unklar": "nicht erkennbar, ob ein Passwortfeld den Fokus hat (ohne kein_passwortfeld vom Kopf)",
    "vordergrund_gewechselt": "Vordergrundfenster hat während der Aktion gewechselt (z. B. Puls holt sein Fenster) — sofort losgelassen",
    "fehler": "unerwarteter Fehler beim Ausführen",
    "uac": "Setup verlangt Administratorrechte (UAC) — der sichere Desktop nimmt keine Eingaben von außen an, nur ein Mensch am PC",
    "keine_ruhe": "Prophos meldet den PC nicht als ruhig (neustart_erlaubt fehlt) — kein Neustart/Setup",
}
VERWEIGERUNG_KUERZEL = tuple(VERWEIGERUNG)
