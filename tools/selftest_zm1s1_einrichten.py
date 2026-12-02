#!/usr/bin/env python3
"""ZM1 Stufe 1 „Einrichten“ (Finn 02.12.2026: „Ich muss am Anfang einmal für jeden einzelnen Kunden den jeweiligen Kontostand bestimmen …“).

Prüft prophos.html mit dem echten Code über jsc:
 (1) zmEinrStatus: vier Schritte je Person (Zahlungsmittel, Anfangsstand, Standard je Firma, Payout-Eingang), fertig-Regel,
     Payout-Schritt „wartet auf Backend“ ohne Spalte payout_eingang (zählt nicht), mit Spalte Pflicht
 (2) zmEinrLeer/zmEinrStaende: nur echte Stände ab Stichtag zählen (nicht aus_start), EUR+USD beide, Wallet unbekannt ≠ leer
 (3) Quelltext: Schreibwege nur über die vorhandenen Routen (…/stand mit Stichtag 01.12.2026, …/firma, …/eintrag aktiv:false bzw. payout_eingang),
     eigene Verdrahtung (kein Sammel-Handler), nur Admin (nicht Haupt-Seite / nur lesen), HTML-Anker
"""
import json
import os
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
html = open(os.path.join(os.path.dirname(HIER), "prophos.html"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
FEHLER = []


def check(ok, text):
    print(("✓ " if ok else "✗ ") + text)
    if not ok:
        FEHLER.append(text)


def stueck(a, b):
    i = html.index(a)
    return html[i:html.index(b, i)]


kern = stueck("    const ZM_STICHTAG = '2026-12-01'", "    window._zmEinrStatus = zmEinrStatus")
js = ("let zmDaten = null; const zmSaldo = z => ({ wert: z._chain }); const zmWallets = z => z._ws || []; const zmWalWert = w => w.v; const zmKonto = z => z._k || null;\n"
      "const S = (b, w, tag) => ({ staende: [{ betrag: b, waehrung: w || 'EUR', stichtag: tag || '2026-12-01' }] });\n" + kern + "\n"
      "const P = (uid, extra) => Object.assign({ user_id: uid, aktiv: true, buchungen: 0 }, extra);\n"
      "const D = (zms, firmen, std) => ({ zahlungsmittel: zms, firmen: firmen || {}, firmen_std: std || {} });\n"
      "const aus = {};\n"
      # u1: alles da, ohne Backend-Spalte → fertig (Payout zählt nicht)
      "zmDaten = D([P('u1', Object.assign({ id: 'a', name: 'Meta Wallet', art: 'wallet', waehrung: 'USDT' }, S(10, 'USDT'))), P('u1', Object.assign({ id: 'b', name: 'Revolut', art: 'konto', waehrung: 'EUR' }, S(0)))],"
      " { u1: ['Lucid Trading', 'Apex Trader'] }, { u1: [{ firma: 'Lucid Trading', zahlungsmittel_id: 'a' }, { firma: 'apex trader', zahlungsmittel_id: 'b' }] });\n"
      "aus.u1 = zmEinrStatus('u1');\n"
      # u2: kein Zahlungsmittel
      "aus.u2 = zmEinrStatus('u2');\n"
      # u3: Stand fehlt bei einem, Firma ohne Standard, Firmen-Standard zeigt auf archiviertes → offen
      "zmDaten = D([P('u3', Object.assign({ id: 'c', name: 'Wallet', art: 'wallet' }, S(5))), P('u3', { id: 'd', name: 'Bank', art: 'konto', stand: { betrag: 900, stichtag: '2026-11-30', aus_start: true } }), P('u3', { id: 'x', name: 'Alt', art: 'konto', aktiv: false })],"
      " { u3: ['Tradeify', 'FTMO'] }, { u3: [{ firma: 'FTMO', zahlungsmittel_id: 'x' }] });\n"
      "aus.u3 = zmEinrStatus('u3');\n"
      # u4: mit Backend-Spalte, Payout-Eingang fehlt bzw. gesetzt
      "zmDaten = D([P('u4', Object.assign({ id: 'e', name: 'K', art: 'konto', waehrung: 'EUR', payout_eingang: false }, S(1))), P('u4', Object.assign({ id: 'f', name: 'W', art: 'wallet', payout_eingang: false }, S(1)))], {}, {});\n"
      "aus.u4 = zmEinrStatus('u4');\n"
      "zmDaten.zahlungsmittel[1].payout_eingang = true; aus.u4w = zmEinrStatus('u4'); zmDaten.zahlungsmittel[1].payout_eingang = false;\n"
      "zmDaten.zahlungsmittel[0].payout_eingang = true; aus.u4b = zmEinrStatus('u4');\n"
      "aus.gut = ['1.234,56', '1,234.56', '1 234,56', \"1'234.56\", '1.234.567,89', '1,234,567.89', '1234,5', '-50', '−50', '–50', '0', '1234', '1234.56', ' 12 € '].map(s => zmEinrZahl(s));\n"
      "aus.mehrdeutig = ['1,000', '1,234', '1.234', '2.500'].map(s => zmEinrZahlPruef(s).grund || null);\n"
      "aus.schlecht = ['1e3', '12,3,4', '1.2.3', '1.23,45', '.5', '5,', '--5', 'abc', '1,2345', '1.234,5678'].map(s => zmEinrZahl(s));\n"
      "aus.zleer = [zmEinrZahl(''), zmEinrZahlPruef('').grund];\n"
      "aus.wallet = [zmEinrZahl('1,2345', true), zmEinrZahl('1.234,5678', true), zmEinrZahl('1,000', true), zmEinrZahlPruef('1,2345').grund];\n"      "const zA = { id: 'aaaa1111', name: 'Revolut', art: 'konto', waehrung: 'EUR', _k: { iban: 'DE00 1234 5678 9012' } }, zB = { id: 'bbbb2222', name: 'Revolut', art: 'konto', waehrung: 'EUR' }, zC = { id: 'c', name: 'Meta', art: 'wallet', waehrung: 'USDT', wallet_adresse: '0xabcdef12' };\n"
      "aus.opt = [zmEinrOptText(zA, [zA, zB, zC]), zmEinrOptText(zB, [zA, zB, zC]), zmEinrOptText(zC, [zA, zB, zC])];\n"
      # Gegenblick: EUR+USD braucht beide Währungen; alter Stand vor dem Stichtag zählt nicht
      "aus.beides = [zmEinrStaende(Object.assign({ waehrung: 'EUR+USD' }, S(5, 'EUR'))).ok, zmEinrStaende({ waehrung: 'EUR+USD', staende: [{ betrag: 1, waehrung: 'USD', stichtag: '2026-12-01' }, { betrag: 2, waehrung: 'EUR', stichtag: '2026-12-01' }] }).ok,"
      " zmEinrStaende(Object.assign({ waehrung: 'EUR' }, S(5, 'EUR', '2026-11-15'))).ok, zmEinrStaende({ waehrung: 'EUR', stand: { betrag: 3, aus_start: true } }).ok];\n"
      "aus.leer = [zmEinrLeer({ art: 'konto', buchungen: 0 }), zmEinrLeer({ art: 'konto', buchungen: 3 }), zmEinrLeer(Object.assign({ art: 'konto' }, S(0))),"
      " zmEinrLeer({ art: 'wallet', _ws: [{ v: 0.3 }] }), zmEinrLeer({ art: 'wallet', _ws: [{ v: 25 }] }), zmEinrLeer({ art: 'wallet', _ws: [{ v: null }] }),"
      " zmEinrLeer({ art: 'wallet', _ws: [] }), zmEinrLeer({ art: 'konto', stand: { betrag: 900, aus_start: true } })];\n"
      "print(JSON.stringify(aus));\n")
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as d:
    d.write(js)
p = subprocess.run([JSC, d.name], capture_output=True, text=True)
os.unlink(d.name)
try:
    e = json.loads(p.stdout.strip().splitlines()[-1])
except Exception:
    e = {}
    print(p.stdout, p.stderr)
ok = lambda s: [x["ok"] for x in s["schritte"]]
check(e.get("u1", {}).get("fertig") is True and ok(e["u1"]) == [True, True, True, None], f"alles da, Payout ohne Backend-Spalte zählt nicht → fertig {e.get('u1')}")
check("wartet auf Backend" in e.get("u1", {}).get("schritte", [{}] * 4)[3].get("text", ""), "Payout-Schritt sagt „wartet auf Backend“")
check(e.get("u2", {}).get("fertig") is False and ok(e["u2"])[:2] == [False, False], "ohne Zahlungsmittel: Schritt 1 und 2 offen")
check(ok(e.get("u3", {"schritte": [{"ok": 0}] * 4})) == [True, False, False, None] and "fehlt bei 1" in e["u3"]["schritte"][1]["text"]
      and "2 Firmen" in e["u3"]["schritte"][2]["text"], f"gedachter Startsaldo (aus_start) zählt nicht als Anfangsstand, Firmen-Standard auf archiviertem zählt nicht → 2 Firmen offen {e.get('u3')}")
check(e.get("beides") == [False, True, False, False], f"EUR+USD braucht beide Stände; Stand vor 01.12. / gedachter Start zählt nicht → {e.get('beides')}")
check(e.get("u4", {}).get("fertig") is False and ok(e["u4"])[3] is False and e.get("u4b", {}).get("fertig") is True, "mit Backend-Spalte: Payout-Eingang Pflicht")
check(ok(e.get("u4w", {"schritte": [{"ok": 0}] * 4}))[3] is False, "Payout-Eingang auf einer Wallet zählt nicht (FI7 wertet nur Konten aus)")
check(e.get("gut") == [1234.56, 1234.56, 1234.56, 1234.56, 1234567.89, 1234567.89, 1234.5, -50, -50, -50, 0, 1234, 1234.56, 12], f"Parser: eindeutige Schreibweisen richtig {e.get('gut')}")
check(e.get("mehrdeutig") == ["Mehrdeutig — bitte 1.234,00 oder 1234 schreiben"] * 4, f"„1,000“ „1,234“ „1.234“ „2.500“ → abgelehnt als mehrdeutig {e.get('mehrdeutig')}")
check(e.get("schlecht") == [None] * 10, f"Unsinn und > 2 Nachkommastellen → abgelehnt {e.get('schlecht')}")
check(e.get("zleer", [0])[0] is None and e.get("zleer")[1] == "leer", "leer = nichts schreiben")
check(e.get("wallet") == [1.23, 1234.57, None, "höchstens 2 Nachkommastellen"], f"Wallet-Zeilen runden auf Cent, mehrdeutig bleibt abgelehnt {e.get('wallet')}")
check(e.get("opt") == ["Revolut · Konto · EUR · …9012", "Revolut · Konto · EUR · …2222", "Meta · Wallet · USDT"], f"Auswahl eindeutig: Name · Art · Währung, bei gleichem Text Kennung {e.get('opt')}")
check(e.get("leer") == [True, False, False, True, False, False, False, True], f"leer = ohne Buchung/echten Stand, Wallet bekannt < 1 $; Bestand unbekannt → nie leer → {e.get('leer')}")

# ── Quelltext ──
r = stueck("    function zmEinrRender(uid){", "    window._zmEinrRender = zmEinrRender")
k = stueck("    $('zm-einr')?.addEventListener('click', async ev => {", "    // FI6: eigene Verdrahtung der Payout-Zeilen")
check("if(!zmDaten || zmFinAn || zmFinRo || !uid){ box.hidden = true" in r and "if(!t || zmFinRo || zmFinAn) return" in k and "if(zmFinRo || zmFinAn) return" in k,
      "nur im Admin, nie auf der Haupt-Seite / nur lesen")
check("const body = { zahlungsmittel_id: zid, betrag: wert, stichtag: ZM_STICHTAG" in k and "zmStandSenden('POST', body" in k and "const ZM_STICHTAG = '2026-12-01'" in html
      and "if(z.waehrung === 'EUR+USD') body.waehrung = w" in k, "Anfangsstand über POST …/stand mit Stichtag 01.12.2026, bei EUR+USD je Währung")
check("placeholder" not in k.split("focusout")[0] and "pr = zmEinrZahlPruef(roh, z.art === 'wallet')" in k and "pr = zmEinrZahlPruef(roh, z?.art === 'wallet')" in k and 'type="text" inputmode="decimal"' in r and "data-zm-einr-chain" in r
      and "${pr.grund}" in k and "zm-feld-fehler" in k and "addEventListener('focusout'" in k and 'type="number"' not in r,
      "gespeichert wird nur ein eingetragener Wert — Chain nur als Knopf, der das Feld füllt")
check("zmEinrLaeuft.has('stand:' + key)" in r and "zmEinrLaeuft.has('firma:' + f)" in r and "zmEinrLaeuft.has('pe')" in r and "async function zmEinrLos(key, fn)" in html and "zmEinrLos(" in k,
      "laufende Aktion bleibt über das Neuzeichnen gesperrt")
check("zmFirmaSetzen(firma, zid)" in k and "zmSenden('PATCH', { id: z.id, aktiv: false }" in k and "zmSenden('PATCH', { id: zid, payout_eingang: true }" in k
      and "zmNeuAuf('')" in k, "Firma, Archivieren, Payout-Eingang, Anlegen über die vorhandenen Wege")
check("1 · Zahlungsmittel von" in r and "2 · Anfangsstand am 01.12.2026" in r and "3 · Womit kauft" in r and "4 · Wo kommen die Payouts" in r
      and r.count('</div>\n        <div class="zm-einr-hilfe">') == 4, "vier Schritte mit klarem Titel und je einem Satz Erklärung")
check('<th>Zahlungsmittel</th><th class="m-weg">Eingetragen (Stand 01.12.)</th><th class="m-weg">Heute</th><th>Anfangsstand 01.12.</th>' in r
      and "gesamt in €" in r and "konten.map(z => " in r and "Wallets stehen hier deshalb nicht zur Wahl" in r and r.count("zmEinrOptText(z, zms)") == 2 and "<th>Firma</th><th>bezahlt mit</th>" in r and "Chain heute: " in r,
      "lesbare Spaltenköpfe, Chain-Stand als Vorschlag bei Wallets")
check('id="zm-einr-panel"' in html and 'id="zm-einr-liste"' in html and 'id="zm-einr" class="zm-einr"' in html and "try{ zmEinrListeRender() }catch(_){}" in html
      and "try{ zmEinrRender(uid) }catch(e)" in html, "HTML-Anker + Aufrufe in fsRender/zmRender (mit try gegen TDZ)")
li = stueck("    function zmEinrListeRender(){", "    // Karte der offenen Person")
check("`Einrichten · ${nF} von ${st.length}" in li and "'fehlt: '" in li and "(a.s.fertig ? 1 : 0) - (b.s.fertig ? 1 : 0)" in li, "Übersicht: Fortschritt, „fehlt: …“, offene oben")

check(all(x in html for x in ('data-zmn-schnell="Revolut EUR|EUR"', 'data-zmn-schnell="Revolut USD|USD"', 'data-zmn-schnell="KAST (Karte)|USD"', 'data-zmn-schnell="OKX|EUR+USD"',
      'data-zmn-schnell="Meta Wallet"', 'data-zmn-schnell="Binance"')) and "if('zmnSchnell' in t.dataset)" in html, "Anlege-Popup: Schnellwahl Revolut, KAST, OKX, Meta Wallet, Binance")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
