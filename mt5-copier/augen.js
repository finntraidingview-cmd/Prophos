/* PROPHOS-AUGEN (29.09.2026, Projekt „Script-Augen", Finn: Puls soll TradingView nicht mehr per Windows-UIA erraten, sondern
 * die Seite selbst lesen — Pixel und Feldwerte aus dem DOM, geklickt wird weiter mit der ECHTEN Maus).
 *
 * Eigenständig und ohne Abhängigkeiten: dieselbe Datei läuft
 *   (A) im Userscript (Tampermonkey, Reader-Muster) und
 *   (B) per Chrome DevTools Protocol aus Python: Runtime.evaluate(expression = <Dateiinhalt> + "\nPROPHOS_AUGEN.stand()",
 *       returnByValue = true).
 * Beide Funktionen geben reines JSON zurück (keine DOM-Knoten), werfen nie und KLICKEN NIE.
 *
 * Koordinaten: rect = [x, y, w, h] in CSS-Pixeln relativ zum Viewport (x/y = linke obere Ecke); geo trägt screenX/Y, outer/inner und
 * devicePixelRatio — Puls rechnet daraus Bildschirm-Pixel (wie beim Reader-Bedienfeld seit 30.08.2026).
 *
 * Signatur-Reihenfolge je Feld (Lehre aus dem Reader 0.3–0.8): stabile data-name/id → role/aria → Text DE+EN → Geometrie.
 * CSS-Klassen nie als Anker (TradingView hasht sie bei jedem Release neu). Gewonnen hat die erste Signatur mit GENAU EINEM
 * sichtbaren Treffer; mehrdeutige werden übersprungen und in 'notiz' gemeldet.
 *
 * Live geprüft (öffentliche Chartseite, ohne Broker, 29.09.2026): keine iframes, kein Shadow DOM; Toast-Gruppen tragen
 * data-name="toast-group-expand-button-<gruppe>" (aria-expanded = Stapel offen/zu) und "toast-group-close-button-<gruppe>";
 * Dialoge sind [role=dialog][data-name=…], ihr X hat weder data-name noch aria-label (Knopf oben rechts, Text „Close menu").
 * Ticket-Anker aus Finns Panel-Dump vom 31.08.2026: [data-name=order-panel], side-control-buy/-sell, #quantity-field,
 * #Market, [data-name=place-and-modify-button]. Die Kopf-Knöpfe [data-name=buy-order-button|sell-order-button] sind
 * SCHNELLHANDEL im Chart — nie mit dem Senden-Knopf des Tickets verwechseln (sie werden hier bewusst ausgeschlossen).
 */
var PROPHOS_AUGEN = (function () {
  'use strict';
  var VERSION = '0.9.2';   // 0.9.2 (14.12.2026, Chris · Tradeify Elite Dual S54068256): Dual-Sim-Kontonummer „S“ + 7–9 Ziffern zählt als Konto (RX_KONTONR_DUAL) // 0.9.1 (02.12.2026, FM1 „Symbol NQ nicht einstellbar … Watchlist-Treffer 0“, pc-onkrbk 62× seit 26.11., Atlas-Foto Fehlstart 2136: Watchlist rechts sehr schmal): Watchlist wie bisher über den Text (breite Listen bitgleich), aber der Weg nach oben zur Zeile endet, bevor er einen Container mit ZWEI Symbolen erreicht (schmale Zeilen < 150 px kletterten bis in die Liste — gleicher Container → zweite Zeile verworfen); getrennt watchlist_attr (data-symbol-short/-full, Zeilenhöhe) — der Bot nimmt sie NUR, wenn der Text-Weg für die Wurzel 0 Zeilen hat (Prüfer-Stopp 9204c82e S1); dazu watchlist_gelesen (rohe Texte, ≤ 12) für die Meldung.   // 0.9.0 (30.11.2026, TR1f, 19:35 Orbit-Start Tradeify Elite Live „Nach dem Login zeigt TradingView kein Konto (40 s)“, obwohl der Umschalter '1234502 -25.88 USD' zeigte): Tradovate-LIVE-Kontonummern bestehen nur aus Ziffern (1234502). Mit stand({live:true}) bzw. konto_scroll({…, live:true}) — NUR wenn der Bot einen Live-Lauf fährt (TR1c) — zählt auch eine freistehende Ziffernfolge von 6–9 Stellen als Kontonummer (Umschalter, Listenzeilen, kontonr). Ohne live bleibt alles bitgleich, Kurse/Kontrakte gelten nie als Konto.   // 0.8.9 (23.11.2026, PS1): konto_scroll({aktion:'zeige', nr}) holt eine gerenderte Konto-Zeile mittig in den Listen-Container (nur dessen scrollTop, nie Klick), Zeilen tragen im_bild — der Bot wählt so ein Ziel aus einer abgeschnittenen/virtualisierten Liste. 0.8.8 (30.10.2026, Simon pc-pmqd8g: Userscript lief im Puls-Chrome im NORMALEN Modus — Abzeichen „● Reader · 1 Pos", Tab-Kennung „t…" statt „puls-…", der reader-server nahm keinen Stand, Fusion schloss nie übers Script): augen.js läuft NUR per CDP im Puls-Chrome und setzt dort auf tradingview.com die Marke localStorage prophos_puls_chrome = '1'; das Userscript (≥ 0.10.4) schaltet damit den Puls-Chrome-Modus ein, solange der Tampermonkey-Schalter nicht ausdrücklich aus steht. 0.8.7 (28.10.2026, Finn: „alles aus Zufall"): konto_scroll-Schritt 55–90 % der Sichthöhe statt fest 80 %. 0.8.6 (27.10.2026, pc-2zc2we Finn + Pascal, FundedNext-Futures-Login: „kein Konto-Umschalter im Broker-Panel erkannt" bei jedem Lauf): der Umschalter zeigte 'FNFTFAFINNSAMUELHE…  155,365.92 USD' — die Kürzung schnitt ALLE Ziffern ab, RX_KONTO fand nichts, s. RX_KENNUNG_GEKUERZT an kontoSchalter. 0.8.5 (26.10.2026, Routine „Puls-Fehler", UNKLAR-Fälle auf 2 PCs mit kleinem Fenster): toasts.log liest das Meldungsprotokoll (role=log) je Textknoten (texte) statt als geklebten textContent-Block — „Buy 1at 29,289.50" fand RX_D_EN nie; meldungen aus dem Protokoll kommen jetzt an, wenn der Stapel unter dem Fensterrand liegt und „Show more" nicht im Bild ist
    // 0.8.4 (19.10.2026, Finn: „Balance nach dem Orbit-Trade wird nicht mehr erkannt"): die Kopfzeile des Account Managers trägt seit dem TradingView-Update kein „Account Balance" mehr — die Balance steht im Umschalter neben der Kennung und kommt als Paar 'USD': '159,011.40' an; konto_summary.balance fällt auf das Währungs-Label zurück (der Bot ergänzt zusätzlich aus dem Umschalter-Text)
    // 0.8.3 (19.10.2026, Finn: TradingView-Update, Konto-Umschalter zeigt jetzt „KENNUNG  153,462.72 USD" in eigenen spans, Puls-Fehlstarts auf 4 PCs „der hat nur APEX6687940000016100" / „aktiv APEX670837000000698,115.70USD"): txtK — Konto-Texte aus den Textknoten MIT Leerzeichen zusammensetzen (textContent klebte Kennung und Balance aneinander, der Bot las die Balance-Ziffern als Teil der Kontonummer); aktiv-Abgleich der Listenzeilen nur noch über die Kontonummer; listeVoll erlaubt Zeilen bis 6 Ebenen unter dem Listen-Container (neues Dropdown „ACCOUNTS" verschachtelt tiefer: „Zeile liegt 5 Ebenen unter dem Vorfahren" → kein Login-Beleg); gekürzte Kennung „FTDFYSLX1507984146…" (title/aria-label mit voller Nummer wird bevorzugt)
    // 0.8.2 (13.10.2026, Routine „Puls-Fehler", „Go ad-free. Everywhere" 34× in 24 h auf 3 PCs): xIn findet das X eines Vollbild-Dialogs an seiner Karte und auch ein namenloses X (nur Symbol) — s. Kommentar an xIn
    // 0.8.1 (08.10.2026, Slave 1, Puls-Fehler pc-2zc2we 13:25 + pc-usq1i6 13:28 UTC „'Take profit' steht nicht auf $ (Einheit '?')"): TradingView rollt je Konto/Browser eine neue Beschriftung aus — „Take profit $" / „Stop loss $" (mit ▾-Wähler) statt „Take profit, $"; tp/sl.einheit liest jetzt beide Formen (Komma ODER Leerzeichen vor der Einheit, ▾ weg, USD → $)   // 0.8.0 (08.10.2026, Slave-Terminal 3, Auftrag Master: Apex-Logins mit vielen Konten, Liste scrollbar): konto_scroll(aktion) — die offene Konto-Liste abschnittsweise lesen: 'anfang' scrollt den Container nach oben, 'schritt' liest die sichtbaren Zeilen und scrollt dann einen Schritt weiter, mit Mitschrift der Scrollposition (vorher/nachher/hoehe/sicht/ende). Scrollt nur den Listen-Container, klickt nie; der Bot führt Abschnitte zusammen und schließt die Liste wie heute mit Esc   // 0.7.9 (08.10.2026, Slave-Terminal 3, Muster „knopf: senden-knopf nicht gedrückt (maus nicht bewiesen über dem knopf)" 4× auf 4 PCs): maus() — wo die Seite den Zeiger zuletzt sah (mousemove-Mitschrift, einmal je Seite installiert), damit der Bot vor dem Hover-Riegel unterscheiden kann „Bewegung kam nie an" (sofort frisch bewegen) und „Ziel bewegt sich unter dem Zeiger"   // 0.7.8 (05.10.2026, Finn: „auch diese kleinen Ads unten links automatisch wegklicken"): toasts.werbung — kleine Werbe-Kachel #charting-ad mit ihrem Knopf „Close ad" (nur Diagnose, geschlossen wird sie im Bot)
    // 0.7.7 (05.10.2026): Kontonummern mit nur 4 Endziffern (mindestens 10 Buchstaben davor) zählen als Konto-Zeile und Umschalter (kontoNrAus, RX_KONTO) — vorher „0x im Dropdown“. 0.7.6 (05.10.2026, Finn: „erkennt das falsche Tradovate-Konto und bricht einfach ab"): konto.liste_kurz — eine kurze Liste (≤ 8 Zeilen) mit Platz darüber und darunter ist ganz zu sehen, auch wenn listeVoll am Container scheitert; konto.liste_voll_grund nennt, woran
    // 0.7.5 (02.10.2026, Finn + Pascal): Kontonummern mit 5 End-Ziffern (FundedNext Futures) — Umschalter nach dem Login sonst „kein Konto“
    // 0.7.4 (30.09.2026, Regression .865): Konto-Umschalter relativ zur Broker-Leiste (auch maximiert oben), konto.panel_lage, keine Ein-Zeilen-Liste ohne Umschalter, konto.liste_voll (ganze Liste im Bild)   // 0.7.3 (29.09.2026, K3): kurz() gibt geheime Felder (Passwort, Login-Formular) nie mit Wert zurück   // 0.7.2 (29.09.2026): Aufnahme stoppt nach 10 min von selbst   // 0.7.1 (29.09.2026, K2 für T3): kauf_knopf.disabled, tp/sl.einheit/wert/neben, summary_reiter   // 0.7.0 (29.09.2026, Aufnahme 00:52): Kontoliste ohne Rollen, Meldungs-Status, Watchlist, Dialog-Knöpfe   // 0.6.1 (29.09.2026): aufnahme_letzte() als Rettungskopie, T3-Banner 'prophos-aufnahme' ausgeblendet   // 0.6.0 (29.09.2026, Aufnahme 00:36 leer): window-capture, roh-Zähler, tab_id, Sichtbarkeit   // 0.5.3 (29.09.2026, Lesung 00:22:50): Konto-Anker Kontonummer zuerst, Summary Total P/L = today   // 0.5.2 (29.09.2026, Lesung 00:22): Panel 'Collapse panel'/Manager-Knopf, Konto entdoppelt + kontonr   // 0.5.1 (29.09.2026, Lesung 00:17 pc-cccccc): Schalter-Rechteck, ticket.seite/bereit, Legende, veraltete Zeilen   // 0.5.0 (29.09.2026): Aufnahme-Modus (Finn klickt den Ablauf einmal selbst, jede Aktion wird mitgeschrieben)   // 0.4.0 (29.09.2026, K1–K4 für T3): positionen, orders, konto_summary, symbolsuche, toasts.meldungen   // 0.3.0 (29.09.2026, erste echte Lesung pc-cccccc): TP/SL-Zustand, Konto-Leiste, Toast-Rückfall   // 0.2.0 (29.09.2026): Vertrag mit T3 — globalThis.prophosAugen, Schlüssel-Whitelist, popups, kauf_knopf

  // 0.8.8: Puls-Chrome-Marke für das Userscript (s. VERSION) — nur auf tradingview.com, wirft nie, klickt nie
  try { if (/(^|\.)tradingview\.com$/.test(location.hostname) && localStorage.getItem('prophos_puls_chrome') !== '1') localStorage.setItem('prophos_puls_chrome', '1'); } catch (_) {}

  // ── Grundwerkzeuge ─────────────────────────────────────────────────────────
  function sichtbar(el) {
    try {
      if (!el || !el.getBoundingClientRect || eigen(el)) return false;
      var r = el.getBoundingClientRect();
      if (r.width < 3 || r.height < 3) return false;
      if (r.bottom < 0 || r.right < 0 || r.top > window.innerHeight || r.left > window.innerWidth) return false;
      var st = window.getComputedStyle(el);
      return st.visibility !== 'hidden' && st.display !== 'none' && st.opacity !== '0';
    } catch (_) { return false; }
  }
  // T3s Aufnahme-Banner/-Rahmen (data-name="prophos-aufnahme", pointer-events none) gehören nicht zu TradingView
  function eigen(el) { try { return !!(el && el.closest && el.closest('[data-name="prophos-aufnahme"]')); } catch (_) { return false; } }
  function rect(el) {
    var r = el.getBoundingClientRect();
    return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)];
  }
  // textContent statt innerText: innerText braucht Layout und liefert in einem verdeckten Tab Leeres (Reader-Fund 01.09.2026)
  function txt(el) { return String((el && el.textContent) || '').replace(/\s+/g, ' ').trim(); }
  // 0.8.3 (19.10.2026): Text aus den einzelnen Textknoten, MIT Leerzeichen dazwischen. textContent kennt keine Grenzen zwischen
  // spans — der neue Konto-Umschalter („TDFYSL150570939125" · „153,462.72" · „USD" in drei spans) wurde so zu
  // 'TDFYSL150570939125153,462.72USD', und der Bot hielt die Balance-Ziffern für das Ende der Kontonummer. Nur für Konto-Texte.
  function txtK(el) {
    if (!el) return '';
    var teile = [];
    try {
      var lauf = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), k;
      while ((k = lauf.nextNode())) { var v = String(k.nodeValue || '').replace(/\s+/g, ' ').trim(); if (v) teile.push(v); }
    } catch (_) { return txt(el); }
    return teile.join(' ').replace(/\s+/g, ' ').trim();
  }
  function wert(el) {
    if (!el) return '';
    if (typeof el.value === 'string') return el.value.trim();
    return txt(el);
  }
  function attr(el, n) { try { return el.getAttribute(n) || ''; } catch (_) { return ''; } }
  function alle(sel, wurzel) {
    try { return Array.prototype.slice.call((wurzel || document).querySelectorAll(sel)); } catch (_) { return []; }
  }
  function kurz(el, extra) {
    var o = { tag: el.tagName.toLowerCase(), dn: attr(el, 'data-name'), role: attr(el, 'role'), aria: attr(el, 'aria-label'),
              id: el.id || '', text: txt(el).slice(0, 60), rect: rect(el) };
    // Geheime Felder nie mit Wert (T3 29.09.2026, K3-Login-Wechsel): inventar() lieferte jeden Feldwert — auch Passwort/Benutzer im
    // Tradovate-Login, und das Ergebnis geht nach puls_augen. geheim() = Passwortfeld oder jedes Feld in einem Login-Formular/-Dialog.
    if (typeof el.value === 'string') o.wert = geheim(el) ? (el.value ? '[verborgen]' : '') : el.value.slice(0, 30);
    var zust = ['aria-expanded', 'aria-selected', 'aria-checked', 'aria-pressed', 'aria-disabled', 'disabled', 'checked'];
    for (var i = 0; i < zust.length; i++) { var v = attr(el, zust[i]); if (v !== '') o[zust[i]] = v; }
    if (el.type === 'checkbox' || el.type === 'radio') o.checked = !!el.checked;
    if (extra) for (var k in extra) o[k] = extra[k];
    return o;
  }
  // erste Signatur mit GENAU EINEM sichtbaren Treffer; sigs = [{q, sel, text?, nicht?, wurzel?}]
  function suche(sigs, wurzel) {
    var notiz = [];
    for (var i = 0; i < sigs.length; i++) {
      var s = sigs[i];
      var els = alle(s.sel, s.wurzel || wurzel).filter(sichtbar);
      if (s.text) els = els.filter(function (e) { return s.text.test(txt(e) + ' ' + attr(e, 'aria-label')); });
      if (s.nicht) els = els.filter(function (e) { return !s.nicht.test(txt(e) + ' ' + attr(e, 'data-name')); });
      if (s.filter) els = els.filter(s.filter);
      if (els.length === 1) return { el: els[0], quelle: s.q, notiz: notiz };
      if (els.length > 1) notiz.push(s.q + ': ' + els.length + ' Treffer');
    }
    return { el: null, quelle: null, notiz: notiz };
  }
  function geo() {
    return { innerWidth: window.innerWidth, innerHeight: window.innerHeight, outerWidth: window.outerWidth,
             outerHeight: window.outerHeight, screenX: window.screenX, screenY: window.screenY, dpr: window.devicePixelRatio || 1,
             scrollX: Math.round(window.scrollX || 0), scrollY: Math.round(window.scrollY || 0) };
  }
  // Nächstes Eingabefeld zu einer Beschriftung: gleiche Zeile rechts daneben oder direkt darunter (≤ 60 px), sonst das nächste
  // Eingabefeld danach in der Dokument-Reihenfolge innerhalb der Wurzel
  function feldZu(label, wurzel) {
    if (!label) return null;
    var lr = label.getBoundingClientRect();
    // nie der Haken/Schalter selbst (Test 29.09.2026: 'Take-Profit, $' trägt seine Checkbox im label) — nur Wertfelder
    var kand = alle('input,[role="spinbutton"],[contenteditable="true"]', wurzel).filter(sichtbar).filter(function (e) {
      return !/^(checkbox|radio|hidden|button|submit)$/i.test(e.type || '') && !label.contains(e);
    });
    var best = null, bestD = 1e9;
    for (var i = 0; i < kand.length; i++) {
      var r = kand[i].getBoundingClientRect();
      var dy = r.top - lr.top, dx = r.left - lr.right;
      var gleicheZeile = Math.abs((r.top + r.height / 2) - (lr.top + lr.height / 2)) <= 14 && dx >= -4 && dx <= 400;
      var darunter = dy >= 0 && dy <= 60 && r.right > lr.left - 20 && r.left < lr.right + 300;
      if (!gleicheZeile && !darunter) continue;
      var d = gleicheZeile ? dx : 1000 + dy;
      if (d < bestD) { bestD = d; best = kand[i]; }
    }
    if (best) return best;
    for (var j = 0; j < kand.length; j++) {
      if (label.compareDocumentPosition(kand[j]) & Node.DOCUMENT_POSITION_FOLLOWING) return kand[j];
    }
    return null;
  }
  /* TP/SL-SCHALTER (erste echte Lesung pc-cccccc 29.09.2026 00:05 UTC): 'Take profit, $' ist ein <button> mit Symbol-Span, der
   * eigentliche Haken ist ein UNSICHTBARES Kästchen (opacity 0) — sichtbar() filtert es weg, tp.an/sl.an blieben null. Deshalb hier
   * OHNE Sichtbarkeits-Filter: Kästchen/Schalter in derselben Zeile (±16 px) nahe der Beschriftung. Rückfall: deaktiviertes/
   * ausgegrautes Wertfeld = aus. -> {an: true|false|null, quelle} */
  function schalterNahe(label, feld, wurzel) {
    try {
      var lr = label.getBoundingClientRect(), mitte = lr.top + lr.height / 2;
      var kand = alle('input[type="checkbox"],[role="switch"],[role="checkbox"],[aria-checked]', wurzel).filter(function (e) {
        var r = e.getBoundingClientRect();
        if (!r.width && !r.height) { var p = e.parentElement; if (p) r = p.getBoundingClientRect(); }
        return Math.abs((r.top + r.height / 2) - mitte) <= 16 && r.left >= lr.left - 60 && r.left <= lr.right + 320;
      });
      if (kand.length === 1 || (kand.length > 1 && kand.every(function (k) { return schalterZustand(k) === schalterZustand(kand[0]); }))) {
        var z = schalterZustand(kand[0]);
        if (z !== null) return { an: z, quelle: 'kaestchen:' + (attr(kand[0], 'role') || kand[0].type || kand[0].tagName.toLowerCase()), schalter: kurz(kand[0]) };
      }
      var inner = label.querySelector && label.querySelector('input[type="checkbox"],[role="switch"],[role="checkbox"],[aria-checked]');
      if (inner && schalterZustand(inner) !== null) return { an: schalterZustand(inner), quelle: 'kaestchen:innen' };
      var ap = attr(label, 'aria-pressed') || attr(label, 'aria-checked');
      if (ap === 'true' || ap === 'false') return { an: ap === 'true', quelle: 'beschriftung:aria' };
      if (feld) {
        if (feld.disabled || feld.readOnly || attr(feld, 'aria-disabled') === 'true') return { an: false, quelle: 'feld:deaktiviert' };
        var op = 1, x = feld;
        for (var i = 0; i < 4 && x; i++) { op *= parseFloat(window.getComputedStyle(x).opacity || '1'); x = x.parentElement; }
        if (op < 0.75) return { an: false, quelle: 'feld:grau(' + op.toFixed(2) + ')' };
        return { an: null, quelle: 'unklar (Feld aktiv, kein Kästchen gefunden)', kandidaten: kand.length };
      }
    } catch (_) {}
    return { an: null, quelle: 'unklar' };
  }
  // 'ABCABC' → 'ABC', 'X Y X Y' → 'X Y' (TradingView legt manche Texte doppelt ins DOM: sichtbar + Mess-/Tooltip-Kopie)
  function entdoppeln(t) {
    t = String(t || '');
    var m = t.match(/^(.+?)\s*\1$/);
    if (m) return m[1];
    var m2 = t.match(/^(.{6,}?)\1(.*)$/);           // 'NR NR USD' als 'NRNRUSD' (versteckte Kopie mitten im Knopf)
    return m2 ? m2[1] + m2[2] : t;
  }
  function schalterZustand(el) {
    if (!el) return null;
    var cb = el.matches && el.matches('input[type="checkbox"]') ? el : (el.querySelector && el.querySelector('input[type="checkbox"]'));
    if (cb) return !!cb.checked;
    var a = attr(el, 'aria-checked') || attr(el, 'aria-pressed');
    if (a === 'true') return true;
    if (a === 'false') return false;
    return null;   // unlesbar — Puls entscheidet dann über den Wert im Feld
  }

  // ── Texte DE + EN ──────────────────────────────────────────────────────────
  var RX_MENGE = /^(units|einheiten|menge|quantity|qty|kontrakte|contracts|anzahl)\b/i;
  var RX_TP = /take[\s-]*profit|gewinnmitnahme/i;
  var RX_SL = /stop[\s-]*loss|verlustbegrenzung/i;
  var RX_SENDEN = /^(buy|sell|kauf(en)?|verkauf(en)?)\s+[\d.,]+\s+\S+\s+(market|markt|limit|stop|stop[\s-]*limit)\b/i;
  var RX_SCHLIESSEN = /close|schlie(ß|ss)en|^[×✕✖]$|dismiss|ausblenden/i;
  var RX_KONTO = /[A-Z]{3,}[A-Z0-9]*\d{5,}|[A-Z]{10,}\d{4}(?!\d)/;   // 0.7.5 (02.10.2026): 5 statt 6 Ziffern — FundedNext Futures FNFTCH…48898 endet mit 5
  // 0.7.7 (05.10.2026, Finn: „er sieht den Account in der Liste, klickt aber nicht drauf“): eine FundedNext-Futures-Nummer endet auf
  // nur VIER Ziffern (FNFTCH + Name + 4 Ziffern). Die Zeile fiel durch RX_KONTO, fehlte in konto.eintraege, der Bot meldete „steht im
  // Dropdown 0x“ und wollte den Login wechseln, obwohl das Konto im selben Login stand. Zusatzregel NUR für diesen Fall: mindestens
  // 10 Buchstaben am Stück, dann genau 4 Ziffern. Kontrakte („NQZ2026“, „MNQZ2026“) haben höchstens 4 Buchstaben davor.
  // kontoNrAus: die alte Regel läuft ZUERST und unverändert — jede bisher erkannte Nummer wird bitgleich erkannt, die neue greift
  // nur, wenn die alte nichts findet.
  var RX_KONTONR = /[A-Z]{2,}[A-Z0-9_-]*?\d{5,}/, RX_KONTONR4 = /[A-Z]{10,}\d{4}(?!\d)/;
  // 0.9.0 (TR1f): Tradovate-Live-Nummern nur aus Ziffern — gilt NUR im Live-Lauf (LIVE, gesetzt von stand/konto_scroll mit live:true);
  // freistehend (kein Buchstabe/Ziffer/Punkt/Komma davor oder danach), damit Kurse ('21,543.25'), Beträge und Kontrakte nie passen
  var RX_KONTONR_LIVE = /(?<![A-Za-z0-9_.,])\d{6,9}(?![A-Za-z0-9_.,])/, LIVE = false;
  // 0.9.2 (Dual Live, 14.12.2026): Tradeifys Dual-Sim-Konten heißen „S“ + Ziffern (S54068256) — ein Buchstabe, die alten Regeln verlangen zwei bzw.
  // drei. In jedem Lauf (Dual lebt auf Demo), freistehend wie die Live-Folge; läuft NACH den alten Regeln, die bleiben bitgleich.
  var RX_KONTONR_DUAL = /(?<![A-Za-z0-9_.,])S\d{7,9}(?![A-Za-z0-9_.,])/;
  function kontoNrAus(t) { t = String(t || ''); return t.match(RX_KONTONR) || t.match(RX_KONTONR4) || t.match(RX_KONTONR_DUAL) || (LIVE ? t.match(RX_KONTONR_LIVE) : null); }
  function istKonto(t) { return RX_KONTO.test(t) || RX_KONTONR_DUAL.test(String(t || '')) || (LIVE && RX_KONTONR_LIVE.test(String(t || ''))); }

  // ── Ticket (Order-Panel des Brokers) ───────────────────────────────────────
  function ticket() {
    var p = suche([{ q: 'data-name:order-panel', sel: '[data-name="order-panel"]' }]);
    var out = { da: !!p.el, quelle: p.quelle, notiz: p.notiz.slice() };
    if (!p.el) return out;
    var w = p.el;
    out.rect = rect(w);
    var kauf = suche([{ q: 'dn:side-control-buy', sel: '[data-name="side-control-buy"]' },
                      { q: 'text:Kaufen', sel: 'button,[role="button"],[role="radio"],[role="tab"]', text: /^(buy|kauf(en)?)\b/i, wurzel: w }], w);
    var verk = suche([{ q: 'dn:side-control-sell', sel: '[data-name="side-control-sell"]' },
                      { q: 'text:Verkaufen', sel: 'button,[role="button"],[role="radio"],[role="tab"]', text: /^(sell|verkauf(en)?)\b/i, wurzel: w }], w);
    out.kaufen = kauf.el ? kurz(kauf.el, { quelle: kauf.quelle }) : null;
    out.verkaufen = verk.el ? kurz(verk.el, { quelle: verk.quelle }) : null;
    var typen = alle('[role="tab"]', w).filter(sichtbar);
    out.typen = typen.map(function (t) { return kurz(t); });
    var aktiv = typen.filter(function (t) { return attr(t, 'aria-selected') === 'true'; })[0];
    out.typ = aktiv ? txt(aktiv) : null;
    var mengeLabel = alle('*', w).filter(function (e) { return e.children.length === 0 && sichtbar(e) && RX_MENGE.test(txt(e)); })[0] || null;
    var menge = suche([{ q: 'id:quantity-field', sel: '#quantity-field' },
                       { q: 'aria:Menge', sel: 'input[aria-label]', text: /menge|quantit|units|einheit/i, wurzel: w },
                       { q: 'label:Menge', sel: '*', filter: function (e) { return e === feldZu(mengeLabel, w); }, wurzel: w }], w);
    out.menge = menge.el ? kurz(menge.el, { quelle: menge.quelle }) : null;
    function klammer(rx, name) {
      var sch = alle('button,[role="button"],[role="switch"],[role="checkbox"],label,span,div', w).filter(function (e) {
        return sichtbar(e) && e.children.length <= 3 && rx.test(txt(e)) && txt(e).length <= 40;
      });
      // innerstes Element mit dem Text
      sch = sch.filter(function (e) { return !sch.some(function (f) { return f !== e && e.contains(f); }); });
      if (sch.length !== 1) return { da: false, notiz: name + ': ' + sch.length + ' Beschriftungen' };
      var feld = feldZu(sch[0], w);
      var z = schalterNahe(sch[0], feld, w);
      // schalter = das (unsichtbare) input[role=switch] rechts in der Zeile — Lesung 00:17: [1196,397,38,20] (TP) / [1196,481,38,20] (SL)
      // Einheit aus der Beschriftung ('Take profit, $' → '$'; 'ticks'/'%'/'Punkte' falls umgestellt); daneben der Umrechnungs-Knopf
      // (#dropdownId, Lesung 00:05: '30651.50price' bzw. '124ticks') — zeigt denselben Abstand in der anderen Einheit
      // Einheit: altes „Take profit, $" (Komma) und neues „Take profit $ ▾" (Leerzeichen, Wähler) — 0.8.1, Lesung pc-usq1i6 13:28 UTC
      var bt = txt(sch[0]), bt2 = bt.replace(/[\u25BE\u25BC\u2304\u25BF]/g, '').replace(/\s+$/, '');
      var em = bt2.match(/,\s*(.+)$/) || bt2.match(/\s(\$|\u20AC|%|usd|eur|ticks?|pips?|points?|punkte|price)$/i);
      if (em && /^usd$/i.test(em[1].trim())) em = [em[0], '$'];
      var neben = null;
      if (feld) {
        var fr = feld.getBoundingClientRect();
        var nb = alle('button,[role="button"]', w).filter(function (b) {
          var r = b.getBoundingClientRect();
          return sichtbar(b) && Math.abs(r.top - fr.top) <= 6 && r.left > fr.right + 20 && r.left - fr.right < 200 && txt(b);
        })[0];
        if (nb) { var nt = txt(nb), nm = nt.match(/^([\d.,\-]+)\s*([A-Za-zäöü%$]+)$/); neben = { text: nt, wert: nm ? zahl(nm[1]) : null, einheit: nm ? nm[2] : null, rect: rect(nb) }; }
      }
      return { da: true, beschriftung: kurz(sch[0]), an: z.an, an_quelle: z.quelle, schalter: z.schalter || null, feld: feld ? kurz(feld) : null,
               einheit: em ? em[1].trim() : null, wert: feld ? zahl(feld.value) : null, neben: neben };
    }
    out.tp = klammer(RX_TP, 'TP');
    out.sl = klammer(RX_SL, 'SL');
    var sd = suche([{ q: 'dn:place-and-modify-button', sel: '[data-name="place-and-modify-button"]' },
                    { q: 'text:Senden', sel: 'button,[role="button"]', text: RX_SENDEN, wurzel: w,
                      nicht: /buy-order-button|sell-order-button/ }], w);
    if (sd.el) {
      var t = txt(sd.el), m = t.match(/^(buy|sell|kauf(?:en)?|verkauf(?:en)?)\s+([\d.,]+)\s+(\S+)\s+(\S+)/i);
      out.senden = kurz(sd.el, { quelle: sd.quelle, disabled: !!(sd.el.disabled || attr(sd.el, 'aria-disabled') === 'true' || sd.el.closest('[aria-disabled="true"],[disabled]')),
                                 seite: m ? (/^(buy|kauf)/i.test(m[1]) ? 'buy' : 'sell') : null,
                                 menge: m ? m[2] : null, symbol: m ? m[3] : null, typ: m ? m[4] : null });
    } else out.senden = null;
    out.seite = out.senden && out.senden.seite ? out.senden.seite : null;
    out.bereit = !!(out.senden && out.senden.seite && out.senden.menge);   // Lesung 00:17: nach der Order 'Start creating order' = keine Seite gewählt
    out.notiz = out.notiz.concat(kauf.notiz, verk.notiz, menge.notiz, sd.notiz);
    return out;
  }

  // ── Toasts (Meldungs-Stapel unten) ─────────────────────────────────────────
  function toasts() {
    var gruppen = [];
    alle('[data-name^="toast-group-expand-button-"]').forEach(function (b) {
      var name = attr(b, 'data-name').replace('toast-group-expand-button-', '');
      var zu = document.querySelector('[data-name="toast-group-close-button-' + name + '"]');
      // Gruppe = der höchste Vorfahr (≤ 6 Ebenen), der KEINE andere Toast-Gruppe enthält (Live 29.09.2026: ohne diese Grenze lief
      // die Suche bis zur gemeinsamen Toast-Liste hoch, und jede Gruppe meldete die Texte aller anderen)
      var g = b, i = 0;
      while (g.parentElement && i < 3 && !/^(BODY|HTML|SECTION)$/.test(g.parentElement.tagName)) {   // TV: Knopf → Steuerleiste → toastGroup
        var hoeher = g.parentElement;
        var fremd = alle('[data-name^="toast-group-expand-button-"]', hoeher).some(function (x) { return x !== b; });
        if (fremd) break;
        g = hoeher; i++;
      }
      if (g === b) g = b.parentElement;
      var texte = [];
      if (g) {
        var lauf = document.createTreeWalker(g, NodeFilter.SHOW_TEXT);
        var k;
        while ((k = lauf.nextNode()) && texte.length < 30) {
          var s = String(k.nodeValue || '').replace(/\s+/g, ' ').trim();
          var el = k.parentElement;
          if (!s || !el || b.contains(el) || (zu && zu.contains(el)) || !sichtbar(el)) continue;
          texte.push({ text: s.slice(0, 80), rect: rect(el) });
        }
      }
      if (!sichtbar(b) && !texte.length) return;   // leere Gruppe ohne Knopf im Bild
      gruppen.push({ gruppe: name, offen: attr(b, 'aria-expanded') === 'true', mehr: sichtbar(b) ? kurz(b) : null,
                     zu: zu && sichtbar(zu) ? kurz(zu) : null, rect: g && sichtbar(g) ? rect(g) : null, texte: texte });
    });
    // Rückfall ohne Gruppen-Knopf (erste echte Lesung: laut Spur 2 Toasts, gruppen leer): Container, deren Klasse mit 'toastGroup-'
    // beginnt (gehasht nur hinten), sichtbare Blatt-Texte einsammeln
    if (!gruppen.some(function (gr) { return gr.texte.length; })) {
      alle('[class*="toastGroup-"],[class*="toastListInner-"]').filter(sichtbar).slice(0, 6).forEach(function (c) {
        if (gruppen.some(function (gr) { return gr._el && (gr._el.contains(c) || c.contains(gr._el)); })) return;
        var texte = [], lauf = document.createTreeWalker(c, NodeFilter.SHOW_TEXT), k;
        while ((k = lauf.nextNode()) && texte.length < 20) {
          var t = String(k.nodeValue || '').replace(/\s+/g, ' ').trim(), el = k.parentElement;
          if (t && el && sichtbar(el)) texte.push({ text: t.slice(0, 80), rect: rect(el) });
        }
        if (texte.length) gruppen.push({ gruppe: 'unbekannt', offen: null, mehr: null, zu: xIn(c), rect: rect(c), texte: texte, quelle: 'klasse:toastGroup' });
      });
    }
    // 0.8.5 (26.10.2026, Routine „Puls-Fehler", Muster „unklar: ergebnis unklar — … in 15 s weder fill-meldung noch neue position":
    // 2 PCs (16.10. 2195×1100, 26.10. 1536×730), beide mit Spur „Show more 1/4 … 4/4: kein Knopf ganz im Bild" + „gruppen: orders(zu,
    // 4 Texte) · log 375 Z" + „Meldungen roh: nichts" — die Order lag). Der Stapel klebt an der Unterkante des kleinen Fensters, die
    // Preiszeile des obersten Toasts liegt unter dem Rand (nicht sichtbar → nicht in texte), und der Rückfall auf TradingViews
    // Meldungsprotokoll (role=log) las textContent: „Buy 1" und „at 29,289.50" stehen in eigenen spans, geklebt „Buy 1at 29,289.50"
    // — RX_D_EN (\bat\b) findet nichts. Jetzt wie bei den Gruppen: die einzelnen Textknoten (texte), meldungenAus setzt „Buy 1" +
    // „at …" selbst zusammen; text (mit Leerzeichen, txtK) bleibt für die Spur-Zählung „log N Z". Nur lesen, kein Klick, kein Riegel.
    var log = alle('[role="log"]').map(function (l) {
      var texte = [];
      try {
        var lauf = document.createTreeWalker(l, NodeFilter.SHOW_TEXT), k;
        while ((k = lauf.nextNode()) && texte.length < 40) {
          var v = String(k.nodeValue || '').replace(/\s+/g, ' ').trim();
          if (v) texte.push({ text: v.slice(0, 80), rect: null });
        }
      } catch (_) { texte = []; }
      return { text: txtK(l).slice(0, 400), live: attr(l, 'aria-live'), texte: texte };
    }).filter(function (l) { return l.text; });
    // Kleine Werbe-Kachel im Meldungsbereich (05.10.2026, Inventar eines Orbit-PCs: div#charting-ad 460×150 unten links, darin eine
    // Google-Anzeige im fremden iframe und EIN Knopf „Close ad" 10×10 px). Nur Diagnose — geschlossen wird sie im Bot (_cdp_kachel_weg).
    // Bewusst NICHT unter popups: ein Eintrag dort unterdrückt im Konto-Schritt das Esc („Dialog offen").
    var werbung = null;
    try {
      var ad = document.getElementById('charting-ad');
      if (ad && sichtbar(ad)) {
        var xk = alle('button,[role="button"]', ad).filter(sichtbar).filter(function (e) {
          return /\bclose ad\b|(?:anzeige|werbung) schlie(?:ß|ss)en/i.test(txt(e) + ' ' + attr(e, 'aria-label') + ' ' + attr(e, 'title')); });
        werbung = { rect: rect(ad), x: xk.length === 1 ? rect(xk[0]) : null, x_anzahl: xk.length };
      }
    } catch (_) {}
    return { gruppen: gruppen, log: log, werbung: werbung };
  }

  // ── Dialoge / Popups / Overlays mit ihrem X ────────────────────────────────
  // 0.8.2 (13.10.2026, Routine „Puls-Fehler", Muster „konto/konto_balance: tradovate-login '#' nicht geschafft (abmelden): kontextmenü
  // neben 'tradovate' blieb leer: dialog 'Go ad-free. Everywhere' liegt über der seite" — 34 Fehlstarts in 24 h auf 3 PCs, Spur jedes
  // Mal „[Werbung] Dialog 'Go ad-free. Everywhere' erkannt, aber kein eindeutiges X (keins)"): xIn maß die Ecke am [role=dialog]-Kasten
  // und verlangte ein Schließen-Wort. Bei diesem Modal ist der Kasten der Vollbild-Schleier, die Karte mit dem X sitzt mittig darin,
  // und TradingViews X trägt dort keinen Namen (nur ein Symbol — s. Kopf: „ihr X hat weder data-name noch aria-label"). Jetzt:
  // (1) die Ecke gilt am Dialog-Kasten ODER an seiner KARTE (größter sichtbarer Kasten darin, der nicht den ganzen Schirm füllt);
  // (2) findet sich kein benanntes X, zählt ein NAMENLOSER kleiner Knopf (button/[role=button], kein Text außer höchstens einem
  //     ×-Zeichen, kein aria-label/title/data-name) in dieser Ecke — nur wenn er der EINZIGE ist und an seinem Mittelpunkt oberstes
  //     Element (nicht verdeckt). Zwei Kandidaten → { mehrdeutig } wie bisher, der Bot klickt dann nichts. Ob das X benannt war,
  //     steht im Ergebnis (namenlos: true) und damit in der Spur. Ein benanntes X gewinnt bitgleich wie vor 0.8.2.
  function karteIn(box) {
    var r = box.getBoundingClientRect(), vw = window.innerWidth || 1, vh = window.innerHeight || 1;
    if (r.width * r.height < 0.6 * vw * vh) return box;          // normaler Dialog: der Kasten selbst ist die Karte
    var best = null, bf = 0;
    alle('*', box).forEach(function (e) {
      if (!sichtbar(e)) return;
      var q = e.getBoundingClientRect(), f = q.width * q.height;
      if (q.width < 200 || q.height < 80 || f > 0.8 * vw * vh || f <= bf) return;
      best = e; bf = f;
    });
    return best || box;
  }
  function obenAn(e) {
    try {
      var q = e.getBoundingClientRect(), o = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
      return !!o && (o === e || e.contains(o));
    } catch (_) { return false; }
  }
  function xIn(box) {
    var r = box.getBoundingClientRect(), k = karteIn(box).getBoundingClientRect();
    function eck(q) {
      return q.width <= 60 && q.height <= 60 &&
        (((r.right - q.right) <= 70 && (q.top - r.top) <= 70) || ((k.right - q.right) <= 70 && (q.top - k.top) <= 70));
    }
    var sicht = alle('button,[role="button"],[data-name*="close"],[aria-label]', box).filter(sichtbar);
    var kand = sicht.filter(function (e) {
      var wort = RX_SCHLIESSEN.test(txt(e) + ' ' + attr(e, 'aria-label') + ' ' + attr(e, 'data-name') + ' ' + attr(e, 'title'));
      return eck(e.getBoundingClientRect()) && (wort || /close/i.test(attr(e, 'data-name')));
    });
    kand = kand.filter(function (e) { return !kand.some(function (f) { return f !== e && e.contains(f); }); });
    var namenlos = false;
    if (!kand.length) {
      kand = sicht.filter(function (e) {
        if (!/^button$/i.test(e.tagName) && attr(e, 'role') !== 'button') return false;
        if ((attr(e, 'aria-label') + attr(e, 'title') + attr(e, 'data-name')).trim()) return false;
        if (!/^[×✕✖xX]?$/.test(txt(e))) return false;
        var q = e.getBoundingClientRect();
        return q.width >= 6 && q.height >= 6 && eck(q) && obenAn(e);
      });
      kand = kand.filter(function (e) { return !kand.some(function (f) { return f !== e && e.contains(f); }); });
      namenlos = kand.length > 0;
    }
    return kand.length === 1 ? kurz(kand[0], namenlos ? { namenlos: true } : null) : (kand.length ? { mehrdeutig: kand.length } : null);
  }
  function dialoge() {
    var gesehen = [];
    var out = [];
    alle('[role="dialog"],[role="alertdialog"],[data-dialog-name],[aria-modal="true"]').filter(sichtbar).forEach(function (d) {
      if (gesehen.some(function (g) { return g.contains(d); })) return;
      gesehen.push(d);
      // Knöpfe mit data-name (Aufnahme 00:52: „Close position"-Dialog → [data-name=submit-button]); submit extra für den Bestätigungs-Klick
      var kn = alle('button[data-name],[role="button"][data-name]', d).filter(sichtbar).slice(0, 8).map(function (b) { return kurz(b); });
      var sub = kn.filter(function (b) { return /submit|confirm|ok|apply/i.test(b.dn); })[0] || null;
      out.push({ dn: attr(d, 'data-name'), name: attr(d, 'data-dialog-name'), role: attr(d, 'role'), rect: rect(d),
                 titel: txt(d.querySelector('h1,h2,h3,[class*="title"]')).slice(0, 60), text: txt(d).slice(0, 120), x: xIn(d), knoepfe: kn, submit: sub });
    });
    // Overlays ohne Dialog-Rolle (Werbung, Broker-Hinweise): fest positioniert, groß, weit oben im Stapel — nur mit X gemeldet
    alle('body > div, body > section, body > aside').forEach(function (e) {
      if (out.length >= 12 || gesehen.some(function (g) { return g.contains(e) || e.contains(g); }) || !sichtbar(e)) return;
      var st = window.getComputedStyle(e), r = e.getBoundingClientRect();
      if (!(st.position === 'fixed' || st.position === 'absolute') || (parseInt(st.zIndex, 10) || 0) < 100 || r.width * r.height < 40000) return;
      if (e.querySelector('[data-name^="toast-group-"]')) return;
      var x = xIn(e);
      if (x) out.push({ dn: attr(e, 'data-name'), name: '', role: 'overlay', rect: rect(e), titel: '', text: txt(e).slice(0, 120), x: x });
    });
    return out;
  }

  // ── Konto (Account-Manager) ────────────────────────────────────────────────
  /* KONTO-DROPDOWN (Aufnahme 00:52 pc-cccccc, T3): Tradovate rendert die Liste OHNE role — Zeilen sind div ~228×32 im 32-px-Raster
   * ([78,600|632|664|696,228,32]), darin ein span mit der Kontonummer; Gruppen-Köpfe (z. B. „Apex") stehen in derselben Spalte ohne
   * Nummer. Direkt nach dem Öffnen kommt ein focusin auf einen gleich breiten Container weiter oben ([6,30,228,32]) — bei gleicher
   * Nummer gewinnt deshalb die Zeile, die dem Umschalter am nächsten liegt. -> {zeilen:[{text, kontonr, rect, aktiv}], gruppen:[{text, rect}]} */
  /* LISTE VOLLSTÄNDIG? (Prüfer 30.09.2026 zur Regression .865): „Ziel 0× in der Liste" belegt einen fremden Login nur, wenn die Liste
   * GANZ zu sehen ist. Bei 358 px unter der Leiste passen ~10 Zeilen, APEX_000000 hat 32 Konten — der Rest liegt unter dem Fensterrand
   * (sichtbar() wirft ihn raus) oder in einem Scroll-Container. Nein, wenn eine Zeile aus dem Fenster ragt, ein enger Container darum
   * scrollt oder abgeschnitten ist, oder darin mehr Konto-Zeilen (auch unsichtbare) stehen als gemeldet. -> true | false */
  var lvGrund = '';   // woran listeVoll zuletzt scheiterte (konto.liste_voll_grund, 05.10.2026 — vorher war ein Nein nicht nachvollziehbar)
  function listeVoll(els, ohne) {
    lvGrund = '';
    function nein(g) { lvGrund = g; return false; }
    if (!els || !els.length) return nein('keine Zeilen');
    var H = window.innerHeight, W = window.innerWidth, oben = Infinity, unten = -Infinity, i;
    for (i = 0; i < els.length; i++) {
      var r = els[i].getBoundingClientRect();
      if (r.top < 0 || r.bottom > H + 1 || r.left < 0 || r.right > W + 1) return nein('Zeile ragt aus dem Fenster');
      oben = Math.min(oben, r.top); unten = Math.max(unten, r.bottom);
    }
    var c = els[0].parentElement;
    while (c && !els.every(function (e) { return c.contains(e); })) c = c.parentElement;
    // Prüfer Runde 3 (30.09.2026): ein gemeldetes Element AUSSERHALB des Listen-Containers (z. B. der Fokus-Container [6,30] mit der
    // aktiven Nummer) zieht den gemeinsamen Vorfahren bis zum Portal/body hoch — dann prüfte die Schleife den Scroll-Container nie.
    // Zeilen einer Liste liegen eng beieinander im DOM: gemeinsamer Vorfahr body oder mehr als 3 Ebenen über einer Zeile → nicht voll.
    if (!c || c === document.body || c === document.documentElement) return nein('gemeinsamer Vorfahr ist body');
    for (i = 0; i < els.length; i++) {
      for (var t = 0, p = els[i]; p && p !== c; t++) {
        p = p.parentElement;
        if (!p || p === c) break;
        // auch ZWISCHEN Zeile und Vorfahr: Scroll-Container bzw. hoher Innen-Wrapper einer virtualisierten Liste (Probe E4)
        var pr = p.getBoundingClientRect(), ps = window.getComputedStyle(p);
        if (pr.bottom > H + 1 || pr.top < -1) return nein('Wrapper ragt aus dem Fenster');
        if (/(auto|scroll|hidden)/.test(ps.overflowY + ' ' + ps.overflow) && p.scrollHeight > p.clientHeight + 2) return nein('Wrapper scrollt (' + p.scrollHeight + ' > ' + p.clientHeight + ')');
      }
      // 0.8.3 (19.10.2026): bis 6 Ebenen — das neue Dropdown „ACCOUNTS" (TradingView-Update) verschachtelt die Zeilen tiefer, 11 Apex-
      // Zeilen ganz im Bild galten mit „Zeile liegt 5 Ebenen unter dem Vorfahren" als unvollständig → kein Login-Beleg, kein Wechsel.
      // Die Scroll-/Wrapper-Prüfung je Ebene oben bleibt — sie, nicht die Ebenenzahl, erkennt eine abgeschnittene Liste.
      if (t > 5) return nein('Zeile liegt ' + (t + 1) + ' Ebenen unter dem Vorfahren');                                             // t = Ebenen ZWISCHEN Zeile und Vorfahr (höchstens 6 Schritte)
    }
    // Prüfer Runde 2 (30.09.2026): nicht beim ersten HOHEN Vorfahren aufhören, sondern auch ihn prüfen — genau der hohe Listen-Container
    // (32 Zeilen, 1024 px, Rand zufällig auf einer Zeilengrenze; virtualisierte Liste) trägt die unsichtbaren Zeilen.
    for (var n = 0, a = c; a && a !== document.body && n < 8; n++, a = a.parentElement) {
      var ar = a.getBoundingClientRect();
      if (ar.bottom > H + 1 || ar.top < -1) return nein('Container ragt aus dem Fenster');                 // Container ragt aus dem Fenster → Zeilen darin können fehlen
      var st = window.getComputedStyle(a);
      if (/(auto|scroll|hidden)/.test(st.overflowY + ' ' + st.overflow) && a.scrollHeight > a.clientHeight + 2) return nein('Container scrollt (' + a.scrollHeight + ' > ' + a.clientHeight + ', Ebene ' + n + ')');
      var nrs = {};
      alle('div,li,button,a,[tabindex]', a).forEach(function (e) {
        if (ohne && (e === ohne || ohne.contains(e) || e.contains(ohne))) return;
        var rr = e.getBoundingClientRect();
        if (rr.height < 24 || rr.height > 44 || rr.width < 150) return;
        var m = kontoNrAus(entdoppeln(txtK(e)));
        if (m) nrs[m[0]] = 1;
      });
      if (Object.keys(nrs).length > els.length) return nein(Object.keys(nrs).length + ' Konto-Zeilen im DOM, ' + els.length + ' gemeldet');             // mehr Konto-Zeilen im DOM als gemeldet (auch unsichtbare)
      if (ar.height > (unten - oben) + 160 || ar.width > 600) break;       // ab hier kein Listen-Container mehr (geprüft ist er trotzdem)
    }
    return true;
  }
  /* KURZE LISTE GANZ IM BILD? (05.10.2026, Finn + Pascal, Endlesung FundedNext Futures: Liste mit 3 Konten, ganz zu sehen — listeVoll
   * sagte trotzdem nein, der Bot hatte keinen Beleg für den fremden Login und brach ab.) Zweiter, rein geometrischer Beweis nur für
   * kurze Listen: höchstens 8 Zeilen, alle ganz im Fenster, über der ersten und unter der letzten ist Platz für eine weitere Zeile
   * (eine abgeschnittene Liste reicht bis an den Fensterrand — Regression .865: 21 von 32 Zeilen), die Zeilen stehen lückenlos
   * (höchstens ein Gruppen-Kopf dazwischen), und im ganzen Dokument steht keine weitere Konto-Zeile (auch keine unsichtbare in einem
   * Scroll-Container). -> true | false */
  function listeKurz(els, ohne) {
    if (!els || !els.length || els.length > 8) return false;
    var H = window.innerHeight, W = window.innerWidth, oben = Infinity, unten = -Infinity, hz = 0, rs = [], i;
    for (i = 0; i < els.length; i++) {
      var r = els[i].getBoundingClientRect();
      if (r.top < 0 || r.bottom > H || r.left < 0 || r.right > W) return false;
      oben = Math.min(oben, r.top); unten = Math.max(unten, r.bottom); hz = Math.max(hz, r.height); rs.push(r);
    }
    if (oben < hz + 8 || H - unten < hz + 8) return false;
    rs.sort(function (a, b) { return a.top - b.top; });
    for (i = 1; i < rs.length; i++) if (rs[i].top - rs[i - 1].bottom > hz + 24) return false;
    var nrs = {};
    alle('div,li,button,a,[tabindex]').forEach(function (e) {
      if (ohne && (e === ohne || ohne.contains(e) || e.contains(ohne))) return;
      if (e.closest('table,[data-name="order-panel"],#footer-chart-panel,[data-name="symbol-list-wrap"],[data-name="tree"],[data-name^="toast-group-"]')) return;
      var rr = e.getBoundingClientRect();
      if (rr.height < 24 || rr.height > 44 || rr.width < 150 || rr.width > 340) return;
      var t = entdoppeln(txtK(e)); if (t.length > 60 || /[A-Z]\d{4}\d*[.,]\d/.test(t.replace(/\s/g, ''))) return;
      var m = kontoNrAus(t);
      if (m) nrs[m[0]] = 1;
    });
    return Object.keys(nrs).length <= els.length;
  }
  function kontoZeilen(schalterEl) {
    var sr = schalterEl ? schalterEl.getBoundingClientRect() : null;
    var kand = [];
    alle('div,li,button,a,[tabindex]').forEach(function (e) {
      if (!sichtbar(e) || (schalterEl && (e === schalterEl || schalterEl.contains(e) || e.contains(schalterEl)))) return;
      if (e.closest('table,[data-name="order-panel"],#footer-chart-panel,[data-name="symbol-list-wrap"],[data-name="tree"],[data-name^="toast-group-"]')) return;
      var r = e.getBoundingClientRect();
      if (sr && Math.abs(r.left - sr.left) > 320) return;           // Liste klappt am Umschalter auf, nicht irgendwo im Chart
      if (r.height < 24 || r.height > 44 || r.width < 150 || r.width > 340) return;
      var t = entdoppeln(txtK(e)); if (!istKonto(t) || t.length > 60) return;
      if (/[A-Z]\d{4}\d*[.,]\d/.test(t.replace(/\s/g, ''))) return;    // Symbol + Kurs ohne Leerzeichen ('NQZ202630,500.75') ist kein Konto
      kand.push({ el: e, t: t, r: r });
    });
    // innerste passende Zeile (nicht die Liste, die mehrere Zeilen umschließt — die ist höher und fiele ohnehin raus)
    kand = kand.filter(function (k) { return !kand.some(function (m) { return m !== k && k.el.contains(m.el); }); });
    var jeNr = {};
    kand.forEach(function (k) {
      var nr = (kontoNrAus(k.t) || [k.t])[0];
      var d = sr ? Math.abs(k.r.top - sr.top) : 0;
      if (!jeNr[nr] || d < jeNr[nr].d) jeNr[nr] = { k: k, d: d, nr: nr };
    });
    var zeilenEl = Object.keys(jeNr).map(function (nr) { return jeNr[nr].k.el; });
    var zeilen = Object.keys(jeNr).map(function (nr) { var k = jeNr[nr].k;
      return { text: k.t, kontonr: nr, rect: rect(k.el), aktiv: attr(k.el, 'aria-selected') === 'true' || attr(k.el, 'aria-checked') === 'true' || null }; })
      .sort(function (a, b) { return a.rect[1] - b.rect[1]; });
    var gruppen = [];
    if (zeilen.length) {
      var x0 = zeilen[0].rect[0], y0 = zeilen[0].rect[1] - 120, y1 = zeilen[zeilen.length - 1].rect[1] + 40;
      alle('div,span').forEach(function (e) {
        if (gruppen.length >= 10 || e.children.length > 2 || !sichtbar(e)) return;
        var r = e.getBoundingClientRect(), t = entdoppeln(txt(e));
        // Kurse ('30,603.00Sell' der Chart-Kauf/Verkauf-Knöpfe unter dem maximierten Panel, Inventar 30.09.2026) sind keine Gruppe
        if (Math.abs(r.left - x0) > 14 || r.top < y0 || r.top > y1 || r.height < 14 || r.height > 40 || !t || t.length > 30 || RX_KONTO.test(t) || /\d{4,}/.test(t) || /\d[.,]\d/.test(t)) return;
        if (gruppen.some(function (g) { return g.text === t; })) return;
        gruppen.push({ text: t, rect: rect(e) });
      });
    }
    var vollZ = zeilen.length <= 40 && listeVoll(zeilenEl, schalterEl);
    return { zeilen: zeilen.slice(0, 40), gruppen: gruppen, voll: vollZ, grund: vollZ ? '' : (zeilen.length > 40 ? 'mehr als 40 Zeilen' : lvGrund), kurz: listeKurz(zeilenEl, schalterEl), els: zeilenEl };   // els (0.8.0): nur für konto_scroll, nie im stand()
  }
  /* KONTO-UMSCHALTER RELATIV ZUR BROKER-LEISTE (30.09.2026, Regression .865 bei pc-cccccc, Inventar 03:13 UTC): maximiert steht
   * #footer-chart-panel OBEN ([56,0,1194,38], Knopf „Restore panel") und der Umschalter direkt darunter ([72,59,199,28] 'PAAPEX…0008USD');
   * normal unten (Leiste 686, Umschalter 745 bzw. [72,510]). Der alte Filter „untere 70 % des Fensters" verlor ihn maximiert →
   * aktiv '' → kontoZeilen hielt den Umschalter selbst für eine offene Liste mit 1 Eintrag → der Bot fand das Ziel darin 0× → Login-Weg
   * meldete eine richtige Tradovate-Sitzung ab. Jetzt: unter der Oberkante der Leiste, im linken Teil; ohne Leiste wie bisher untere
   * 70 %. Mehrere → der nächste unter der Leiste (Notiz). -> {el, quelle, notiz} wie suche() */
  /* GEKÜRZTE KENNUNG OHNE ZIFFERN (0.8.6, 27.10.2026, pc-2zc2we, Inventar 14:41 UTC: Knopf [76,741,281,34]
   * 'FNFTFAFINNSAMUELHE…155,365.92USD', ohne title/aria): TradingView kürzt lange Tradovate-Namen im Umschalter; bei FundedNext
   * Futures (FNFTFAFINNSAMUELHERM + 5 Ziffern) fallen dabei alle Ziffern weg — RX_KONTO fand keinen Umschalter, aktiv blieb '' und
   * Puls brach jeden Lauf mit „kein Konto-Umschalter im Broker-Panel erkannt" ab, auch für Konten anderer Logins. Jetzt zählt auch
   * ein Knopf, dessen Text mit einer gekürzten Kennung beginnt (≥ 4 Großbuchstaben, ≥ 10 Zeichen, direkt „…"/„..."), an derselben
   * Stelle wie bisher (unter der Broker-Leiste, links). Die Kennung bleibt gekürzt im aktiv-Text: Ob sie das Ziel ist, entscheidet
   * order_bot (gekürzt = kein Beleg ohne Liste bzw. eindeutigen Anfang, cdp_ein_konto_eindeutig). */
  var RX_KENNUNG_GEKUERZT = /^[A-Z]{4,}[A-Z0-9_-]{6,}\s*(?:…|\.{3})/;
  function kontoSchalter() {
    var leiste = document.getElementById('footer-chart-panel');
    var lr = leiste && sichtbar(leiste) ? leiste.getBoundingClientRect() : null;
    var kand = alle('button,[role="button"]').filter(sichtbar).filter(function (e) {
      var tk = txtK(e);
      if (!istKonto(tk + ' ' + attr(e, 'aria-label')) && !RX_KENNUNG_GEKUERZT.test(entdoppeln(tk))) return false;
      if (e.closest('[data-name="order-panel"],table,[role="listbox"],[role="menu"],[data-name="menu-inner"],[data-name="popup-menu-container"]')) return false;
      var r = e.getBoundingClientRect();
      return lr ? (r.top >= lr.top - 4 && r.left <= lr.left + 400) : r.top > window.innerHeight * 0.3;
    });
    // innerster Knopf (ein Knopf im Knopf zählt einmal)
    kand = kand.filter(function (k) { return !kand.some(function (m) { return m !== k && k.contains(m); }); });
    if (!kand.length) return { el: null, quelle: null, notiz: [] };
    var notiz = kand.length > 1 ? ['text:Kontonummer: ' + kand.length + ' Treffer, der nächste unter der Broker-Leiste gilt'] : [];
    if (lr) kand.sort(function (a, b) { return (a.getBoundingClientRect().top - lr.top) - (b.getBoundingClientRect().top - lr.top); });
    else if (kand.length > 1) return { el: null, quelle: null, notiz: ['text:Kontonummer: ' + kand.length + ' Treffer ohne Broker-Leiste'] };
    return { el: kand[0], quelle: lr ? 'text:Kontonummer (unter Broker-Leiste)' : 'text:Kontonummer', notiz: notiz };
  }
  function konto(texte) {
    // Lesung 00:22:50: '[data-name*=account] button' traf 'Column setup' in der Account-Manager-Tabelle — jetzt zuerst die KONTONUMMER
    // als Text (unser eigener Anker, z. B. 'PAAPEX0000000000009USD' [72,510]), data-name-Wege nur noch mit Kontonummer im Text
    var s = kontoSchalter();
    if (!s.el) {
      var s2 = suche([{ q: 'dn:account-manager-account-select', sel: '[data-name="account-manager-account-select"]' },
                      { q: 'dn*account button', sel: '[data-name*="account"][role="button"], [data-name*="account"] button', text: RX_KONTO }]);
      s = { el: s2.el, quelle: s2.quelle, notiz: s.notiz.concat(s2.notiz) };
    }
    var optEl = alle('[role="listbox"] [role="option"],[role="menu"] [role="menuitem"],[data-name="menu-inner"] [role="option"],[data-name="popup-menu-container"] [role="menuitem"]')
      .filter(sichtbar);
    var eintraege = optEl.slice(0, 40).map(function (e) { var k = kurz(e); k.text = txtK(e).slice(0, 60); return k; });   // 0.8.3: Text mit Leerzeichen zwischen den spans
    var gruppen = [], voll = optEl.length <= 40 && listeVoll(optEl, s.el), vollGrund = voll ? '' : lvGrund, kurzOk = listeKurz(optEl, s.el);
    if (!eintraege.length) { var kl = kontoZeilen(s.el); eintraege = kl.zeilen; gruppen = kl.gruppen; voll = kl.voll; vollGrund = kl.grund; kurzOk = kl.kurz; }
    // External IDs als Text suchen (Reader-Lehre 21.09.2026: eine 17-stellige Kontonummer kann TradingView nicht umbenennen)
    var treffer = [];
    var nadeln = (texte || []).map(function (x) { return String(x || '').replace(/[^a-z0-9]/gi, '').toUpperCase(); })
      .filter(function (n) { return n.length >= 3; });
    if (nadeln.length && document.body) {
      var lauf = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), k, gesehen = [];
      while ((k = lauf.nextNode()) && treffer.length < 40) {
        var norm = String(k.nodeValue || '').replace(/[^a-z0-9]/gi, '').toUpperCase();
        if (norm.length < 3 || !nadeln.some(function (n) { return norm.indexOf(n) >= 0; })) continue;
        var el = k.parentElement;
        if (!el || gesehen.indexOf(el) >= 0 || !sichtbar(el)) continue;
        gesehen.push(el);
        treffer.push(kurz(el, { liste: !!el.closest('[role="listbox"],[role="menu"],[data-name="menu-inner"],[data-name="popup-menu-container"]') }));
      }
    }
    // Broker-Leiste unten (erste echte Lesung 29.09.2026): #footer-chart-panel mit Knopf aria 'Open account manager' (Text = Broker,
    // z. B. 'Tradovate') und [data-name=toggle-visibility-button] 'Open panel'/'Close panel'. Ist das Panel zu, steht die Kontonummer
    // NICHT auf dem Schirm — dann ehrlich 'panel_zu' statt eines leeren Kontos.
    var leiste = document.getElementById('footer-chart-panel');
    var mgr = suche([{ q: 'aria:account manager', sel: '#footer-chart-panel button[aria-label], button[aria-label]', text: /account\s*manager|konto(-|\s*)?manager|kontoverwaltung/i }]);
    var tog = document.querySelector('#footer-chart-panel [data-name="toggle-visibility-button"], [data-name="toggle-visibility-button"]');
    var togA = tog ? (attr(tog, 'aria-label') || attr(tog, 'title')) : '';
    // Lesung 00:22: offen heißt der Knopf 'Collapse panel' (zu: 'Open panel'), der Manager-Knopf 'Close account manager' / 'Open account manager'
    var ZU_RX = /open|öffnen|oeffnen|einblenden|show|expand|aufklappen|ausklappen|maximi/i, OFFEN_RX = /close|schlie|ausblenden|hide|minim|collapse|einklappen|zuklappen/i;
    var panel = tog ? (OFFEN_RX.test(togA) ? 'offen' : ZU_RX.test(togA) ? 'zu' : null) : null;
    var mgrA = mgr.el ? attr(mgr.el, 'aria-label') : '';
    if (!panel && mgrA) panel = /^(close|schlie)/i.test(mgrA) ? 'offen' : /^(open|öffnen|oeffnen)/i.test(mgrA) ? 'zu' : null;
    if (!panel) panel = tog || mgr.el ? 'unklar' : null;
    var schalter = s.el ? kurz(s.el, { quelle: s.quelle }) : null;
    // Lesung 00:22: textContent las 'PAAPEX0000000000009USDPAAPEX0000000000009USD' (versteckter Doppel-Text) — entdoppeln, Nummer extra
    // 0.8.3 (19.10.2026): txtK statt txt — Kennung, Balance und Währung stehen seit dem TradingView-Update in eigenen spans
    var aktivText = s.el ? entdoppeln(txtK(s.el)).slice(0, 60) : '';
    // Gekürzte Kennung („FTDFYSLX1507984146…", 20-stellige Tradeify-Namen, Befund Chris 19.10.2026): trägt der Umschalter oder ein
    // Kind die volle Nummer in title/aria-label, gilt die — sonst bleibt das „…" im Text stehen, der Bot wertet es dann nie als Beleg.
    if (s.el && /…|\.\.\./.test(aktivText)) {
      var vollNr = null;
      [s.el].concat(alle('*', s.el)).some(function (e) {
        var a = attr(e, 'title') + ' ' + attr(e, 'aria-label'), mm = kontoNrAus(a);
        if (mm && !/…|\.\.\./.test(a)) { vollNr = mm[0]; return true; }
        return false;
      });
      if (vollNr) aktivText = (vollNr + ' ' + aktivText.replace(/^\S+/, '')).replace(/\s+/g, ' ').trim().slice(0, 60);
    }
    var kontonrM = kontoNrAus(aktivText);
    eintraege.forEach(function (e) { e.text = entdoppeln(e.text); });
    // aktiv-Abgleich nur über die KONTONUMMER (0.8.3): mit der Balance im Umschalter-Text fand sich der Text nie in einer Zeile wieder
    var n2 = (kontonrM ? kontonrM[0] : aktivText).replace(/[^a-z0-9]/gi, '').toUpperCase();
    eintraege.forEach(function (e) {
      var m1 = kontoNrAus(String(e.text || '')), n1 = (m1 ? m1[0] : String(e.text || '')).replace(/[^a-z0-9]/gi, '').toUpperCase();
      e.aktiv = e['aria-selected'] === 'true' || e['aria-checked'] === 'true' || (!!n1 && !!n2 && (n1.indexOf(n2) >= 0 || n2.indexOf(n1) >= 0));
    });
    if (schalter) schalter.text = entdoppeln(schalter.text);
    // offen = mindestens zwei Zeilen oder eine, die nicht das aktive Konto ist (nur die aktive Nummer irgendwo reicht nicht).
    // Eine einzelne Zeile OHNE gefundenen Umschalter ist fast sicher der Umschalter selbst (Regression 30.09.2026) → nicht offen.
    var offenListe = eintraege.length >= 2 || (eintraege.length === 1 && !!s.el && !eintraege[0].aktiv);
    // Panel-Lage aus dem Maximieren-Knopf (Inventar 30.09.2026: maximiert heißt er 'Restore panel', sonst 'Maximize panel')
    var mx = document.querySelector('#footer-chart-panel [data-name="toggle-maximize-button"], [data-name="toggle-maximize-button"]');
    var mxA = mx ? (attr(mx, 'aria-label') || attr(mx, 'title')) : '';
    var lage = !mx ? null : /restore|wiederherst/i.test(mxA) ? 'maximiert' : /maxim/i.test(mxA) ? 'normal' : null;
    // EIN-KONTO-LOGIN (0.8.6, 27.10.2026): mit mehreren Konten trägt der Umschalter rechts den Aufklapp-Pfeil ⌄ als Symbol im Knopf
    // (Inventar 27.10.: pc-c19p2l span[role=img] [339,527,18,18], pc-pmqd8g [328,654,18,18]); hat der Tradovate-Login nur EIN Konto,
    // zeigt TradingView nur Kennung + Balance ohne Pfeil (pc-2zc2we [76,741,281,34], kein Symbol). ein_konto = Umschalter ohne
    // sichtbares svg/[role=img] — nur ein Hinweis; order_bot zählt ihn erst, wenn auch der Klick keine Liste öffnet.
    var pfeil = s.el ? alle('svg,[role="img"]', s.el).some(sichtbar) : null;
    if (schalter) schalter.pfeil = pfeil;
    return { schalter: schalter, aktiv: aktivText, ein_konto: s.el ? !pfeil : null, kontonr: kontonrM ? kontonrM[0] : null, gruppen: gruppen, liste_offen: offenListe, eintraege: eintraege, treffer: treffer, notiz: s.notiz,
             broker: mgr.el ? txt(mgr.el).slice(0, 30) : (leiste ? txt(leiste).slice(0, 30) : ''), manager_knopf: mgr.el ? kurz(mgr.el) : null,
             panel: panel, panel_knopf: tog && sichtbar(tog) ? kurz(tog) : null, panel_lage: lage, liste_voll: !!(offenListe && voll),
             liste_kurz: !!(offenListe && kurzOk), liste_voll_grund: offenListe && !voll ? String(vollGrund || '').slice(0, 80) : '',
             hinweis: (!s.el && !treffer.length && panel === 'zu') ? 'Broker-Panel zu — Kontonummer nicht sichtbar (panel_knopf öffnet es)' : null };
  }


  // ── Zahlen DE/EN (wie zahlAusText im Reader / tv_zahl_lesen im Bot) ─────────
  function zahl(t) {
    var z = String(t == null ? '' : t).replace(/−/g, '-').replace(/[^\d.,\-]/g, '');
    if (!/\d/.test(z)) return null;
    if (z.indexOf(',') >= 0 && z.indexOf('.') >= 0) {
      var dez = z.lastIndexOf(',') > z.lastIndexOf('.') ? ',' : '.';
      z = z.split(dez === ',' ? '.' : ',').join('').replace(dez, '.');
    } else if (/^-?\d{1,3}([.,]\d{3})+$/.test(z)) z = z.replace(/[.,]/g, '');
    else z = z.replace(',', '.');
    var n = Number(z);
    return isFinite(n) ? n : null;
  }
  function seiteNorm(t) {
    var u = String(t || '').trim().toLowerCase();
    if (/^(buy|kauf|long)/.test(u)) return 'buy';
    if (/^(sell|verkauf|short)/.test(u)) return 'sell';
    return null;
  }

  // ── Tabellen: Positionen + Orders (td[data-label], Spaltennamen wie im Reader) ─
  var SP = {
    symbol: ['Symbol'], seite: ['Seite', 'Side'], menge: ['Menge', 'Anz.', 'Anzahl', 'Qty', 'Quantity'],
    avg: ['Durchschn. Ausführungspreis', 'Durchschnittlicher Erfüllungspreis', 'Ø Ausführungspreis', 'Avg Fill Price', 'Avg. Fill Price'],
    pnl: ['Unrealisierter G&V', 'Profit', 'Unrealized P&L', 'P&L', 'G&V'],
    typ: ['Typ', 'Type', 'Auftragsart', 'Order Type'], status: ['Status'],
    preis: ['Limitpreis', 'Limit-Preis', 'Limit Price', 'Preis', 'Price', 'Stopp-Preis', 'Stop Price'],
    id: ['Order-ID', 'Order ID', 'Auftrags-ID', 'Auftragsnummer', 'Order Id']
  };
  function sp(z, namen) { for (var i = 0; i < namen.length; i++) { var v = z[namen[i]]; if (v != null && String(v).trim() !== '') return String(v).trim(); } return null; }
  var RX_ZU = /close|schlie(ß|ss)en|flatten|glattstellen|cancel|stornieren|abbrechen|^[×✕✖]$/i;
  function zeilenKnopf(tr, rx) {
    var k = alle('button,[role="button"],[data-name],[aria-label],[title]', tr).filter(function (e) {
      return rx.test(attr(e, 'aria-label') + ' ' + attr(e, 'title') + ' ' + attr(e, 'data-name') + ' ' + txt(e));
    });
    k = k.filter(function (e) { return !k.some(function (f) { return f !== e && e.contains(f); }); });
    var sicht = k.filter(sichtbar);
    return sicht.length === 1 ? kurz(sicht[0]) : sicht.length ? { mehrdeutig: sicht.length } : (k.length ? { versteckt: k.length } : null);
  }
  function tabellen() {
    var zeilen = [];
    var map = new Map();
    alle('td[data-label]').forEach(function (td) {
      var tr = td.closest('tr'); if (!tr) return;
      if (!map.has(tr)) { map.set(tr, {}); zeilen.push(tr); }
      map.get(tr)[attr(td, 'data-label')] = txt(td);
    });
    var pos = [], ord = [];
    zeilen.forEach(function (tr) {
      var z = map.get(tr), symbol = sp(z, SP.symbol);
      if (!symbol) return;
      var istOrder = !!(sp(z, SP.status) || sp(z, SP.id) || (sp(z, SP.typ) && !sp(z, SP.pnl)));
      // Unsichtbare Zeile (Panel zu) = womöglich VERALTET: Lesung 00:17 zeigte versteckt Avg 30556.75, der echte Fill war 30543.75
      var sb = sichtbar(tr);
      var basis = { symbol: symbol, seite: seiteNorm(sp(z, SP.seite)), menge: zahl(sp(z, SP.menge)), zeile_rect: sb ? rect(tr) : null,
                    sichtbar: sb, veraltet_moeglich: !sb, spalten: z };
      if (istOrder) {
        basis.typ = sp(z, SP.typ); basis.preis = zahl(sp(z, SP.preis)); basis.status = sp(z, SP.status);
        basis.cancel = zeilenKnopf(tr, /cancel|stornieren|abbrechen|^[×✕✖]$/i);
        ord.push(basis);
      } else {
        basis.avg = zahl(sp(z, SP.avg)); basis.pl_text = sp(z, SP.pnl);
        basis.close = zeilenKnopf(tr, RX_ZU);
        pos.push(basis);
      }
    });
    // „keine Position" vs „nicht lesbar" (T3 29.09.2026): ist ein Tabellenkopf der Art überhaupt sichtbar?
    var koepfe = alle('th,[role="columnheader"]').filter(sichtbar).map(function (h) { return txt(h); });
    function kopfHat(namen) { return koepfe.some(function (k) { return namen.some(function (n) { return k.indexOf(n) === 0; }); }); }
    var posSicht = pos.some(function (z) { return z.sichtbar; }) || kopfHat(SP.avg.concat(['Unrealized', 'Unrealisiert', 'Avg']));
    var ordSicht = ord.some(function (z) { return z.sichtbar; }) || kopfHat(SP.status.concat(SP.id, ['Limit Price', 'Limitpreis', 'Stop Price']));
    return { positionen: pos.slice(0, 20), orders: ord.slice(0, 20), positionen_sichtbar: posSicht, orders_sichtbar: ordSicht };
  }

  // ── Konto-Zusammenfassung (Label → Wert im Account Manager; Reader liesZusammenfassung) ─
  var RX_WERT = /^\(?\s*[+\-−–]?\s*(?:[$€£]|USD|EUR|GBP|CHF)?\s*[+\-−–]?\d[\d.,\s ']*\s*(?:%|USD|EUR|GBP|CHF|\$|€|£)?\s*\)?$/;
  function istWert(t) { return t.length >= 1 && t.length <= 24 && /\d/.test(t) && RX_WERT.test(t); }
  function istLabel(t) { return t.length >= 2 && t.length <= 40 && /[A-Za-zÄÖÜäöüß]/.test(t) && !/\d{4,}/.test(t); }
  function geldZahl(t) {
    var s0 = String(t || '').trim(), neg = /^\(.*\)$/.test(s0) || /^[\-−–]/.test(s0.replace(/^[\s($€£A-Z]+/, ''));
    var n = zahl(s0.replace(/[()]/g, ''));
    return n == null ? null : (neg && n > 0 ? -n : n);
  }
  function zusammenfassung() {
    var paare = {}, n = 0;
    function setze(l, v) { l = String(l || '').replace(/[:\s]+$/, '').trim(); v = String(v || '').trim(); if (!l || !v || paare[l] !== undefined || n >= 40) return; paare[l] = v; n++; }
    var zmap = new Map();
    alle('td[data-label]').forEach(function (td) { var tr = td.closest('tr'); if (!tr) return; if (!zmap.has(tr)) zmap.set(tr, []); zmap.get(tr).push([attr(td, 'data-label'), txt(td)]); });
    zmap.forEach(function (zellen) {
      if (zellen.some(function (c) { return SP.symbol.indexOf(c[0]) >= 0 || SP.seite.indexOf(c[0]) >= 0; })) return;
      zellen.forEach(function (c) { if (istLabel(c[0]) && istWert(c[1])) setze(c[0], c[1]); });
    });
    // Panel zu: dann nur die Fußleiste (#footer-chart-panel) — stehen dort Balance/Equity, kommen sie mit, sonst null (T3 29.09.2026)
    var wurzel = document.querySelector('[data-name="account-manager"],[data-name^="account-manager"],[class*="accountManager"]') || document.getElementById('footer-chart-panel');
    if (wurzel) {
      var w = wurzel, st = 0;
      while (w.parentElement && w !== document.body && st < 12) { var r = w.getBoundingClientRect(); if (r.height >= 120 && r.width >= window.innerWidth * 0.4) break; w = w.parentElement; st++; }
      alle('*', w).slice(0, 6000).forEach(function (el) {
        if (n >= 40 || el.children.length || el.closest('table,script,style,input,textarea')) return;
        var t = txt(el); if (!t || t.length > 70) return;
        var m = t.match(/^([^:\d]{2,40}):\s*(.+)$/);
        if (m && istLabel(m[1].trim()) && istWert(m[2].trim())) { setze(m[1], m[2]); return; }
        if (!istLabel(t)) return;
        var p = el.parentElement, kand = [el.nextElementSibling, el.previousElementSibling];
        if (p) { for (var i = 0; i < p.children.length; i++) if (p.children[i] !== el && kand.indexOf(p.children[i]) < 0) kand.push(p.children[i]); kand.push(p.nextElementSibling, p.previousElementSibling); }
        for (var j = 0; j < kand.length; j++) { var k = kand[j]; if (!k || k === el) continue; var v = txt(k); if (!v || v.length > 40) continue; if (istWert(v)) { setze(t, v); break; } if (istLabel(v) && k.parentElement === p) break; }
      });
    }
    if (!n) return null;
    // Welcher Reiter des Account Managers ist aktiv (T3 29.09.2026): 'Total P/L' (= heute) steht NUR im Reiter #summary; im Reiter
    // #positions zeigt die Kopfzeile nur Account Balance · Equity · Profit (Profit = offene Positionen, NICHT heute)
    var reiter = null;
    try { var rt = document.querySelector('#id_account-manager-tabs [role="tab"][aria-selected="true"]'); reiter = rt ? (rt.id || txt(rt)) : null; } catch (_) {}
    function nimm(rx, nicht) { for (var l in paare) { if (rx.test(l) && !(nicht && nicht.test(l))) return { label: l, text: paare[l], wert: geldZahl(paare[l]) }; } return null; }
    var UNREAL = /unreal|nicht\s*real|offen|open/i;
    // Tradovate 'Account summary' (Lesung 00:22:50): Account Balance · Equity · Net Liq · Open P/L · Total P/L · Profit · Margins.
    // Finn: 'Total P/L' ist das P&L von heute (ein Trade pro Tag) → today_pnl; 'Open P/L' = unrealisiert; 'Profit' eigenes Feld.
    return { balance: nimm(/^(account\s*)?balance$|kontostand|saldo|guthaben|^balance/i) || nimm(/^(usd|eur|gbp|chf|aud|cad|jpy)$/i),   // 0.8.4: Währungs-Paar aus dem Umschalter
             equity: nimm(/equity|eigenkapital|net\s*liq|netto-?liquid/i),
             realisiert: nimm(/realized|realisiert/i, UNREAL), unrealisiert: nimm(/unrealized|unrealisiert|nicht\s*realisiert|open\s*p/i),
             today_pnl: nimm(/today|heutig|tages|^total\s*p\/?l|gesamt\s*g(&|u)v/i, UNREAL), profit: nimm(/^profit$|^gewinn$/i),
             net_liq: nimm(/net\s*liq|netto-?liquid/i), reiter: reiter, texte: paare };
  }

  // ── Symbolsuche (Kopfleiste + Such-Dialog) ─────────────────────────────────
  function symbolsuche() {
    var k = suche([{ q: 'id:header-toolbar-symbol-search', sel: '#header-toolbar-symbol-search' }, { q: 'aria:Symbol', sel: 'button[aria-label^="Symbol"]' }]);
    var dlg = document.querySelector('[data-name="symbol-search-items-dialog"]');
    var f = suche([{ q: 'data-role:search', sel: 'input[data-role="search"]' }, { q: 'dialog>input', sel: '[data-name="symbol-search-items-dialog"] input' },
                   { q: 'aria/placeholder:Suche', sel: 'input[aria-label*="uch"], input[placeholder*="uch"], input[aria-label*="earch"], input[placeholder*="earch"]' }]);
    var treffer = [];
    if (dlg && sichtbar(dlg)) {
      var gesehen = [];
      alle('*', dlg).forEach(function (e) {
        if (treffer.length >= 20 || e.children.length || !sichtbar(e)) return;
        var t = txt(e);
        if (!/^[A-Z][A-Z0-9!.]{1,11}$/.test(t)) return;          // Symbol-artiger Text (MNQZ2026, NQ1!, MNQ)
        var zeile = e.closest('[role="row"],[role="option"],[data-role="list-item"],a,[tabindex]') || e.parentElement;
        if (!zeile || gesehen.indexOf(zeile) >= 0) return;
        gesehen.push(zeile);
        treffer.push({ symbol: t, text: txt(zeile).slice(0, 80), rect: rect(zeile) });
      });
    }
    var leg = suche([{ q: 'aria:Change symbol', sel: 'button[aria-label]', text: /change symbol|symbol (ä|ae)ndern/i }]);
    // Watchlist rechts (Aufnahme 00:52: Finn wechselte NQ↔MNQ per Klick in [data-name=symbol-list-wrap] / [data-name=tree], Zeile ~80×27)
    var watch = [], watchAttr = [], wlGelesen = [];
    var RX_WL_SYM = /^[A-Z][A-Z0-9]{0,5}([FGHJKMNQUVXZ]\d{2,4}|\d!)$/;
    var wl = document.querySelector('[data-name="symbol-list-wrap"]') || document.querySelector('[data-name="tree"]');
    if (wl && sichtbar(wl)) {
      var gs = [];
      // 0.9.1 (FM1, Prüfer-Stopp 9204c82e S1): ERST der Text-Weg wie bisher — breite Listen bitgleich (die 150-px-Abfrage bricht vor zwei() ab). Neu nur
      // der Stopp vor einem Container mit zwei VERSCHIEDENEN Symbolen (schmale Zeilen < 150 px kletterten bis in die Liste, die zweite Zeile fiel weg).
      var zwei = function (el) {
        var m = txt(el).match(/[A-Z][A-Z0-9]{0,5}(?:[FGHJKMNQUVXZ]\d{2,4}|\d!)/g) || [], u = [];
        m.forEach(function (x) { if (u.indexOf(x) < 0) u.push(x); }); return u.length >= 2;
      };
      alle('*', wl).forEach(function (e) {
        if (watch.length >= 30 || e.children.length || !sichtbar(e)) return;
        var t = txt(e); if (!RX_WL_SYM.test(t)) return;
        var z = e, i = 0;
        while (z.parentElement && z.parentElement !== wl && i < 5) {
          var rr = z.getBoundingClientRect(); if (rr.width >= 150 && rr.height >= 18 && rr.height <= 44) break;
          if (zwei(z.parentElement)) break;   // 0.9.1: nie in einen Container mit zwei Symbolen klettern (schmale Zeilen)
          z = z.parentElement; i++;
        }
        if (gs.indexOf(z) >= 0) return; gs.push(z);
        watch.push({ symbol: t, rect: rect(z), text_rect: rect(e) });
      });
      // 0.9.1: Attribut-Weg GETRENNT (watchlist_attr) — der Bot nimmt ihn nur, wenn der Text-Weg für die Plan-Wurzel 0 Zeilen hat. Äußerstes Element
      // mit data-symbol-short/-full in Zeilenhöhe 18–44 px.
      alle('[data-symbol-short],[data-symbol-full]', wl).forEach(function (e) {
        if (watchAttr.length >= 30 || !sichtbar(e)) return;
        var vor = e.parentElement && e.parentElement.closest ? e.parentElement.closest('[data-symbol-short],[data-symbol-full]') : null;
        if (vor && wl.contains(vor)) return;
        var voll = String(e.getAttribute('data-symbol-full') || ''), kz = String(e.getAttribute('data-symbol-short') || '');
        var s = (kz || voll.split(':').pop() || '').toUpperCase().replace(/\s+/g, '');
        if (!RX_WL_SYM.test(s)) return;
        var ra = e.getBoundingClientRect(); if (ra.height < 18 || ra.height > 44 || ra.width < 20) return;
        watchAttr.push({ symbol: s, rect: rect(e), text_rect: rect(e), quelle: 'attr', voll: voll.slice(0, 40) });
      });
      alle('*', wl).forEach(function (e) {   // 0.9.1: rohe Texte für die Meldung (was stand da?) — nur kurze, großgeschriebene Blätter
        if (wlGelesen.length >= 12 || e.children.length || !sichtbar(e)) return;
        var t = txt(e); if (t && t.length <= 16 && /^[A-Z][A-Z0-9!.:_\u2026-]*$/.test(t)) wlGelesen.push(t);
      });
    }
    return { knopf: k.el ? kurz(k.el, { quelle: k.quelle }) : null, legende: leg.el ? kurz(leg.el) : null, watchlist: watch, watchlist_attr: watchAttr, watchlist_gelesen: wlGelesen, dialog: dlg && sichtbar(dlg) ? { rect: rect(dlg), x: xIn(dlg) } : null,
             feld: f.el ? kurz(f.el, { quelle: f.quelle }) : null, treffer: treffer, notiz: k.notiz.concat(f.notiz) };
  }

  // ── Order-Meldungen aus Toast-Texten (EN + DE, Regeln wie tv_meldung_preise im Bot) ─
  var RX_M_TP = /take[\s-]*profit|gewinnmitnahme/i, RX_M_SL = /stop[\s-]*loss|verlustbegrenzung|stop[\s-]*order/i;
  var RX_M_FILL = /executed|filled|position opened|ausgef(ü|ue)hrt|gef(ü|ue)llt/i;
  // Status aus dem Titel (Aufnahme 00:52: Close position → „Take Profit/Stop Loss order CANCELLED … Buy 1 at …" — das sind die
  // stornierten Bracket-Beine eines Shorts, keine neuen TP/SL; ohne Status sah das wie ein falsch zugeordnetes TP/SL aus)
  var RX_M_STORNO = /cancel+ed|canceled|storniert|abgebrochen|gel(ö|oe)scht/i, RX_M_ABGELEHNT = /reject|abgelehnt/i;
  var RX_M_GEAENDERT = /modified|ge(ä|ae)ndert/i, RX_M_PLATZIERT = /placed|platziert|submitted|aufgegeben/i;
  var RX_M_TITEL = /\border\b|auftrag|position opened|marktorder|limitorder|stop-?order/i;
  var RX_D_EN = /\b(buy|sell|kauf(?:en)?|verkauf(?:en)?)\s+([\d.,]+)\s*(?:@|\bat\b|\bzu\b|\bbei\b)\s*(\d[\d.,]*)/i;
  var RX_D_DE = /(?:(?:^|\s)(\d+)\s+)?\b(?:zu|bei|@)\s*(\d[\d.,]*)\s+(verkaufen|kaufen|verkauf|kauf)\b/i;
  function meldungenAus(texte) {
    var out = [], art = null, status = null;
    for (var i = 0; i < texte.length; i++) {
      var t = texte[i].text, r = texte[i].rect;
      // Jeder Titel setzt Art UND Status neu — die Preis-Zeile darunter gehört zu genau diesem Toast
      if (RX_M_TITEL.test(t) || RX_M_TP.test(t) || RX_M_SL.test(t)) {
        art = RX_M_TP.test(t) ? 'tp' : RX_M_SL.test(t) ? 'sl' : RX_M_FILL.test(t) ? 'fill' : 'order';
        status = RX_M_STORNO.test(t) ? 'storniert' : RX_M_ABGELEHNT.test(t) ? 'abgelehnt' : RX_M_FILL.test(t) ? 'ausgefuehrt'
               : RX_M_GEAENDERT.test(t) ? 'geaendert' : RX_M_PLATZIERT.test(t) ? 'platziert' : null;
        if (status === 'ausgefuehrt' && art !== 'fill') art = 'fill';
      }
      var m = t.match(RX_D_EN), seite = null, menge = null, preis = null;
      if (!m && i + 1 < texte.length && /^(buy|sell|kauf(en)?|verkauf(en)?)\s+[\d.,]+$/i.test(t) && /^(@|at|zu|bei)\s*\d/i.test(texte[i + 1].text)) {
        m = (t + ' ' + texte[i + 1].text).match(RX_D_EN); if (m) i++;               // 'Buy 4' + 'at 30,594.25' als zwei Knoten
      }
      if (m) { seite = seiteNorm(m[1]); menge = zahl(m[2]); preis = zahl(m[3]); }
      else { var d = t.match(RX_D_DE); if (d) { seite = /^verkauf/i.test(d[3]) ? 'sell' : 'buy'; menge = d[1] ? zahl(d[1]) : null; preis = zahl(d[2]); } }
      // aktiv = zählt als laufendes TP/SL bzw. echter Fill; stornierte/abgelehnte Meldungen bleiben zur Nachvollziehbarkeit stehen
      if (preis != null && preis > 0) out.push({ art: art, status: status, aktiv: status !== 'storniert' && status !== 'abgelehnt',
                                                seite: seite, menge: menge, preis: preis, text: t.slice(0, 80), rect: r });
    }
    return out;
  }


  /* ── AUFNAHME-MODUS (29.09.2026, Finns Idee): Finn klickt den Order-Ablauf im Puls-Chrome einmal selbst bis VOR den Kauf-Knopf,
   * jede Aktion wird mit Ziel + 3 Vorfahren + Zone mitgeschrieben — daraus werden die Signaturen gebaut. Capture-Listener auf
   * document (sehen jedes Ereignis zuerst, ändern nichts: kein preventDefault, kein stopPropagation). Zustand in
   * window.__prophosAufnahme, damit ein erneutes Evaluate derselben Datei die Listener weder doppelt setzt noch verliert.
   * Datenschutz: Passwort-/Kreditkartenfelder nie mit Wert, von der Tastatur nur Enter/Tab/Esc (kein Mitschnitt von Tipperei). */
  var AUFNAHME_MAX = 300;
  var AUFNAHME_TYPEN = ['pointerdown', 'mousedown', 'click', 'input', 'change', 'keydown', 'focusin'];
  function zoneVon(e) {
    try {
      if (e.closest('[data-name="order-panel"]')) return 'ticket';
      if (e.closest('[role="dialog"],[role="alertdialog"],[data-dialog-name]')) return 'dialog';
      if (e.closest('[data-name^="toast-group-"],[class*="toastGroup-"]')) return 'toast';
      if (e.closest('[role="listbox"],[role="menu"],[data-name="menu-inner"],[data-name="popup-menu-container"]')) return 'menu';
      if (e.closest('[data-name*="account"],#footer-chart-panel,[class*="accountManager"]')) return 'konto';
      if (e.closest('table,[role="table"],[role="grid"]')) return 'tabelle';
      var r = e.getBoundingClientRect();
      return r.top < 70 ? 'kopf' : r.left > window.innerWidth * 0.6 ? 'rechts' : r.top > window.innerHeight * 0.6 ? 'unten' : 'mitte';
    } catch (_) { return '?'; }
  }
  function geheim(el) {
    try {
      var t = String(el.type || '').toLowerCase(), ac = attr(el, 'autocomplete').toLowerCase();
      if (t === 'password' || /password|cc-|one-time-code/.test(ac) || /passw|kennwort|pin\b|cvc|cvv/i.test(attr(el, 'name') + ' ' + attr(el, 'aria-label') + ' ' + attr(el, 'placeholder'))) return true;
      // Login-Formulare/-Dialoge (Tradovate/TradingView-Anmeldung, T3 29.09.2026): JEDES Feld dort verborgen, auch Benutzername
      var f = el.closest('form'); if (f && f.querySelector('input[type="password"]')) return true;
      var d = el.closest('[role="dialog"],[role="alertdialog"],[data-dialog-name],[aria-modal="true"]');
      if (d && (d.querySelector('input[type="password"]') || /sign\s*in|log\s*in|anmeld|einloggen|login|passwort|password/i.test(txt(d).slice(0, 300)))) return true;
      return false;
    } catch (_) { return true; }
  }
  function aufnahmeKnoten(el) {
    if (!el || !el.tagName) return null;
    var o = { tag: el.tagName.toLowerCase(), dn: attr(el, 'data-name'), role: attr(el, 'role'), aria: attr(el, 'aria-label'), id: el.id || '',
              text: txt(el).slice(0, 60), rect: el.getBoundingClientRect ? rect(el) : null };
    if (typeof el.value === 'string') o.wert = geheim(el) ? '[verborgen]' : el.value.slice(0, 60);
    var zust = ['aria-expanded', 'aria-selected', 'aria-checked', 'aria-pressed', 'data-dialog-name', 'title', 'placeholder', 'type'];
    for (var i = 0; i < zust.length; i++) { var v = attr(el, zust[i]); if (v !== '') o[zust[i]] = v.slice(0, 60); }
    if (el.type === 'checkbox' || el.type === 'radio') o.checked = !!el.checked;
    return o;
  }
  // Tab-Kennung (sessionStorage): zeigt beim Stopp, ob Start und Stopp im selben Tab liefen (Aufnahme 00:36: 0 Ereignisse, Tab 'hidden')
  function tabId() {
    try { var id = sessionStorage.getItem('prophos_augen_tab'); if (!id) { id = 'a' + Date.now().toString(36) + Math.random().toString(36).slice(2, 7); sessionStorage.setItem('prophos_augen_tab', id); } return id; }
    catch (_) { return window.__prophosAugenTab || (window.__prophosAugenTab = 'w' + Math.random().toString(36).slice(2, 9)); }
  }
  function fokus() { try { return document.hasFocus(); } catch (_) { return null; } }
  function aufnahmeEintrag(ev) {
    var A = window.__prophosAufnahme; if (!A || !A.an) return;
    try {
      var typ = ev.type;
      A.roh = (A.roh || 0) + 1;                       // JEDES Ereignis vor den Filtern — 0 heißt: in diesem Tab kam gar nichts an
      if (typ === 'visibilitychange') { if (A.liste.length < AUFNAHME_MAX) A.liste.push({ n: A.liste.length + 1, t: Date.now() - A.t0, typ: 'sichtbarkeit', zone: '-', ziel: null, vorfahren: [], maus: null, wert: document.visibilityState }); return; }
      // mousedown nur, wenn kein pointerdown auf dasselbe Ziel direkt davor (sonst jeder Klick doppelt)
      if (typ === 'mousedown' && A.letztPd && A.letztPd.el === ev.target && Date.now() - A.letztPd.t < 150) return;
      if (typ === 'pointerdown') A.letztPd = { el: ev.target, t: Date.now() };
      if (typ === 'keydown' && !/^(Enter|Tab|Escape)$/.test(ev.key)) return;
      var ziel = ev.target && ev.target.nodeType === 1 ? ev.target : (ev.target && ev.target.parentElement);
      if (!ziel || eigen(ziel)) return;
      // input: pro Feld nur der letzte Stand (sonst 300 Einträge nach ein paar Tastendrücken)
      if (typ === 'input' && A.liste.length) {
        var letzt = A.liste[A.liste.length - 1];
        if (letzt.typ === 'input' && letzt._el === ziel) { letzt.wert = geheim(ziel) ? '[verborgen]' : String(ziel.value || '').slice(0, 60); letzt.t_ende = Date.now() - A.t0; return; }
      }
      if (A.liste.length >= AUFNAHME_MAX) { A.voll = true; return; }
      var vorfahren = [], p = ziel.parentElement;
      for (var i = 0; i < 3 && p && p !== document.body; i++) { vorfahren.push(aufnahmeKnoten(p)); p = p.parentElement; }
      var e = { n: A.liste.length + 1, t: Date.now() - A.t0, typ: typ, zone: zoneVon(ziel), ziel: aufnahmeKnoten(ziel), vorfahren: vorfahren,
                maus: (typeof ev.clientX === 'number' && typ !== 'keydown') ? [Math.round(ev.clientX), Math.round(ev.clientY)] : null };
      if (typ === 'keydown') e.taste = ev.key;
      if (typ === 'input' || typ === 'change') e.wert = geheim(ziel) ? '[verborgen]' : String(ziel.value == null ? '' : ziel.value).slice(0, 60);
      Object.defineProperty(e, '_el', { value: ziel, enumerable: false });   // nur für das Zusammenfassen, nie im JSON
      A.liste.push(e);
    } catch (_) {}
  }
  /* SELBST-STOPP (29.09.2026, Finn hatte eine Aufnahme offen gelassen): nach max_ms (Standard 10 min) stoppt die Aufnahme selbst —
   * Listener ab, Ergebnis in __prophosAufnahmeLetzte (holt „augen aufnahme senden"), T3s roter Banner/Rahmen weg. Der Timer liegt in
   * window, damit ein erneutes Evaluate ihn weder verdoppelt noch verliert; ein Stopp von Hand räumt ihn ab. */
  var AUFNAHME_MAX_MS = 10 * 60 * 1000;
  function aufnahmeTimerWeg() {
    try { if (window.__prophosAufnahmeTimer) clearTimeout(window.__prophosAufnahmeTimer); } catch (_) {}
    window.__prophosAufnahmeTimer = null;
  }
  function aufnahmeAutoStopp() {
    window.__prophosAufnahmeTimer = null;
    var A = window.__prophosAufnahme; if (!A || !A.an) return;
    var r = aufnahme_stopp();
    try { r.auto_stopp = true; var ms_ = A.max_ms || AUFNAHME_MAX_MS; r.grund = 'zeit_' + (ms_ >= 60000 ? Math.round(ms_ / 60000) + 'min' : Math.round(ms_ / 1000) + 's'); } catch (_) {}
    try { alle('[data-name="prophos-aufnahme"]').forEach(function (e) { e.remove(); }); } catch (_) {}
  }
  function aufnahme_start(opts) {
    opts = opts || {};
    var A = window.__prophosAufnahme;
    if (A && A.an) return { ok: true, laeuft: true, eintraege: A.liste.length, roh: A.roh || 0, tab_id: A.tab_id, seit_ms: Date.now() - A.t0 };
    // WINDOW + capture: sieht jedes Ereignis als Allererstes, noch vor einem stopImmediatePropagation der Seite auf document/window
    A = window.__prophosAufnahme = { an: true, t0: Date.now(), liste: [], voll: false, lst: aufnahmeEintrag, url: location.href, roh: 0,
                                     tab_id: tabId(), sichtbar_start: document.visibilityState, fokus_start: fokus(),
                                     max_ms: (opts.max_ms > 0 && opts.max_ms <= 30 * 60 * 1000) ? opts.max_ms : AUFNAHME_MAX_MS };
    aufnahmeTimerWeg();
    window.__prophosAufnahmeTimer = setTimeout(aufnahmeAutoStopp, A.max_ms);
    AUFNAHME_TYPEN.forEach(function (t) { window.addEventListener(t, A.lst, true); });
    document.addEventListener('visibilitychange', A.lst, true);
    return { ok: true, gestartet: true, t0: A.t0, tab_id: A.tab_id, sichtbar: A.sichtbar_start, fokus: A.fokus_start, url: location.href,
             stopp_um: A.t0 + A.max_ms };
  }
  function aufnahme_stopp() {
    var A = window.__prophosAufnahme;
    aufnahmeTimerWeg();
    if (!A) {
      // schon von selbst gestoppt? Dann liegt das Ergebnis in der Rettungskopie
      var L = window.__prophosAufnahmeLetzte;
      if (L && L.auto_stopp) return L;
      return { ok: true, verloren: true, ereignisse: [], hinweis: 'kein Aufnahme-Puffer (Seite neu geladen oder nie gestartet)' };
    }
    AUFNAHME_TYPEN.forEach(function (t) { try { window.removeEventListener(t, A.lst, true); } catch (_) {} try { document.removeEventListener(t, A.lst, true); } catch (_) {} });
    try { document.removeEventListener('visibilitychange', A.lst, true); } catch (_) {}
    A.an = false;
    var liste = JSON.parse(JSON.stringify(A.liste));   // _el fällt raus (nicht aufzählbar)
    var o = { ok: true, verloren: false, v: VERSION, t0: A.t0, dauer_ms: Date.now() - A.t0, url: A.url, url_jetzt: location.href, voll: A.voll,
              anzahl: liste.length, roh: A.roh || 0, tab_id: A.tab_id, sichtbar_start: A.sichtbar_start, fokus_start: A.fokus_start,
              sichtbar_stopp: document.visibilityState, fokus_stopp: fokus(), geo: geo(), ereignisse: liste };
    window.__prophosAufnahme = null;
    // Rettungskopie (T3 29.09.2026: 119 Ereignisse verloren, weil der Upload scheiterte und der Puffer schon null war) — bleibt bis
    // zur nächsten Aufnahme bzw. bis die Seite neu lädt; aufnahme_letzte() liefert sie für „augen aufnahme senden"
    try { window.__prophosAufnahmeLetzte = o; } catch (_) {}
    return o;
  }
  function aufnahme_letzte() {
    var L = window.__prophosAufnahmeLetzte;
    return L ? L : null;
  }
  function aufnahme_stand() {
    var A = window.__prophosAufnahme;
    return A ? { ok: true, laeuft: !!A.an, eintraege: A.liste.length, roh: A.roh || 0, voll: A.voll, tab_id: A.tab_id, sichtbar: document.visibilityState, fokus: fokus(), seit_ms: Date.now() - A.t0 }
             : { ok: true, laeuft: false, tab_id: tabId() };
  }

  // ── Öffentliche Funktionen ─────────────────────────────────────────────────
  /* Stand für Puls: alles, was er vor und nach einem Klick braucht. opts.kontoTexte = External IDs (Suche als Text). */
  /* VERTRAG MIT T3 (29.09.2026, Route im Augen-Prozess): nur diese Schlüssel kommen durch — v, ts, url, titel, geo, sichtbar,
   * fokus, popups, konto, ticket, kauf_knopf, positionen, orders, toasts, konto_summary (+ fehler). Rechtecke [x, y, w, h] in
   * CSS-Pixeln. positionen/orders/konto_summary bleiben leer bzw. null, bis das Inventar die Selektoren liefert. ≤ ~50 KB. */
  var STAND_MAX = 48000;
  function stand(opts) {
    opts = opts || {};
    LIVE = opts.live === true;   // 0.9.0 (TR1f): nur der Bot im Live-Lauf setzt das
    var fehler = [];
    var g = geo(); g.lang = document.documentElement.lang || '';
    var o = { v: VERSION, ts: Date.now(), url: location.href, titel: document.title, geo: g,
              sichtbar: document.visibilityState, fokus: (function () { try { return document.hasFocus(); } catch (_) { return null; } })(),
              popups: [], konto: null, ticket: null, kauf_knopf: null, positionen: [], orders: [], toasts: null, konto_summary: null };
    try { o.ticket = ticket(); o.kauf_knopf = (o.ticket && o.ticket.senden) || null; } catch (e) { fehler.push('ticket: ' + e); }
    try { o.toasts = toasts(); } catch (e) { fehler.push('toasts: ' + e); }
    try { o.popups = dialoge(); } catch (e) { fehler.push('popups: ' + e); }
    try { o.konto = konto(opts.kontoTexte); } catch (e) { fehler.push('konto: ' + e); }
    // Sichtbarkeit der Tabellen unter konto (Master 29.09.2026: KEINE neuen Top-Schlüssel — die Route in app.py bleibt unverändert,
    // sonst Backend-Neustart auf allen PCs): konto.positionen_sichtbar / konto.orders_sichtbar
    var ps = false, os_ = false;
    try { var tb = tabellen(); o.positionen = tb.positionen; o.orders = tb.orders; ps = tb.positionen_sichtbar; os_ = tb.orders_sichtbar; }
    catch (e) { fehler.push('tabellen: ' + e); }
    if (!o.konto) o.konto = {};
    o.konto.positionen_sichtbar = ps; o.konto.orders_sichtbar = os_;
    try { o.konto_summary = zusammenfassung(); } catch (e) { fehler.push('konto_summary: ' + e); }
    try { if (o.ticket) o.ticket.symbolsuche = symbolsuche(); } catch (e) { fehler.push('symbolsuche: ' + e); }
    try {
      if (o.toasts) {
        var ms = [];
        (o.toasts.gruppen || []).forEach(function (gr) { meldungenAus(gr.texte || []).forEach(function (m) { m.gruppe = gr.gruppe; ms.push(m); }); });
        (o.toasts.log || []).forEach(function (l) { meldungenAus(l.texte && l.texte.length ? l.texte : [{ text: l.text, rect: null }]).forEach(function (m) { m.gruppe = 'log'; ms.push(m); }); });   // 0.8.5: je Textknoten
        // erst_gesehen je Meldung (T3): Merker überlebt mehrfaches Evaluate im selben Tab (globalThis), neu geladen = neu
        var merk = globalThis.__prophosAugenGesehen = globalThis.__prophosAugenGesehen || {};
        var jetzt = Date.now();
        ms.forEach(function (m) { var k = (m.art || '') + '|' + m.seite + '|' + m.menge + '|' + m.preis + '|' + m.text; if (!merk[k]) merk[k] = jetzt; m.erst_gesehen = merk[k]; });
        o.toasts.meldungen = ms.slice(0, 20);
      }
    } catch (e) { fehler.push('meldungen: ' + e); }
    // Größen-Riegel: erst die langen Listen kürzen, nie die Knöpfe/Rechtecke
    try {
      if (JSON.stringify(o).length > STAND_MAX) {
        if (o.konto) { o.konto.treffer = (o.konto.treffer || []).slice(0, 10); o.konto.eintraege = (o.konto.eintraege || []).slice(0, 15); }
        if (o.toasts && o.toasts.gruppen) o.toasts.gruppen.forEach(function (gr) { gr.texte = (gr.texte || []).slice(0, 8); });
        if (o.toasts && o.toasts.log) o.toasts.log = o.toasts.log.slice(0, 3).map(function (l) { if (l && l.texte) l.texte = l.texte.slice(0, 12); return l; });   // 0.8.5: Knoten gekürzt, meldungen sind schon gerechnet
        if (o.ticket && o.ticket.typen) o.ticket.typen = o.ticket.typen.slice(0, 6);
        (o.positionen || []).concat(o.orders || []).forEach(function (z) { delete z.spalten; });
        if (o.konto_summary) delete o.konto_summary.texte;
        if (JSON.stringify(o).length > STAND_MAX) fehler.push('stand über ' + STAND_MAX + ' Zeichen');
      }
    } catch (e) { fehler.push('groesse: ' + e); }
    if (fehler.length) o.fehler = fehler;
    return o;
  }

  /* Inventar (Etappe 0): der relevante DOM EINMAL als JSON — daraus werden die Signaturen für Ticket/Konto/Toasts gebaut.
   * Alles Sichtbare mit data-name / role / aria-label / id / data-dialog-name, dazu Eingaben und Knöpfe, mit Zone. Gekappt. */
  function inventar(opts) {
    opts = opts || {};
    var max = opts.max || 600;
    var zonen = [
      ['ticket', '[data-name="order-panel"]'], ['dialog', '[role="dialog"],[role="alertdialog"],[data-dialog-name]'],
      ['toast', 'section,[data-name^="toast-group-"]'], ['menu', '[role="listbox"],[role="menu"],[data-name="menu-inner"],[data-name="popup-menu-container"]'],
      ['konto', '[data-name*="account"]'], ['tabelle', 'table,[role="table"],[role="grid"]']
    ];
    function zone(e) {
      for (var i = 0; i < zonen.length; i++) { try { var z = e.closest(zonen[i][1]); if (z && (i !== 2 || z.querySelector('[data-name^="toast-group-"]') || /^toast-group-/.test(attr(z, 'data-name')))) return zonen[i][0]; } catch (_) {} }
      var r = e.getBoundingClientRect();
      return r.top < 70 ? 'kopf' : r.left > window.innerWidth * 0.6 ? 'rechts' : r.top > window.innerHeight * 0.6 ? 'unten' : 'mitte';
    }
    var sel = 'button,[role],input,select,textarea,[data-name],[aria-label],[data-dialog-name],[id],th,td[data-label],label';
    var els = alle(sel).filter(sichtbar);
    var liste = [];
    for (var i = 0; i < els.length && liste.length < max; i++) {
      var e = els[i];
      var t = txt(e);
      var dn = attr(e, 'data-name'), ro = attr(e, 'role'), al = attr(e, 'aria-label');
      // Hüllen ohne eigene Merkmale mit viel Text sind Rauschen
      if (!dn && !ro && !al && !e.id && !/^(button|input|select|textarea|th|td|label)$/i.test(e.tagName)) continue;
      if (t.length > 120 && !dn && !ro) continue;
      var z = kurz(e, { zone: zone(e), ddn: attr(e, 'data-dialog-name') || undefined, dlabel: attr(e, 'data-label') || undefined,
                        title: attr(e, 'title') || undefined, ph: attr(e, 'placeholder') || undefined });
      liste.push(z);
    }
    // unsichtbare Kästchen/Schalter (TP/SL-Haken, 29.09.2026) — sichtbar() filtert sie, für die Signaturen brauchen wir sie trotzdem
    var kaestchen = alle('input[type="checkbox"],input[type="radio"],[role="switch"],[role="checkbox"]').slice(0, 60).map(function (e) {
      var r = e.getBoundingClientRect(), st = window.getComputedStyle(e);
      return kurz(e, { zone: zone(e), opacity: st.opacity, display: st.display, sichtbar: sichtbar(e),
                       eltern: e.parentElement ? (e.parentElement.tagName.toLowerCase() + ':' + txt(e.parentElement).slice(0, 30)) : '' });
    });
    var o = { ok: true, art: 'augen_inventar', v: VERSION, kaestchen: kaestchen, ts: Date.now(), url: location.href, titel: document.title,
              lang: document.documentElement.lang || '', sichtbar: document.visibilityState, geo: geo(),
              iframes: alle('iframe').map(function (f) { return { src: String(f.src || '').slice(0, 120), rect: sichtbar(f) ? rect(f) : null }; }),
              shadow: alle('*').filter(function (x) { return !!x.shadowRoot; }).slice(0, 20).map(function (x) { return x.tagName.toLowerCase(); }),
              anzahl: els.length, gekappt: els.length > liste.length, elemente: liste };
    try { o.stand = stand(opts); } catch (e2) { o.stand = { fehler: String(e2) }; }
    return o;
  }

  /* KONTO-LISTE SCROLLEN (0.8.0, 08.10.2026, Auftrag Master für Slave-Terminal 3: Apex-Logins mit vielen Konten — die Liste ist
   * scrollbar, liste_voll sagt nein, der Konto-weg-Beleg (gleicher Apex-User, Ziel 0×) war dort nicht möglich). aktion:
   *   'anfang'  → Scroll-Container der offenen Liste nach oben (scrollTop 0), keine Zeilen
   *   'schritt' → sichtbare Zeilen lesen, DANN einen Schritt weiter scrollen (80 % der Sichthöhe, mindestens 40 px)
   *   'lesen'   → nur lesen, nicht scrollen
   * -> { ok, zeilen:[{text, kontonr, rect, aktiv}], scroll:{vorher, top, hoehe, sicht, ende, bewegt}, grund }
   * ende = beim Lesen stand der Container schon am unteren Rand (vorher + sicht ≥ hoehe − 2). Scrollt NUR den Listen-Container
   * (Vorfahr der ersten Zeile mit overflow auto/scroll und scrollHeight > clientHeight, ≤ 10 Ebenen), klickt nie, tippt nie.
   * Zeilen wie in konto(): role=option/menuitem, sonst kontoZeilen(). Der Bot (order_bot.py _cdp_liste_scrollen) ruft das im
   * Takt mit Pausen, führt die Abschnitte zusammen (Duplikate aus der Überlappung) und schließt die Liste wie heute mit Esc. */
  /* 0.8.9 (23.11.2026, PS1, Auftrag Master nach KA1-F — zwei FTMO-Futures-Konten: virtualisierte Liste, 5 von 6 Konten gerendert, Fehlstart
   * „steht im Dropdown 0x … Container ragt aus dem Fenster"): aktion darf ein Objekt sein. {aktion:'zeige', nr} scrollt den Listen-
   * Container so, dass die Zeile mit GENAU dieser Kontonummer mittig steht (nur scrollTop des Containers, kein scrollIntoView — die Seite
   * selbst bewegt sich nie), und klickt nie; nicht genau einmal gerendert → ok false. Jede gelesene Zeile trägt im_bild: ganz im
   * sichtbaren Teil des Containers UND des Fensters (der Bot klickt nur so eine Zeile, über den normalen Konto-Schritt). */
  function kontoScroll(aktion) {
    if (aktion && typeof aktion === 'object' && 'live' in aktion) LIVE = aktion.live === true;   // 0.9.0 (TR1f)
    try {
      var akt = (aktion && typeof aktion === 'object') ? aktion : { aktion: aktion };
      aktion = akt.aktion;
      var s = kontoSchalter();
      var optEl = alle('[role="listbox"] [role="option"],[role="menu"] [role="menuitem"],[data-name="menu-inner"] [role="option"],[data-name="popup-menu-container"] [role="menuitem"]').filter(sichtbar);
      var els = optEl.length ? optEl : (kontoZeilen(s.el).els || []);
      if (!els.length) return { ok: false, zeilen: [], scroll: null, grund: 'keine Liste' };
      var c = els[0].parentElement, n = 0;
      while (c && c !== document.body && n < 10) {
        var st = window.getComputedStyle(c);
        if (/(auto|scroll)/.test(st.overflowY + ' ' + st.overflow) && c.scrollHeight > c.clientHeight + 2) break;
        c = c.parentElement; n++;
      }
      var ohneC = !c || c === document.body || c === document.documentElement;
      function imBild(r) {
        var H = window.innerHeight, o = 0, u = H;
        if (!ohneC) { var cr = c.getBoundingClientRect(); o = Math.max(0, cr.top); u = Math.min(H, cr.bottom); }
        return r.height > 0 && r.top >= o - 1 && r.bottom <= u + 1;
      }
      function lies() {
        return els.slice(0, 60).map(function (e) {
          var t = entdoppeln(txt(e)), m = kontoNrAus(t);
          return { text: t.slice(0, 60), kontonr: m ? m[0] : '', rect: rect(e), im_bild: imBild(e.getBoundingClientRect()),
                   aktiv: attr(e, 'aria-selected') === 'true' || attr(e, 'aria-checked') === 'true' || null };
        });
      }
      if (ohneC) return { ok: false, zeilen: lies(), scroll: null, grund: 'kein Scroll-Container' };
      var vorher = c.scrollTop, zeilen = (aktion === 'anfang' || aktion === 'zeige') ? [] : lies();
      if (aktion === 'zeige') {
        var ziel = String(akt.nr || '').replace(/[^A-Za-z0-9]/g, '').toUpperCase();
        var treffer = els.filter(function (e) { var m = kontoNrAus(entdoppeln(txt(e))); return !!ziel && !!m && String(m[0]).replace(/[^A-Za-z0-9]/g, '').toUpperCase() === ziel; });
        if (treffer.length !== 1) return { ok: false, zeilen: [], scroll: null, grund: 'Ziel ' + treffer.length + '× gerendert (nicht genau einmal)' };
        // mittig im SICHTBAREN Teil des Containers (Schnitt mit dem Fenster) — ragt er aus dem Fenster (KA1-F), zählt nur, was man sieht
        var zr = treffer[0].getBoundingClientRect(), crz = c.getBoundingClientRect();
        var so = Math.max(0, crz.top), su = Math.min(window.innerHeight, crz.bottom);
        var soll = c.scrollTop + (zr.top - so) - Math.max(0, ((su - so) - zr.height) / 2);
        c.scrollTop = Math.max(0, Math.min(Math.round(soll), Math.max(0, c.scrollHeight - c.clientHeight)));
      }
      else if (aktion === 'anfang') c.scrollTop = 0;
      // 28.10.2026 (Finn: „alles aus Zufall"): Schrittweite je Schritt 55–90 % der Sichthöhe statt immer 80 % — bleibt < 100 %, keine Zeile fällt aus
      else if (aktion === 'schritt') c.scrollTop = Math.min(vorher + Math.max(40, Math.round(c.clientHeight * (0.55 + Math.random() * 0.35))), Math.max(0, c.scrollHeight - c.clientHeight));
      var nach = c.scrollTop, cf = c.getBoundingClientRect();
      // im_fenster (0.8.9, Prüfer 23.11.2026): Container ganz im Fenster — nur dann beweist „ende", dass alle Zeilen gelesen wurden
      return { ok: true, zeilen: zeilen, grund: '',
               scroll: { vorher: Math.round(vorher), top: Math.round(nach), hoehe: c.scrollHeight, sicht: c.clientHeight,
                         ende: vorher + c.clientHeight >= c.scrollHeight - 2, bewegt: Math.round(nach) !== Math.round(vorher),
                         im_fenster: cf.top >= -1 && cf.bottom <= window.innerHeight + 1 } };
    } catch (e) { return { ok: false, zeilen: [], scroll: null, grund: 'konto_scroll: ' + String(e) }; }
  }

  /* MAUS-MITSCHRIFT (0.7.9, 08.10.2026): wo hat die SEITE den Zeiger zuletzt gesehen? Der Bot fährt die echte Windows-Maus hin und
   * beweist :hover — in 4 Senden-Fällen (4 PCs, 04.–06.10.) und 61 Hover-Fehlschlägen seit 01.10. stand der Zeiger laut Windows am
   * Ziel, die Seite wusste es nicht (Werbe-Kachel: „am Punkt 'close ad', Zeiger laut Seite über 'svg'"). Ein Capture-Listener auf
   * mousemove, einmal je Seite (window.__prophosMaus bleibt über ein Nachladen von augen.js erhalten), nur Zahlen, nie DOM-Knoten.
   * -> {x, y, vor_ms, n} in CSS-px; n = 0 = seit dem Laden keine Bewegung gesehen. Wirft nie, klickt nie. */
  function mausMitschrift() {
    try {
      if (!window.__prophosMaus) {
        window.__prophosMaus = { x: null, y: null, t: 0, n: 0 };
        document.addEventListener('mousemove', function (e) {
          var m = window.__prophosMaus; m.x = e.clientX; m.y = e.clientY; m.t = Date.now(); m.n++;
        }, true);
      }
    } catch (_) {}
  }
  function maus() {
    try {
      mausMitschrift();
      var m = window.__prophosMaus || {};
      return { x: m.x == null ? null : Math.round(m.x), y: m.y == null ? null : Math.round(m.y), vor_ms: m.t ? Date.now() - m.t : null, n: m.n || 0 };
    } catch (e) { return { x: null, y: null, vor_ms: null, n: 0, fehler: String(e) }; }
  }
  mausMitschrift();   // beim Laden installieren, damit die erste Fahrt des Laufs schon mitgeschrieben wird

  return { v: VERSION, version: VERSION, stand: stand, inventar: inventar, maus: maus, konto_scroll: kontoScroll,
           aufnahme_start: aufnahme_start, aufnahme_stopp: aufnahme_stopp, aufnahme_stand: aufnahme_stand, aufnahme_letzte: aufnahme_letzte };
})();
// Vertrag T3: globalThis.prophosAugen = { v, stand(), inventar() } — mehrfaches Ausführen setzt es einfach neu (idempotent).
// PROPHOS_AUGEN / augenStand / augenInventar bleiben als Alias.
globalThis.prophosAugen = PROPHOS_AUGEN;
function augenStand(opts) { return PROPHOS_AUGEN.stand(opts); }
function augenInventar(opts) { return PROPHOS_AUGEN.inventar(opts); }
