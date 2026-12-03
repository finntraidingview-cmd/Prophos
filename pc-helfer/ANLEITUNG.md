# KI-Helfer Version 0: Test am PC von Finn

Stand 02.12.2026 (KA3, Version 0.5.1).

**Was es ist:** ein kleines Programm auf dem Windows-PC. Es macht Bildschirmfotos und bewegt die echte Maus und Tastatur, aber nur genau den einen Schritt, den Prophos gerade schickt. Es denkt nicht selbst und kennt keine Firmen.

**Was es nicht kann:**
- Es klickt und tippt nie in Handels-Fenstern: TopstepX, MetaTrader 5 (ganzes Programm), TradingView (auch Chart-Tabs wie „NQ1! 27,238 ▼ …“). Geprüft wird am Fenster vorn und am Fenster unter dem Mauszeiger, nach Titel, Programmname und Browser-Profil.
- Es drückt keine Handels-Tasten (F9, Umschalt+B/S, Alt+B/S, Strg+B/S).
- **Keine Windows-Werkzeuge:** Es klickt und tippt nie in Konsolen und im Windows-Explorer. Dazu zählen Eingabeaufforderung, PowerShell, Windows Terminal, Python-Konsole und der Ausführen-Dialog (Kürzel `shell`).
- Ebenso tabu sind Registrierungs-Editor, Task-Manager, Systemsteuerung, Einstellungen, Benutzerkontensteuerung, Startmenü und Suche (Kürzel `system`).
- **Keine System-Tasten:** Gesperrt sind die Windows-Taste in jeder Kombination, Strg+Alt+…, Alt+F4, Alt+Tab, Strg+Umschalt+Esc und Strg+Esc, dazu alle Funktionstasten außer F5.
- Es tippt nicht, wenn ein Passwort-, Code- oder Kartenfeld aktiv ist. **Einfügen (Strg+V, Umschalt+Einfg) ist immer gesperrt**, denn die Zwischenablage kann Zugangsdaten enthalten.
- **Browser:** Klicken und Tippen geht nur im eigenen KI-Chrome (Profil `%LOCALAPPDATA%\Prophos\ki-chrome`). Das **Puls-Chrome ist ganz gesperrt**, egal welcher Tab vorn ist; erkannt wird es am Profil bzw. am Debug-Port 9333, nicht am Titel. Jedes andere Browser-Fenster und jedes Fenster, das sich nicht sicher zuordnen lässt, ist ebenfalls gesperrt.
- **Adressen** öffnet er nur im KI-Chrome und nie TradingView, TopstepX, Tradovate, Fusion oder MetaTrader.
- **Downloads und Datei-Dialoge:** Im KI-Chrome fragt Chrome vor jedem Download nach dem Speicherort. In Datei-Dialogen (Speichern unter, Öffnen, Hochladen) klickt und tippt der Helfer nie (Kürzel `dateidialog`). Ein Download bleibt also stehen, bis ein Mensch entscheidet. Das gilt nur für das KI-Chrome-Profil, nicht für das Puls-Chrome oder Finns Chrome.
- **Tippen:** höchstens 60 Zeichen je Schritt, kein Enter und kein Tab im Text (dafür gibt es eine eigene Taste).
- **Passwortfelder:** Kann er nicht erkennen, ob ein Passwortfeld aktiv ist, tippt er nur, wenn der Kopf ausdrücklich „kein Passwortfeld“ angibt.
- **Prüfung:** vor JEDEM Klick, jeder Taste, jedem Zeichen und jedem Mausrad-Schritt neu.
- **Erlaubte Aktionen legt nur dieser PC fest:** Standard sind Foto, Maus bewegen, Klick, Doppelklick, Scrollen, Warten und Adresse öffnen. **Tippen, Tasten und Rechtsklick sind aus.** Einschalten geht nur in der Datei `ki_helfer_config.json` am PC (siehe Abschnitt 5); Prophos kann das nicht ändern.
- Er arbeitet nie, solange Prophos den PC sperrt, das Panel einen Lauf meldet (jeder TradingView-/TopstepX-Lauf von Puls, MT5-Orders, Polar, K3), der Bildschirm gesperrt ist oder jemand anderes Eingaben macht (du, Parsec oder Puls selbst). **Ohne laufendes Panel tut er nichts**, weil er dann nicht weiß, ob Puls arbeitet.

**Test-PC:** „Finn+Pascal“ (**pc-2zc2we**). Dort laufen Puls-Chrome und Echo. Die Probe also nur machen, wenn in Prophos in der nächsten Stunde **kein Start** auf diesem PC steht.

**Voraussetzung KB2 (Vorrang):** In `C:\mt5-copier` liegt `ki_vorrang.json` mit `{"vorrang": true}`. Nur dann sehen Puls und Echo den Helfer und haben Vorrang. Ohne diese Datei macht der Helfer **keine einzige Eingabe**, er steht dann auf „gesperrt (KB2-Vorrang am PC aus)“. Auf PCs ohne die Datei ist der Vorrang-Kern im Panel komplett stumm.

**Voraussetzung:** Python mit **comtypes** (kommt mit pywinauto, auf den Prophos-PCs installiert).
- Ohne comtypes erkennt der Helfer Passwortfelder im Browser nicht und kann die Adresse des KI-Chrome nicht lesen. Die Adresse bleibt dann leer, und jeder Klick im KI-Chrome endet beim Kopf in „braucht Finn“.
- Für Stufe 1 (nur beobachten) ist comtypes nicht nötig.
- Pillow ist optional; ohne Pillow schickt der Helfer PNG statt JPEG.

---

## 1. Dateien auf den PC bringen (einmal)

Am Mac im Terminal (baut ein Paket nur mit dem Helfer-Ordner, ohne Zugangsdaten):

```bash
git -C /Applications/Prophos archive --format=zip -o "$HOME/Desktop/ki-helfer.zip" ka3-pc-helfer pc-helfer
```

1. `ki-helfer.zip` per Parsec auf den Schreibtisch des PCs legen.
2. Am PC: Rechtsklick auf die Datei → **Alle extrahieren…** → als Ziel `C:\mt5-copier` eintragen → **Extrahieren**.
3. **Fertig, wenn** es den Ordner `C:\mt5-copier\pc-helfer` gibt und darin `start-ki-helfer.bat` liegt.

Der Helfer liest den Schlüssel dieses PCs selbst aus `C:\mt5-copier` (`code_token.txt` und `pc_id.json`). Beide Dateien sind auf diesem PC schon da. Du musst nichts eintippen.

## 2. Probe unter Aufsicht: Reihenfolge

Der Prüfer hat die Probe nur **unter Aufsicht und in einer Trade-Lücke** freigegeben. Die Schritte bitte genau in dieser Reihenfolge, und erst zum nächsten, wenn der vorige stimmt. Wenn etwas nicht wie beschrieben aussieht: aufhören, `ki_helfer.log` an den Master schicken.

### 2a. Nur beobachten (Helfer gibt nichts ein): Puls-Erkennung belegen
Hier laufen Panel und Puls **normal** weiter.
1. `start-ki-helfer-beobachten.bat` doppelklicken. Oben rechts erscheint das kleine Fenster „Prophos KI-Helfer“. Der Helfer bewegt in diesem Modus **nichts**.
2. In `ki_helfer.log` (im Helfer-Ordner, mit dem Editor öffnen) steht eine Zeile **„Browser erkannt: …“**. Prüfen:
   - Das Puls-Chrome (das mit TradingView) steht dort als **puls_chrome**.
   - Ein normales Chrome, falls offen, steht als **browser_fremd**.
   - Später das KI-Chrome als **ki_browser** (siehe 2c). Öffnet oder schließt sich ein Browser-Fenster, kommt eine neue Zeile.
3. In Prophos für ein Konto **dieses PCs** einmal „↻ Balance lesen“ drücken. Solange Puls liest, muss im kleinen Fenster **„KI-Helfer: gesperrt (Puls/Panel: …)“** stehen, danach wieder „wartet“.
   - Steht auch ohne Puls-Lauf oft „gesperrt“, ist das kein Fehler: Das Panel meldet jeden laufenden Auftrag.
4. Das kleine Fenster schließen und das schwarze Attrappe-Fenster auch schließen.

### 2b. Not-Aus und „Mensch am PC“ belegen (Maus bewegt sich nur, kein Klick)
1. In Prophos prüfen: In der nächsten Stunde steht **kein Start** auf diesem PC. Sonst Puls für diesen PC pausieren.
   - Panel **nicht beenden**, sonst macht der Helfer nichts.
   - Das Puls-Chrome minimieren und den **Editor** maximiert nach vorn holen; über dem Puls-Chrome bewegt der Helfer die Maus nicht.
2. `start-ki-helfer-probe.bat` doppelklicken und auf die Frage **PROBE** eintippen. Die Maus fährt in ruhigen Bögen an 4 Stellen.
3. Belegen, dass jeder dieser Wege den Helfer stoppt (jedes Mal die Probe neu starten):
   - **Pause** oder **F12** dreimal schnell drücken → kleines Fenster „gestoppt (Not-Aus-Taste)“, die Maus steht.
   - Das **kleine Fenster schließen** → der Helfer endet.
   - Die eigene Maus kurz bewegen → „Pause — Mensch am PC“.
   - **Über Parsec** die Maus bewegen und eine Taste drücken → ebenfalls „Pause — Mensch am PC“.
4. **Fertig, wenn** alle vier Wege gestoppt bzw. pausiert haben und im Log je Weg eine Zeile steht.

### 2c. Erste Klicks (erst wenn die Prophos-Sperre live ist)
Das geht erst, wenn Slave 1 die Prophos-Türen gebaut hat **und** Prophos den PC frei meldet (kein Trade, kein Start in 45 min).
- **Erlaubt:** Fotos, Mausbewegung, **Klick nur im KI-Chrome** und **Tippen nur im Editor** (Notepad).
- Tippen ist im Standard aus. Für den Editor-Test legt Finn im Helfer-Ordner die Datei `ki_helfer_config.json` an, mit diesem Inhalt:
  `{"erlaubte_aktionen": ["foto", "maus_bewegen", "klick", "doppelklick", "scrollen", "warten", "url_oeffnen", "tippen"]}`
  Nach dem Test die Datei wieder löschen. Ohne die Datei gilt der Standard.
- **Kein Tippen im Browser** in dieser Probe. Einfügen (Strg+V) ist ohnehin immer gesperrt.
- Du sitzt dabei und hast die Hand an **Pause/F12**.
- Der Helfer läuft dann mit `start-ki-helfer.bat`, nicht mit der Probe-Datei.

Ohne Aufsicht darf der Helfer erst laufen, wenn der gegenseitige Ausschluss mit Puls/Echo (KB2, siehe Abschnitt 6) geprüft und auf dem PC ausgerollt ist.

## 3. Echter Betrieb mit Prophos (erst wenn Slave 1 die Türen gebaut hat)

**`start-ki-helfer.bat`** doppelklicken. Das kleine Fenster oben rechts zeigt immer, was gerade los ist:

| Anzeige | Bedeutung |
|---|---|
| KI-Helfer: wartet | kein Auftrag, fragt alle 8–15 s nach |
| KI-Helfer: arbeitet an Auftrag … | führt gerade einen Schritt aus |
| KI-Helfer: gesperrt (…) | Prophos lässt ihn nicht (z. B. Trade läuft) |
| KI-Helfer: Pause — Mensch am PC | du warst an Maus/Tastatur, er wartet 5–10 s nach deiner letzten Eingabe |
| KI-Helfer: Backend nicht erreichbar | Internet weg oder Prophos-Tür noch nicht da |
| KI-Helfer: gestoppt (…) | Not-Aus |

Es gibt noch **keinen Autostart**. Nach einem Neustart des PCs läuft der Helfer nicht, bis du ihn wieder startest.

## 3b. Ohne Lotse: das Panel holt, startet und hält den Helfer (KE1, ab Helfer 0.9.2)

Standard ist **aus**. Ohne die Schritte unten verhält sich der PC genau wie vorher.

**Einschalten.** Alle drei Bedingungen müssen gelten:
1. **Am PC:** Im Ordner `C:\mt5-copier\pc-helfer` die Datei `ki_helfer_config.json` anlegen (oder ergänzen) mit `"autostart": true`.
   - Beispiel: `{"autostart": true}`
   - Prophos schreibt diese Datei nie.
2. **In Prophos:** Der PC steht in der KI-Einstellung unter `pcs`.
3. **Panel:** Das Panel hat den KB2-Vorrang. Ohne KB2 startet nichts.

**Was dann passiert.** Das Panel holt die vier Code-Dateien `helfer_kern.py`, `windows_io.py`, `schnappschuss.py` und `ki_helfer.py` über denselben Weg wie `order_bot.py`.
- Es übernimmt nur einen ganzen, fehlerfreien Satz.
- `ki_helfer_config.json` (mit Befehls- und Setup-Liste) und das Log fasst es nie an.
- Dann startet es den Helfer ohne Konsole. Oben rechts erscheint das kleine Statusfenster.
- Es läuft immer höchstens ein Helfer.
- Stirbt er, kommt er mit wachsendem, gestreutem Abstand wieder, höchstens 4-mal je Stunde.
- Gibt es eine neue Helfer-Version, endet der alte erst, wenn er zwei Takte hintereinander nichts zu tun hatte. Danach startet der neue.

**Ausschalten.** Jeder dieser Wege genügt:
- **Lokal:** Statusfenster schließen, Pause/F12 dreimal drücken oder `KI-HELFER-STOP.txt` in den Ordner bzw. auf den Schreibtisch legen.
  - Der Helfer bleibt aus, bis jemand die Datei löscht.
  - Alternativ `"autostart": true` aus der Datei nehmen.
- **Prophos:** PC aus `pcs` nehmen. Der Helfer endet nach wenigen Minuten (meist 1–3, höchstens etwa 7).

**Von Hand gestartete Helfer** (z. B. Proben mit `start-ki-helfer.bat`) fasst das Panel nie an. Neue Dateien legt das Panel nur in `pc-helfer\_neu` bereit. Eingespielt werden sie erst, wenn gerade kein Helfer läuft. Gestartet wird nur ein Satz, zu dem die Marker-Datei `ki_helfer_satz.json` passt.

**Für Entwickler:** Jede Änderung an `helfer_kern.py`, `windows_io.py`, `schnappschuss.py` oder `ki_helfer.py` braucht eine **neue VERSION** in `helfer_kern.py`. Sonst merkt das Panel den neuen Code nicht als neue Version. Der Selbsttest `tools/selftest_ke1_helfer_autostart.py` schlägt fehl, solange `tools/pc_helfer_satz.json` nicht zum Code passt (nachziehen mit `--satz-nachziehen`).

## 3c. Atlas auf einem weiteren PC einrichten (03.12.2026, läuft auf PC von Chris pc-c19p2l; am PC von Aurel wieder abgebaut)

Alles geht vom Mac per Lotse (`pc-fernzugriff/mac/pc.sh` und `do.sh`), niemand muss an den PC. Dateien ohne BOM schreiben (`[IO.File]::WriteAllText`).
Vorher nachsehen, in welchem Ordner das Panel wirklich läuft. Am PC von Chris ist es `C:\mt5-copier\mt5-copier` (das äußere `C:\mt5-copier` ist eine alte Kopie). Dann beide Dateien dort anlegen und in die Helfer-Config zusätzlich `"mt5_ordner": "<dieser Ordner>"` schreiben.
1. `C:\mt5-copier\ki_vorrang.json` mit `{"vorrang": true}` anlegen. Das Panel liest sie alle 60 s, kein Neustart.
2. `C:\mt5-copier\pc-helfer\ki_helfer_config.json` mit `{"autostart": true, "zonen": {"tippen": true}}` anlegen.
3. Chrome-Profil „Atlas“ im normalen Chrome anlegen, ohne Klicks:
   - Ordner `%LOCALAPPDATA%\Google\Chrome\User Data\Profile 1` anlegen (nur wenn es ihn noch nicht gibt).
   - Darin `Preferences` mit `{"profile":{"name":"Atlas","using_default_name":false},"bookmark_bar":{"show_on_all_tabs":true}}`.
   - Darin `Bookmarks` mit den Firmen-Lesezeichen dieser ID (aus den Lesezeichen des normalen Profils übernehmen).
   - Einmal in der Desktop-Sitzung starten: `chrome.exe "--profile-directory=Profile 1" https://www.google.com` (per `do.sh`: PowerShell starten, Zeile tippen).
   - Prüfen: in `Local State` steht `Profile 1 = Atlas`. Den Dialog „Choose your search engine“ einmal bestätigen (Google → Set as default). Öffnet Chrome stattdessen die Profil-Auswahl: dort „Beim Start anzeigen“ ausschalten und die Auswahl schließen.
4. PC in `ki_einstellung.wert.pcs` aufnehmen. Das Panel holt den Helfer in 1–2 min selbst und startet ihn (`ki_helfer_status.json`, erste Log-Zeile nennt Profil „Atlas“).
5. **Einziger Handgriff für einen Menschen:** im Atlas-Chrome bei jeder Firma einmal anmelden und das Passwort speichern. Das neue Profil hat keine Logins.

Abbauen: PC aus `ki_einstellung.wert.pcs` nehmen (Helfer stoppt selbst), `ki_vorrang.json` und `pc-helfer` löschen, Profil „Atlas“ in Chromes Profilverwaltung löschen.

## 4. Sofort stoppen (Not-Aus)

Jeder dieser Wege stoppt den Helfer sofort und lässt eine gedrückte Maustaste los:
- **Pause** oder **F12** dreimal schnell hintereinander drücken
- das kleine Fenster „Prophos KI-Helfer“ schließen
- eine Datei **`KI-HELFER-STOP.txt`** auf den Schreibtisch legen (Inhalt egal)

Liegt die Datei auf dem Schreibtisch, startet der Helfer auch nicht wieder, bis du sie löschst. Die Datei im Helfer-Ordner räumt er beim nächsten Start selbst weg.

## 5. Wo man nachsieht

- `C:\mt5-copier\pc-helfer\ki_helfer.log`: jede Zeile mit Uhrzeit. Was getippt wurde, steht nie darin, nur die Zahl der Zeichen. Der Schlüssel steht nie darin.
- Einstellungen (optional): `ki_helfer_config.json` im Helfer-Ordner.
  - Damit lassen sich weitere gesperrte Fenstertitel, Programme und Tasten **hinzufügen**. Die festen Sperren kann man damit nicht abschalten.
  - `erlaubte_aktionen` legt fest, welche Aktions-Typen der Helfer überhaupt ausführt. Fehlt der Eintrag, gilt der Standard ohne Tippen, Tasten und Rechtsklick.
  - Welche Aktionen gerade erlaubt sind, steht in der ersten Log-Zeile beim Start.
  - `erlaubte_browser` (ab 0.6.0) legt fest, in welchen Browser-Fenstern der Helfer klicken darf. Fehlt der Eintrag, gilt nur das eigene KI-Chrome (ohne Firmen-Logins).
    Mit `{"erlaubte_browser": ["browser_fremd"], "chrome_profil": "Profile 2", "erlaubte_domains": ["tradeify.co"]}` darf er auch im **normalen Chrome** des Benutzers klicken und scrollen, dort sind die Firmen angemeldet.
    `erlaubte_domains` ist die Liste der Seiten, auf denen er dort klicken darf (Unter-Domains eingeschlossen). Ohne Liste geht im normalen Chrome nichts.
    Zur Seite kommt er per Adresse öffnen (nur Domains aus der Liste), nicht über Lesezeichen. Prophos selbst (localhost, prophos.pages.dev, railway.app, supabase.co, Fenster „Prophos“) ist immer gesperrt, auch wenn es in der Liste steht.
    `chrome_profil` ist Pflicht: das Chrome-Profil mit den Firmen-Logins (Verzeichnis wie „Default“/„Profile 2“ oder der Anzeigename). Nur Fenster dieses Profils sind frei.
    Nie frei sind die Profile von Puls und TV-Reader (`tv_chrome_profil`/`tv_reader_profil` aus der config.json des Bots). Ohne `tv_chrome_profil` ist „Default“ nur frei, solange das Puls-Chrome im eigenen Datenordner läuft (der Helfer prüft das vor jedem Klick). Alternativ bestätigt man das am PC mit `"puls_im_eigenen_chrome": true`. Nennt eine Bot-Config (`config.json` oder `config-*.json`) „Default“ als `tv_chrome_profil`, bleibt es immer gesperrt.
    Adressen öffnet er dann in diesem Profil (neuer Tab). Das gilt nur für Chrome, nicht für Edge oder Firefox.
    Geklickt wird nur, wenn das Fenster unter dem Mauspunkt dasselbe ist wie vorn. Kassen-, Login-, Reset- und Auszahlungsseiten bleiben gesperrt, ebenso chrome://-Seiten und lokale Adressen.
    Immer gesperrt bleiben: das Puls-Chrome, Tabs mit TradingView, Tradovate, TopstepX und anderen Handels-Seiten, ein Tab mit unlesbarer Adresse, MT5, Konsolen und Systemfenster.
    Tippen bleibt aus, solange `erlaubte_aktionen` es nicht erlaubt. Prophos kann diese Einstellung nicht aus der Ferne ändern, nur die Datei am PC.
  - Welche Browser erlaubt sind, steht ebenfalls in der ersten Log-Zeile.
  - **Zwei Schlüssel:** Eine Zone wirkt nur, wenn sie **hier in der Datei** offen ist **und** Prophos (Admin-Einstellung je PC) sie für diesen PC freigibt.
    Meldet Prophos nichts oder ist es nicht erreichbar, gilt nur das Schauen im KI-Chrome. Für eine Probe mit der lokalen Attrappe (ohne Prophos) gibt es den
    Schalter `"probe_ohne_backend": true` — er wirkt nur zusammen mit `"backend": "http://127.0.0.1:…"` und öffnet höchstens das Tippen (wie in Abschnitt 2c).
  - **Vor dem Öffnen der Zone `programme`:** im Editor alle Tabs schließen und unter Einstellungen „Sitzung wiederherstellen“ / „Beim Start: neues Fenster“
    einstellen, damit keine alten Dateien wieder aufgehen.
  - **Option (nicht gebaut, braucht einmal Admin):** die Einstellung nach `C:\ProgramData\Prophos\ki` legen und dort für den Benutzer nur Lesen erlauben —
    dann kann auch ein Programm unter dem Benutzer sie nicht mehr ändern.
  - **Wichtig:** `ki_helfer_config.json` (und Bot-`config*.json`, `.bat`-Dateien) **nie im Editor offen lassen**. Der Windows-11-Editor öffnet zuletzt offene
    Dateien beim nächsten Start wieder. Am sichersten: fertige Einstellung als Datei hineinkopieren statt im Editor bearbeiten. Der Helfer bedient im Editor
    ohnehin nur leere Fenster oder Dateien, die er selbst aus einem freigegebenen Ordner geöffnet hat (ab 0.7.3).
    Restlücke: ohne Administratorrechte kann der Helfer die Datei nicht gegen den eigenen Benutzer schützen — darum diese Regel.
  - `zonen` (ab 0.7.0) schaltet ganze Bereiche frei, **nur hier in der Datei am PC**. Prophos kann das nicht aus der Ferne. Fehlt der Eintrag oder ist die Datei kaputt, gilt der enge Standard.
    Beispiel: `{"zonen": {"tippen": true, "programme": true, "dateien": true}, "datei_wurzeln": ["C:\\Prophos-Setup"]}`
    - `tippen`: Text und Tasten in erlaubten Fenstern (z. B. im Editor). Passwort-, Code- und Kartenfelder bleiben immer zu.
      In die Adressleiste des Browsers wird nie getippt, und Strg+L, Alt+D, F6, Strg+T/N/K/E sind gesperrt. Seiten öffnet die KI nur über „Adresse öffnen“ (mit Domain-Prüfung).
      Die Zonen wirken nur, wenn auch Prophos (Kopf) die Aktion erlaubt. Der Kopf kann also enger sein als der PC.
    - `programme`: Programme starten. Ohne eigene Liste nur der Editor. Zusätzlich möglich sind nur Paint und SumatraPDF, mit vollem Pfad:
      `"programme": {"pdf": "C:\\Program Files\\SumatraPDF\\SumatraPDF.exe"}`. Alles andere (Konsolen, Explorer, Office, Notepad++, Browser, MT5, Installer) nie.
      Drucken, Öffnen und „Speichern unter“ sind gesperrt (Tasten und Dialoge), weil diese Dialoge Befehle ausführen können.
    - `dateien`: Dateien kopieren, `.zip` entpacken, Ordner anlegen, Ordner auflisten — nur in den Ordnern aus `datei_wurzeln`.
      Nie: Laufwerk, `C:\\Users` und das Benutzerprofil selbst (nur Unterordner wie `...\\Desktop\\Arbeit`), Windows-, Programm- und System-Ordner, AppData, Autostart,
      Chrome-Profile, `C:\\mt5-copier`, der Helfer-Ordner und Schlüssel-Dateien. Verknüpfungen/Junctions werden nicht verfolgt.
      Nur harmlose Dateien (txt, csv, log, md, pdf, Bilder, zip); Programme und Skripte werden nie kopiert oder entpackt.
      Vorhandene Dateien werden nie überschrieben.
    - `browser_normal`: wie `erlaubte_browser: ["browser_fremd"]` (siehe oben, mit `chrome_profil` und `erlaubte_domains`).
    - Immer gesperrt, egal welche Zone: Handels-Fenster (Puls-Chrome, TradingView, Tradovate, TopstepX, MT5), Prophos selbst, Zahlungen, Passwörter.
    - `shell`: nur **benannte Befehle** aus einer festen Liste, keine eigene Befehlszeile. Beispiel:
      `"befehle": {"prophos_einrichten": {"programm": "C:\\Prophos-Setup\\einrichten.bat", "sekunden": 600}}`.
      Nur `.exe`, `.bat`, `.cmd`, `.ps1` mit vollem Pfad; feste Argumente ohne Sonderzeichen. Nie Konsole/PowerShell direkt, nie Format/Registry/Dienste/Rechte.
      Nie Download-Werkzeuge (msiexec, curl, wget, winget …) und keine Adressen oder kodierten Befehle in den Argumenten. Ein Befehl startet nur, wenn das freie
      Fenster von Prophos noch lang genug ist; beim Abbruch endet auch alles, was das Skript gestartet hat. Die Ausgabe wird vor dem Melden geschwärzt.
      **Ein benannter Befehl darf nichts Dauerhaftes starten:** am Ende (und bei Abbruch) beendet der Helfer alle Programme, die das Skript gestartet hat.
      Panel, Copier oder Puls also nie als benannten Befehl starten — dafür braucht es einen eigenen Weg. Meldet Prophos kein Fensterende, startet kein Befehl.
      Fertiges Beispiel (nur lesend): `pc-helfer\beispiele\copier_version.bat` nach `C:\Prophos-KI\befehle\` kopieren und den Eintrag aus
      `pc-helfer\beispiele\befehle_beispiel.json` in die Einstellung übernehmen.
    - `shell_frei` (freie Konsole) gibt es **noch nicht**: das wäre Vollzugriff (die KI könnte z. B. diese Datei umschreiben). Kommt nur nach Finns Entscheidung.
    - Benannte Befehle brechen ab bei Not-Aus, wenn Puls/Panel zu arbeiten beginnt oder ein Mensch an Maus/Tastatur geht. Skript und Arbeitsordner dürfen
      nicht in einem Ordner aus `datei_wurzeln` liegen (dort kann die KI Dateien ablegen).
    - `system`: Neustart und Herunterfahren (mit 60 Sekunden Vorlauf, am PC abbrechbar mit `shutdown /a`). Nicht, wenn in der letzten Minute jemand am PC war. Der Helfer bricht selbst ab (`shutdown /a`), sobald im Vorlauf jemand an Maus/Tastatur geht, Puls/Panel arbeitet oder Not-Aus kommt. Ebenfalls **nur**, wenn Prophos den PC als ruhig meldet.
    - `installer`: Setup-Programme starten, **nur** aus einer festen Liste mit Fingerabdruck (SHA-256), still im Hintergrund, und nur wenn Prophos den PC
      als ruhig meldet. Beispiel: `"installer": {"mt5": {"datei": "C:\\Prophos-Installer\\mt5setup.exe", "sha256": "…64 Zeichen…", "argumente": ["/auto"]}}`.
      Den Fingerabdruck zeigt PowerShell: `Get-FileHash C:\Prophos-Setup\mt5setup.exe`. Eine ausgetauschte Datei startet nie.
      Der Setup-Ordner darf **nicht** in `datei_wurzeln` liegen (dort kann die KI Dateien ablegen) — z. B. `C:\\Prophos-Installer`. Der Helfer kopiert das
      Setup vor dem Start in einen eigenen leeren Ordner, prüft dort den Fingerabdruck und startet die Kopie (keine fremden Nachbar-Dateien).
      Nur **Offline-Installer** eintragen: ein Online-Lader holt Teile aus dem Netz, die der Fingerabdruck nicht abdeckt. Setups, die danach ein
      Handels-Programm starten (z. B. MT5 mit `/auto`), meldet der Helfer als gesperrtes Fenster. `.msi` nur mit Werten wie `ALLUSERS=1`.
      **Ehrlich zu UAC:** Will ein Setup Administratorrechte, erscheint die Windows-Abfrage auf dem „sicheren Desktop“. Dort nimmt Windows keine Eingaben
      von Programmen an, auch nicht vom Helfer. Der Helfer meldet dann „uac“ und Finn muss am PC (oder per Parsec) selbst auf „Ja“ klicken.

## Fertige Profile (zum Hineinkopieren)
Im Ordner `pc-helfer\profile` liegen drei fertige Einstellungen. So nimmst du eine:
1. Die gewünschte Datei kopieren.
2. Im Helfer-Ordner als `ki_helfer_config.json` einfügen (vorhandene ersetzen).
3. Den Helfer neu starten (Fenster schließen, `start-ki-helfer.bat` doppelklicken). In der ersten Log-Zeile steht, was jetzt erlaubt ist.

| Profil | Wofür | Was die KI darf |
|---|---|---|
| `profil_eng.json` | Standard, jeder Handels-PC | Schauen, Maus, Klick und Adressen im eigenen KI-Chrome (ohne Logins). Kein Tippen. |
| `profil_dashboards.json` | Dashboards der Firmen lesen | Zusätzlich das normale Chrome mit den Logins, nur auf den Seiten aus `erlaubte_domains`. Kein Tippen.  **Achtung: bis zum KB2b-Fix nicht an Handels-PCs verwenden** (das normale Chrome „Default“ ist dort nicht sicher vom Puls getrennt). |
| `profil_voll_ohne_trades.json` | **Nur** ein neuer PC beim Einrichten, auf dem noch nicht gehandelt wird | Tippen, Editor, Dateien in `C:\Prophos-Setup`, der lesende Beispiel-Befehl `copier_version`, Setups mit Fingerabdruck aus `C:\Prophos-Installer`, Neustart — Befehle, Setups und Neustart nur, wenn Prophos den PC als ruhig meldet. Kein normales Chrome, kein Handels-Autostart. |

In **jedem** Profil gesperrt: Handels-Fenster (Puls-Chrome, TradingView, Tradovate, TopstepX, MT5), Prophos selbst, Zahlungen, Passwort-/Code-/Kartenfelder,
Konsolen und Systemwerkzeuge. Nach dem Einrichten eines PCs wieder `profil_eng.json` oder `profil_dashboards.json` nehmen.
Auch mit offenem Profil gilt: Prophos (der Kopf) kann enger sein — er bietet nur an, was beide Seiten erlauben.
- Jede Verweigerung meldet ein Kürzel (z. B. `shell`, `system`, `taste_gesperrt`, `aktion_nicht_erlaubt`, `handelsfenster`, `puls`, `mensch`). Die vollständige Liste steht in `helfer_kern.py` unter `VERWEIGERUNG`.

## 6. Bekannte Lücken (Stand 0.4.1)
- **Puls und Helfer kennen sich (KB2, ab Copier-Stand mit KB2 und Helfer 0.8.2; auf Windows noch ungeprüft).**
  - Vor jedem Lauf mit echten Eingaben setzt Puls/Echo das Signal „ich komme“. Gemeint sind TradingView-/TopstepX-Läufe, Lesungen, Neuladen, MT5-Orders, Echo-Tippen und Polar.
  - Puls wartet dann höchstens 1,5 s, bis der Helfer seine Eingabe losgelassen hat, und läuft danach in jedem Fall los. Ein Trade wird so nie verhindert.
  - Der Helfer prüft das Signal vor jedem einzelnen Bahnpunkt, jeder Taste und jedem Zeichen und lässt sofort los.
  - Danach wartet er einen Nachlauf von 2–4 s, einstellbar über `puls_nachlauf_s` in `ki_helfer_config.json`.
  - Holt Puls sein Fenster nach vorn, lässt der Helfer ebenfalls los. Er stellt danach nichts wieder her.
  - Ohne laufenden Helfer verhält sich das Panel wie vorher.
- **Passwortfelder in Chrome** sind nur über UI Automation erkennbar (comtypes, kommt mit pywinauto). Ohne das tippt der Helfer nur mit dem ausdrücklichen „kein Passwortfeld“ vom Kopf, der das Foto sieht.
- **Eingabe-Haken:** Hängt Windows die Haken ab (zu langsam), merkt der Helfer das über einen Abgleich mit der letzten Eingabe des Systems und **stoppt**. Er muss dann neu gestartet werden.
- **Parsec und andere eingespeiste Eingaben** zählen als „jemand anderes am PC“, ebenso Puls' eigene Mausbewegungen. Dann pausiert der Helfer.

## 7. Was noch nie auf Windows lief (ehrlich)

Am Mac geprüft (Selbsttest `tools/selftest_ka3_pc_helfer.py`, 5× grün):
- Mausbahn: geschwungen, erst schnell, dann langsam, nie gleich
- Umrechnung Foto ↔ Bildschirm inklusive 150 % und zweitem Monitor
- alle Sperren
- Protokoll gegen die Attrappe

**Ungeprüft auf Windows**, erst bei dieser Probe sichtbar:
- echte Maus und Tastatur (SendInput), Mausrad
- Bildschirmfoto (GDI), Fenstertitel unter dem Mauszeiger
- Erkennung „Mensch am PC“ (Eingabe-Haken) und Not-Aus-Tasten. Windows entfernt einen Haken, der zu langsam antwortet. Darum gibt es als zweiten Weg den Abgleich der Mausposition: Steht die Maus nicht dort, wo der Helfer sie hingesetzt hat, gilt das als Mensch am PC.
- Bildschirm gesperrt (Eingabe-Desktop)
- Puls-Sperre (Datei `puls_handlauf.lock` und Echo-Tipp-Sperre)
- Passwortfeld- und Fokus-Erkennung (UI Automation über comtypes, sonst klassische Felder), Programmname zum Fenster
- Befehlszeile des Browser-Prozesses (NtQueryInformationProcess), also die Erkennung von Puls-Chrome und KI-Chrome
- Panel-Tür `/api/beschaeftigt` während echter Puls-Läufe (muss belegt sein, Probe-Schritt 4 des Prüfers)
- KI-Chrome-Start (`chrome.exe --user-data-dir=…\ki-chrome`), Eingabe-Sperre (Mutex), Haken-Wächter (GetLastInputInfo)
- Adresse des KI-Chrome über die Adressleiste (UI Automation, Name „Adress- und Suchleiste“ / „Address and search bar“). Chrome zeigt dort meist keine „https://“; der Helfer meldet die Adresse, wie sie angezeigt wird. Ist sie nicht lesbar, ist das Feld leer, und der Kopf klickt im Browser nicht.
- SendInput gegen MT5 als Administrator (UIPI), zwei Monitore mit verschiedener Skalierung
- Statusfenster (tkinter), DPI-Einstellung des Prozesses
- Fotos: JPEG nur, wenn Pillow installiert ist, sonst PNG (Feld `foto_typ`)

Wenn etwas nicht geht: `ki_helfer.log` an den Master schicken.
