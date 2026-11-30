// ==UserScript==
// @name         Prophos TV-Reader
// @namespace    prophos
// @version      0.10.11
// @description  Liest offene TradingView-Positionen live aus dem DOM und schickt sie an den lokalen Prophos-Empfaenger. Seit 0.3 zusaetzlich das BEDIENFELD (Konto-Umschalter, Symbol-Suche, Order-Ticket, Kaufen/Verkaufen) mit Bildschirm-Geometrie — die Augen fuer den Puls, der mit echter Maus klickt. Seit 0.5 auch die KONTO-ZUSAMMENFASSUNG (Balance, Today's P&L …) fuer den Orbit-V2-Rundgang.
// @match        https://*.tradingview.com/*
// @grant        GM_xmlhttpRequest
// @grant        unsafeWindow
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_registerMenuCommand
// @connect      127.0.0.1
// @connect      localhost
// @run-at       document-start
// @updateURL    http://127.0.0.1:8790/userscript/tv-reader.meta.js
// @downloadURL  http://127.0.0.1:8790/userscript/tv-reader.user.js
// ==/UserScript==

// Warum GM_xmlhttpRequest statt fetch: umgeht CORS/Mixed-Content sauber
// (HTTPS-Seite -> http://127.0.0.1). Ist die Standard-Zapfstelle fuer
// Userscripts, die mit einem lokalen Prozess reden.
//
// Seit 24.09.2026 optional (Finn: „Nein — alles ohne Tampermonkey-Script,
// wenn es geht"): Bot liest per UIA, das Script beschleunigt nur (Reader-
// Stand < 1 s statt UIA-Scan ~1–2 s). Rundgang (tvlesen) und Schliessen
// (tvclose) laufen ohne Reader vollstaendig ueber die Windows-UI-Automation;
// ist der Reader da und >= 0.5.0, bleibt er die bevorzugte Quelle. Update
// kommt ueber @updateURL/@downloadURL (GitHub-raw) von selbst.
//
// CHANGELOG (Kurzform, Details an den Stellen im Code):
//   0.10.11 30.11.2026 LIVE-KONTO JE TEXTKNOTEN (Gegenblick TR1i): textContent klebt Nummer + Betrag aus getrennten spans („2332403-609.25USD“) — die
//                      Live-Form wird je Textknoten mit Leerzeichen gelesen (wie augen.js txtK); Live-Merker nur aus der Umschalter-Form.
//   0.10.10 30.11.2026 TRADOVATE-LIVE-KONTO (TR1i, Jacob pc-auzre5: Umschalter „2332403 -609.25 USD“ → „Reader blind: kein Konto angemeldet“, Hedge
//                      schloss nicht mit): reine 6–9-Ziffern-Nummer zaehlt als Konto, NUR in der vollen Umschalter-Form „<Nr> <Betrag> <Waehrung>“ (RX_KONTO_LIVE). Demo bitgleich.
//   0.10.9 02.11.2026  KEIN RUECKSTAU (Lotse Simon: /positions.ts lief der Uhr 101 → 323 s hinterher, 1:1 wachsend): je Endpunkt hoechstens EIN offener POST (postEinzeln),
//                      ein Tick waehrend des Laufs merkt nur den neuesten Stand und schickt ihn sofort nach der Antwort — nie eine Warteschlange. Plakette
//                      zeigt die Laufzeit des letzten POST in ms.
//   0.10.9 02.11.2026  NUR DIE POSITIONS-TABELLE (Finn-Test Simon 69900aaa: Master zu 15:29:31, Schluss erst 15:30:07; Lotse-Spur): Im Puls-Chrome liest lesePositionen nur Zeilen
//                      aus SEL_POS_TABELLE bei aktivem Reiter Positions. Vorher zaehlten alle td[data-label] im Dokument, auch die Orders-Tabelle: ihre Zeilen fielen
//                      zwar als Order raus, hielten aber leseBefund.zeilen > 0, die leere Tabelle galt nie als flach, der Tab meldete blind, der Stand fror ein.
//                      Dazu: Im Puls-Chrome laeuft der Takt nur auf /chart/-Seiten (die Seite „Refer-a-Friend“ war ein zweiter Broker-Tab ohne Konto).
//   0.10.8 02.11.2026  SCHLUSS EINFACH (Finn: „direkt schliessen, Kontoerkennung, indem man auf den Puls draufklickt“): flach = Reiter Positions aktiv, Tabelle da, keine Zeile, kein Laden-/Fehlertext. Kein Leer-Text mehr noetig; leer_beweis sagt den strengeren Lesern, ob er da war.
//   0.10.7 02.11.2026  HEDGE-SCHNELLER (Finn: „zack direkt auf Fusion durch“): Order-Meldungen im Puls-Chrome alle ~0,1 s, sie loesen dort den Fusion-Schluss aus. Eine Meldung gibt genau einen Fill. Was beim Start im DOM steht, und jede schon gesehene Meldung, gilt 8 h nie als neu (Sperre im GM-Speicher, ueberlebt Neuladen und neuen Tab). Teil-Fill zaehlt nicht. Zeile ohne P&L ist nur bei aktivem Reiter Positions nicht blind.
//   0.10.6 02.11.2026  READER-BLIND-PNL (Aurel, Plan 7bbb63d4, wie Marco 30.10.): Zeile mit lesbarem Symbol, Seite und Menge, aber leerem P&L macht den Puls-Chrome nicht mehr blind. Sie ist eine offene Position, kein Flach-Beweis haengt am P&L; pnl_beleg nennt die Spalten der Zeile.
//   0.10.5 30.10.2026  PULS-CHROME-MODUS auch ohne Tampermonkey-Schalter (Simon: Abzeichen „● Reader · 1 Pos" im Puls-Chrome): Marke
//                      localStorage prophos_puls_chrome = '1' der Puls-Augen (augen.js ≥ 0.8.8, nur per CDP im Puls-Chrome) schaltet ihn ein,
//                      ausser der Schalter steht ausdruecklich auf aus (pulsChromeModus). Neue Leer-Phrase „(Your trading) activity will appear
//                      here". Leer-Text nur aus td-Zellen (nie Spaltenkoepfe). Kein freier Leer-Text nach einer Position (Pruefer S2).
//   0.10.4 30.10.2026  LEER-BEWEIS OHNE FESTEN TEXT (Simon pc-pmqd8g mit 0.10.3 weiter blind, Tabelle „…Position IDNothi…"): leer gilt
//                      auch, wenn in table[data-name$="positions-table"] nach dem Spaltenkopf „Position ID" ein Leer-Block mit Wort-Text
//                      steht, keine td[data-label] Text traegt und der Text nicht nach Laden/Verbinden/Fehler klingt (leerStrukturPasst).
//                      Gilt erst bei der ZWEITEN gleichen Lesung (Konto + Text) >= 0,4 s nach der ersten; Position/kein Konto/unklar
//                      dazwischen startet neu. Leer-Muster mit \s+ (geschuetzte Leerzeichen). Reiter Positions muss weiter gewaehlt sein.
//                      Blind-Grund getrennt: „kein Leer-Beweis: Reiter Positions nicht aktiv" | „…: Leer-Text nicht erkannt | Konto: <Umschalter>".
//   0.10.3 30.10.2026  LEER-BEWEIS „Make …" (Finn: „Tampermonkey-Script schliesst nicht"): TradingView zeigt in der leeren Positions-
//                      Tabelle neu „Make …" mit Buy-/Sell-Knoepfen statt „Nothing to show yet" — kein Leer-Beweis, Reader blind, Radar/
//                      Notfall schlossen statt des Userscripts. Zaehlt jetzt nur in table[data-name$="positions-table"], direkt nach
//                      „Position ID" und ohne Symbol-/Position-ID-Zelle mit Text (leerMakePasst). Sonst unveraendert.
//   0.10.2 30.10.2026  EXIT-FILL-STEMPEL (Finn 29.10. freigegeben): der Kern liest im Takt TradingViews Order-Meldungen (Toast-Stapel
//                      + Meldungsprotokoll role=log) und meldet jede AUSGEFUEHRTE Order („Market/Limit/Stop order executed … Sell 1
//                      at 30,000.00") mit der Zeit ihres ersten Auftauchens in ms im Feld fills (Broker-Tab). Nur lesen — kein Klick,
//                      auch kein „Show more": neue Meldungen stehen beim Erscheinen im DOM, auch im zugeklappten Stapel. Prophos
//                      stempelt damit das echte Master-Ende (hedge.master_exit), der Radar rechnet „… nach Master" ab diesem Fill.
//   0.10.1 29.10.2026  DOPPELLAUF-RIEGEL (Master: „lieber blind (Hedge bleibt) als doppelt"): der Kern setzt beim Start
//                      unsafeWindow.__prophosKernAn und kehrt bei einem zweiten Start in derselben Seite sofort um — ein halb gestarteter,
//                      dann geworfener nachgeladener Kern laeuft so nie neben der eingebauten Fassung. Kern sonst = 0.9.13 (Konto-Liste).
//   0.10.0 29.10.2026  LADER (Finn 05:20: „dass das Tampermonkey-Script in Zukunft immer automatisch und schneller aktualisiert wird —
//                      es dauert ewig"; Befund: kein Puls-PC auf 0.9.11/0.9.12, zwei noch auf 0.9.7 vom 05.10. — Tampermonkey zieht
//                      @updateURL praktisch nie). Die Datei ist jetzt Lader + eingebauter Kern: der Kern (zwischen KERN-START und
//                      KERN-ENDE) ist der bisherige Reader UNVERAENDERT (Leer-Beweis/Schliess-Logik 0.9.12 Zeichen fuer Zeichen), nur in
//                      die Funktion prophosKern gelegt und mit dem Feld „lader" im Positions-Payload. Der Lader holt im Hintergrund
//                      http://127.0.0.1:8790/userscript/kern.json (eigener reader-server, der die Datei von Railway holt), prueft SHA-256
//                      und merkt eine NEUERE Fassung in GM_setValue; beim naechsten Laden des Tabs laeuft sie (new Function in der
//                      Tampermonkey-Sandbox). eval gesperrt (MV3), nichts gemerkt oder Fehler → die eingebaute Fassung, nie schlechter
//                      als vorher. Stand im Payload: lader {v, eval, laeuft, quelle, bereit, fehler}.
//   0.9.13 29.10.2026  Konto-Liste an Prophos (Finn 03:10: „Konten automatisch anlegen ueber das Konto-Dropdown in TradingView — fast
//                      noch besser als Mail"): konto.konten_liste im Bedienfeld = volle Kontonamen aus der OFFENEN Konto-Liste (nur wenn
//                      Puls oder Finn sie ohnehin geoeffnet hat — das Script klickt nie) plus der volle Umschalter-Name; gekuerzte „…"-Namen
//                      und angeklebte Balancen fallen raus (kontenAusEintraegen, REIN RECHNEND). Der reader-server meldet neue Namen an
//                      Railway (tv_konten), der Admin-Reiter „Konten aus Mail & TV" zeigt sie. Positionen/Order-Pfade unveraendert.
//   0.9.12 29.10.2026  Leer-Beweis nachgeschaerft (Pruefer S2 zu 0.9.11): „Nothing to show yet" ist TradingViews generischer Leer-Text
//                      (auch Orders/History/Notifications). Er zaehlt jetzt nur noch INNERHALB der Positions-Tabelle
//                      (table[data-name$="positions-table"]) oder zusammen mit deren Spaltenkopf „Position ID" im selben Vorfahren —
//                      bei eingeklapptem Panel (Reiter gewaehlt, Tabelle nicht gerendert) traf der Vorfahren-Lauf sonst ein beliebiges
//                      Seitenelement mit dem generischen Text. „No open positions" (alter Text) bleibt wie bisher tabellen-eindeutig.
//   0.9.11 29.10.2026  Leer-Beweis nach dem TradingView-Update (ab 26.10. ausgerollt): die leere Positions-Tabelle sagt jetzt
//                      „Nothing to show yet. You …" statt „No open positions" — RX_LEER_POS kannte den Text nicht, jedes flache
//                      Konto galt als blind („kein Leer-Beweis"), kein Reader-Ende mehr (28.10.: 0 von 26 Hedge-Enden ueber das
//                      Userscript, alle Puls-PCs positionen_ok=false). Beleg: Puls-Augen-Inventar pc-7ftp5l 23:19 Dubai, Tabelle
//                      TRADOVATE.positions-table „Symbol Side Qty … Position ID Nothing to show yet. You". Jetzt zaehlt der neue Text.
//   0.9.10 27.10.2026  Gekuerzte Kennung OHNE Ziffern im Umschalter („FNFTFAFINNSAMUELHE… 155,365.92 USD", pc-2zc2we, Tradovate-Login
//                      mit nur einem Konto): galt als „kein Konto angemeldet" → Reader blind. Jetzt meldet er das Stueck mit „…"
//                      (z. B. „FNFTFAFINNSAMUELHE…"); das Frontend ordnet es ueber kontoTextBezug ('kurz', eindeutig) zu, der exakte
//                      Hedge-Abgleich (hedgeKontoPasst) bleibt streng — ein gekuerzter Text schliesst dort nie etwas.
//   0.9.8  05.10.2026  Kontonummern mit nur VIER Endziffern zaehlen als Konto (Zusatzregel wie augen.js 0.7.7: mindestens 10
//                      Buchstaben am Stueck + genau 4 Ziffern). Anlass 05.10.2026: ein FundedNext-Futures-Konto dieser Form
//                      stand als aktives Konto im Umschalter, fuer den Reader galt „kein Konto angemeldet" — keine Positions-
//                      Meldungen fuer genau dieses Konto. Die alte Regel (mindestens 5 Ziffern) laeuft zuerst und unveraendert.
//   0.9.7  01.10.2026  Puls-Chrome-Modus wartet auf readyState 'complete' höchstens 15 s ab Script-Start — Live-Befund Chris
//                      01.10.2026 21:04: TradingView blieb dauerhaft 'interactive', Abzeichen hing bei „Prophos-Reader startet …“
//   0.9.6  01.10.2026  Puls-Chrome schneller beim Schliessen: Takt 0,05 s, Leer-Beweis-Merkzeit 0,15 s (vorher 0,5 s — konnte das
//                      „Position weg" um bis zu 0,5 s verzoegern). Suche bleibt auf das Panel beschraenkt (billig).
//   0.9.5  01.10.2026  Puls-Chrome: Leer-Beweis billig (Befund Moritz 11:49–12:10 UTC: TradingView im Puls-Chrome lud nicht mehr fertig,
//                      Puls: „Seite nach 25 s nicht fertig geladen" + Verbindungsabbruch). Die Suche nach „no open positions" lief
//                      seit 0.9.3 als TreeWalker über die GANZE Seite, seit 0.9.4 zehnmal je Sekunde. Jetzt nur noch vom Reiter
//                      #positions aufwärts im Panel (höchstens 8 Ebenen, kleinster Bereich mit dem Text), Ergebnis 0,5 s gemerkt;
//                      solange die Seite lädt (readyState != complete), liest der Puls-Modus gar nicht.
//   0.9.4  01.10.2026  Puls-Chrome liest alle 0,1 s (Finn: „Fusion so schnell wie es geht"); Konto/Bedienfeld weiter alle 0,5 s.
//   0.9.3  01.10.2026  Puls-Chrome: Hand-Schliessen/Liquidation muss ankommen (Live-Befund Moritz 01.10.2026 23:19 UTC, erster Orbit-V3-
//                      Trade: Master in TV von Hand zu, Fusion blieb offen — echoplus_live zeigte konto null, positionen_ok false).
//                      (1) Eigene Tab-Kennung 'puls-…' (sessionStorage prophos_tab_id_puls): der reader-server merkt sich jede
//                      tab_id, die einmal als 'feed' kam, 7 Tage als Feed (feed_tabs.json) — der Puls-Chrome-Tab hatte sich vor
//                      0.9.1 so gemeldet und wurde seitdem als Positions-Quelle ignoriert. (2) Im Puls-Chrome nie Rolle 'feed':
//                      ohne Konto 'broker' + blind („kein Konto angemeldet") — kein Urteil, Hedge bleibt stehen. (3) Flach nur mit
//                      Beweis: Reiter Positions aktiv UND TradingViews Leer-Text („no open positions"); dann auch im verdeckten/
//                      minimierten Tab eine Aussage (sonst blieb die alte Verdeckt-Regel 0.4.1 = blind). Ohne Beweis = blind.
//   0.9.2  01.10.2026  Konto-Umschalter wie augen.js 0.7.4 (Live-Befund Moritz 01.10.2026: Badge „kein Konto angemeldet", obwohl
//                      TDFYSL… im Umschalter stand — [data-name=account-manager-account-select] gibt es nicht mehr): Rueckfall =
//                      Knopf, dessen TEXT eine Kontonummer ist, an der Broker-Leiste (#footer-chart-panel, auch maximiert oben),
//                      nie im Order-Panel/Tabelle/Liste; textContent (verdeckter Tab) + entdoppelt. kontoMerk.text ist dann die
//                      reine Kontonummer — der Hedge-Waechter vergleicht sie exakt mit der External ID (hedgeKontoPasst).
//   0.9.1  01.10.2026  Puls-Chrome-Modus ignoriert eine alte Feed-Markierung (Live-Befund Moritz 01.10.2026: Badge „Feed-Tab ohne
//                      Konto", obwohl Tradovate verbunden — der Tab stand nach dem Chrome-Start > 10 min ohne Konto, sessionStorage
//                      'prophos_feed_tab' ueberlebt auch das Neuladen beim Umschalten). Im Puls-Chrome entscheidet nur das Konto.
//   0.9.0  01.10.2026  Orbit V3 — Puls-Chrome-Modus (Finn: „im Chrome-Tab vom Puls-Bot das Tampermonkey-Script installieren,
//                      was die Position ausliest, auch wenn der Tab im Hintergrund ist"). Einmal je Chrome-Profil im
//                      Tampermonkey-Menue „Puls-Chrome (Orbit V3)" einschalten (GM_setValue, ueberlebt Neustarts). Dann liest
//                      das Script NUR Konto + Positionen (Broker-Tab): kein WebSocket-Mithoeren, keine Kurse/Kerzen (sonst schriebe
//                      jeder Hedge-PC zusaetzlich tv_kurse — Realtime-Kontingent, Ausfall 30.09.), kein Neuladen, keine
//                      Feed-Markierung/-Heilung — Puls arbeitet in diesem Tab, ein Reload mitten im Lauf risse ihm die Seite weg.
//                      Aus = alles exakt wie 0.8.8 (Reader-Chrome des Feed-PCs unberuehrt).
//   0.8.8  26.09.2026  Feed-Tab heilt sich selbst (Koordination B3, Befund R3: Freitag fehlte MNQ ~520 von 635 min, jede
//                      Luecke begann mit einem Puls-Eingriff ins Reader-Chrome; 17:02–21:00 blieb tot, weil der Tab danach
//                      NQ1! und ein Konto zeigte). Ein Tab, der 10 min am Stueck Feed war, bleibt Feed (sessionStorage) —
//                      auch nach einem Login; der Login wird als feed_login gemeldet und im Abzeichen gewarnt. Er merkt sich
//                      sein Layout (URL + Symbol, solange MNQ tickt) und kehrt bei offenem Markt dorthin zurueck, wenn er
//                      2 min ein anderes Symbol zeigt oder 2 min kein MNQ-Kurs kam — nie waehrend Eingaben, hoechstens alle 10 min.
//   0.8.7  25.09.2026  Feed-Tab ohne Konto (Finn, Reader-Chrome auf pc-usq1i6 ohne Broker: „Kannst du einstellen, dass der
//                      Reader auch geht, wenn man nirgends in einem Konto angemeldet ist?"): kein Konto im Umschalter → Rolle
//                      'feed' wie seit 0.8.5, jetzt auch OHNE Positions-Lesung und ohne 'Reader blind'-Abzeichen — stattdessen
//                      neutral '● Feed-Tab ohne Konto — nur Kurse'. Kurse/Kerzen unveraendert.
//   0.8.6  25.09.2026  24/7: Feed-Tab ohne WebSocket-DATEN (qsd/du) > 60 s bei offenem CME-Markt → Tab neu laden,
//                      hoechstens alle 5 min, nur ohne Maus/Tastatur (Nutzer oder Puls) in den letzten 2 min; Grund landet
//                      wie bisher im Payload (reload_grund). Bisherige Regel (kein Frame + kein Kurs > 90 s) bleibt.
//   0.8.5  25.09.2026  Mehrere Tabs an einem reader-server: jeder Tab traegt eine stabile tab_id (sessionStorage)
//                      und eine Rolle — 'broker' nur mit echter Konto-Kennung im Konto-Umschalter (≥ 5 Ziffern,
//                      z. B. PAAPEX6416990000007; 'Paper Trading' zaehlt NICHT), sonst 'feed'. Ein Feed-Tab
//                      meldet KEINE Positionen und kein Konto (nie 'flach'); Kurse/Kerzen/Bedienfeld tragen
//                      tab_id + rolle, das Bedienfeld zusaetzlich fokus (document.hasFocus) fuer den Puls.
//   0.8.4  25.09.2026  Zeilen mit Symbol + Menge, aber ohne lesbaren P&L (Spalte fehlt/Zelle leer) und ohne
//                      Order-Merkmale werden BEHALTEN und die Lesung gilt als blind ('pnl-spalte fehlt' /
//                      'pnl leer') — vorher fielen sie weg, ein offener Master sah flach aus, und der
//                      Master-weg-Waechter haette den Hedge schliessen koennen (Gegenpruefung der Koordination).
//   0.8.3  25.09.2026  Positions-Payload fuer den Master-zu-Waechter (Finn: 'Fusion soll sofort schliessen,
//                      wenn der Master in TradingView zu ist'): je Position zusaetzlich wurzel, richtung
//                      (buy/sell), menge_zahl, avg_fill (Zahl), ts; dazu konto + konto_ts (Konto-Umschalter
//                      des Broker-Panels), positionen_ts (letzte VOLLSTAENDIGE Lesung) und positionen_ok
//                      (false = blind, kein Beweis).
//   0.8.2  25.09.2026  Serien-Zaehler nach Ursache getrennt (Moritz' PC: 'unbek 366' bei 'Serien 3' — ein
//                      Zaehler je Bar sagte nicht, WELCHE Serie): fremd (Symbol bekannt, weder NQ noch MNQ),
//                      unaufgeloest (Send gehoert, Symbol-Id noch ohne Klartext — wird nachgezogen, sobald
//                      symbol_resolved kommt) und unbekannt (kein Send, kein Rueckfall) — je Serie, nicht je Bar
//   0.8.1  25.09.2026  Kurs-ts = EMPFANGSZEIT (Moritz' PC: reader_ts hinkte 0–60 s, weil lp_time nur minuten-
//                      genau kommt → Markt-Kopf/Hedge-Waechter hielten den laufenden Feed fuer tot); lp_time
//                      bleibt als lp_time/lp_time_ms daneben. Serien-Rueckfall, wenn die Sends vor dem Wrapper
//                      liefen: genau ein aufgeloestes Symbol → Tab-Titel-Symbol → einzige qsd-Wurzel.
//   0.8.0  24.09.2026  TradingViews EIGENE WebSocket-Verbindung passiv mitgehoert (document-start, unsafeWindow):
//                      Kurse (qsd: lp/bid/ask/lp_time) und Minutenkerzen (timescale_update/du) fuer NQ + MNQ —
//                      laeuft auch im verdeckten Tab; POST /kerzen; feed-Nachweis im Bedienfeld; Legende/Titel
//                      bleiben Rueckfall; Reload nur, wenn KEIN Frame mehr kommt (auch kein Herzschlag)
//   0.7.0  24.09.2026  BEIDE Kurse NQ + MNQ aus den Legenden-Knöpfen (Sell/Buy = Bid/Ask) je Chart-Pane,
//                      Tab-Titel nur Rückfall; Stale-Wächter + Selbstheilung per Reload (kurse, stale, reload_grund)
//   0.6.0  24.09.2026  Live-Kurs aus dem Tab-Titel (kurs) im Positions-Strom — Winning-Day-Gegenhedge auf Fusion
//   0.5.2  24.09.2026  Sprache egal: Englisch wird gelesen statt gewarnt (Verbinder parst beide Zahlformate)
//   0.5.1  24.09.2026  Zusammenfassung robuster: Label/Wert in getrennten Divs
//                      derselben Elternebene (auch mit Icon dazwischen), Werte
//                      wie „−1,234.50 USD“, „-1.234,50 $“, „USD 1,234.50“,
//                      „(12.50)“. Vollumstieg „Ohne Hedge“ (Rundgang + tvclose).
//   0.5.0  24.09.2026  Konto-Zusammenfassung (summary + today_pnl_text) im
//                      Bedienfeld — Orbit-V2-Rundgang: Puls liest, ob die
//                      Position noch offen ist, und nach dem Ende „Today's P&L".
//                      Das exakte Label kennt erst der erste Live-Lauf: im
//                      Bedienfeld-Dump unter 'summary' nachsehen, wie es
//                      wirklich heisst, dann NUR TODAY_PNL_LABELS anpassen.
//   0.4.2  21.09.2026  Text-Suche auf Anforderung (treffer) — Konto-IDs im DOM.
//   0.4.1  01.09.2026  Verdeckter Tab darf nie auf „flach" wechseln.
//   0.4.0  01.09.2026  textContent statt innerText, Blind-Pruefung, Worker-Takt.
//   0.3.x  30./31.08.  Bedienfeld, Kompakt-Dump, Spaltentitel-Listen.

/* ══ LADER 0.10.0 (29.10.2026, s. CHANGELOG): prophosKern ist der eigentliche Reader. Alles zwischen den Markern KERN-START und KERN-ENDE
 * holt der Lader neuer nach (reader-server /userscript/kern.json) — die Marker nie verschieben oder doppeln (Selbsttest prueft sie). ══ */
function prophosKern(GM_xmlhttpRequest, GM_getValue, GM_setValue, GM_registerMenuCommand, unsafeWindow, PROPHOS_LADER) {
// ==KERN-START==
(function () {
  'use strict';
  // 0.10.1 DOPPELLAUF-RIEGEL: nie zwei Kerne in einer Seite (eingebaute UND nachgeladene Fassung) — lieber blind als doppelt
  if (unsafeWindow.__prophosKernAn) return;
  unsafeWindow.__prophosKernAn = true;

  // Version doppelt: einmal im @version-Kopf fuer Tampermonkey, einmal hier
  // fuer die Ferndiagnose. Klingt redundant, ist es nicht -- an Finns PC wurde
  // dreimal ein Update vermutet, das gar nicht aktiv war (31.08.2026), und von
  // aussen war das nur an FEHLENDEN Feldern zu erraten. Ab jetzt sagt jeder
  // Bedienfeld-Abruf, welcher Stand wirklich laeuft.
  // 0.9.9 (07.10.2026): nur @updateURL/@downloadURL — Repo privat, Update kommt über den lokalen Reader (127.0.0.1:8790/userscript/…)
  // 0.9.10 (27.10.2026): gekuerzte Kennung ohne Ziffern im Umschalter zaehlt als Konto (s. RX_KONTO_KURZ)
  const VERSION    = '0.10.11';
  const SCRIPT_START_MS = Date.now();   // 0.9.7: Bezug für die Lade-Schonfrist im Puls-Chrome
  // 0.9.0: Puls-Chrome-Modus (Orbit V3) — je Chrome-Profil gespeichert, siehe CHANGELOG
  // 0.10.4 (30.10.2026, Simon pc-pmqd8g): der Schalter fehlte nach einer Tampermonkey-Neuinstallation (Abzeichen „● Reader · 1 Pos" statt
  // „● Orbit V3 · Puls-Chrome") → Tab-Kennung „t…", der reader-server nahm keinen Stand, Fusion schloss nie uebers Script. Jetzt zusaetzlich die
  // Marke localStorage prophos_puls_chrome = '1', die NUR die Puls-Augen (augen.js ≥ 0.8.8, per CDP im Puls-Chrome) setzen — zaehlt nur,
  // solange der Schalter nicht ausdruecklich AUS steht (false); ein nie gesetzter Schalter (null) folgt der Marke
  let PULS_CHROME = false;
  try { PULS_CHROME = pulsChromeModus(GM_getValue('prophos_puls_chrome', null), (() => { try { return localStorage.getItem('prophos_puls_chrome'); } catch (_) { return null; } })()); } catch (_) {}
  // REIN RECHNEND (testbar): Schalter (true | false | null = nie gesetzt) + Marke der Puls-Augen → Puls-Chrome-Modus?
  function pulsChromeModus(schalter, marke) {
    if (schalter === true) return true;
    if (schalter === false) return false;
    return marke === '1';
  }
  try {
    // MK1b (05.11.2026, Master: ein Modell = ein Name): „Orbit“ statt „Orbit V3“ — nur Text; VERSION bewusst NICHT angehoben, wirkt mit dem nächsten Rollout
    GM_registerMenuCommand(PULS_CHROME ? '✓ Puls-Chrome (Orbit) — ausschalten' : 'Puls-Chrome (Orbit) — einschalten', () => {
      try { GM_setValue('prophos_puls_chrome', !PULS_CHROME); } catch (_) {}
      location.reload();   // bewusst nur auf Handklick: der Socket-Haken haengt an document-start
    });
  } catch (_) {}
  const ENDPOINT   = 'http://127.0.0.1:8790/positions';
  const BEDIENFELD = 'http://127.0.0.1:8790/bedienfeld';
  const KERZEN     = 'http://127.0.0.1:8790/kerzen';       // 0.8.0: Bars aus dem Socket, gebuendelt
  const INTERVALMS = PULS_CHROME ? 50 : 250;   // wie oft gelesen + gesendet wird (0,25 s; 0.9.4: Puls-Chrome 0,1 s — dort loesen die Positionen das Hedge-Schliessen aus)
  const BF_JEDER   = PULS_CHROME ? 10 : 2;      // Bedienfeld nur jeden n-ten Tick (500 ms) — die
                             // Steuerelement-Suche geht durchs halbe DOM, das
                             // muss nicht im Hedge-Takt laufen. Puls wartet
                             // ohnehin auf einen Stand, der JUENGER ist als
                             // sein letzter Klick (Beweis statt Vermutung).

  // --- Auslese-Kern (das am 28.08.2026 live bewiesene Snippet, als Funktion) ---
  // Die TradingView-Positionstabelle ist eine ka-table: jede Zelle traegt ein
  // stabiles data-label (Spaltentitel). Daran haengt der Reader auf, NICHT an
  // den gehashten CSS-Klassen (die aendern sich bei TV-Updates).
  // Sprache egal (0.5.2, 24.09.2026, Finn: „stell ein, dass es egal ist, ob es auf Deutsch ist"):
  // die Spaltentitel stehen deutsch UND englisch in SPALTEN, und der Verbinder
  // (tv_snapshot.parse_de_zahl) wie der Puls (tv_zahl_lesen) lesen beide
  // Zahlformate ('29.618,25' und '29,618.25'). Englisch wird weiter ERKANNT
  // (spracheFremd, fuer die Ferndiagnose im Payload), aber nicht mehr gewarnt.
  let spracheFremd = false;
  let spaltenGesehen = [];      // fuer die Ferndiagnose: was die Tabelle WIRKLICH anbietet
  // Was der letzte Lesevorgang WIRKLICH vorgefunden hat (0.4.0) — Grundlage
  // fuer die Blind-Entscheidung in tick(). zeilen/zellen/tabelle statt eines
  // blossen "0 Positionen".
  let leseBefund = { zeilen: 0, zellen: 0, tabelle: false, unklar: 0, unklar_fest: 0, pnl_spalte: true };

  /* Spaltentitel sind NICHT stabil (Fund 31.08.2026 an Finns PC): die Tabelle
   * hiess auf Deutsch mal "Menge / Durchschn. Ausfuehrungspreis /
   * Unrealisierter G&V" und heisst jetzt "Anz. / Durchschnittlicher
   * Erfuellungspreis / Profit". Der Reader hat deshalb 0 Positionen gemeldet,
   * waehrend 3 Kontrakte short offen waren -- und "0 Positionen" ist die
   * gefaehrlichste Falschaussage, die dieser Reader treffen kann.
   *
   * Deshalb ab 0.3.4: pro Feld eine LISTE moeglicher Titel, erster Treffer
   * gewinnt. Neue Schreibweisen kosten hier eine Zeile statt eines Ausfalls.
   * Englisch steht bewusst mit drin -- lieber lesen wir die Position auch auf
   * Englisch, als sie zu uebersehen; die Sprachwarnung bleibt trotzdem, weil
   * der Verbinder deutsche ZAHLEN parst. */
  const SPALTEN = {
    symbol:   ['Symbol'],
    seite:    ['Seite', 'Side'],
    menge:    ['Menge', 'Anz.', 'Anzahl', 'Qty', 'Quantity'],
    einstieg: ['Durchschn. Ausführungspreis', 'Durchschnittlicher Erfüllungspreis',
               'Ø Ausführungspreis', 'Avg Fill Price'],
    pnl:      ['Unrealisierter G&V', 'Profit', 'Unrealized P&L', 'P&L'],
    sl:       ['Stop Loss', 'Stop-Loss'],
    tp:       ['Take Profit', 'Take-Profit'],
  };

  function feld(zeile, namen) {
    for (const n of namen) {
      const v = zeile[n];
      if (v !== undefined && v !== null && String(v).trim() !== '') return String(v).trim();
    }
    return null;
  }

  /* Zellen-Text OHNE Layout (0.4.0, 01.09.2026 — der Tabwechsel-Fund).
   * Bis 0.3.7 stand hier td.innerText. innerText ist der GERENDERTE Text: er
   * braucht ein aktuelles Layout und liefert fuer uebersprungene Teilbaeume
   * (content-visibility) einen LEEREN String. Genau das passiert, sobald der
   * TradingView-Tab in den Hintergrund geht — Chrome haelt Rendering und
   * Layout des verdeckten Tabs an. Die Zeilen standen also weiter im DOM,
   * aber jede Zelle kam leer zurueck, der Filter unten warf sie raus, und der
   * Reader meldete mit FRISCHEM Zeitstempel "0 Positionen". Ein frisches
   * "flat" ist fuer die ganze Kette ein Beweis: der Verbinder friert nicht
   * ein (die Daten sind ja frisch!), und der Copier schliesst den Hedge.
   * Beim naechsten Tick war die Zelle wieder lesbar -> Hedge wieder auf.
   * Das war Finns Sekundentakt-Flattern vom 01.09.2026.
   * textContent haengt an keinem Layout und liest im verdeckten Tab genauso
   * wie im sichtbaren. Die Umbruch-Normalisierung unten macht ohnehin schon
   * das, wofuer innerText hier ueberhaupt gebraucht wurde. */
  function zellText(td) {
    return (td.textContent || '').replace(/\s+/g, ' ').trim();
  }

  /* Beweis, dass die Positionstabelle ueberhaupt DA ist (0.4.0).
   * Wichtig, weil "keine Zeilen" zwei voellig verschiedene Dinge heissen kann:
   *   · Konto ist flach          -> echte Aussage, Hedge MUSS zugehen
   *   · Panel weg/zugeklappt/leer -> Unwissen, Hedge MUSS stehenbleiben
   * Ohne diesen Anker kann der Reader die beiden nicht auseinanderhalten —
   * und "0 Positionen" ist die gefaehrlichste Falschaussage, die er treffen
   * kann. Anker ist das Broker-Panel (der Konto-Umschalter aus Finns Dump
   * vom 31.08.2026 lebt darin); zusaetzlich zaehlen sichtbare Datenzeilen
   * selbst als Beweis. */
  function tabelleDa() {
    const anker = [
      '[data-name="account-manager-account-select"]',
      '[data-name^="account-manager"]',
      '[class*="accountManager"]',
    ];
    for (const s of anker) {
      try { if (document.querySelector(s)) return true; } catch (_) {}
    }
    return document.querySelector('td[data-label]') !== null;
  }

  function lesePositionen() {
    const rows = new Map();
    const labels = new Set();
    // 0.10.9: im Puls-Chrome nur die Positions-Tabelle bei aktivem Reiter Positions — nie die Orders-Tabelle oder andere Reiter im selben Dokument.
    // Kein Reiter oder keine Tabelle: keine Zeile, blindGrund meldet dann „Reiter nicht aktiv“ bzw. keinen Leer-Beweis (nie flach)
    let quelle = document;
    if (PULS_CHROME) {
      let reiter = false, tabelle = null;
      try { const r = document.getElementById('positions'); reiter = !!(r && r.getAttribute('aria-selected') === 'true'); } catch (_) {}
      try { tabelle = reiter ? document.querySelector(SEL_POS_TABELLE) : null; } catch (_) {}
      quelle = tabelle;
    }
    (quelle ? quelle.querySelectorAll('td[data-label]') : []).forEach((td) => {
      const tr = td.closest('tr');
      if (!tr) return;
      if (!rows.has(tr)) rows.set(tr, {});
      const label = td.getAttribute('data-label');
      labels.add(label);
      // \s+ -> ' ': TradingView bricht manche Zellen um ("+190,00\nUSD") — Zeilenumbrueche raus
      rows.get(tr)[label] = zellText(td);
    });
    spaltenGesehen = [...labels];
    // Englisch erkennen an einem Titel, den es auf Deutsch NICHT gibt. "Profit"
    // taugt dafuer nicht — das Wort steht in beiden Sprachen so da.
    spracheFremd = labels.has('Unrealized P&L') || labels.has('Avg Fill Price');
    // Zeilen da, aber ALLE Zellen leer = gelesen, nichts verstanden (0.4.0).
    // Das ist Unwissen, keine Flachstellung — siehe zellText().
    let zellen = 0;
    for (const r of rows.values()) {
      for (const k in r) if (r[k]) zellen++;
    }
    const aus = positionenAusZeilen([...rows.values()], labels, Date.now());
    leseBefund = { zeilen: rows.size, zellen: zellen, tabelle: tabelleDa(), unklar: aus.unklar, unklar_fest: aus.unklarFest, pnl_spalte: aus.pnlSpalte };
    return aus.positionen;
  }

  // REIN RECHNEND (testbar, 0.8.4): Tabellenzeilen {label: text} → Positionen.
  // Eine Zeile ist eine offene Position, wenn sie Symbol UND einen G&V-Wert traegt; Order-Verlauf-Zeilen
  // (mit 'Order-ID'/'Status') fallen raus. NEU: Symbol + Menge, aber KEIN lesbarer G&V und keine Order-
  // Merkmale = 'unklar' — die Zeile bleibt in der Liste (pnl null) und blindGrund meldet die Lesung als
  // blind. Fehlt die G&V-Spalte ganz (Layout/Sprache), sah ein offener Master sonst flach aus.
  const ORDER_MERKMALE = ['Status', 'Order-ID', 'Order ID', 'Auftrags-ID', 'Auftragsnummer', 'Order Id'];
  function positionenAusZeilen(zeilen, labels, jetzt) {
    const pnlSpalte = SPALTEN.pnl.some((l) => labels && labels.has(l));
    let unklar = 0, unklarFest = 0;   // unklarFest (0.10.6): auch Symbol, Seite oder Menge nicht lesbar
    const positionen = (zeilen || [])
      .map((r) => {
        const symbol = feld(r, SPALTEN.symbol), seite = feld(r, SPALTEN.seite);
        const menge = feld(r, SPALTEN.menge), einstieg = feld(r, SPALTEN.einstieg);
        return {
          symbol, seite, menge, einstieg,
          sl:       feld(r, SPALTEN.sl),
          tp:       feld(r, SPALTEN.tp),
          pnl:      feld(r, SPALTEN.pnl),
          // 0.8.3: gedeutete Felder fuer den Master-zu-Waechter im Prophos-Tab — Texte bleiben
          // daneben stehen (Beweis), die Zahlen sind nur Bequemlichkeit
          wurzel:     kursWurzelAusText(symbol),
          richtung:   seiteNorm(seite),
          menge_zahl: zahlAusText(menge),
          avg_fill:   zahlAusText(einstieg),
          ts:         jetzt,
          _order:     ORDER_MERKMALE.some((k) => r[k] !== undefined && String(r[k]).trim() !== ''),
          _spalten:   Object.keys(r).filter((k) => String(r[k] || '').trim() !== '').join('|').slice(0, 160),
          _alle:      Object.keys(r).join('|').slice(0, 160),
        };
      })
      .filter((p) => {
        if (!p.symbol) return false;
        if (p.pnl !== null) return true;                 // wie bisher: Symbol + G&V = Position
        if (p._order || !p.menge) return false;          // Order-Verlauf oder Zeile ohne Menge: wie bisher raus
        unklar++;
        p.pnl_unklar = true;                             // behalten: offene Position ohne P&L, nie ein Flach-Beweis
        p.pnl_beleg = { gefuellt: p._spalten, alle: p._alle };   // 0.10.6: Ursache belegen (leere Zelle oder Zeile ohne die Spalte)
        if (!(p.wurzel && p.richtung && p.menge_zahl > 0)) unklarFest++;
        return true;
      })
      .map((p) => { delete p._order; delete p._spalten; delete p._alle; return p; });
    return { positionen, unklar, unklarFest, pnlSpalte };
  }

  // 'Buy'/'Kauf'/'Long' -> 'buy', 'Sell'/'Verkauf'/'Short' -> 'sell', sonst null
  function seiteNorm(t) {
    const u = String(t || '').trim().toLowerCase();
    if (/^(buy|kauf|long)/.test(u)) return 'buy';
    if (/^(sell|verkauf|short)/.test(u)) return 'sell';
    return null;
  }
  // Zahl aus einem Zellen-Text, deutsch ('30.486,79', '1.234') oder englisch ('30,486.79', '1,234'),
  // Waehrung/Leerzeichen egal, U+2212 als Minus. null = keine Zahl.
  function zahlAusText(t) {
    let z = String(t || '').replace(/\u2212/g, '-').replace(/[^\d.,\-]/g, '');
    if (!/\d/.test(z)) return null;
    if (z.indexOf(',') >= 0 && z.indexOf('.') >= 0) {
      const dez = z.lastIndexOf(',') > z.lastIndexOf('.') ? ',' : '.';
      z = z.split(dez === ',' ? '.' : ',').join('').replace(dez, '.');
    } else if (/^-?\d{1,3}([.,]\d{3})+$/.test(z)) {
      z = z.replace(/[.,]/g, '');
    } else {
      z = z.replace(',', '.');
    }
    const n = Number(z);
    return isFinite(n) ? n : null;
  }
  // Konto-Kennung aus dem Broker-Panel (Konto-Umschalter, gleiche Signaturen wie das Bedienfeld),
  // nur jeden BF_JEDER-ten Tick neu gelesen — die Suche geht durchs halbe DOM.
  const kontoMerk = { text: null, ts: 0, live: false };   // live: 0.10.10 — Text kam aus einem Live-Umschalter (nur Ziffern)
  // 0.8.5: stabile Kennung dieses Tabs (ueberlebt F5 im selben Tab, nicht einen neuen Tab)
  const TAB_ID = (() => {
    // 0.9.3: Puls-Chrome mit eigener Kennung — nie eine vom reader-server als Feed gemerkte tab_id weiterverwenden
    const key = PULS_CHROME ? 'prophos_tab_id_puls' : 'prophos_tab_id';
    let id = null;
    try { id = sessionStorage.getItem(key); } catch (_) {}
    if (!id) {
      id = (PULS_CHROME ? 'puls-' : 't') + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
      try { sessionStorage.setItem(key, id); } catch (_) {}
    }
    return id;
  })();
  // Echte Broker-Konto-Kennung (Tradovate: Buchstaben + mindestens 5 Ziffern). 'Paper Trading' o. ae. zaehlt
  // nicht — sonst hielte sich ein Feed-Konto mit Paper-Trading-Leiste fuer einen Broker und meldete 'flach'.
  const RX_KONTO_ECHT = /[A-Z]{2,}[A-Z0-9_-]*\d{5,}/i;
  // 0.9.8 (05.10.2026): eine FundedNext-Futures-Nummer endet auf nur VIER Ziffern (Kuerzel + Name + 4 Ziffern). Sie fiel durch
  // RX_KONTO_ECHT: stand sie als aktives Konto im Umschalter, galt „kein Konto angemeldet" — der Tab meldete fuer dieses Konto
  // keine Positionen (Positions-Ende, Orbit-V3-Schliessen). Zusatzregel NUR fuer diesen Fall, gleich wie augen.js 0.7.7 und
  // order_bot.py: mindestens 10 GROSSBUCHSTABEN am Stueck, dann genau 4 Ziffern. Kontrakte („NQZ2026", „MNQZ2026") haben
  // hoechstens 4 Buchstaben davor und zaehlen nie. Die alte Regel laeuft ZUERST und unveraendert — jede bisher erkannte
  // Kennung wird bitgleich erkannt, die neue greift nur, wenn die alte nichts findet.
  const RX_KONTO_ECHT4 = /[A-Z]{10,}\d{4}(?!\d)/;
  const RX_KONTONR = /[A-Z]{2,}[A-Z0-9_-]*?\d{5,}/i;   // Kontonummer aus dem Knopf-Text (0.9.2, unveraendert)
  // 0.9.10: gekuerzte Kennung (≥ 4 Grossbuchstaben, ≥ 10 Zeichen, direkt „…"/„...") — wie augen.js 0.8.6 RX_KENNUNG_GEKUERZT
  const RX_KONTO_KURZ = /^([A-Z]{4,}[A-Z0-9_-]{6,})\s*(?:…|\.{3})/;
  // 0.10.10 (30.11.2026, TR1i, Jacob pc-auzre5, Live-Trade offen: Umschalter „2332403 -609.25 USD", Badge „Reader blind: kein Konto
  // angemeldet — Stand eingefroren, Hedge bleibt stehen" → der Fusion-Hedge schloss nicht mit). Tradovate-LIVE-Konten bestehen nur aus
  // Ziffern (wie order_bot/augen.js TR1f). Erkannt NUR in genau der Umschalter-Form „<6–9 Ziffern> <Betrag> <Waehrung>" (ganzer Text) bzw.
  // als nackte 6–9-stellige Nummer, die aus genau so einem Umschalter kam — das ist das Live-Kennzeichen: Demo-/Eval-Kennungen tragen
  // immer Buchstaben (TDFY…, PAAPEX…, FTDFYSLX…), fuer sie greift wie bisher zuerst die alte Regel und alles bleibt bitgleich.
  // Kurse („21,543.25"), Kontrakte („NQZ6") oder Mengen haben nie diese Form.
  const RX_KONTO_LIVE = /^(\d{6,9}) (?:[-−] ?)?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})? [A-Z]{3}$/;
  const kontoLiveText = (t) => kontoEntdoppeln(String(t || '').replace(/\s+/g, ' ').trim());
  function kontoIstLive(t) { return RX_KONTO_LIVE.test(kontoLiveText(t)); }
  function kontoIstEcht(t) { t = String(t || ''); return RX_KONTO_ECHT.test(t) || RX_KONTO_ECHT4.test(t) || RX_KONTO_KURZ.test(t.trim()) || kontoIstLive(t); }
  function kontoNrAus(t) { t = String(t || ''); return t.match(RX_KONTONR) || t.match(RX_KONTO_ECHT4); }
  // Live-Nummer aus dem Umschalter-Text MIT Leerzeichen (ohne sie klebt die Balance an der Nummer: „2332403609.25USD") → '' | Nummer
  function kontoNrLive(t) { const m = kontoLiveText(t).match(RX_KONTO_LIVE); return m ? m[1] : ''; }
  // Gegenblick TR1i (STOPP): textContent klebt Nummer, Betrag und Waehrung aus getrennten spans zusammen („2332403-609.25USD“, positiv sogar
  // „2332403150,012.40USD“ — dann ist die Grenze nicht mehr eindeutig). Fuer die Live-Form deshalb den Text JE TEXTKNOTEN mit Leerzeichen
  // lesen — gleiche Regel wie augen.js txtK (0.8.3), aus der der Vorfall-Text „2332403 -609.25 USD“ stammt.
  function textKnoten(el) {
    if (!el) return '';
    const teile = [];
    try {
      const lauf = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let k;
      while ((k = lauf.nextNode())) { const v = String(k.nodeValue || '').replace(/\s+/g, ' ').trim(); if (v) teile.push(v); }
    } catch (_) { return String((el && el.textContent) || ''); }
    return teile.join(' ').replace(/\s+/g, ' ').trim();
  }
  let kontoNrWarLive = false;   // die letzte Nummer aus kontoNummerAmSchalter kam aus der Live-Form (nur dann zaehlt eine nackte Nummer)
  // Konto im Umschalter angemeldet? (Rohwert — vor 0.8.8 war das allein die Rolle)
  function kontoAngemeldet(jetzt) {
    return !!(kontoMerk.text && (kontoIstEcht(kontoMerk.text) || kontoMerk.live) && (jetzt - kontoMerk.ts) < 30000);
  }
  // 0.8.8: ein markierter Feed-Tab bleibt Feed, auch wenn sich jemand (Puls) darin anmeldet
  function feedMarkiert() {
    try { return sessionStorage.getItem('prophos_feed_tab') === '1'; } catch (_) { return false; }
  }
  function tabRolle(jetzt) {
    if (PULS_CHROME) return 'broker';   // 0.9.3: nie 'feed' (sonst merkt der reader-server den Tab 7 Tage als Feed); ohne Konto = blind
    if (feedMarkiert()) return 'feed';
    return kontoAngemeldet(jetzt) ? 'broker' : 'feed';
  }
  // 0.9.2: 'NR NR USD' / 'NRNRUSD' (versteckte Kopie im Knopf) → einmal — gleiche Regel wie augen.js entdoppeln()
  function kontoEntdoppeln(t) {
    t = String(t || '');
    const m = t.match(/^(.+?)\s*\1$/);
    if (m) return m[1];
    const m2 = t.match(/^(.{6,}?)\1(.*)$/);
    return m2 ? m2[1] + m2[2] : t;
  }
  // 0.9.2: Konto-Umschalter ueber die Kontonummer als Text (Port von augen.js kontoSchalter, 0.7.4). -> Kontonummer | ''
  function kontoNummerAmSchalter() {
    const leiste = document.getElementById('footer-chart-panel');
    const lr = leiste && sichtbar(leiste) ? leiste.getBoundingClientRect() : null;
    const tc = (e) => kontoEntdoppeln(String((e && e.textContent) || '').replace(/\s+/g, ' ').trim());
    let kand = [...document.querySelectorAll('button,[role="button"]')].filter(sichtbar).filter((e) => {
      if (!kontoIstEcht(tc(e)) && !kontoIstLive(textKnoten(e))) return false;   // 0.9.8: auch 4 Endziffern; 0.9.10: auch gekuerzt; 0.10.10: Live je Textknoten
      if (e.closest('[data-name="order-panel"],table,[role="listbox"],[role="menu"],[data-name="menu-inner"],[data-name="popup-menu-container"]')) return false;
      const r = e.getBoundingClientRect();
      return lr ? (r.top >= lr.top - 4 && r.left <= lr.left + 400) : r.top > window.innerHeight * 0.3;
    });
    kand = kand.filter((k) => !kand.some((m) => m !== k && k.contains(m)));   // innerster Knopf
    if (!kand.length || (!lr && kand.length > 1)) return '';
    if (lr) kand.sort((a, b) => (a.getBoundingClientRect().top - lr.top) - (b.getBoundingClientRect().top - lr.top));
    kontoNrWarLive = false;
    const m = kontoNrAus(tc(kand[0]).replace(/\s/g, ''));   // 0.9.8: alte Regel zuerst, sonst 4 Endziffern
    if (m) return m[0];
    const nrLive = kontoNrLive(textKnoten(kand[0]));   // 0.10.10 TR1i: Tradovate-Live (nur Ziffern) — nur in der vollen Umschalter-Form, je Textknoten
    if (nrLive) { kontoNrWarLive = true; return nrLive; }
    const k = tc(kand[0]).match(RX_KONTO_KURZ);   // 0.9.10: nur das Stueck mit „…" — nie als volle Nummer ausgeben
    return k ? k[1] + '…' : '';
  }
  // 0.9.13: Konto-Liste aus dem offenen Umschalter — REIN RECHNEND (testbar): Eintraege [{text}] + aktiver Umschalter-Text →
  // [{name, quelle}]. Ein Eintrag zaehlt nur, wenn sein ERSTES Wort genau eine volle Kontonummer ist („PAAPEX6843320000001 158,491.44 USD");
  // gekuerzte Namen („FTDFYSLX1502279877…"), angeklebte Balancen („TDFYSL150000000000156,981.20USD" — das erste Wort waere laenger als die
  // Nummer) und „Paper Trading" fallen raus. Nie ein Klick: steht die Liste nicht offen, ist die Liste leer.
  function kontenAusEintraegen(eintraege, aktivText) {
    const aus = new Map();
    const nimm = (t, quelle) => {
      const txt = kontoEntdoppeln(String(t || '').replace(/\s+/g, ' ').trim());
      const wort = txt.split(' ')[0] || '';
      if (!wort || RX_KONTO_KURZ.test(txt) || /…|\.\.\./.test(wort) || !kontoIstEcht(wort)) return;
      // ganzes Wort = Kennung (Buchstaben vorn, Ziffern hinten, dazwischen nur A–Z/0–9/_/-): eine angeklebte Balance bringt Komma/Punkt
      // mit („…156,981.20USD") und faellt raus; kontoNrAus taugt hier nicht (faul: „EXPRESS-V2-679005-57119155" → „EXPRESS-V2-679005")
      if (!/^[A-Z][A-Z0-9_-]{4,38}[0-9]{4}$/i.test(wort)) return;
      const name = wort.toUpperCase();
      if (!aus.has(name) || quelle === 'dropdown') aus.set(name, quelle);
    };
    // Nur die KONTO-Liste: das aktive Konto (Umschalter, oft gekuerzt „PAAPEX684332000000…") muss in der offenen Liste stehen — eine
    // andere offene Listbox/Menue (Symbolsuche, Optionen „QQQ261218C00500000") bringt sonst Kennungs-Formen mit (Pruefer 29.10.2026)
    const aktivWort = String(aktivText || '').replace(/\s+/g, ' ').trim().split(' ')[0].replace(/(…|\.{3})$/, '').toUpperCase();
    const liste = (Array.isArray(eintraege) ? eintraege : []).map((e) => String((e && e.text) || '').trim().toUpperCase());
    const passt = aktivWort.length >= 6 && liste.some((t) => t.startsWith(aktivWort));
    if (passt) liste.forEach((t) => nimm(t, 'dropdown'));
    if (aktivText) nimm(aktivText, 'umschalter');
    return [...aus].map(([name, quelle]) => ({ name, quelle }));
  }
  // 0.9.13 ENDE kontenAusEintraegen
  function liesKonto() {
    try {
      const k = suche(SIG_KONTO_SCHALTER);
      let t = k && k.text ? String(k.text).replace(/\s+/g, ' ').trim().slice(0, 64) : '';
      let live = kontoIstLive(t);
      if (!kontoIstEcht(t)) { const nr = kontoNummerAmSchalter(); if (nr) { t = nr; live = kontoNrWarLive; } }   // 0.9.2 / 0.9.8; 0.10.10: Live nur aus der Umschalter-Form
      if (t) { kontoMerk.text = t; kontoMerk.ts = Date.now(); kontoMerk.live = live; }
    } catch (_) {}
    return kontoMerk;
  }

  /* ═════════════════════════════════════════════════════════════════════════
   * BEDIENFELD (0.3.0, 30.08.2026 — Orbit-Puls Schritt 2 „Order platzieren")
   *
   * Arbeitsteilung, bewusst so geschnitten:
   *   Userscript = AUGEN — findet die Steuerelemente im DOM und meldet ihre
   *                Rechtecke + den sichtbaren Text. Es klickt NICHTS.
   *   Puls       = HAENDE + KOPF — entscheidet (passt das Konto? das Symbol?)
   *                und klickt mit echter Maus (_klick_absolut).
   *
   * Warum nicht das Userscript selbst klicken lassen: ein element.click()
   * traegt isTrusted=false und ist damit als Automat markierbar. Die ganze
   * Puls-Doktrin (15.08.2026) ist „muss wie ein Handklick aussehen" — auf der
   * MT5-Seite wegen der Expert-Markierung, hier aus demselben Reflex. Der
   * Umweg ueber Bildschirm-Koordinaten kostet die Kalibrierung unten, kauft
   * dafuer echte Maus-Events.
   *
   * Rechtecke sind [x, y, breite, hoehe] in CSS-Pixeln RELATIV ZUM VIEWPORT.
   * Die Umrechnung in Bildschirm-Pixel macht Puls (tv_bildschirm_punkt) aus
   * geo{} + dem Fenster-Rechteck, das er selbst per UIA misst — der Browser
   * kennt seine eigene Fensterdekoration nicht zuverlaessig genug.
   * ═════════════════════════════════════════════════════════════════════════ */

  function sichtbar(el) {
    if (!el || !el.getBoundingClientRect) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 3 || r.height < 3) return false;
    // Ausserhalb des Viewports = fuer einen Maus-Klick nicht erreichbar
    if (r.bottom < 0 || r.right < 0 ||
        r.top > window.innerHeight || r.left > window.innerWidth) return false;
    const st = window.getComputedStyle(el);
    return st.visibility !== 'hidden' && st.display !== 'none' && st.opacity !== '0';
  }

  function rectOf(el) {
    const r = el.getBoundingClientRect();
    return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)];
  }

  function txt(el) {
    return ((el && (el.innerText || el.textContent)) || '').replace(/\s+/g, ' ').trim();
  }

  function wert(el) {
    // Bei Eingabefeldern ist der INHALT der value, nicht der Text (gleiche
    // Lehre wie _feld_lesen im order_bot: window_text liefert dort das Label).
    if (!el) return '';
    if (typeof el.value === 'string') return el.value.trim();
    return txt(el);
  }

  /* Ein Steuerelement ueber MEHRERE unabhaengige Signaturen suchen — nie ueber
   * einen einzelnen String-Treffer (Lehre 18.08.2026, EA-Dialog-Fehlgriff).
   * Gewonnen hat die ERSTE Signatur, die GENAU EIN sichtbares Element liefert.
   * Mehrdeutige Signaturen werden uebersprungen, aber gemeldet — daran sieht
   * die Ferndiagnose, ob TV umgebaut wurde oder ob nur der Filter zu weit war. */
  function suche(sigs, wurzel) {
    const basis = wurzel || document;
    const notiz = [];
    for (const s of sigs) {
      let els;
      try {
        els = [...basis.querySelectorAll(s.sel)];
      } catch (_) { continue; }          // ungueltiger Selektor killt nie den Tick
      els = els.filter(sichtbar);
      if (s.text) els = els.filter((e) => s.text.test(txt(e)));
      if (s.nicht) els = els.filter((e) => !s.nicht.test(txt(e)));
      if (els.length === 1) {
        return { rect: rectOf(els[0]), text: txt(els[0]).slice(0, 80),
                 wert: wert(els[0]).slice(0, 40), quelle: s.q, notiz };
      }
      if (els.length > 1) notiz.push(`${s.q}: ${els.length} Treffer`);
    }
    return notiz.length ? { fehlt: true, notiz } : null;
  }

  /* Sammelsuche fuer Listen (Konto-Auswahl im offenen Dropdown): hier ist
   * MEHR als ein Treffer der Normalfall — Puls sucht sich den Eintrag mit der
   * External ID heraus. */
  function sucheAlle(sigs, wurzel) {
    const basis = wurzel || document;
    for (const s of sigs) {
      let els;
      try {
        els = [...basis.querySelectorAll(s.sel)];
      } catch (_) { continue; }
      els = els.filter(sichtbar).filter((e) => txt(e));
      if (els.length) {
        return els.slice(0, 40).map((e) => ({ rect: rectOf(e), text: txt(e).slice(0, 80), quelle: s.q }));
      }
    }
    return [];
  }

  // --- Signatur-Tabellen -----------------------------------------------------
  // Reihenfolge = Vertrauensreihenfolge: erst stabile data-name/id-Anker, dann
  // aria-Label, dann Text. Beim Haerten nach dem ersten PC-Lauf wird hier eine
  // Zeile ergaenzt — nichts anderes muss sich aendern.

  /* ECHTE Anker, aus Finns Panel-Dump vom 31.08.2026 gelesen -- bis 0.3.4
   * standen hier Vermutungen. Die geratenen Signaturen bleiben als zweite
   * Reihe stehen: faellt TradingView eine Umbenennung ein, greift der Text-Weg
   * weiter, und der Dump sagt, was sich geaendert hat. */
  const SIG_SYMBOL_KNOPF = [
    { q: 'id:header-toolbar-symbol-search', sel: '#header-toolbar-symbol-search' },
    { q: 'aria:Symbol aendern',             sel: 'button[aria-label^="Symbol"]' },
  ];
  const SIG_SUCHFELD = [
    { q: 'data-role:search',        sel: 'input[data-role="search"]' },
    { q: 'dialog>input',            sel: '[data-name="symbol-search-items-dialog"] input' },
    { q: 'aria/placeholder:Suche',  sel: 'input[aria-label*="uch"], input[placeholder*="uch"]' },
  ];
  const SIG_KONTO_SCHALTER = [
    { q: 'data-name:account-select', sel: '[data-name="account-manager-account-select"]' },
    { q: 'data-name*account',        sel: '[data-name*="account"][role="button"], [data-name*="account"] button' },
  ];
  const SIG_KONTO_EINTRAEGE = [
    { q: 'role:option',   sel: '[role="listbox"] [role="option"], [data-name="menu-inner"] [role="option"]' },
    { q: 'role:menuitem', sel: '[data-name="popup-menu-container"] [role="menuitem"]' },
  ];
  // Das "Ticket" ist bei TradingView kein Dialog, sondern das fest angedockte
  // Handelspanel rechts. Ist der Trade-Bereich zugeklappt, gibt es das Element
  // nicht -- dann meldet Puls genau das, statt irgendwo hinzuklicken.
  const SIG_TICKET = [
    { q: 'data-name:order-panel', sel: '[data-name="order-panel"]' },
  ];
  const SIG_PANEL_KAUFEN = [
    { q: 'data-name:side-control-buy',  sel: '[data-name="side-control-buy"]' },
  ];
  const SIG_PANEL_VERKAUFEN = [
    { q: 'data-name:side-control-sell', sel: '[data-name="side-control-sell"]' },
  ];
  const SIG_MARKT_REITER = [
    { q: 'id:Market', sel: '#Market' },
    { q: 'tab:Markt', sel: '[role="tab"]', text: /^(markt|market)$/i },
  ];
  const SIG_MENGE = [
    { q: 'id:quantity-field', sel: '#quantity-field' },
    { q: 'aria:Menge',        sel: 'input[aria-label*="eng"], input[aria-label*="uantit"]' },
  ];
  // Der Senden-Knopf traegt Richtung, Menge, Symbol und Orderart IM TEXT
  // ("Kauf 3 NQU6 MARKT"). Das ist die beste Ruecklese-Probe im ganzen Ablauf:
  // Puls prueft den Text, bevor er den unumkehrbaren Klick macht.
  const SIG_TICKET_SENDEN = [
    { q: 'data-name:place-and-modify-button', sel: '[data-name="place-and-modify-button"]' },
  ];
  // TP/SL: die Schalter tragen den Text "Take Profit, $" / "Stop-Loss, $", die
  // Wertfelder daneben haben WEDER id NOCH data-name -- sie sind nur ueber
  // ihre Lage im Panel zu finden. Deshalb bleibt SL/TP eine eigene Stufe;
  // gemeldet wird hier nur, ob die Schalter da sind.
  const SIG_TP_SCHALTER = [
    { q: 'text:TakeProfit', sel: '[data-name="order-panel"] button', text: /take\s*profit/i },
  ];
  const SIG_SL_SCHALTER = [
    { q: 'text:StopLoss',   sel: '[data-name="order-panel"] button', text: /stop[-\s]?loss/i },
  ];

  /* Kandidaten-Dump fuer die Ferndiagnose — NUR auf Anforderung (der Server
   * antwortet dump:true, wenn Puls einen Fehlversuch hatte). Grund: der Dump
   * laeuft durchs ganze DOM und waere im 500-ms-Takt reine Verschwendung.
   * Zweck ist derselbe wie modus_inspect beim MT5-Puls: „Dump an Claude
   * schicken, daraus wird die Zuordnung gebaut" — nur eben fuer eine Webseite. */
  function dumpKandidaten() {
    const out = [];
    const sel = 'button,[role="button"],[role="option"],[role="menuitem"],input,[data-name],[data-dialog-name]';
    let els;
    try { els = [...document.querySelectorAll(sel)]; } catch (_) { return out; }
    for (const e of els) {
      if (out.length >= 150) break;
      if (!sichtbar(e)) continue;
      const t = txt(e).slice(0, 60);
      const dn = e.getAttribute('data-name') || e.getAttribute('data-dialog-name') || '';
      const al = e.getAttribute('aria-label') || '';
      if (!t && !dn && !al && e.tagName !== 'INPUT') continue;
      out.push({ tag: e.tagName.toLowerCase(), id: e.id || '', dn, al,
                 rolle: e.getAttribute('role') || '',
                 text: t, wert: wert(e).slice(0, 30), rect: rectOf(e) });
    }
    return out;
  }

  let dumpAn = false;   // vom Server gesetzt (Antwort auf /bedienfeld) -> VOLLER Dump

  /* Text-Suche auf Anforderung (0.4.2, 21.09.2026 — Futures-Puls Schritt 2).
   * Der Puls nennt ueber den Server Texte (die External IDs der Konten), hier
   * werden sie im GANZEN DOM gesucht und mit Rechteck zurueckgemeldet.
   * Warum: Finns erster Lauf am 21.09. — der Konto-Umschalter stand sichtbar
   * im Panel, beide data-name-Signaturen hatten null Treffer (TradingView hat
   * umbenannt), und die Aufklappliste haengt am ENDE des DOM, hinter der
   * 130er-Kappung von dumpKompakt. Eine 17-stellige Kontonummer ist dagegen
   * ein Anker, der UNS gehoert: TradingView kann ihn nicht umbenennen.
   * Verglichen wird nur-alphanumerisch (wie _nur_alnum im Puls), gesucht ueber
   * TEXTKNOTEN — das liefert von selbst das innerste Element statt aller
   * Huellen. Nur solange der Server Texte mitschickt (90 s), nie im
   * Dauerbetrieb. Geklickt wird auch hier NIE — das bleibt die echte Maus. */
  let suchTexte = [];
  const nurAlnum = (x) => String(x == null ? '' : x).replace(/[^a-z0-9]/gi, '').toUpperCase();

  function sucheTexte() {
    const nadeln = suchTexte.map(nurAlnum).filter((n) => n.length >= 3);
    const out = [];
    if (!nadeln.length || !document.body) return out;
    const gesehen = new Set();
    const lauf = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let knoten;
    while ((knoten = lauf.nextNode()) && out.length < 40) {
      const roh = knoten.nodeValue;
      if (!roh || roh.length < 3) continue;
      const norm = nurAlnum(roh);
      if (norm.length < 3 || !nadeln.some((n) => norm.includes(n))) continue;
      const el = knoten.parentElement;
      if (!el || gesehen.has(el) || !sichtbar(el)) continue;
      if (el.closest('script,style,noscript')) continue;
      gesehen.add(el);
      const rolle = el.closest('[role]');
      out.push({
        rect: rectOf(el), text: txt(el).slice(0, 80),
        rolle: rolle ? (rolle.getAttribute('role') || '') : '',
        // Liegt der Treffer in einer Aufklappliste? Der Puls unterscheidet
        // daran nicht hart (die Rollen koennen sich aendern wie die
        // data-names), aber die Ferndiagnose sieht es sofort.
        liste: !!el.closest('[role="listbox"],[role="menu"],[data-name="menu-inner"],[data-name="popup-menu-container"]'),
      });
    }
    return out;
  }

  /* Kompakt-Dump, IMMER dabei (0.3.2, 31.08.2026). Vorher gab es den Dump nur
   * auf Anforderung: Server setzt ein Flag, das Userscript liefert beim
   * UEBERNAECHSTEN Tick. Genau daran ist Finn zweimal gescheitert -- ist der
   * TradingView-Tab verdeckt, drosselt Chrome auf einen Lauf pro Minute, und
   * der Hin- und Rueckweg dauert dann Minuten statt Sekunden. Jetzt liegt der
   * Dump immer schon beim Server, auch wenn der Tab seit einer Weile
   * eingefroren ist -- ein Abruf genuegt, ohne Timing und ohne Tabwechsel.
   * Begrenzt auf die zwei Zonen, um die es geht: obere Werkzeugleiste
   * (Symbol-Suche), rechte Spalte (Order-Panel) und unterer Bereich
   * (Broker-Panel mit Konto-Umschalter und Positionstabelle).
   * Seit 0.3.3 auch die element-id: bei TradingView ist sie der stabilste
   * Anker (header-toolbar-symbol-search &c.), und mehrere Knoepfe der
   * Werkzeugleiste tragen ueberhaupt kein data-name. */
  function dumpKompakt() {
    const out = [];
    const grenzeX = window.innerWidth * 0.6;
    // Unterer Bereich = das Broker-Panel (Tradovate) mit dem KONTO-Umschalter.
    // Fehlte bis 0.3.5 und war damit der tote Winkel, der Puls am Konto-Schritt
    // scheitern liess: er meldete "Konto steht auf '?'" -- nicht weil das Konto
    // falsch war, sondern weil er es nicht LESEN konnte (Finns Lauf 31.08.2026).
    const grenzeY = window.innerHeight * 0.6;
    let els;
    try {
      els = [...document.querySelectorAll(
        'button,[role="button"],[role="option"],[role="tab"],input,select,[data-name]')];
    } catch (_) { return out; }
    for (const e of els) {
      if (out.length >= 130) break;
      if (!sichtbar(e)) continue;
      const r = e.getBoundingClientRect();
      if (!(r.top < 70 || r.left > grenzeX || r.top > grenzeY)) continue;
      const t = txt(e).slice(0, 45);
      const dn = e.getAttribute('data-name') || '';
      const al = e.getAttribute('aria-label') || '';
      if (!t && !dn && !al && e.tagName !== 'INPUT') continue;
      out.push({ tag: e.tagName.toLowerCase(), id: e.id || '', dn, al,
                 rolle: e.getAttribute('role') || '',
                 text: t, wert: wert(e).slice(0, 24), rect: rectOf(e) });
    }
    return out;
  }

  /* ═════════════════════════════════════════════════════════════════════════
   * KONTO-ZUSAMMENFASSUNG (0.5.0, 24.09.2026 — Orbit-V2-Rundgang)
   *
   * Finn: „Der Bot geht sich in einem gewissen Intervall automatisch in das
   * Konto bei Tradovate auf TradingView, genauso wie man einen Trade startet.
   * Er liest, ob die Position noch offen ist oder schon beendet. Ist sie
   * beendet, kann man bei Today's P&L sehen, wie viel sich bewegt hat, weil
   * man immer nur eine Position pro Tag macht."
   *
   * Der exakte DOM der Zusammenfassung (die Leiste bzw. der Reiter im Account
   * Manager mit Balance / Realized P&L / Unrealized P&L …) ist beim Bau NICHT
   * bekannt — Tradovate-in-TradingView war auf keinem Mac zu sehen. Deshalb
   * bewusst GENERISCH, wie beim Spaltentitel-Fund vom 31.08.2026: alle
   * Label→Wert-Paare im Bereich des Account Managers einsammeln, deutsch wie
   * englisch, und als 'summary' mitschicken. Zwei Wege, beide ueber
   * textContent (nie innerText — der Tabwechsel-Fund vom 01.09.2026 gilt hier
   * genauso, der Rundgang laeuft ja gerade, WEIL der Tab oft hinten liegt):
   *   (a) ka-table-Zeilen OHNE Symbol-/Seite-Spalte: so sieht der Reiter
   *       „Account Summary" aus, wenn er offen ist (td[data-label] wie die
   *       Positionstabelle, nur ohne Positionen);
   *   (b) Blatt-Elemente mit Text-Label und einem BENACHBARTEN Zahlen-Text
   *       (naechstes/vorheriges Geschwister, Geschwister des Elternteils) im
   *       Account-Manager-Panel — so sehen die kleinen Kacheln in der Leiste
   *       aus. Plus „Label: Wert" in einem Element.
   * Gekappt auf SUMMARY_MAX Paare, erster Treffer je Label gewinnt.
   *
   * 'today_pnl_text' ist der Wert des ERSTEN Labels aus TODAY_PNL_LABELS, das
   * als Teilstring (ohne Gross/Klein) in einem Summary-Label steckt. Riegel:
   * Labels mit „unreal…"/„nicht real…" zaehlen nie — „Unrealized P&L" enthaelt
   * „Realized P&L" als Teilstring, und der offene G&V ist genau NICHT das
   * Tagesergebnis. Nach dem ersten Live-Lauf steht im Dump, wie das Label bei
   * Tradovate wirklich heisst — dann nur die Liste anpassen, sonst nichts.
   * ═════════════════════════════════════════════════════════════════════════ */
  const TODAY_PNL_LABELS = ["Today's P&L", "Today's Realized P&L", "Realized P&L",
                            "Heutiger G&V", "Heutiger realisierter G&V", "Realisierter G&V",
                            "Tages-G&V", "Realisiert"];
  const RX_NICHT_TODAY = /unreal|nicht\s*real|offen/i;     // offener/unrealisierter G&V ist nie das Tagesergebnis
  const SUMMARY_MAX = 40;
  // Zahlen-Text: Vorzeichen (auch U+2212 „−" wie im TV-Titel), Waehrung vorn
  // oder hinten, Tausender-/Dezimalzeichen deutsch wie englisch, Prozent.
  // 0.5.1: zusaetzlich Waehrungswort VORN („USD 1,234.50“, „USD -12.50“) und Buchhalter-
  // Klammern („(12.50)“, „(1.234,50 $)“) — Tradovates Kopfzeile „Balance · Realized P&L ·
  // Unrealized P&L“ schreibt je nach Einstellung so. Das Vorzeichen bleibt im Text; der
  // Puls liest es (tv_geld_lesen: U+2212, Gedankenstrich, Klammer-Minus).
  const RX_WERT  = /^\(?\s*[+\-−–]?\s*(?:[$€£]|USD|EUR|GBP|CHF)?\s*[+\-−–]?\d[\d.,\s\u00a0']*\s*(?:%|USD|EUR|GBP|CHF|\$|€|£)?\s*\)?$/;
  const RX_LABEL = /[A-Za-zÄÖÜäöüß]/;

  function textKurz(el) {
    return ((el && el.textContent) || '').replace(/\s+/g, ' ').trim();
  }
  function istWert(t) {
    return t.length >= 1 && t.length <= 24 && /\d/.test(t) && RX_WERT.test(t);
  }
  function istLabel(t) {
    // Kein Konto-/Ordernummern-Text (4+ Ziffern), kein Satz, kein Leerstring
    return t.length >= 2 && t.length <= 40 && RX_LABEL.test(t) && !/\d{4,}/.test(t);
  }

  /* Wurzel des Account Managers: vom stabilsten Anker aus hochklettern, bis
   * ein Vorfahr breit und hoch genug ist, um das ganze Panel zu sein. Ohne
   * Layout (verdeckter Tab -> alle Rechtecke 0) fuenf Stufen blind hoch — das
   * Panel ist nie der Anker selbst, und textContent liest auch ohne Layout. */
  function kontoManagerWurzel() {
    const anker = [
      '[data-name="account-manager"]',
      '[data-name="account-manager-account-select"]',
      '[data-name^="account-manager"]',
      '[class*="accountManager"]',
      'td[data-label]',
    ];
    let el = null;
    for (const s of anker) {
      try { el = document.querySelector(s); } catch (_) { el = null; }
      if (el) break;
    }
    if (!el) return null;
    const r0 = el.getBoundingClientRect();
    let w = el, stufen = 0;
    if (!r0.width && !r0.height) {
      while (w.parentElement && w.parentElement !== document.body && stufen < 5) { w = w.parentElement; stufen++; }
      return w;
    }
    while (w && w !== document.body && stufen < 12) {
      const r = w.getBoundingClientRect();
      if (r.height >= 120 && r.width >= window.innerWidth * 0.4) return w;
      w = w.parentElement; stufen++;
    }
    return el.parentElement || el;
  }

  function liesZusammenfassung() {
    const paare = {};
    let n = 0;
    const setze = (label, wert) => {
      label = String(label || '').replace(/[:\s]+$/, '').trim();
      wert = String(wert || '').trim();
      if (!label || !wert || paare[label] !== undefined || n >= SUMMARY_MAX) return;
      paare[label] = wert;
      n++;
    };

    // (a) Tabellenzeilen ohne Symbol/Seite = Konto-Zusammenfassung als ka-table
    const zeilen = new Map();
    document.querySelectorAll('td[data-label]').forEach((td) => {
      const tr = td.closest('tr');
      if (!tr) return;
      if (!zeilen.has(tr)) zeilen.set(tr, []);
      zeilen.get(tr).push([td.getAttribute('data-label') || '', zellText(td)]);
    });
    for (const zellen of zeilen.values()) {
      if (zellen.some(([l]) => SPALTEN.symbol.includes(l) || SPALTEN.seite.includes(l))) continue;
      for (const [l, v] of zellen) if (istLabel(l) && istWert(v)) setze(l, v);
    }

    // (b) Label + benachbarter Zahlen-Text im Account-Manager-Panel
    const wurzel = kontoManagerWurzel();
    if (wurzel) {
      // (c) schlichte Tabelle ohne data-label: <th>Label</th><td>Wert</td>
      try {
        wurzel.querySelectorAll('th').forEach((th) => {
          const td = th.nextElementSibling;
          const l = textKurz(th), v = td ? textKurz(td) : '';
          if (istLabel(l) && istWert(v)) setze(l, v);
        });
      } catch (_) {}
      let els;
      try { els = wurzel.querySelectorAll('*'); } catch (_) { els = []; }
      let geprueft = 0;
      for (const el of els) {
        if (n >= SUMMARY_MAX || ++geprueft > 6000) break;
        if (el.children.length) continue;                      // nur Blaetter als Label
        if (el.closest('table,script,style,input,textarea')) continue;
        const t = textKurz(el);
        if (!t || t.length > 70) continue;
        // „Label: 1.234,00" in EINEM Element
        const m = t.match(/^([^:\d]{2,40}):\s*(.+)$/);
        if (m && istLabel(m[1].trim()) && istWert(m[2].trim())) { setze(m[1], m[2]); continue; }
        if (!istLabel(t)) continue;
        // 0.5.1 (Vollumstieg „Ohne Hedge“ — Rundgang und tvclose lesen Today's P&L hieraus):
        // Tradovates Kopfzeile im Reiter „Positionen“ stellt Label und Wert oft als
        // getrennte Divs unter EINEM Elternteil — mit einem Info-Icon oder Trenner
        // dazwischen. Deshalb nicht nur die direkten Nachbarn, sondern ALLE Geschwister
        // des Labels (naechster zuerst, dann die uebrigen), danach die Geschwister des
        // Elternteils. Erster Treffer, der wie ein Wert aussieht, gewinnt; ein Geschwister
        // derselben Ebene, das selbst wie ein Label aussieht, beendet die Suche (sonst
        // naehme „Balance“ den Wert von „Equity“ daneben).
        const p = el.parentElement;
        const gp = p && p.parentElement;
        const kand = [el.nextElementSibling, el.previousElementSibling];
        if (p) for (const g of p.children) if (g !== el && kand.indexOf(g) < 0) kand.push(g);
        if (p) kand.push(p.nextElementSibling, p.previousElementSibling);
        if (gp && p) for (const g of gp.children) if (g !== p && kand.indexOf(g) < 0) kand.push(g);
        let gefunden = false;
        for (const k of kand) {
          if (!k || k === el) continue;
          const v = textKurz(k);
          if (!v || v.length > 40) continue;
          if (istWert(v)) { setze(t, v); gefunden = true; break; }
          if (istLabel(v) && k.parentElement === p) break;
        }
        if (gefunden) continue;
      }
    }

    // Tages-G&V: erstes Label aus der Liste, das in einem Summary-Label steckt
    let todayLabel = null, todayText = null;
    const keys = Object.keys(paare).filter((k) => !RX_NICHT_TODAY.test(k));
    for (const such of TODAY_PNL_LABELS) {
      const sl = such.toLowerCase();
      const k = keys.find((x) => x.toLowerCase().includes(sl));
      if (k) { todayLabel = k; todayText = paare[k]; break; }
    }
    return { summary: paare, today_pnl_text: todayText, today_label: todayLabel };
  }

  function liesBedienfeld() {
    const ticketTreffer = suche(SIG_TICKET);
    // Wurzel fuer die Ticket-Felder: das gefundene Ticket-Element selbst.
    // Ohne diese Einengung wuerden 'erstes input'-Signaturen irgendwo auf der
    // Seite zuschnappen — der Kontext IST hier die halbe Signatur.
    let ticketEl = null;
    if (ticketTreffer && ticketTreffer.rect) {
      for (const s of SIG_TICKET) {
        let c;
        try { c = [...document.querySelectorAll(s.sel)].filter(sichtbar); } catch (_) { continue; }
        if (s.text) c = c.filter((e) => s.text.test(txt(e)));
        if (c.length === 1) { ticketEl = c[0]; break; }
      }
    }

    const symbolKnopf = suche(SIG_SYMBOL_KNOPF);
    const kontoSchalter = suche(SIG_KONTO_SCHALTER);
    const kontoEintraege = sucheAlle(SIG_KONTO_EINTRAEGE);   // 0.9.13: einmal lesen, fuer eintraege + konten_liste
    // Konto-Zusammenfassung (0.5.0) — darf das Bedienfeld nie mitreissen:
    // ein Fehler hier wird gemeldet, alles andere geht trotzdem raus.
    let zus;
    try {
      zus = liesZusammenfassung();
    } catch (e) {
      zus = { summary: null, today_pnl_text: null, today_label: null,
              summary_fehler: String((e && e.message) || e) };
    }

    return {
      ts: Date.now(),
      version: VERSION,
      // Seitentitel + Adresse (0.3.1, 30.08.2026): der Puls sucht den
      // TradingView-Tab in der Chrome-Tableiste. Bis .192 suchte er nach dem
      // Wort "tradingview" — an Finns PC steht im Tab aber nur
      // "NQU2026 29.491,75 ▼ −0,69 %", und er fand nichts. Statt zu raten,
      // sagt die Seite jetzt selbst, wie sie heisst; Puls nimmt daraus den
      // stabilen Teil (das erste Wort, also das Symbol) als Suchbegriff —
      // der Preis im Titel tickt sekuendlich, ein Volltext-Vergleich waere
      // also praktisch nie ein Treffer.
      titel: document.title || '',
      url: location.href || '',
      // Selbst-Kalibrierung: Puls rechnet CSS-Pixel in Bildschirm-Pixel um.
      // devicePixelRatio traegt in Chrome BEIDES — Windows-Skalierung und
      // Seiten-Zoom —, deshalb ist es der einzige noetige Faktor; die
      // Plausibilitaet prueft Puls gegen das gemessene Fenster-Rechteck.
      geo: {
        innerWidth: window.innerWidth, innerHeight: window.innerHeight,
        outerWidth: window.outerWidth, outerHeight: window.outerHeight,
        screenX: window.screenX, screenY: window.screenY,
        dpr: window.devicePixelRatio || 1,
      },
      sprache_fremd: spracheFremd,
      // Was die Positionstabelle WIRKLICH an Spalten anbietet. Genau diese
      // Liste haette den Blind-Fall vom 31.08.2026 sofort erklaert.
      spalten: spaltenGesehen,
      konto: {
        aktiv: kontoSchalter && kontoSchalter.text ? kontoSchalter.text : '',
        schalter: kontoSchalter,
        eintraege: kontoEintraege,
        konten_liste: (() => { try { return kontenAusEintraegen(kontoEintraege, kontoSchalter && kontoSchalter.text); } catch (_) { return []; } })(),   // 0.9.13: volle Namen fuer tv_konten (nie das Bedienfeld kosten)
      },
      // Konto-Zusammenfassung (0.5.0, Orbit-V2-Rundgang): alle Label→Wert-Paare
      // des Account Managers + der Tages-G&V nach TODAY_PNL_LABELS. null =
      // nicht lesbar (Fehler steht in summary_fehler), {} = nichts gefunden.
      summary: zus.summary,
      today_pnl_text: zus.today_pnl_text,
      today_label: zus.today_label,
      summary_fehler: zus.summary_fehler || null,
      symbol: {
        aktiv: symbolKnopf && symbolKnopf.text ? symbolKnopf.text : '',
        knopf: symbolKnopf,
        suchfeld: suche(SIG_SUCHFELD),
      },
      panel: {
        kaufen: suche(SIG_PANEL_KAUFEN),
        verkaufen: suche(SIG_PANEL_VERKAUFEN),
      },
      ticket: {
        offen: !!ticketEl,
        markt: ticketEl ? suche(SIG_MARKT_REITER) : null,   // Reiter liegt ausserhalb des Panels
        menge: ticketEl ? suche(SIG_MENGE, ticketEl) : null,
        senden: ticketEl ? suche(SIG_TICKET_SENDEN, ticketEl) : null,
        tp_schalter: ticketEl ? suche(SIG_TP_SCHALTER) : null,
        sl_schalter: ticketEl ? suche(SIG_SL_SCHALTER) : null,
      },
      dump: dumpAn ? dumpKandidaten() : null,   // voll, nur auf Anforderung
      // Text-Treffer (0.4.2): null = es wurde nichts gesucht, [] = gesucht und
      // nichts gefunden. Der Unterschied zaehlt — "nicht gesucht" darf beim
      // Puls nie als "steht nicht da" ankommen.
      treffer: suchTexte.length ? sucheTexte() : null,
      // 0.8.0: Nachweis, was der Socket liefert — auch im verdeckten Tab (Frames/Minute je Quelle, Modus, Serien)
      feed: pxFeedStand(),
      panel: dumpKompakt(),                     // Werkzeugleiste + rechte Spalte, immer
    };
  }

  // --- On-Screen-Status (damit man ohne offene Console sieht, dass es laeuft) ---
  const badge = document.createElement('div');
  badge.style.cssText =
    'position:fixed;z-index:2147483647;bottom:12px;right:12px;' +
    'background:#0b0b0b;color:#38d66b;font:12px/1.4 ui-monospace,monospace;' +
    'padding:6px 10px;border-radius:8px;opacity:.9;pointer-events:none;' +
    'box-shadow:0 2px 8px rgba(0,0,0,.4)';
  badge.textContent = '● Prophos-Reader startet …';
  const mount = () => { if (document.body) document.body.appendChild(badge); else setTimeout(mount, 300); };
  mount();

  // farbe: 'ok' gruen, 'warn' orange, 'pause' grau (Reader per Prophos pausiert)
  function setBadge(text, farbe) {
    badge.textContent = text;
    badge.style.color = { ok: '#38d66b', warn: '#f0a020', pause: '#9aa4b2' }[farbe] || '#f0a020';
  }

  // --- Tick: lesen + senden ---
  // Auch pausiert wird weiter gesendet (billig, rein lokal) — der Server friert
  // den Stand ein und antwortet an:false; Wiedereinschalten greift so sofort.
  let tickNr = 0;

  /* KEIN RUECKSTAU (0.10.9, Lotse Simon 02.11.2026): Im Puls-Chrome tickt das Script alle 50 ms und schickte je Tick einen POST. Antwortet der Weg langsamer, stauten sich
   * die Anfragen in Tampermonkey, der Reader bekam Minuten alte Staende. Jetzt je Endpunkt hoechstens EIN offener POST; was waehrenddessen kommt, ersetzt nur den
   * gemerkten neuesten Stand und geht sofort nach der Antwort (onload/onerror/ontimeout) raus. REIN bis auf den uebergebenen Sender (Selbsttest mit langsamem Fake). */
  const POST_HAENGT_MS = 10000;
  const _postLauf = {};   // url → { busy, neu: opts | null, ms, start }
  function postEinzeln(opts, senden) {
    const z = _postLauf[opts.url] || (_postLauf[opts.url] = { busy: false, neu: null, ms: null, start: 0, nr: 0 });
    if (z.busy && Date.now() - z.start < POST_HAENGT_MS) { z.neu = opts; return false; }   // ohne jede Antwort nach 10 s gilt der Lauf als verloren
    z.neu = null;   // S9: beim 10-s-Ausweg gilt nur dieser neueste Stand, ein aelterer gemerkter darf nicht hinterher
    const nr = ++z.nr;
    z.busy = true; z.start = Date.now();
    const fertig = (h) => (r) => {
      try { if (h) h(r); } catch (_) {}
      if (nr !== z.nr) return;   // spaete Antwort eines aufgegebenen Laufs: gibt den laufenden nicht frei
      z.ms = Date.now() - z.start; z.busy = false;
      const n = z.neu; z.neu = null;
      if (n) postEinzeln(n, senden);
    };
    (senden || GM_xmlhttpRequest)(Object.assign({}, opts, { onload: fertig(opts.onload), onerror: fertig(opts.onerror), ontimeout: fertig(opts.ontimeout), onabort: fertig(opts.onabort) }));
    return true;
  }
  const postMs = (url) => (_postLauf[url] && _postLauf[url].ms != null) ? ` · ${_postLauf[url].ms} ms` : '';

  function sendeBedienfeld() {
    let bf;
    try {
      bf = liesBedienfeld();
    } catch (e) {
      // Die Steuerelement-Suche darf den Positions-Reader NIE mitreissen —
      // der Hedge haengt am Positions-Strom, das Bedienfeld nur am Puls.
      bf = { ts: Date.now(), fehler: String((e && e.message) || e) };
    }
    // 0.8.5: Herkunft fuers reader-server-Routing (Puls klickt im Tab mit Fokus)
    try { bf.tab_id = TAB_ID; bf.rolle = tabRolle(Date.now()); bf.fokus = document.hasFocus(); bf.version = bf.version || VERSION; } catch (_) {}
    postEinzeln({
      method: 'POST', url: BEDIENFELD,
      headers: { 'Content-Type': 'application/json' },
      data: JSON.stringify(bf), timeout: 2500,
      onload: (r) => {
        try {
          const a = JSON.parse(r.responseText);
          dumpAn = a.dump === true;
          suchTexte = Array.isArray(a.suche) ? a.suche.slice(0, 60) : [];
        } catch (_) { dumpAn = false; suchTexte = []; }
      },
      onerror: () => {},      // alter reader-server ohne /bedienfeld: still ignorieren
      ontimeout: () => {},
    });
  }

  /* Blind-Pruefung (0.4.0, 01.09.2026; verschaerft 0.4.1 am selben Abend).
   * Gibt den GRUND zurueck, warum dieser Lesevorgang nicht als Aussage
   * taugt — oder null, wenn er es tut.
   *
   * Die Regel dahinter ist dieselbe wie ueberall in Prophos ("Beweis oder
   * leer"), nur an der einen Stelle, an der sie bisher fehlte: der Reader
   * durfte "0 Positionen" sagen, ohne zu wissen, ob er die Tabelle ueberhaupt
   * gesehen hat. Der Server nimmt einen blinden Stand nicht an, der Stand
   * friert ein, und die Frische-Doktrin des Verbinders haelt den Hedge —
   * stale != flat. Ein blinder Reader schliesst nie einen Hedge.
   *
   * 0.4.1, warum die 0.4.0-Pruefung NICHT gereicht hat (Finns Lauf vom
   * selben Abend, Flattern trotz Fix): sie kannte nur "Zeilen da, Zellen
   * leer". Nimmt TradingView die Zeilen im verdeckten Tab aber KOMPLETT aus
   * dem DOM (Virtualisierung/Unmount), ist der Befund "Anker da, 0 Zeilen" —
   * und das fiel als "Tabelle da, wirklich flach" durch. textContent liest
   * dann auch nichts mehr, weil es nichts zu lesen GIBT. Deshalb jetzt die
   * haertere Invariante: EIN VERDECKTER TAB DARF NIE EINEN WECHSEL AUF
   * "FLACH" BEHAUPTEN. Massstab ist die letzte SICHTBARE Lesung: waren da
   * Positionen offen, ist ein leerer Befund im verdeckten Tab Unwissen —
   * egal, welchen DOM-Trick Chrome oder TradingView diesmal spielt.
   *
   * WICHTIG, beide Richtungen bleiben offen: Positionen gehen IMMER durch
   * (auch im verdeckten Tab — Zeilen im DOM sind Beweis genug), und ein
   * SICHTBARER Tab mit vorhandener Tabelle darf weiter flach melden (echte
   * Closes muessen den Hedge zumachen). War die letzte sichtbare Lesung
   * schon flach, darf auch der verdeckte Tab flach bleiben. */
  let sichtbarePosZahl = null;   // Positionszahl der letzten SICHTBAREN, nicht blinden Lesung

  // 0.9.3 (Puls-Chrome): positiver Leer-Beweis — Reiter Positions aktiv UND TradingViews Leer-Text im Panel
  // 0.9.11 (29.10.2026): TradingView zeigt in der leeren Positions-Tabelle seit dem Update vom 26./27.10. „Nothing to show yet. You …"
  // (Inventar pc-7ftp5l 28.10. 23:19 Dubai); vorher „No open positions". Ohne den Text gab es keinen Leer-Beweis → blind → kein Reader-Ende.
  // 0.9.12: der alte Text ist tabellen-eindeutig; der neue, generische zaehlt nur in der Positions-Tabelle (oder mit „Position ID" daneben)
  // 0.10.4: \s+ statt Leerzeichen — TradingView setzt teils geschuetzte Leerzeichen (U+00A0), die ein ' ' im Muster nie trifft
  const RX_LEER_POS = /no\s+open\s+positions|keine\s+offenen\s+positionen|keine\s+positionen/i;
  const RX_LEER_NEU = /nothing\s+to\s+show\s+yet/i;
  const RX_LEER_KOPF = /position\s*id/i;
  const SEL_POS_TABELLE = 'table[data-name$="positions-table"]';
  // 0.10.3 (30.10.2026): DRITTER Leer-Text. TradingView rollt seit 29.10. eine neue Leer-Ansicht aus: die leere Positions-Tabelle zeigt
  // direkt unter dem Spaltenkopf „Make …" mit eigenen Buy-/Sell-Knoepfen (Augen-Inventar 29.10. abends: pc-7ftp5l, -auzre5, -2zc2we,
  // -usq1i6, -onkrbk, -t8wg97 „…Position IDMake " — alle mit positionen_ok=false; PCs mit „Nothing to show yet" waren ok). Ohne diesen
  // Beweis blieb jedes flache Konto blind → 14× reader_wartet „kein Leer-Beweis" in 48 h, 0 Userscript-Schluesse. Nur in der Positions-
  // Tabelle selbst: der Text muss UNMITTELBAR auf den Spaltenkopf „Position ID" folgen (eine Datenzeile stuende mit ihrem Symbol dazwischen)
  // und keine Zelle Symbol/Position ID darf Text tragen. Fehlt etwas davon → kein Beweis (blind wie bisher, nie ein falsches „flach").
  const RX_LEER_MAKE = /position\s*id\s*make\b/i;
  // REIN RECHNEND (testbar): Positions-Tabelle (Element) → neue „Make …"-Leer-Ansicht bewiesen?
  function leerMakePasst(tabelle) {
    if (!tabelle) return false;
    if (!RX_LEER_MAKE.test(String(tabelle.textContent || ''))) return false;
    let zellen; try { zellen = tabelle.querySelectorAll('td[data-label]'); } catch (_) { return false; }
    if (!zellen) return false;
    for (const td of zellen) {
      const lab = String((td.getAttribute && td.getAttribute('data-label')) || '').trim().toLowerCase();
      if ((lab === 'symbol' || lab === 'position id') && String(td.textContent || '').trim()) return false;
    }
    return true;
  }
  // 0.10.4 (30.10.2026, Simon pc-pmqd8g: mit 0.10.3 weiter blind, seine leere Tabelle zeigt „…Position IDNothi…", trotzdem kein Beweis —
  // TradingView hat den Leer-Text binnen vier Tagen dreimal geaendert, jede Aenderung legte den Userscript-Schluss still): Leer-Beweis
  // OHNE festen Text, nur aus dem Aufbau der Positions-Tabelle. Alles muss stimmen, sonst kein Beweis (blind wie bisher):
  //   · Spaltenkopf „Position ID" (auch „Positions-ID") steht in der Tabelle,
  //   · keine einzige Zelle td[data-label] traegt Text (jede Datenzeile hat mindestens Symbol, Menge, Position ID),
  //   · nach dem Spaltenkopf steht ein Leer-Block mit Wort-Text, OHNE eine einzige Ziffer (jede Datenzeile traegt Menge, Preis, ID —
  //     auch wenn TradingView sie einmal ohne tr/td/data-label rendert; Pruefung 30.10.2026),
  //   · der Text BEGINNT mit einer ganzen Leer-Phrase (nothing to show / nothing here / no (open) positions / make your first trade /
  //     keine (offenen) Positionen / noch keine Positionen) — Positiv-Liste ganzer Phrasen, verankert direkt nach dem Spaltenkopf
  //     (Pruefer S2 30.10.2026: Einzelwoerter liessen „Keine Berechtigung", „Account not ready yet", „Empty response", „Market closed —
  //     nothing to show" als leer gelten); „Something went wrong", „Request failed", „Log in to see positions" usw. sind nie leer,
  //   · und klingt NICHT nach Laden/Verbinden/Fehler (dann ist die Liste noch nicht da, nicht leer),
  //   · und DIESELBE Lesung (gleicher Leer-Text) steht zweimal hintereinander mit ≥ LEER_STRUKTUR_MS Abstand (leerBeweis) — eine Tabelle,
  //     die gerade laedt oder neu aufbaut (Kopf da, Zeilen noch nicht), darf nie als leer gelten (Master 30.10.2026: „fail-closed").
  const RX_LEER_KOPF_ALLE = /positions?[\s-]*id/gi;
  const RX_LEER_WORT = /^(nothing\s+(to\s+show|here)|no\s+(open\s+)?positions|make\s+your\s+first\s+trade|keine\s+(offenen\s+)?positionen|noch\s+keine\s+positionen|(your\s+)?(trading\s+)?activity\s+will\s+appear\s+here)\b/i;   // „…ctivity will appear here" Simon 30.10.2026
  const RX_LEER_NICHT = /load|lade|laed|connect|verbind|wait|warte|sync|retry|erneut|error|fehler|fail|wrong|offline|timeout|expired|log\s*in|sign\s*in|anmeld|fetch|abruf|aktualis|unavailable|nicht verf|denied|restrict|permission|berechtig|support|unterst|disabled|deaktiv|available|verfügbar|data|daten|info|access|zugriff|…|\.\.\./i;
  const LEER_STRUKTUR_MS = 400;
  // REIN RECHNEND (testbar): Positions-Tabelle (Element) → Leer-Text (Schluessel fuer die zweite Lesung) | '' (kein Beweis).
  // Kein „freier" Leer-Text, auch nicht nach einer gerade gesehenen Position (Pruefer S2 30.10.2026: dann waere die Sperrliste der einzige
  // Riegel — „Updating", „Pending", „Market closed", „Positions hidden" … galten als leer); nur die ganzen Leer-Phrasen aus RX_LEER_WORT
  function leerStrukturPasst(tabelle) {
    if (!tabelle) return '';
    const text = String(tabelle.textContent || '');
    let ende = -1, m;
    RX_LEER_KOPF_ALLE.lastIndex = 0;
    while ((m = RX_LEER_KOPF_ALLE.exec(text))) ende = m.index + m[0].length;
    if (ende < 0) return '';
    // Leer-Text NUR aus den Tabellenzellen (td) — nie aus Spaltenkoepfen (th): steht „Position ID" nicht ganz hinten (Spalten umgestellt),
    // laege hinter dem Treffer sonst „Avg Fill Price Profit …" als „Wort-Text" (Pruefung 30.10.2026)
    let tdsAlle; try { tdsAlle = tabelle.querySelectorAll('td'); } catch (_) { return ''; }
    const rest = [...(tdsAlle || [])].map((td) => String(td.textContent || '')).join(' ').replace(/\s+/g, ' ').trim();
    if (!RX_LEER_WORT.test(rest) || RX_LEER_NICHT.test(rest) || /\d/.test(rest)) return '';
    let zellen, zeilen;
    try { zellen = tabelle.querySelectorAll('td[data-label]'); zeilen = tabelle.querySelectorAll('tr'); } catch (_) { return ''; }
    if (!zellen || !zeilen) return '';
    for (const td of zellen) if (String(td.textContent || '').trim()) return '';
    // zweiter Riegel, unabhaengig von data-label: eine Datenzeile hat mehrere Zellen mit Text (Symbol, Seite, Menge, Preis …), der
    // Leer-Block hoechstens eine — sonst kein Beweis (fiele data-label je weg, saehe der Reader 0 Positionen UND einen „Leer-Block")
    for (const tr of zeilen) {
      let tds; try { tds = tr.querySelectorAll('td'); } catch (_) { return ''; }
      let n = 0;
      for (const td of (tds || [])) if (String(td.textContent || '').trim() && ++n > 1) return '';
    }
    return rest.slice(0, 200);
  }
  // REIN RECHNEND (testbar): Vorfahr-Text + Positions-Tabelle darin (Element oder null) → flach bewiesen?
  function leerTextPasst(text, tabelle) {
    const t = String(text || '');
    if (RX_LEER_POS.test(t)) return true;
    if (leerMakePasst(tabelle)) return true;   // 0.10.3: „Make …"-Leer-Ansicht, nur mit Tabellen-Element
    if (!RX_LEER_NEU.test(t)) return false;
    if (tabelle) return RX_LEER_NEU.test(String(tabelle.textContent || ''));   // Text steht in der Positions-Tabelle selbst
    return RX_LEER_KOPF.test(t);                                               // kein Tabellen-Element gefunden: Spaltenkopf „Position ID" muss dabeistehen
  }
  let leerMerk = { ms: 0, wert: false };
  let strukturMerk = { key: '', seit: 0 };   // 0.10.4: erste Lesung des Struktur-Beweises (Text + Zeit)
  function leerBeweis() {
    const jetzt = Date.now();
    if (jetzt - leerMerk.ms < 150) return leerMerk.wert;   // 0.9.6: höchstens alle 0,15 s neu suchen (0.9.5: 0,5 s)
    let wert = false, struktur = '';
    try {
      const r = document.getElementById('positions');
      if (r && r.getAttribute('aria-selected') === 'true') {
        // 0.9.5: nur im Panel — vom Reiter aufwärts, bis ein Vorfahr den Leer-Text enthält (höchstens 8 Ebenen), nie die ganze Seite
        let el = r.parentElement;
        for (let i = 0; el && i < 8 && el !== document.body; i++, el = el.parentElement) {
          let tab = null; try { tab = el.querySelector(SEL_POS_TABELLE); } catch (_) {}
          if (leerTextPasst(el.textContent, tab)) { wert = true; break; }
          if (!struktur && tab) struktur = leerStrukturPasst(tab);
        }
      }
    } catch (_) { struktur = ''; }
    // 0.10.4: Struktur-Beweis erst bei der ZWEITEN gleichen Lesung ≥ LEER_STRUKTUR_MS nach der ersten; jede andere Lesung startet neu.
    // Das Konto gehoert zum Schluessel: derselbe Leer-Text im naechsten Konto (Wechsel) ist eine NEUE erste Lesung
    if (struktur) struktur = String(kontoMerk.text || '') + '|' + struktur;   // voller Umschalter-Text (auch gekuerzte Namen bleiben getrennt)
    if (!wert && struktur) {
      if (strukturMerk.key !== struktur) strukturMerk = { key: struktur, seit: jetzt };
      else if (jetzt - strukturMerk.seit >= LEER_STRUKTUR_MS) wert = true;
    } else if (!wert) strukturMerk = { key: '', seit: 0 };
    leerMerk = { ms: jetzt, wert };
    return wert;
  }
  // REIN RECHNEND (Selbsttest, 0.10.7): wie viele Zeilen ohne P&L machen die Lesung blind?
  function unklarBlind(befund, reiterPositions) { return reiterPositions ? (befund.unklar_fest || 0) : (befund.unklar || 0); }
  // REIN (Selbsttest, 0.10.8): flach nur, wenn der Reader keine Zeile gelesen hat, die Tabelle da ist, keine Datenzeile in ihr steht (Zeile mit mehr als einer gefuellten Zelle, wie leerStrukturPasst)
  // und nichts nach Laden/Verbinden/Fehler klingt. Stopp S9: aendert TradingView die Tabelle (kein data-label, Filter verwirft die Zeile), waere sonst jede offene Position „weg“.
  function tabelleFlach(befund, tabelle) {
    if (!befund || befund.zeilen !== 0 || !tabelle) return false;
    let tds, zeilen; try { tds = tabelle.querySelectorAll('td'); zeilen = tabelle.querySelectorAll('tr'); } catch (_) { return false; }
    if (!tds || !zeilen) return false;
    for (const tr of zeilen) {
      let zellen; try { zellen = tr.querySelectorAll('td'); } catch (_) { return false; }
      let n = 0;
      for (const td of (zellen || [])) if (String(td.textContent || '').trim() && ++n > 1) return false;
    }
    const rest = [...tds].map((td) => String(td.textContent || '')).join(' ').replace(/\s+/g, ' ').trim();
    return !RX_LEER_NICHT.test(rest) && !/\d/.test(rest);   // Ziffer = moeglicher Wert einer Zeile, wie leerStrukturPasst (S9)
  }
  let leerBeweisMerk = true;   // 0.10.8: fuer leer_beweis im Payload — die anderen Leser (1-s-Waechter, Master-nie-da, Neuladen) bleiben beim Leer-Text
  function blindGrund(positionen) {
    leerBeweisMerk = true;
    if (PULS_CHROME) {   // 0.9.3: strenger — ohne Konto kein Urteil, flach nur mit Beweis (auch verdeckt)
      // 0.10.4: jede Lesung OHNE Leer-Beweis-Versuch (kein Konto, unklar, Position da) verwirft die erste Struktur-Lesung — die zweite
      // muss unmittelbar auf eine leere folgen, nie ueber eine Position oder einen Kontowechsel hinweg
      if (!kontoAngemeldet(Date.now())) { strukturMerk = { key: '', seit: 0 }; leerMerk = { ms: 0, wert: false }; return 'kein Konto angemeldet'; }
      // 0.10.6: blind nur, wenn die Zeile selbst nicht lesbar ist — Symbol, Seite und Menge da = offene Position (Zweig unten). Der reader-server friert bei blind den Stand ein: die
      // Position galt nie als gesehen, das Ende wurde nicht erkannt, Fusion schloss erst am Level (Aurel 02.11.2026). 0.10.7 (S9): nur bei aktivem Reiter Positions — sonst kann die Zeile
      // aus einem anderen Reiter stammen und waere ein falsches „gesehen“.
      let reiterPos = false;
      try { const r = document.getElementById('positions'); reiterPos = !!(r && r.getAttribute('aria-selected') === 'true'); } catch (_) {}
      const nBlind = unklarBlind(leseBefund, reiterPos);
      if (nBlind) { strukturMerk = { key: '', seit: 0 }; leerMerk = { ms: 0, wert: false }; return 'pnl unlesbar in ' + nBlind + ' Zeile(n)'; }
      if (positionen.length) {
        strukturMerk = { key: '', seit: 0 }; leerMerk = { ms: 0, wert: false };
        return null;
      }
      if (leerBeweis()) return null;
      // 0.10.4: Grund getrennt — „Reiter" repariert ein Heimweg (Puls klickt Positions), „Leer-Text" nicht (die Heim-Wache laesst dann
      // den Blind-Heimweg weg, wenn Puls belegt im Plan-Konto steht; sonst blockierte der Heimweg 1–4 min den Hedge-Schluss, Simon 30.10.)
      let reiterAn = false;
      try { const r = document.getElementById('positions'); reiterAn = !!(r && r.getAttribute('aria-selected') === 'true'); } catch (_) {}
      let tabelleOk = false;
      try { tabelleOk = reiterAn && tabelleFlach(leseBefund, document.querySelector(SEL_POS_TABELLE)); } catch (_) {}
      if (tabelleOk) { leerBeweisMerk = false; return null; }   // 0.10.8: Reiter + leere Tabelle reichen
      // das AKTUELLE Konto steht beim Leer-Text-Grund dabei: der reader-server friert bei blind den Stand ein (konto = letztes sehendes
      // Konto) — ohne diese Angabe saehe die Heim-Wache einen Handwechsel in ein fremdes Konto nicht (Pruefung 30.10.2026)
      return reiterAn ? 'kein Leer-Beweis: Leer-Text nicht erkannt | Konto: ' + String(kontoMerk.text || '').slice(0, 64)
                      : 'kein Leer-Beweis: Reiter Positions nicht aktiv';
    }
    // 0.8.4: Zeilen mit Symbol + Menge ohne lesbaren G&V = die Liste kann einen offenen Master verbergen
    if (leseBefund.unklar) return leseBefund.pnl_spalte
      ? ('pnl leer in ' + leseBefund.unklar + ' Zeile(n) mit Symbol + Menge')
      : 'pnl-spalte fehlt (' + leseBefund.unklar + ' Zeile(n) mit Symbol + Menge)';
    if (positionen.length) return null;                  // Positionen = Beweis genug
    if (!leseBefund.tabelle) return 'Positionstabelle nicht auffindbar (Panel zu?)';
    if (leseBefund.zeilen && !leseBefund.zellen) return 'Tabellenzellen kamen leer zurueck';
    if (document.visibilityState !== 'visible') {
      if (sichtbarePosZahl === null)
        return 'Tab verdeckt, noch keine sichtbare Lesung als Massstab';
      if (sichtbarePosZahl > 0)
        return 'Tab verdeckt — zuletzt sichtbar waren ' + sichtbarePosZahl +
               ' Position(en) offen, ein leerer Befund beweist hier nichts';
    }
    return null;                                          // Tabelle da, wirklich flach
  }

  // Tab-Titel „NQZ2026 30,448.25 ▼ −1.03% Unnamed" (auch „(2) NQ1! 30,510.50 ▼ −0.83% …"
  // bei ungelesenen Meldungen, und ohne Pfeil bei genau 0 %). Dieselbe Signatur wie
  // TV_RX_CHART_TITEL im Puls (order_bot.py), nur mit Fanggruppen fuer Symbol + Kurs.
  const RX_TITEL_KURS = /^(?:\(\d+\)\s*)?([A-Za-z][A-Za-z0-9!:._-]{1,24})\s+([\d.,]+)\s+(?:[▲▼]\s*)?[−\-+]?[\d.,]+\s*%/;
  function liesKursAusTitel() {
    const m = RX_TITEL_KURS.exec(String(document.title || '').trim());
    if (!m) return null;
    return { symbol: m[1], text: m[2], ts: Date.now() };
  }

  /* 0.7.0 (24.09.2026, Finn: „ich muss das zu 100 % sicher haben: die MNQ- und NQ-Live-Daten
   * in Prophos, mit einem Script, das die ganze Zeit liest, auf einem PC, der 24/7 an ist —
   * genau von dem NQ und MNQ, wo auch die Order platziert ist"):
   * BEIDE Symbole gleichzeitig, aus einem TradingView-Layout mit zwei Chart-Panes (NQ1! oben,
   * MNQ1! unten). Quelle je Pane: die Sell/Buy-Knoepfe in der Chart-Legende
   * ([data-name="sell-order-button"] / [data-name="buy-order-button"]) — sie tragen Bid und
   * Ask als Text ('30,738.50Sell' / '30,739.00Buy', deutsch 'Verkaufen'/'Kaufen') und haengen
   * an data-name-Ankern, nicht an gehashten Klassen. Welches Symbol das Pane zeigt, steht in
   * der Legende daneben: entweder als Symbol ('CME_MINI:NQ1!') oder als Beschreibung
   * ('NASDAQ 100 E-mini Futures' / 'Micro E-mini Nasdaq-100') — beides wird erkannt.
   * Rueckfall: der Tab-Titel (nur das aktive Chart-Symbol) wie in 0.6.0.
   * Am Mac ohne Login geprueft (24.09.2026): Knoepfe + Legende so vorhanden; das 2-Pane-Layout
   * und das Ticken im VERDECKTEN Tab kann nur der PC beweisen — deshalb meldet der Payload
   * ehrlich sichtbar/stale je Symbol. */
  // Kein \b am Ende: nach '1!' gibt es keine Wortgrenze (Browser-Test 24.09.2026: 'NQ1!' fiel durch) — stattdessen
  // „danach kein Buchstabe/keine Ziffer", damit 'NQZ2026' nicht als 'NQ' + Rest gelesen wird.
  const RX_KURS_SYMBOL = /\b(M?NQ)(?:\d*!|[FGHJKMNQUVXZ]\d{1,4})?(?![A-Z0-9])/;
  // \d+ zuerst (Browser-Test: '30739Buy' wurde als '307' gelesen, weil die Dreiergruppen-Form zuerst griff)
  const RX_KURS_ZAHL = /\d+(?:[.,]\d{3})*(?:[.,]\d+)?/;
  function kursWurzelAusText(t) {
    const s = String(t || '');
    const m = RX_KURS_SYMBOL.exec(s.toUpperCase());
    if (m) return m[1];
    if (/micro/i.test(s) && /nasdaq|nq/i.test(s)) return 'MNQ';
    if (/nasdaq\s*-?\s*100|e-mini nasdaq/i.test(s)) return 'NQ';
    return '';
  }
  function kursZahlText(t) {
    const m = RX_KURS_ZAHL.exec(String(t || '').replace(/\u2212/g, '-'));
    return m ? m[0] : '';
  }
  // Legenden-Knoepfe je Pane lesen → { NQ: {bid, ask, text, symbol_text, quelle}, MNQ: {...} }
  function liesKurseAusLegenden() {
    const out = {};
    let knoepfe;
    try { knoepfe = document.querySelectorAll('[data-name="buy-sell-buttons"]'); } catch (_) { return out; }
    for (const k of knoepfe) {
      let leg = k.parentElement;
      while (leg && !/legend/i.test(String(leg.className))) leg = leg.parentElement;
      const legText = leg ? (leg.textContent || '').replace(/\s+/g, ' ') : '';
      const wurzel = kursWurzelAusText(legText);
      if (!wurzel || out[wurzel]) continue;               // unbekanntes Pane oder Doppel (erstes gewinnt)
      const sell = k.querySelector('[data-name="sell-order-button"]');
      const buy = k.querySelector('[data-name="buy-order-button"]');
      const bid = kursZahlText(sell && sell.textContent), ask = kursZahlText(buy && buy.textContent);
      if (!bid && !ask) continue;
      out[wurzel] = { bid: bid || null, ask: ask || null, text: bid || ask, symbol_text: legText.slice(0, 60), quelle: 'legende' };
    }
    return out;
  }
  /* ═══ 0.8.0 (24.09.2026 spaet): TradingViews EIGENE WebSocket-Verbindung passiv mithoeren ═══
   * Finn: „Ich muss das zu 100 % sicher haben: die MNQ- und NQ-Live-Daten in Prophos … auf einem
   * PC, der 24/7 an ist — genau von dem NQ und MNQ, wo auch die Order platziert ist." Spec:
   * Vault „Prophos - Live-Chart NQ MNQ ueber TV-Reader" (Session „Live-Daten fuer NQ und MNQ").
   * Kein eigener Socket, keine eigene Anfrage: das Script haengt sich an die Verbindung, die
   * TradingView selbst oeffnet, und liest mit, was ohnehin ankommt. WebSocket-message-Events
   * werden im verdeckten Tab NICHT gedrosselt — deshalb liefert dieser Weg auch, wenn Prophos
   * vorn liegt (der Tab-Titel friert dort ein). Dafuer @run-at document-start (der Socket ist
   * bei document-idle laengst offen) und @grant unsafeWindow (mit @grant laeuft das Script in
   * der Sandbox, das Seiten-Objekt WebSocket erreicht man nur ueber unsafeWindow).
   * Am 24.09.2026 im Browser-Pane am echten TradingView mitgelesen (MessageEvent-Getter, 8 s):
   *   Frame  = '~m~<len>~m~<json>' (mehrere je Frame), '~m~<len>~m~~h~<n>' = Herzschlag
   *   qsd    → p[1] = {n:'CME_MINI:NQ1!' ODER n:'={"symbol":"CME_MINI:NQ1!",…}', s:'ok',
   *                    v:{bid, ask, lp, lp_time, ch, chp, volume, …}}  (Teil-Updates: nur die
   *                    Felder, die sich geaendert haben — deshalb wird gemerged, nie ersetzt)
   *   du / timescale_update → p[1] = {'sds_1': {s:[{i, v:[t, o, h, l, c, vol]}], lbs:{…}},
   *                    'st1': {st:[…]} (Studien — fallen durch die 5–6-Zahlen-Regel)}
   *   Serie → Symbol/Aufloesung nur ueber die SENDS: resolve_symbol (p[1]=Symbol-Id,
   *   p[2]='={"symbol":…}') und create_series/modify_series (p[1]=Serien-Id, p[3]=Symbol-Id,
   *   p[4]=Aufloesung, z. B. '1'). Serien-Id nie hart verdrahten.
   * Alles hier ist gegen Fehler abgeschottet: ein Fehler im Mithoeren darf TradingView nie
   * stoeren (wir reichen jedes Event unveraendert weiter) und den Positions-Reader nie mitreissen. */
  const feed = {
    sockets: 0, frames: [], qsd: [], du: [], titel: [],   // Zeitstempel (ms) der letzten 60 s
    letzter_frame_ms: 0, letzter_ws_ms: 0,                // irgendein Frame (auch ~h~) / Kurs- oder Bar-Frame
    serien: {},          // serienId -> { symbol, wurzel, aufloesung }
    symbole: {},         // symbolId (sds_sym_1) -> symbol
    kurse: {},           // wurzel -> { lp, bid, ask, lp_time, symbol, ts, geaendert_ms }
    bars: [],            // wartende Bars fuer POST /kerzen
    erstladung: false,
    unbekannte_serien: 0, fehler: 0, aufloesung_warnung: null,
    // 0.8.2: je Serien-Id statt je Bar — sid -> Bars, damit die Live-Zeile sagt, welche Serie es ist
    unbekannt: {},       // kein create_series-Send gehoert UND kein Rueckfall (pxSerieRaten) moeglich
    unaufgeloest: {},    // Send gehoert, aber die Symbol-Id hat noch keinen Klartext (resolve_symbol lief vor dem Wrapper)
    fremd: {},           // Symbol bekannt, Wurzel weder NQ noch MNQ (ES, Vergleichssymbol, …) -> keine Bars, kein Fehler
    modus: null, delay_s: null,   // update_mode aus qsd/series_completed ('streaming' | 'delayed_streaming_600'), delay aus symbol_resolved
    info: {},            // symbolId -> { symbol, root, front_contract, pointvalue, tick } aus symbol_resolved (eingehend)
    bevorzugt: {},       // wurzel -> Symbol der Chart-Serie (NQ1! und NQZ2026 liefern dieselben qsd — nur eine Quelle je Wurzel)
  };
  const feedZaehl = (liste, jetzt) => { liste.push(jetzt); while (liste.length && liste[0] < jetzt - 60000) liste.shift(); };
  // Framing als reine Funktion (testbar): Text -> [{m, p} | {h: n}]
  function pxFramesParsen(text) {
    const out = [];
    const s = String(text || '');
    let i = 0;
    while (i < s.length) {
      const m = /^~m~(\d+)~m~/.exec(s.slice(i, i + 24));
      if (!m) break;
      const len = Number(m[1]);
      const body = s.substr(i + m[0].length, len);
      i += m[0].length + len;
      if (body.startsWith('~h~')) { out.push({ h: Number(body.slice(3)) || 0 }); continue; }
      try { const j = JSON.parse(body); if (j && typeof j === 'object') out.push(j); } catch (_) { out.push({ fehler: body.slice(0, 40) }); }
    }
    return out;
  }
  // 'CME_MINI:NQ1!' | '={"symbol":"CME_MINI:NQ1!",…}' -> 'CME_MINI:NQ1!'
  function pxSymbolAusN(n) {
    let s = String(n || '');
    if (s.startsWith('=')) { try { s = JSON.parse(s.slice(1)).symbol || ''; } catch (_) { const m = /"symbol"\s*:\s*"([^"]+)"/.exec(s); s = m ? m[1] : ''; } }
    return s;
  }
  function pxSendMerken(text) {
    for (const msg of pxFramesParsen(text)) {
      if (!msg || !msg.m || !Array.isArray(msg.p)) continue;
      if (msg.m === 'resolve_symbol' && msg.p.length >= 3) {
        const sym = pxSymbolAusN(msg.p[2]);
        if (sym) feed.symbole[String(msg.p[1])] = sym;
      } else if ((msg.m === 'create_series' || msg.m === 'modify_series') && msg.p.length >= 5) {
        const sym = feed.symbole[String(msg.p[3])] || '';
        const info = feed.info[String(msg.p[3])];
        const wurzel = (info && info.root) || kursWurzelAusText(sym);
        // symbol_id merken (0.8.2): ist der Klartext noch unbekannt, zieht pxSerienNachziehen ihn nach,
        // sobald symbol_resolved fuer diese Id eintrifft — statt jede Bar als 'unbekannt' zu zaehlen.
        feed.serien[String(msg.p[1])] = { symbol: sym, wurzel, aufloesung: String(msg.p[4]), symbol_id: String(msg.p[3]) };
        if (wurzel && sym) feed.bevorzugt[wurzel] = sym;
      }
    }
  }
  // 0.8.1: Serie ohne mitgehoerten create_series-Send (Wrapper kam nach den Sends — Tampermonkey-Update
  // ohne F5, oder Chart schon aufgebaut) — drei Rueckfaelle, jeder als 'geraten' markiert, damit das
  // Reader-Fenster sagt, worauf die Zuordnung beruht: (1) genau EIN aufgeloestes Symbol (symbol_resolved
  // kommt eingehend, braucht keinen Send) → das; (2) Tab-Titel „MNQZ2026 30,448.25 ▼ …" = Symbol des
  // aktiven Charts; (3) genau EINE Wurzel im qsd-Strom. Aufloesung bleibt '1' als Annahme — der
  // reader-server prueft die Kerzenabstaende nicht, aber die Bars sind ohnehin nur brauchbar, wenn der
  // Chart auf 1 min steht (Finns Screenshot 24.09.: „1m"). Mehrdeutig → unbekannte_serien zaehlt hoch.
  function pxSerieRaten(sid) {
    let symbol = '', grund = '';
    const ids = Object.keys(feed.info);
    if (ids.length === 1) { symbol = feed.info[ids[0]].symbol; grund = 'einziges aufgeloestes Symbol'; }
    if (!symbol) { const t = liesKursAusTitel(); if (t && t.symbol) { symbol = t.symbol; grund = 'Tab-Titel'; } }
    if (!symbol) { const ws = Object.keys(feed.kurse); if (ws.length === 1) { symbol = feed.kurse[ws[0]].symbol || ws[0]; grund = 'einzige qsd-Wurzel'; } }
    const wurzel = symbol ? kursWurzelAusText(symbol) : '';
    if (!wurzel) return null;
    return (feed.serien[sid] = { symbol, wurzel, aufloesung: '1', geraten: true, grund });
  }
  // 0.8.2: Serien, deren Send gehoert wurde, deren Symbol-Id aber noch keinen Klartext hatte, bekommen
  // ihn nach — feed.symbole/feed.info fuellen sich durch symbol_resolved (eingehend) auch dann, wenn
  // das resolve_symbol selbst vor dem Wrapper lief.
  function pxSerienNachziehen() {
    for (const sid of Object.keys(feed.serien)) {
      const se = feed.serien[sid];
      if (!se || se.wurzel || !se.symbol_id) continue;
      const sym = feed.symbole[se.symbol_id] || '';
      const info = feed.info[se.symbol_id];
      if (!sym && !info) continue;
      se.symbol = sym || (info && info.symbol) || '';
      se.wurzel = (info && info.root) || kursWurzelAusText(se.symbol);
      if (se.wurzel && se.symbol) feed.bevorzugt[se.wurzel] = se.symbol;
      if (se.wurzel) { delete feed.unaufgeloest[sid]; feed.unbekannte_serien = Object.keys(feed.unbekannt).length + Object.keys(feed.unaufgeloest).length; }
    }
  }
  const WURZELN = ['NQ', 'MNQ'];   // nur dafuer gibt es Bars — alles andere (ES, Vergleichssymbol) ist 'fremd', kein Fehler
  const zaehl = (obj, sid) => { obj[sid] = (obj[sid] || 0) + 1; };
  function pxBarsAusUpdate(p1, erstladung) {
    if (!p1 || typeof p1 !== 'object') return 0;
    let n = 0;
    for (const sid of Object.keys(p1)) {
      const eintrag = p1[sid];
      const s = eintrag && Array.isArray(eintrag.s) ? eintrag.s : null;
      if (!s || !s.length) continue;
      let serie = feed.serien[sid];
      if (serie && !serie.wurzel && serie.symbol_id) { pxSerienNachziehen(); serie = feed.serien[sid]; }
      if (!serie) serie = pxSerieRaten(sid);
      for (const b of s) {
        const v = b && Array.isArray(b.v) ? b.v : null;
        if (!v || v.length < 5 || v.length > 6 || !v.every(x => typeof x === 'number')) continue;
        if (!serie || !serie.wurzel || WURZELN.indexOf(serie.wurzel) < 0) {
          // Ursache getrennt zaehlen (0.8.2), je Serie: fremd / unaufgeloest / unbekannt
          if (serie && serie.symbol) { const f = feed.fremd[sid] || (feed.fremd[sid] = { symbol: serie.symbol, bars: 0 }); f.bars++; }
          else if (serie && serie.symbol_id) zaehl(feed.unaufgeloest, sid);
          else zaehl(feed.unbekannt, sid);
          feed.unbekannte_serien = Object.keys(feed.unbekannt).length + Object.keys(feed.unaufgeloest).length;
          continue;
        }
        feed.bars.push({ wurzel: serie.wurzel, symbol: serie.symbol, aufloesung: serie.aufloesung,
                         minute: Math.floor(v[0]), o: v[1], h: v[2], l: v[3], c: v[4], vol: v[5] == null ? null : v[5] });
        n++;
      }
    }
    if (n && erstladung) { feed.erstladung = true; feed.erstladung_erwartet = null; }
    if (feed.bars.length > 2000) feed.bars = feed.bars.slice(-2000);   // Erstladung ist begrenzt, du-Updates sind klein
    return n;
  }
  function pxModus(m) {
    if (typeof m !== 'string' || !m) return;
    feed.modus = m;
    const d = /delayed[^0-9]*(\d+)/.exec(m);
    if (d) feed.delay_s = Number(d[1]);
    else if (m === 'streaming') feed.delay_s = 0;
  }
  function pxNachricht(msg, jetzt) {
    if (!msg || !msg.m || !Array.isArray(msg.p)) return;   // Begruessung ohne m, Herzschlag: nichts zu tun
    if (msg.m === 'symbol_resolved' && msg.p.length >= 3 && msg.p[2] && typeof msg.p[2] === 'object') {
      // eingehend: Symbol-Id -> Klartext + Wurzel + Frontkontrakt + Punktwert (kein Regex noetig)
      const i = msg.p[2], sym = String(i.pro_name || i.full_name || i.name || '');
      const root = String(i.root || '') || kursWurzelAusText(sym);
      feed.info[String(msg.p[1])] = { symbol: sym, root, front_contract: i.front_contract || null, pointvalue: i.pointvalue || null,
                                      tick: (i.minmov && i.pricescale) ? i.minmov / i.pricescale : null };
      if (sym) feed.symbole[String(msg.p[1])] = sym;
      if (typeof i.delay === 'number') feed.delay_s = i.delay;
      pxSerienNachziehen();   // 0.8.2: wartende Serien mit dieser Symbol-Id bekommen jetzt Klartext + Wurzel
      return;
    }
    if (msg.m === 'series_completed' && msg.p.length >= 3) { pxModus(msg.p[2]); return; }
    if (msg.m === 'series_loading' && msg.p.length >= 2) {
      // Serie wird neu geladen (Symbol-/Aufloesungswechsel): das naechste timescale_update ersetzt den Ring
      feed.erstladung_erwartet = String(msg.p[1]);
      return;
    }
    if (msg.m === 'qsd') {
      const p1 = msg.p[1];
      if (!p1 || typeof p1 !== 'object' || !p1.v) return;
      const sym = pxSymbolAusN(p1.n), wurzel = kursWurzelAusText(sym);
      if (!wurzel) return;
      if (p1.v.update_mode) pxModus(p1.v.update_mode);
      // Nur EINE Quelle je Wurzel (NQ1! und NQZ2026 senden identische qsd): die Chart-Serie hat Vorrang,
      // sonst das zuerst gesehene Symbol; ein anderes Symbol darf erst uebernehmen, wenn die Quelle > 10 s still ist.
      const bev = feed.bevorzugt[wurzel];
      const k0 = feed.kurse[wurzel];
      if (k0 && k0.symbol && k0.symbol !== sym) {
        const quelleAktiv = (jetzt - (k0.empf_ms || 0)) < 10000;
        if (quelleAktiv && (bev ? k0.symbol === bev : true) && sym !== bev) return;
      }
      const k = feed.kurse[wurzel] || (feed.kurse[wurzel] = { lp: null, bid: null, ask: null, lp_time: null, symbol: sym, ts: 0, geaendert_ms: 0, empf_ms: 0 });
      const v = p1.v;
      let neu = false;
      for (const f of ['lp', 'bid', 'ask', 'lp_time']) {
        if (typeof v[f] === 'number' && isFinite(v[f])) { if (k[f] !== v[f]) neu = true; k[f] = v[f]; }
      }
      if (sym) k.symbol = sym;
      k.empf_ms = jetzt;
      // 0.8.1: ts ist die EMPFANGSZEIT. Vorher lp_time×1000 — TradingView liefert lp_time aber nur
      // minutengenau/sporadisch (Mitschnitt 24.09.: lp-Updates ohne lp_time, lp_time = Minutengrenze).
      // Moritz' PC 24.09. 21:40: reader_ts = 17:40:00,000 exakt, 46 s alt bei 5 s altem updated_at —
      // jeder Leser mit 30-s-Grenze (hedgeKursLesen, Markt-Kopf, Farmer-Zeile) hielt den Feed fuer tot.
      k.ts = jetzt;
      if (neu) k.geaendert_ms = jetzt;
      feedZaehl(feed.qsd, jetzt); feed.letzter_ws_ms = jetzt;
    } else if (msg.m === 'du' || msg.m === 'timescale_update') {
      if (pxBarsAusUpdate(msg.p[1], msg.m === 'timescale_update')) { feedZaehl(feed.du, jetzt); feed.letzter_ws_ms = jetzt; }
    }
  }
  function pxFrameVerarbeiten(data) {
    if (typeof data !== 'string' || data.indexOf('~m~') !== 0) return;
    const jetzt = Date.now();
    feedZaehl(feed.frames, jetzt); feed.letzter_frame_ms = jetzt;
    for (const msg of pxFramesParsen(data)) { try { pxNachricht(msg, jetzt); } catch (_) { feed.fehler++; } }
  }
  function pxSocketHaken(ws) {
    feed.sockets++;
    try { ws.addEventListener('message', ev => { try { pxFrameVerarbeiten(ev.data); } catch (_) { feed.fehler++; } }); } catch (_) {}
    try {
      const origSend = ws.send;
      ws.send = function (d) { try { if (typeof d === 'string') pxSendMerken(d); } catch (_) { feed.fehler++; } return origSend.apply(this, arguments); };
    } catch (_) {}
  }
  (function pxWebSocketWrappen() {
    if (PULS_CHROME) return;   // 0.9.0: im Puls-Chrome TradingViews Socket nie anfassen — keine Kurse von hier
    const W = (typeof unsafeWindow !== 'undefined' && unsafeWindow) ? unsafeWindow : window;
    const Orig = W.WebSocket;
    if (!Orig || Orig.__prophos) return;
    function PxWebSocket(url, protocols) {
      const ws = (protocols === undefined) ? new Orig(url) : new Orig(url, protocols);
      try { pxSocketHaken(ws); } catch (_) { feed.fehler++; }
      return ws;
    }
    PxWebSocket.prototype = Orig.prototype;
    for (const k of ['CONNECTING', 'OPEN', 'CLOSING', 'CLOSED']) { try { PxWebSocket[k] = Orig[k]; } catch (_) {} }
    PxWebSocket.__prophos = true;
    try { W.WebSocket = PxWebSocket; } catch (_) { feed.fehler++; }
  })();
  // Kurse aus dem Socket in der Payload-Form (Vorrang vor Legende/Titel): preis = lp, sonst Mitte bid/ask
  function pxKurse() {
    const out = {};
    for (const w of Object.keys(feed.kurse)) {
      const k = feed.kurse[w];
      const preis = (typeof k.lp === 'number') ? k.lp : (typeof k.bid === 'number' && typeof k.ask === 'number') ? Math.round((k.bid + k.ask) * 100 / 2) / 100 : null;
      if (!(preis > 0)) continue;
      out[w] = { bid: k.bid, ask: k.ask, lp: k.lp, lp_time: k.lp_time,
                 lp_time_ms: (typeof k.lp_time === 'number' && k.lp_time > 1e9) ? k.lp_time * 1000 : null,   // 0.8.1: Handelszeit getrennt vom ts
                 text: String(preis), symbol_text: k.symbol, quelle: 'ws', ts: k.ts,
                 modus: feed.modus, delay_s: feed.delay_s };
    }
    return out;
  }
  // Nachweis fuers Bedienfeld: was liefert der Socket gerade — auch im verdeckten Tab?
  function pxFeedStand() {
    return {
      ws_frames_min: feed.frames.length, qsd_min: feed.qsd.length, du_min: feed.du.length, titel_min: feed.titel.length,
      letzter_frame_ms: feed.letzter_frame_ms, letzter_ws_ms: feed.letzter_ws_ms, sockets: feed.sockets,
      serien: feed.serien, symbole: Object.keys(feed.symbole).length, unbekannte_serien: feed.unbekannte_serien,
      unbekannt: feed.unbekannt, unaufgeloest: feed.unaufgeloest, fremd: feed.fremd,   // 0.8.2: je Serie, mit Bars
      fehler: feed.fehler, aufloesung_warnung: feed.aufloesung_warnung, sichtbar: document.visibilityState === 'visible',
      bars_wartend: feed.bars.length, modus: feed.modus, delay_s: feed.delay_s,
      info: Object.values(feed.info).map(i => ({ symbol: i.symbol, root: i.root, front_contract: i.front_contract, pointvalue: i.pointvalue, tick: i.tick })),
      bevorzugt: feed.bevorzugt,
    };
  }
  // Bars gebuendelt an den Empfaenger (POST /kerzen), hoechstens alle 2 s, nur wenn welche warten
  let pxKerzenZuletzt = 0;
  function pxKerzenSenden() {
    const jetzt = Date.now();
    if (!feed.bars.length || jetzt - pxKerzenZuletzt < 2000) return;
    pxKerzenZuletzt = jetzt;
    const bars = feed.bars; feed.bars = [];
    const erst = feed.erstladung; feed.erstladung = false;
    const andere = bars.filter(b => b.aufloesung !== '1');
    feed.aufloesung_warnung = andere.length ? ('Chart-Aufloesung ' + andere[0].aufloesung + ' statt 1 — keine Minutenkerzen') : null;
    GM_xmlhttpRequest({
      method: 'POST', url: KERZEN, headers: { 'Content-Type': 'application/json' },
      data: JSON.stringify({ ts: jetzt, version: VERSION, tab_id: TAB_ID, rolle: tabRolle(jetzt), quelle: 'ws', erstladung: erst, modus: feed.modus, delay_s: feed.delay_s, bars }), timeout: 4000,
      onerror: () => {}, ontimeout: () => {},
    });
  }

  // Stale-Waechter (0.7.0): je Wurzel den letzten Text und wann er sich ZULETZT geaendert hat.
  // Kein neuer Wert > 45 s → stale:true im Payload (der Chart ist eingefroren oder der Markt
  // steht — beides darf nie als „live" durchgehen). > 90 s ohne jeden Tick → einmal
  // location.reload() (hoechstens 1x je 10 min, Grund landet nach dem Reload im Payload),
  // damit ein eingefrorener Chart sich selbst heilt. Der Reload-Stempel liegt in
  // localStorage (ueberlebt den Reload), der Grund in sessionStorage (nur dieser Tab).
  const STALE_S = 45, RELOAD_S = 90, RELOAD_SPERRE_MS = 10 * 60 * 1000;
  const kursMerk = {};   // wurzel -> { text, geaendert_ms }
  let reloadGrund = null;
  try { reloadGrund = sessionStorage.getItem('prophos_reader_reload_grund') || null; sessionStorage.removeItem('prophos_reader_reload_grund'); } catch (_) {}
  // 0.8.6: CME Globex offen? So 17:00 – Fr 16:00 Chicago, taeglich Pause 16:00–17:00 (Intl → Sommer-/Winterzeit richtig).
  // Gleiche Regel wie cmeMarktOffen in Prophos; Feiertage kennt sie nicht (dort hoechstens ein Reload je 5 min).
  function cmeOffen(ms) {
    try {
      const teile = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Chicago', weekday: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(ms));
      const w = (teile.find((t) => t.type === 'weekday') || {}).value;
      const m = Number((teile.find((t) => t.type === 'hour') || {}).value) * 60 + Number((teile.find((t) => t.type === 'minute') || {}).value);
      if (w === 'Sat') return false;
      if (w === 'Sun') return m >= 17 * 60;
      if (w === 'Fri') return m < 16 * 60;
      return !(m >= 16 * 60 && m < 17 * 60);
    } catch (_) { return true; }
  }
  // Letzte Maus-/Tastatur-Eingabe in diesem Tab — Puls klickt mit echter Maus (SendInput), also zaehlt er mit.
  let letzteEingabeMs = 0;
  try { ['mousedown', 'keydown', 'wheel', 'touchstart'].forEach((ev) => document.addEventListener(ev, () => { letzteEingabeMs = Date.now(); }, true)); } catch (_) {}
  const DATEN_S = 60, DATEN_SPERRE_MS = 5 * 60 * 1000, EINGABE_RUHE_MS = 2 * 60 * 1000;
  function staleUndReload(kurse) {
    const jetzt = Date.now();
    let juengste = 0;
    for (const w of Object.keys(kurse)) {
      const m = kursMerk[w] || (kursMerk[w] = { text: null, geaendert_ms: jetzt });
      if (kurse[w].text !== m.text) { m.text = kurse[w].text; m.geaendert_ms = jetzt; }
      const alter = (jetzt - m.geaendert_ms) / 1000;
      kurse[w].stale = alter > STALE_S;
      kurse[w].unveraendert_s = Math.round(alter);
      if (m.geaendert_ms > juengste) juengste = m.geaendert_ms;
    }
    // Reload-Kriterium (Koordination 24.09.2026 spaet): nur wenn KEIN WebSocket-Frame mehr kommt (auch kein
    // Herzschlag — am Wochenende/in der CME-Pause laeuft der Herzschlag weiter, die Verbindung ist gesund) UND
    // kein Titel-/Legenden-Wert sich > RELOAD_S geaendert hat — und nicht oefter als alle 10 min. Ohne jemals
    // einen Frame (kein Chart-Tab) kein Reload.
    const socketTot = feed.letzter_frame_ms > 0 && (jetzt - feed.letzter_frame_ms) / 1000 > RELOAD_S;
    if (socketTot && juengste && (jetzt - juengste) / 1000 > RELOAD_S) {
      let letzter = 0;
      try { letzter = Number(localStorage.getItem('prophos_reader_reload_ms')) || 0; } catch (_) {}
      if (jetzt - letzter > RELOAD_SPERRE_MS) {
        try {
          localStorage.setItem('prophos_reader_reload_ms', String(jetzt));
          sessionStorage.setItem('prophos_reader_reload_grund', 'kein WebSocket-Frame seit ' + Math.round((jetzt - feed.letzter_frame_ms) / 1000) + ' s, kein neuer Kurs seit ' + Math.round((jetzt - juengste) / 1000) + ' s');
        } catch (_) {}
        setTimeout(() => location.reload(), 500);
        return true;
      }
    }
    // 0.8.6 (25.09.2026, Koordination „Reader 24/7"): Socket gesund (Herzschlag), aber keine DATEN — der Chart haengt, obwohl
    // der Markt offen ist. Nur im Feed-Tab, der schon Daten hatte; nie waehrend jemand (oder Puls) in diesem Tab arbeitet.
    const ohneDaten = feed.letzter_ws_ms > 0 && (jetzt - feed.letzter_ws_ms) / 1000 > DATEN_S;
    if (ohneDaten && cmeOffen(jetzt) && tabRolle(jetzt) === 'feed' && jetzt - letzteEingabeMs > EINGABE_RUHE_MS) {
      let letzter = 0;
      try { letzter = Number(localStorage.getItem('prophos_reader_daten_reload_ms')) || 0; } catch (_) {}
      if (jetzt - letzter > DATEN_SPERRE_MS) {
        try {
          localStorage.setItem('prophos_reader_daten_reload_ms', String(jetzt));
          sessionStorage.setItem('prophos_reader_reload_grund', 'keine WebSocket-Daten seit ' + Math.round((jetzt - feed.letzter_ws_ms) / 1000) + ' s bei offenem CME-Markt (Herzschlag ' + (feed.letzter_frame_ms ? Math.round((jetzt - feed.letzter_frame_ms) / 1000) + ' s alt' : 'fehlt') + ')');
        } catch (_) {}
        setTimeout(() => location.reload(), 500);
        return true;
      }
    }
    return false;
  }
  // ── Feed-Tab-Selbstheilung (0.8.8, 26.09.2026, Koordination B3) ────────────────────────────────────────────────
  // Der Reader-Tab auf pc-usq1i6 wurde von Puls auf NQ1! umgeschaltet und bei Tradovate angemeldet; die bisherigen
  // Reload-Regeln griffen nicht, weil der Socket gesund war und NQ weiter tickte — MNQ fehlte 4 h. Deshalb:
  //  - Markierung: 10 min am Stueck Rolle 'feed' → sessionStorage 'prophos_feed_tab' (ueberlebt Reload/Navigation in
  //    diesem Tab, nicht einen neuen Tab). Ein Handels-Tab ohne Konto wird so nicht markiert, solange darin binnen
  //    10 min ein Konto erscheint.
  //  - Layout lernen: markiert + Titel zeigt MNQ + MNQ tickt → Layout-URL (/chart/<id>/) und Titel-Symbol in
  //    localStorage (je Chrome-Profil, also nur im Reader-Profil).
  //  - Heilen: markiert + CME offen + seit FALSCH_S ein anderes Symbol im Titel ODER kein neuer MNQ-Kurs → zurueck zur
  //    Layout-URL; nie, solange in den letzten 2 min Maus/Tastatur (auch Puls) im Tab war; hoechstens alle 10 min.
  const FEED_MARKE_MS = 10 * 60 * 1000, FALSCH_S = 120, HEIL_SPERRE_MS = 10 * 60 * 1000;
  let feedSeitMs = 0, falschSeitMs = 0;
  function feedLayout() {
    try { return JSON.parse(localStorage.getItem('prophos_feed_layout') || 'null'); } catch (_) { return null; }
  }
  function feedPflegen(jetzt, titel) {
    if (!feedMarkiert()) {
      if (!kontoAngemeldet(jetzt)) {
        if (!feedSeitMs) feedSeitMs = jetzt;
        if (jetzt - feedSeitMs >= FEED_MARKE_MS) { try { sessionStorage.setItem('prophos_feed_tab', '1'); } catch (_) {} }
      } else feedSeitMs = 0;
      return;
    }
    const mnq = kursMerk.MNQ;
    if (titel && kursWurzelAusText(titel.symbol) === 'MNQ' && mnq && jetzt - mnq.geaendert_ms < 30000
        && /^\/chart\/[A-Za-z0-9_-]+\/?$/.test(location.pathname)) {
      try { localStorage.setItem('prophos_feed_layout', JSON.stringify({ url: location.origin + location.pathname, symbol: titel.symbol, ts: jetzt })); } catch (_) {}
    }
  }
  function feedHeilen(jetzt, titel) {
    if (!feedMarkiert() || !cmeOffen(jetzt)) { falschSeitMs = 0; return false; }
    const lay = feedLayout();
    if (!lay || !lay.url) return false;
    const mnq = kursMerk.MNQ;
    const symbolFalsch = !!(titel && titel.symbol && lay.symbol && titel.symbol !== lay.symbol);
    const ohneMnq = !mnq || (jetzt - mnq.geaendert_ms) / 1000 > FALSCH_S;
    if (!symbolFalsch && !ohneMnq) { falschSeitMs = 0; return false; }
    if (!falschSeitMs) falschSeitMs = jetzt;
    if ((jetzt - falschSeitMs) / 1000 < FALSCH_S || jetzt - letzteEingabeMs < EINGABE_RUHE_MS) return false;
    let letzter = 0;
    try { letzter = Number(localStorage.getItem('prophos_feed_heil_ms')) || 0; } catch (_) {}
    if (jetzt - letzter < HEIL_SPERRE_MS) return false;
    const grund = (symbolFalsch ? 'Feed-Tab zeigte ' + titel.symbol + ' statt ' + lay.symbol
                                : 'kein neuer MNQ-Kurs') + ' seit ' + Math.round((jetzt - falschSeitMs) / 1000) + ' s → zurueck zum Layout';
    try {
      localStorage.setItem('prophos_feed_heil_ms', String(jetzt));
      sessionStorage.setItem('prophos_reader_reload_grund', grund);
    } catch (_) {}
    setTimeout(() => { location.href = lay.url; }, 500);
    return true;
  }

  // Gesamtbild fuer den Payload: Legenden zuerst, Tab-Titel als Rueckfall fuer die Wurzel des aktiven Charts
  function liesKurse() {
    if (PULS_CHROME) return {};   // 0.9.0: keine Kurse, kein Stale-Reload
    // 0.8.0: Socket zuerst (laeuft auch verdeckt), dann Legende (0.7.0), dann Tab-Titel (0.6.0)
    const kurse = pxKurse();
    const leg = liesKurseAusLegenden();
    for (const w of Object.keys(leg)) if (!kurse[w]) kurse[w] = leg[w];
    const t = liesKursAusTitel();
    if (t) {
      feedZaehl(feed.titel, Date.now());
      const w = kursWurzelAusText(t.symbol);
      if (w && !kurse[w]) kurse[w] = { bid: null, ask: null, text: t.text, symbol_text: t.symbol, quelle: 'titel' };
    }
    const ts = Date.now();
    for (const w of Object.keys(kurse)) if (!kurse[w].ts) kurse[w].ts = ts;
    staleUndReload(kurse);
    return kurse;
  }

  /* EXIT-FILL-STEMPEL (0.10.2, 30.10.2026, Finn 29.10. freigegeben): ausgefuehrte Orders aus TradingViews Meldungen — Regeln wie
   * augen.js meldungenAus (Titel setzt Art/Status, „Buy 1" + „at 30,801.00" als zwei Text-Knoten zusammensetzen, Live-Befund a9b3b671),
   * Zeit = erstes Auftauchen im DOM (Takt 50 ms im Puls-Chrome). Quellen: Toast-Stapel ([data-name^="toast-group-"] bzw. Klasse
   * toastGroup-/toastListInner-) und Meldungsprotokoll [role="log"] — gelesen wird textContent, also auch zugeklappte Meldungen; nie ein
   * Klick. NEU ist eine Meldung nur, wenn ihre Anzahl gegenueber dem vorigen Takt WAECHST (fillsNeu) — was beim Start schon dastand und
   * alte Protokoll-Zeilen bleiben so fuer immer alt. Doppelt (Toast + Protokoll-Kopie, React baut neu) zaehlt eine Meldung mit gleicher
   * Seite/Menge/Preis/Symbol binnen FILL_DOPPELT_MS einmal — mit der FRUEHESTEN Zeit. */
  const FILL_MAX = 10, FILL_HALT_MS = 8 * 3600000, FILL_DOPPELT_MS = 8 * 3600000;   // 0.10.6: 8 h statt 10 min — die Meldung loest jetzt den Fusion-Schluss aus, eine wieder aufgetauchte behaelt ihre alte Zeit und gilt nie als frisch (zaehlt ein echter gleicher Fill nicht, greift der Flach-Weg)
  const RX_F_TITEL = /\border\b|auftrag|position opened|marktorder|limitorder|stop-?order/i;
  const RX_F_FILL = /executed|filled|ausgef(ü|ue)hrt|gef(ü|ue)llt/i;
  const RX_F_NICHT = /cancel+ed|storniert|abgebrochen|reject|abgelehnt|modified|ge(ä|ae)ndert|partial|teilweise/i;   // 0.10.6: Teil-Fill ist kein Exit-Beweis
  const RX_F_EN = /\b(buy|sell|kauf(?:en)?|verkauf(?:en)?)\s+([\d.,]+)\s*(?:@|\bat\b|\bzu\b|\bbei\b)\s*(\d[\d.,]*)/i;
  const RX_F_DE = /(?:(?:^|\s)(\d+)\s+)?\b(?:zu|bei|@)\s*(\d[\d.,]*)\s+(verkaufen|kaufen|verkauf|kauf)\b/i;
  const RX_F_SYMBOL = /\b((?:MNQ|NQ|MES|ES|MYM|YM|M2K|RTY)[FGHJKMNQUVXZ]\d{1,2})\b|\b((?:MNQ|NQ|MES|ES)1!)/;
  const FILL_START_MS = 15000, FILL_SPERRE_KEY = 'prophos_fill_sperre';
  const fillMerk = { fills: [], vorher: null, fehler: 0, naechst: 0, sperre: {} };
  try { fillMerk.sperre = JSON.parse(GM_getValue(FILL_SPERRE_KEY, '{}') || '{}') || {}; } catch (_) {}   // GM-Speicher (S9): ueberlebt Neuladen und neuen Tab
  function fillZahl(t) {
    t = String(t || '').replace(/\s/g, '');
    if (/^\d{1,3}(,\d{3})+(\.\d+)?$/.test(t)) t = t.replace(/,/g, '');            // 30,801.00
    else if (/^\d{1,3}(\.\d{3})+(,\d+)?$/.test(t)) t = t.replace(/\./g, '').replace(',', '.');   // 30.801,00
    else t = t.replace(',', '.');
    const z = Number(t);
    return isFinite(z) ? z : null;
  }
  // REIN (Selbsttest): Textknoten einer Meldungsquelle → [{art, seite, menge, preis, symbol, text}] nur fuer AUSGEFUEHRTE Orders
  function fillsAusTexten(texte) {
    const out = [];
    let art = null, fill = false, symbol = null;
    for (let i = 0; i < texte.length; i++) {
      const t = String(texte[i] || '');
      const sy = t.match(RX_F_SYMBOL);
      if (RX_F_TITEL.test(t)) {
        fill = RX_F_FILL.test(t) && !RX_F_NICHT.test(t);
        art = /\bmarket|markt/i.test(t) ? 'market' : /\blimit/i.test(t) ? 'limit' : /\bstop/i.test(t) ? 'stop' : /take[\s-]*profit/i.test(t) ? 'tp' : 'order';
        symbol = sy ? (sy[1] || sy[2]) : null;
      } else if (sy && !symbol) symbol = sy[1] || sy[2];
      let m = t.match(RX_F_EN), seite = null, menge = null, preis = null, roh = t;
      if (!m && i + 1 < texte.length && /^(buy|sell|kauf(en)?|verkauf(en)?)\s+[\d.,]+$/i.test(t.trim()) && /^(@|at|zu|bei)\s*\d/i.test(String(texte[i + 1]).trim())) {
        roh = t + ' ' + texte[i + 1]; m = roh.match(RX_F_EN); if (m) i++;
      }
      if (m) { seite = /^(buy|kauf)/i.test(m[1]) ? 'buy' : 'sell'; menge = fillZahl(m[2]); preis = fillZahl(m[3]); }
      else { const d = t.match(RX_F_DE); if (d) { seite = /^verkauf/i.test(d[3]) ? 'sell' : 'buy'; menge = d[1] ? fillZahl(d[1]) : null; preis = fillZahl(d[2]); } }
      if (fill && preis != null && preis > 0 && seite) {
        out.push({ art: art, seite: seite, menge: menge, preis: preis, symbol: symbol, text: roh.replace(/\s+/g, ' ').trim().slice(0, 80) });
        fill = false;   // 0.10.7: eine Meldung = ein Fill; weiterer Koerpertext („Sell 2 at <TP-Preis>“) bis zum naechsten Titel ist keiner
      }
    }
    return out;
  }
  const fillSig = f => [f.seite, f.menge, f.preis, f.symbol || ''].join('|');
  // REIN (Selbsttest): Meldungen dieses Takts gegen den vorigen → {neu: Meldungen, deren Anzahl gewachsen ist, zaehl: Anzahl je Meldung}.
  // vorher null (erster Takt) → nichts neu
  function fillsNeu(vorher, jetztListe) {
    const zaehl = {}, neu = [];
    (jetztListe || []).forEach(function (f) {
      const k = fillSig(f); zaehl[k] = (zaehl[k] || 0) + 1;
      if (vorher && zaehl[k] > (vorher[k] || 0)) neu.push(f);
    });
    return { neu: neu, zaehl: zaehl };
  }
  // 0.10.7: Sperre je Meldung (Seite/Menge/Preis/Symbol → zuletzt gesehen). Alles, was gelesen wird, kommt hinein; neu ist nur, was seit FILL_DOPPELT_MS nicht mehr da war und nicht in den
  // ersten FILL_START_MS nach Script-Start auftaucht. Die Meldung schliesst Fusion: S9 stellte nach, dass eine wieder auftauchende Zeile bisher jetzt-Zeit bekam (beim Start nur in „vorher“).
  // REIN (Selbsttest): → {neu, sperre}. Unbekannt = gesperrt nur bei Start.
  function fillsSperren(neu, alle, sperre, jetzt, seitStart) {
    const s = {};
    for (const k in sperre || {}) if (jetzt - sperre[k] <= FILL_DOPPELT_MS) s[k] = sperre[k];
    const raus = seitStart < FILL_START_MS ? [] : (neu || []).filter((f) => !(fillSig(f) in s));
    (alle || []).forEach((f) => { s[fillSig(f)] = jetzt; });
    return { neu: raus, sperre: s };
  }
  // REIN (Selbsttest): neue Meldungen in die Liste — gleiche binnen FILL_DOPPELT_MS nur einmal (frueheste Zeit bleibt), Alte raus
  function fillsMerken(liste, neu, jetzt, konto) {
    const out = (liste || []).filter(f => jetzt - f.at <= FILL_HALT_MS);
    for (const f of neu || []) {
      if (out.some(g => fillSig(g) === fillSig(f) && Math.abs(jetzt - g.at) <= FILL_DOPPELT_MS)) continue;
      out.push(Object.assign({}, f, { at: jetzt, konto: konto || null }));
    }
    return out.slice(-FILL_MAX);
  }
  function fillsLesen() {
    // gestreut statt in jedem 50-ms-Takt (Prüfer S2 30.10.2026: Last im Puls-Chrome)
    const jetztL = Date.now();
    if (jetztL < fillMerk.naechst) return fillMerk.fills.slice(-FILL_MAX);
    fillMerk.naechst = jetztL + (PULS_CHROME ? 80 + Math.random() * 40 : 250 + Math.random() * 250);   // 0.10.6: im Puls-Chrome loest die Meldung den Fusion-Schluss aus
    try {
      const quellen = Array.prototype.slice.call(document.querySelectorAll('[data-name^="toast-group-"],[class*="toastGroup-"],[class*="toastListInner-"],[role="log"]'));
      const alle_ = [];
      quellen.forEach(function (q) {
        if (quellen.some(function (x) { return x !== q && x.contains(q); })) return;   // innerste Quelle nur einmal
        const texte = [], lauf = document.createTreeWalker(q, NodeFilter.SHOW_TEXT);
        let k;
        while ((k = lauf.nextNode()) && texte.length < 400) {
          const v = String(k.nodeValue || '').replace(/\s+/g, ' ').trim();
          if (v) texte.push(v.slice(0, 80));
        }
        // die JUENGSTEN 80 Knoten — das Protokoll waechst nach unten; am Schnitt nur ganze Meldungen (Titel zuerst)
        let ab = Math.max(0, texte.length - 80);
        while (ab > 0 && ab < texte.length && !RX_F_TITEL.test(texte[ab])) ab++;
        fillsAusTexten(texte.slice(ab)).forEach(function (f) { alle_.push(f); });
      });
      const n = fillsNeu(fillMerk.vorher, alle_);
      fillMerk.vorher = n.zaehl;
      const g = fillsSperren(n.neu, alle_, fillMerk.sperre, Date.now(), Date.now() - SCRIPT_START_MS);
      const merkNeu = Object.keys(g.sperre).length !== Object.keys(fillMerk.sperre).length;
      fillMerk.sperre = g.sperre;
      if (merkNeu) { try { GM_setValue(FILL_SPERRE_KEY, JSON.stringify(g.sperre)); } catch (_) {} }
      if (g.neu.length) fillMerk.fills = fillsMerken(fillMerk.fills, g.neu, Date.now(), kontoMerk.text);
    } catch (_) { fillMerk.fehler++; }
    return fillMerk.fills.slice(-FILL_MAX);
  }

  function tick() {
    // 0.10.9: im Puls-Chrome nur auf Chart-Seiten — eine andere TradingView-Seite (Refer-a-Friend, Konto, Preise) liest nichts und meldet sich nicht beim Reader
    if (PULS_CHROME && !/^\/chart(\/|$)/.test(location.pathname)) { setBadge('● Puls-Chrome · keine Chart-Seite, Reader aus', 'pause'); return; }
    if (PULS_CHROME && document.readyState !== 'complete' && Date.now() - SCRIPT_START_MS < 15000) return;   // 0.9.5/0.9.7: Seite lädt — höchstens 15 s schonen
    // 0.8.7: Rolle ZUERST — ein Feed-Tab (kein Broker-Konto im Umschalter) liest keine Positionen und ist nie 'blind';
    // er liefert nur Kurse/Kerzen (die Positions-Felder schickt er seit 0.8.5 ohnehin nicht)
    if ((tickNr % BF_JEDER) === 0) liesKonto();
    // 0.8.8: Feed-Markierung pflegen, Login im Feed-Tab erkennen (Rolle bleibt dann 'feed')
    const titelJetzt = liesKursAusTitel();
    if (!PULS_CHROME) feedPflegen(Date.now(), titelJetzt);   // 0.9.0: Puls-Chrome wird nie Feed-Tab
    const feedLogin = !PULS_CHROME && feedMarkiert() && kontoAngemeldet(Date.now()) ? kontoMerk.text : null;
    const rolle = tabRolle(Date.now());
    const positionen = rolle === 'broker' ? lesePositionen() : [];
    const blind = rolle === 'broker' ? blindGrund(positionen) : null;
    // Massstab fuer die Verdeckt-Regel nachfuehren: NUR sichtbare, nicht
    // blinde Lesungen zaehlen. Eine Lesung im verdeckten Tab veraendert den
    // Massstab nie — sonst wuerde ein einzelner leerer Befund sich selbst
    // zum neuen "Normal" erklaeren und die Regel aushebeln.
    if (rolle === 'broker' && !blind && document.visibilityState === 'visible')
      sichtbarePosZahl = positionen.length;
    // Auch blind wird GESENDET — der Server soll den Grund kennen (und die
    // Orbit-Karte spaeter auch). Er uebernimmt den Stand dann nur nicht.
    // 0.8.5: Positions-Felder NUR als Broker-Tab — ein Feed-Tab (kein Broker) schickt keine Liste und kein
    // Konto; der reader-server nimmt von ihm nur Kurse/Kerzen (ein fehlendes Feld ist nie 'flach')
    const posFelder = rolle === 'broker' ? {
      positionen,
      blind: !!blind, blind_grund: blind || '', leer_beweis: leerBeweisMerk,
      // 0.8.3: Beweis-Felder fuer den Master-zu-Waechter — positionen_ts nur bei VOLLSTAENDIGER
      // Lesung (nicht blind), positionen_ok = diese Liste ist eine Aussage; konto aus dem Umschalter
      positionen_ts: blind ? null : Date.now(),
      positionen_ok: !blind,
      konto: kontoMerk.text,
      konto_ts: kontoMerk.ts || null,
      fills: fillsLesen(),   // 0.10.2: ausgefuehrte Orders mit Zeit des ersten Auftauchens (Exit-Fill-Stempel)
    } : { positionen_quelle: 'feed' };
    const payload = JSON.stringify(Object.assign({
      ts: Date.now(), version: VERSION, tab_id: TAB_ID, rolle,
      // 0.10.0: Lader-Stand (welche Fassung laeuft, eval moeglich, neuere bereit) — fuer Version-Wache und Neuladen-Anstoss
      lader: (typeof PROPHOS_LADER !== 'undefined' && PROPHOS_LADER) ? Object.assign({}, PROPHOS_LADER) : null,
      sichtbar: document.visibilityState === 'visible',
      // 0.6.0 (24.09.2026, Winning-Day-Gegenhedge auf Fusion — Finn: „auf einem PC,
      // der 24/7 laeuft, per Reader immer in Echtzeit die aktuellen NQ-/MNQ-Punkte
      // haben"): der Kurs aus dem TAB-TITEL. Bewusst nicht aus der Watchlist oder
      // der Chart-Legende — deren Anker gehoeren TradingView und wurden schon
      // zweimal umbenannt (31.08., 21.09.); der Titel tickt seit Monaten in
      // derselben Form. Nur Roh-Text, gedeutet wird im Prophos-Tab (Zahlformat
      // deutsch/englisch, gleiche Regel wie tv_snapshot.parse_de_zahl). null =
      // Titel nicht lesbar (kein Chart-Tab) — nie ein stilles 0.
      kurs: PULS_CHROME ? null : titelJetzt,
      puls_chrome: PULS_CHROME,   // 0.9.0: Kennung im Payload (reader-server ignoriert das Feld bisher — nur Nachweis im Rohstand)
      // 0.7.0: beide Symbole aus den Legenden (kurse.NQ / kurse.MNQ mit bid/ask/text/ts/quelle/stale),
      // Rueckfall Tab-Titel; reload_grund nur im ersten Tick nach einer Selbstheilung.
      kurse: liesKurse(),
      reload_grund: reloadGrund,
      feed_login: feedLogin,
    }, posFelder));
    if (!PULS_CHROME) feedHeilen(Date.now(), titelJetzt);
    reloadGrund = null;

    if ((tickNr++ % BF_JEDER) === 0) sendeBedienfeld();
    if (!PULS_CHROME) { try { pxKerzenSenden(); } catch (_) { feed.fehler++; } }   // 0.8.0: wartende Bars gebuendelt an /kerzen

    postEinzeln({
      method: 'POST',
      url: ENDPOINT,
      headers: { 'Content-Type': 'application/json' },
      data: payload,
      timeout: 2500,
      onload: (r) => {
        let an = true;
        try { an = JSON.parse(r.responseText).an !== false; } catch (_) {}
        if (!an)             setBadge(`⏸ Reader pausiert (via Prophos)`, 'pause');
        else if (feedLogin)  setBadge(`⚠ Feed-Tab: Broker-Konto angemeldet (${feedLogin}) — hier nie handeln, bitte abmelden`, 'warn');   // 0.8.8
        else if (rolle !== 'broker') setBadge(PULS_CHROME ? `● Orbit · Puls-Chrome · kein Konto angemeldet` : `● Feed-Tab ohne Konto — nur Kurse`, PULS_CHROME ? 'warn' : 'ok');   // 0.8.7: keine Warnung ohne Konto
        else if (blind)      setBadge(`⚠ Reader blind: ${blind} — Stand eingefroren, Hedge bleibt stehen${postMs(ENDPOINT)}`, 'warn');
        // 0.5.2: Englisch ist kein Warnfall mehr — Spalten und Zahlen werden in beiden Sprachen gelesen
        else if (PULS_CHROME) setBadge(`● Orbit · Puls-Chrome · ${positionen.length} Pos${postMs(ENDPOINT)}`, 'ok');
        else                 setBadge(`● Reader · ${positionen.length} Pos · Copier ok`, 'ok');
      },
      onerror:   () => setBadge(`● Reader · ${positionen.length} Pos · Copier OFFLINE`, 'warn'),
      ontimeout: () => setBadge(`● Reader · ${positionen.length} Pos · Timeout`, 'warn'),
    });
  }

  /* Takt aus einem Web Worker (0.4.0, 01.09.2026 — zweite Haelfte des
   * Tabwechsel-Funds). setInterval im Seiten-Kontext wird von Chrome gedrosselt,
   * sobald der Tab verdeckt ist: erst auf 1 Lauf/Sekunde, nach 5 Minuten auf
   * 1 Lauf/MINUTE. Mit dem 10-s-Frischefenster des Verbinders heisst das:
   * Orbit steht 50 von 60 Sekunden eingefroren, nur weil Finn in Prophos
   * schaut. Timer in einem eigenen Worker unterliegen dieser Drosselung nicht;
   * der Worker schickt nur einen Weckruf, gelesen und gesendet wird weiter im
   * Seiten-Kontext (GM_xmlhttpRequest gibt es nur dort).
   *
   * Faellt der Worker aus (TradingView-CSP verbietet blob:-Worker), bleibt es
   * beim gedrosselten setInterval — langsamer, aber durch die Blind-/Frische-
   * Regeln oben weiterhin sicher. Deshalb Fallback statt Abbruch. */
  function starteTakt() {
    try {
      const quelle = `let id=null;onmessage=e=>{if(id)clearInterval(id);` +
                     `id=setInterval(()=>postMessage(0),e.data)}`;
      const w = new Worker(URL.createObjectURL(new Blob([quelle], { type: 'text/javascript' })));
      w.onmessage = tick;
      w.postMessage(INTERVALMS);
      return 'worker';
    } catch (_) {
      setInterval(tick, INTERVALMS);
      return 'interval';
    }
  }

  // document-start (0.8.0): der Socket-Wrapper oben muss vor TradingViews erstem WebSocket stehen —
  // der DOM-Reader (Positionen, Bedienfeld, Badge) laeuft wie bisher erst, wenn die Seite da ist.
  const start = () => { starteTakt(); tick(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
  else start();
})();
// ==KERN-ENDE==
}

(function prophosLader() {
  'use strict';
  const LADER_V = 1;
  const EINGEBAUT = '0.10.11';                 // = VERSION im Kern (Selbsttest prueft die Gleichheit)
  const KERN_URL = 'http://127.0.0.1:8790/userscript/kern.json';
  const MERK = 'prophos_kern_v1';             // GM-Speicher: {version, sha, code, at}
  const info = { v: LADER_V, eval: null, laeuft: EINGEBAUT, quelle: 'eingebaut', bereit: null, fehler: '' };
  // REIN RECHNEND: '0.10.0' > '0.9.12' (Zahl je Stelle)
  function neuer(a, b) {
    const x = String(a || '').split('.').map(Number), y = String(b || '').split('.').map(Number);
    for (let i = 0; i < Math.max(x.length, y.length); i++) {
      const d = (x[i] || 0) - (y[i] || 0);
      if (d) return d > 0;
    }
    return false;
  }
  let evalOk = false;
  try { evalOk = new Function('return 1')() === 1; } catch (e) { info.fehler = 'eval gesperrt: ' + String((e && e.message) || e).slice(0, 80); }
  info.eval = evalOk;
  const PARAM = ['GM_xmlhttpRequest', 'GM_getValue', 'GM_setValue', 'GM_registerMenuCommand', 'unsafeWindow', 'PROPHOS_LADER'];
  const gm = () => [GM_xmlhttpRequest, GM_getValue, GM_setValue, GM_registerMenuCommand, (typeof unsafeWindow !== 'undefined' ? unsafeWindow : window)];
  let laeuft = false;
  if (evalOk) {
    let m = null;
    try { m = GM_getValue(MERK, null); } catch (_) {}
    if (m && typeof m.code === 'string' && m.version && neuer(m.version, EINGEBAUT)) {
      let fn = null;
      try { fn = new Function(...PARAM, m.code); } catch (e) { info.fehler = 'gemerkte Fassung ' + m.version + ' nicht lesbar: ' + String((e && e.message) || e).slice(0, 80); }
      if (fn) {
        info.laeuft = m.version; info.quelle = 'nachgeladen';
        try { fn(...gm(), info); laeuft = true; }
        catch (e) { info.laeuft = EINGEBAUT; info.quelle = 'eingebaut'; info.fehler = 'gemerkte Fassung ' + m.version + ' warf: ' + String((e && e.message) || e).slice(0, 80); }
      }
      if (!laeuft) { try { GM_setValue(MERK, null); } catch (_) {} }   // kaputte Fassung nie wieder starten
    }
  }
  if (!laeuft) {
    const uw = gm()[4];
    if (uw && uw.__prophosKernAn) { info.quelle = 'blind (Riegel)'; info.fehler += ' — Doppellauf-Riegel: eingebaute Fassung nicht gestartet'; }
    prophosKern(...gm(), info);
  }
  if (!evalOk) return;                          // ohne eval nie etwas nachladen — die eingebaute Fassung bleibt
  // Hintergrund: neuere Fassung vom eigenen reader-server holen, pruefen, fuer das NAECHSTE Laden merken (nie zwei Kerne in einer Seite)
  async function sha256(t) {
    const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t));
    return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('');
  }
  function holen() {
    try {
      GM_xmlhttpRequest({ method: 'GET', url: KERN_URL, timeout: 8000, onload: async (r) => {
        try {
          if (r.status !== 200) { info.fehler = 'kern.json HTTP ' + r.status; return; }
          const j = JSON.parse(r.responseText);
          if (!j || typeof j.kern !== 'string' || !j.version || !/^[0-9a-f]{64}$/.test(String(j.sha || ''))) { info.fehler = 'kern.json unvollstaendig'; return; }
          if (!neuer(j.version, info.laeuft)) { info.bereit = null; return; }   // nichts Neues
          if ((await sha256(j.kern)) !== j.sha) { info.fehler = 'Pruefsumme passt nicht (' + j.version + ')'; return; }
          try { new Function(...PARAM, j.kern); } catch (e) { info.fehler = 'Fassung ' + j.version + ' nicht lesbar'; return; }
          GM_setValue(MERK, { version: j.version, sha: j.sha, code: j.kern, at: Date.now() });
          info.bereit = j.version; info.fehler = '';
        } catch (e) { info.fehler = 'kern.json: ' + String((e && e.message) || e).slice(0, 80); }
      }, onerror: () => { info.fehler = 'reader-server nicht erreichbar (kern.json)'; } });
    } catch (e) { info.fehler = 'holen: ' + String((e && e.message) || e).slice(0, 80); }
  }
  // gestreut (Jitter-Regel): erster Blick 10–40 s nach dem Laden, dann alle 20–40 min
  const naechster = (a, b) => a + Math.random() * (b - a);
  setTimeout(function takt() { holen(); setTimeout(takt, naechster(20 * 60000, 40 * 60000)); }, naechster(10000, 40000));
})();
