# KI-Helfer Version 0: Test am PC von Finn

Stand 02.12.2026 (KA3).

**Was es ist:** ein kleines Programm auf dem Windows-PC. Es macht Bildschirmfotos und bewegt die echte Maus und Tastatur, aber nur genau den einen Schritt, den Prophos gerade schickt. Es denkt nicht selbst und kennt keine Firmen.

**Was es nicht kann:**
- Es klickt und tippt nie in Handels-Fenstern: TopstepX, MetaTrader 5 (ganzes Programm), TradingView (auch Chart-Tabs wie „NQ1! 27,238 ▼ …“). Das prüft es vor der Aktion und noch einmal direkt vor dem Klick bzw. dem ersten Zeichen, am Fenster vorn und am Fenster unter dem Mauszeiger, nach Titel und Programmname.
- Es drückt keine Handels-Tasten (F9, Umschalt+B/S, Alt+B/S, Strg+B/S).
- Es tippt nicht (auch kein Einfügen per Taste), wenn ein Passwort-, Code- oder Kartenfeld aktiv ist.
- Es arbeitet nie, solange Prophos den PC sperrt (Trade oder Start in Kürze), Puls/Echo gerade arbeitet, der Bildschirm gesperrt ist oder du selbst an Maus oder Tastatur bist.

**Test-PC:** „Finn+Pascal“ (**pc-2zc2we**). Dort laufen Puls-Chrome und Echo. Heute gab es 95 Puls-Läufe, der letzte um 07:44 UTC, der PC war um 08:32 UTC zuletzt aktiv. Die Probe also nur machen, wenn in Prophos in der nächsten Stunde **kein Start** auf diesem PC steht.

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

## 2. Probe ohne Prophos (geht schon heute)

Die Probe macht nur Fotos und bewegt die Maus an ein paar Stellen. Sie **klickt nicht und tippt nicht**.

1. In Prophos prüfen: In der nächsten Stunde steht kein Start auf diesem PC.
2. Im Ordner `C:\mt5-copier\pc-helfer` **`start-ki-helfer-probe.bat`** doppelklicken.
3. Es öffnen sich ein schwarzes Fenster „KI-Helfer Attrappe“ und oben rechts ein kleines Fenster **„Prophos KI-Helfer“**.
4. Die Maus fährt jetzt in ruhigen, leicht geschwungenen Bögen an 4 Stellen. **Die Maus dabei nicht anfassen.** Sobald du sie bewegst, bricht der Helfer ab und zeigt „Pause — Mensch am PC“. Das ist gewollt.
5. **Fertig, wenn** im kleinen Fenster „KI-Helfer: wartet“ steht und in `ki_helfer.log` 7 Zeilen „Schritt probe-… ok“ stehen.
6. Danach das kleine Fenster schließen. Damit stoppt der Helfer. Das schwarze Attrappe-Fenster auch schließen.

## 3. Echter Betrieb mit Prophos (erst wenn Slave 1 die Türen gebaut hat)

**`start-ki-helfer.bat`** doppelklicken. Das kleine Fenster oben rechts zeigt immer, was gerade los ist:

| Anzeige | Bedeutung |
|---|---|
| KI-Helfer: wartet | kein Auftrag, fragt alle 8–15 s nach |
| KI-Helfer: arbeitet an Auftrag … | führt gerade einen Schritt aus |
| KI-Helfer: gesperrt (…) | Prophos lässt ihn nicht (z. B. Trade läuft) |
| KI-Helfer: Pause — Mensch am PC | du warst an Maus/Tastatur, er wartet 3–5 min |
| KI-Helfer: Backend nicht erreichbar | Internet weg oder Prophos-Tür noch nicht da |
| KI-Helfer: gestoppt (…) | Not-Aus |

Es gibt noch **keinen Autostart**. Nach einem Neustart des PCs läuft der Helfer nicht, bis du ihn wieder startest.

## 4. Sofort stoppen (Not-Aus)

Jeder dieser Wege stoppt den Helfer sofort und lässt eine gedrückte Maustaste los:
- **Pause** oder **F12** dreimal schnell hintereinander drücken
- das kleine Fenster „Prophos KI-Helfer“ schließen
- eine Datei **`KI-HELFER-STOP.txt`** auf den Schreibtisch legen (Inhalt egal)

Liegt die Datei auf dem Schreibtisch, startet der Helfer auch nicht wieder, bis du sie löschst. Die Datei im Helfer-Ordner räumt er beim nächsten Start selbst weg.

## 5. Wo man nachsieht

- `C:\mt5-copier\pc-helfer\ki_helfer.log`: jede Zeile mit Uhrzeit. Was getippt wurde, steht nie darin, nur die Zahl der Zeichen. Der Schlüssel steht nie darin.
- Einstellungen (optional): `ki_helfer_config.json` im Helfer-Ordner. Damit lassen sich weitere gesperrte Fenstertitel und Tasten **hinzufügen**. Die festen Sperren kann man damit nicht abschalten.

## 6. Was noch nie auf Windows lief (ehrlich)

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
- Statusfenster (tkinter), DPI-Einstellung des Prozesses
- Fotos: JPEG nur, wenn Pillow installiert ist, sonst PNG (Feld `foto_typ`)

Wenn etwas nicht geht: `ki_helfer.log` an den Master schicken.
