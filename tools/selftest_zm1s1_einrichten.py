#!/usr/bin/env python3
"""ZM1 Stufe 1 „Einrichten“ (Finn 02.12.2026: „Ich muss am Anfang einmal für jeden einzelnen Kunden den jeweiligen Kontostand bestimmen …“).

Prüft prophos.html mit dem echten Code über jsc:
 (1) zmEinrStatus: vier Schritte je Person (Zahlungsmittel, Anfangsstand, Standard je Firma, Payout-Eingang), fertig-Regel,
     Payout-Schritt „wartet auf Backend“ ohne Spalte payout_eingang (zählt nicht), mit Spalte Pflicht
 (2) zmEinrLeer: leer = keine Buchung, kein Stand, Wallet < 1 $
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
js = ("let zmDaten = null; const zmSaldo = z => ({ wert: z._chain });\n" + kern + "\n"
      "const P = (uid, extra) => Object.assign({ user_id: uid, aktiv: true, buchungen: 0 }, extra);\n"
      "const D = (zms, firmen, std) => ({ zahlungsmittel: zms, firmen: firmen || {}, firmen_std: std || {} });\n"
      "const aus = {};\n"
      # u1: alles da, ohne Backend-Spalte → fertig (Payout zählt nicht)
      "zmDaten = D([P('u1', { id: 'a', name: 'Meta Wallet', art: 'wallet', stand: { betrag: 10 } }), P('u1', { id: 'b', name: 'Revolut', art: 'konto', stand: { betrag: 0 } })],"
      " { u1: ['Lucid Trading', 'Apex Trader'] }, { u1: [{ firma: 'Lucid Trading', zahlungsmittel_id: 'a' }, { firma: 'apex trader', zahlungsmittel_id: 'b' }] });\n"
      "aus.u1 = zmEinrStatus('u1');\n"
      # u2: kein Zahlungsmittel
      "aus.u2 = zmEinrStatus('u2');\n"
      # u3: Stand fehlt bei einem, Firma ohne Standard, Firmen-Standard zeigt auf archiviertes → offen
      "zmDaten = D([P('u3', { id: 'c', name: 'Wallet', art: 'wallet', stand: { betrag: 5 } }), P('u3', { id: 'd', name: 'Bank', art: 'konto' }), P('u3', { id: 'x', name: 'Alt', art: 'konto', aktiv: false })],"
      " { u3: ['Tradeify', 'FTMO'] }, { u3: [{ firma: 'FTMO', zahlungsmittel_id: 'x' }] });\n"
      "aus.u3 = zmEinrStatus('u3');\n"
      # u4: mit Backend-Spalte, Payout-Eingang fehlt bzw. gesetzt
      "zmDaten = D([P('u4', { id: 'e', name: 'W', art: 'wallet', stand: { betrag: 1 }, payout_eingang: false })], {}, {});\n"
      "aus.u4 = zmEinrStatus('u4');\n"
      "zmDaten.zahlungsmittel[0].payout_eingang = true; aus.u4b = zmEinrStatus('u4');\n"
      "aus.leer = [zmEinrLeer({ art: 'konto', buchungen: 0 }), zmEinrLeer({ art: 'konto', buchungen: 3 }), zmEinrLeer({ art: 'konto', stand: { betrag: 0 } }),"
      " zmEinrLeer({ art: 'wallet', _chain: 0.3 }), zmEinrLeer({ art: 'wallet', _chain: 25 }), zmEinrLeer({ art: 'wallet', _chain: null })];\n"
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
      and "2 Firmen" in e["u3"]["schritte"][2]["text"], f"Stand fehlt bei 1, Firmen-Standard auf archiviertem zählt nicht → 2 Firmen offen {e.get('u3')}")
check(e.get("u4", {}).get("fertig") is False and ok(e["u4"])[3] is False and e.get("u4b", {}).get("fertig") is True, "mit Backend-Spalte: Payout-Eingang Pflicht")
check(e.get("leer") == [True, False, False, True, False, True], f"leer = ohne Buchung/Stand, Wallet < 1 $ → {e.get('leer')}")

# ── Quelltext ──
r = stueck("    function zmEinrRender(uid){", "    window._zmEinrRender = zmEinrRender")
k = stueck("    $('zm-einr')?.addEventListener('click', async ev => {", "    // FI6: eigene Verdrahtung der Payout-Zeilen")
check("if(!zmDaten || zmFinAn || zmFinRo || !uid){ box.hidden = true" in r and "if(!t || zmFinRo || zmFinAn) return" in k and "if(zmFinRo || zmFinAn) return" in k,
      "nur im Admin, nie auf der Haupt-Seite / nur lesen")
check("zmStandSenden('POST', { zahlungsmittel_id: zid, betrag: wert, stichtag: ZM_STICHTAG" in k and "const ZM_STICHTAG = '2026-12-01'" in html,
      "Anfangsstand über POST …/stand mit Stichtag 01.12.2026")
check("zmFirmaSetzen(f.dataset.zmEinrFirma, f.value)" in k and "zmSenden('PATCH', { id: z.id, aktiv: false }" in k and "zmSenden('PATCH', { id: p.value, payout_eingang: true }" in k
      and "zmNeuAuf('')" in k, "Firma, Archivieren, Payout-Eingang, Anlegen über die vorhandenen Wege")
check("1 · Zahlungsmittel von" in r and "2 · Anfangsstand am 01.12.2026" in r and "3 · Womit kauft" in r and "4 · Wo kommen die Payouts" in r
      and r.count('</div>\n        <div class="zm-einr-hilfe">') == 4, "vier Schritte mit klarem Titel und je einem Satz Erklärung")
check('<th>Zahlungsmittel</th><th class="m-weg">Stand jetzt</th><th>Anfangsstand</th>' in r and "<th>Firma</th><th>bezahlt mit</th>" in r and "Chain: " in r,
      "lesbare Spaltenköpfe, Chain-Stand als Vorschlag bei Wallets")
check('id="zm-einr-panel"' in html and 'id="zm-einr-liste"' in html and 'id="zm-einr" class="zm-einr"' in html and "try{ zmEinrListeRender() }catch(_){}" in html
      and "try{ zmEinrRender(uid) }catch(e)" in html, "HTML-Anker + Aufrufe in fsRender/zmRender (mit try gegen TDZ)")
li = stueck("    function zmEinrListeRender(){", "    // Karte der offenen Person")
check("`Einrichten · ${nF} von ${st.length}" in li and "'fehlt: '" in li and "(a.s.fertig ? 1 : 0) - (b.s.fertig ? 1 : 0)" in li, "Übersicht: Fortschritt, „fehlt: …“, offene oben")

print(f"\n{'ALLES GRÜN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
