#!/usr/bin/env python3
"""Selbsttest ZM1 „BEZAHLT MIT?“ beim Kaufliste-Knopf „Gekauft“ (Finn 30.11.2026: „wenn man einmal auf ‚Gekauft' drückt, noch ganz kurz das
Zahlungsmittel bestätigen … da, wo Puls die Accounts automatisch hinzufügt“).

Aufruf:  python3 tools/selftest_zm1_gekauft_zahlungsmittel.py
Ohne Netz, ohne DB. Prüft:
 1 Railway rein rechnend (per AST aus app.py): pa1_zm_lesen (nur UUID), pa1_posten_plus merkt zm am Posten (letzte Wahl gilt, ohne Wahl bleibt die alte,
   Deckel unverändert), pa1_posten behält zm, pa1_posten_zm je Vorlage.
 2 _pa1_anlegen mit nachgebauter DB: Kauf-Buchung trägt zahlungsmittel_id genau dann, wenn eine gültige Wahl da ist (sonst Feld fehlt → Trigger = Standard).
 3 Verdrahtung app.py: POST /konto-suche liest zm und schreibt es in posten (neu + weiterer Klick), _pa1_erledigt reicht je Vorlage zm an _pa1_anlegen.
 4 Frontend: klZmWahl (Node) — Firmen-Standard > ID-Standard > erstes; leer/Fehler → keine Liste; pa1Gekauft schickt zahlungsmittel_id; Kaufliste fragt
   vor PA1 UND Fenster (nicht bei langem Drücken), Abbrechen meldet nichts; Bulk-Fenster übernimmt die Wahl als Hand-Wahl (bulk-zm)."""
import ast
import json
import os
import re
import shutil
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
SRC = open(os.path.join(WURZEL, "app.py"), encoding="utf-8").read()
HTML = open(os.path.join(WURZEL, "prophos.html"), encoding="utf-8").read()
FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


NAMEN = {"ADMIN_MAIL_UID_RE", "PA1_MAX_ANZAHL", "pa1_zm_lesen", "pa1_posten_zm", "pa1_posten_plus", "pa1_posten", "_pa1_anlegen"}
baum = ast.parse(SRC)
teile, funcs = [], {}
for n in baum.body:
    if isinstance(n, ast.FunctionDef):
        funcs[n.name] = n
        if n.name in NAMEN:
            teile.append(ast.get_source_segment(SRC, n))
    elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in NAMEN for t in n.targets):
        teile.append(ast.get_source_segment(SRC, n))


class _HTTPError(Exception):
    pass


DB = {"insert": [], "update": [], "delete": []}


def sb_insert(tab, zeile):
    DB["insert"].append((tab, dict(zeile)))
    return {"id": "acc-" + str(len(DB["insert"]))} if tab == "accounts" else {}


ns = {"re": re, "datetime": __import__("datetime").datetime, "timezone": __import__("datetime").timezone,
      "requests": type("R", (), {"exceptions": type("E", (), {"HTTPError": _HTTPError})}),
      "sb_insert": sb_insert, "sb_update": lambda *a, **k: DB["update"].append(a) or [{}], "sb_delete": lambda *a, **k: DB["delete"].append(a),
      "pa1_konto_zeile": lambda v, f, k: {"name": f"150k {k} → Challenge", "firm": f, "account_type": "challenge", "external_id": k,
                                           "purchase_cost": v.get("purchase_cost"), "max_drawdown": 4500},
      "_wd_num": lambda v: float(v) if v not in (None, "") else None, "konto_dd_ergaenzen": lambda *a: None, "_konto_dd_regeln": lambda *a: ()}
exec("\n\n".join(teile), ns)
fehlend = sorted(x for x in NAMEN if x not in ns)
check(not fehlend, f"alle ZM1-Bausteine in app.py gefunden {fehlend or ''}")

ZM_A, ZM_B, VID1, VID2 = "11111111-2222-3333-4444-555555555555", "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", "0f0f0f0f-0000-0000-0000-000000000001", "0f0f0f0f-0000-0000-0000-000000000002"

# ── 1 rein rechnend ──
L = ns["pa1_zm_lesen"]
check(L({"zahlungsmittel_id": ZM_A.upper()}) == ZM_A and L({"zahlungsmittel_id": " " + ZM_A + " "}) == ZM_A, "pa1_zm_lesen: UUID (auch groß/mit Leerzeichen) → klein")
check(all(L(b) is None for b in ({}, None, "x", {"zahlungsmittel_id": ""}, {"zahlungsmittel_id": "1; drop"}, {"zahlungsmittel_id": 5}, {"zahlungsmittel_id": None})),
      "pa1_zm_lesen: leer/kaputt/keine UUID → None (Kauf geht trotzdem)")
P = ns["pa1_posten_plus"]
p1, s1 = P([], VID1, 2, "2026-11-30T10:00:00+00:00", zm=ZM_A)
check(s1 == 2 and p1 == [{"vorlage_id": VID1, "anzahl": 2, "at": "2026-11-30T10:00:00+00:00", "ab": "2026-11-30T10:00:00+00:00", "zm": ZM_A}],
      f"erster Klick: Posten trägt zm ({p1})")
p2, s2 = P(p1, VID1, 1, "2026-11-30T10:05:00+00:00")
check(s2 == 3 and p2[0]["zm"] == ZM_A and p2[0]["ab"] == "2026-11-30T10:00:00+00:00", "weiterer Klick ohne Wahl: zm bleibt")
p3, s3 = P(p2, VID1, 1, "2026-11-30T10:06:00+00:00", zm=ZM_B)
check(s3 == 4 and p3[0]["zm"] == ZM_B and p2[0]["zm"] == ZM_A, "weiterer Klick mit anderer Wahl: letzte gilt, alte Liste unverändert (Kopie)")
p4, s4 = P(p3, VID2, 1, "2026-11-30T10:07:00+00:00")
check(s4 == 5 and len(p4) == 2 and "zm" not in p4[1] and p4[0]["zm"] == ZM_B, "andere Vorlage ohne Wahl: eigener Posten ohne zm")
check(P(p4, VID1, 20, None, zm=ZM_A) == (None, 5), "Deckel PA1_MAX_ANZAHL unverändert")
check(P([], VID1, 1)[0] == [{"vorlage_id": VID1, "anzahl": 1}], "ohne Zeit/Wahl bitgleich wie vorher")
po = ns["pa1_posten"]({"posten": p4})
check(po[0]["zm"] == ZM_B and po[1].get("zm") is None, "pa1_posten behält zm")
Z = ns["pa1_posten_zm"]
check(Z(p4, VID1) == ZM_B and Z(p4, VID2) is None and Z([], VID1) is None and Z([{"vorlage_id": VID1, "zm": "kaputt"}], VID1) is None
      and Z(None, VID1) is None, "pa1_posten_zm: je Vorlage, kaputt/fehlend → None")

# ── 2 _pa1_anlegen mit nachgebauter DB ──
A = ns["_pa1_anlegen"]
DB["insert"].clear()
aus = A("uid-1", {"id": "auf-1", "firma": "Tradeify"}, ["TDFYSL150555000111"], {"purchase_cost": 120}, zm=ZM_A)
tx = [z for t, z in DB["insert"] if t == "transactions"]
check(len(aus) == 1 and len(tx) == 1 and tx[0].get("zahlungsmittel_id") == ZM_A and tx[0]["kind"] == "account_purchase" and tx[0]["amount"] == -120,
      f"Kauf-Buchung trägt das bestätigte Zahlungsmittel ({tx})")
for leer in (None, "", "kaputt"):
    DB["insert"].clear()
    A("uid-1", {"id": "auf-1", "firma": "Tradeify"}, ["TDFYSL150555000222"], {"purchase_cost": 120}, zm=leer)
    tx = [z for t, z in DB["insert"] if t == "transactions"]
    check(len(tx) == 1 and "zahlungsmittel_id" not in tx[0], f"ohne gültige Wahl ({leer!r}): Feld fehlt → Trigger setzt Standard")
DB["insert"].clear()
A("uid-1", {"id": "auf-1", "firma": "Tradeify"}, ["TDFYSL150555000333"], {"purchase_cost": 120})
check("zahlungsmittel_id" not in [z for t, z in DB["insert"] if t == "transactions"][0], "Aufruf ohne zm (alte Signatur) bitgleich")
check(not any(t == "accounts" and "zahlungsmittel_id" in z for t, z in DB["insert"]), "accounts-Zeile bekommt kein zahlungsmittel_id")

# ── 3 Verdrahtung app.py ──
ks = ast.get_source_segment(SRC, funcs["konto_suche"])
check("zm = pa1_zm_lesen(b)" in ks and "pa1_posten_plus(pa1_posten(o) if gek else [], vid, anzahl, jetzt.isoformat(), zm=zm)" in ks
      and '**({"zm": zm} if zm else {})' in ks, "POST /konto-suche: zm aus dem Body → posten (weiterer Klick und neuer Auftrag)")
er = ast.get_source_segment(SRC, funcs["_pa1_erledigt"])
check("zm=pa1_posten_zm(posten, vid)" in er, "_pa1_erledigt: je Vorlage das Zahlungsmittel ihres Postens an _pa1_anlegen")
zr = ast.get_source_segment(SRC, funcs["konto_suche_zurueck"])
check("zm" not in re.sub(r"#.*", "", zr), "Zurücknehmen unverändert (zm bleibt am Posten)")

# ── 4 Frontend ──
m = re.search(r"  function klZmWahl\(d, firma\)\{.*?\n  \}\n", HTML, re.S)
check(bool(m), "klZmWahl in prophos.html gefunden")
node = shutil.which("node")
if m and node:
    js = m.group(0) + """
const fall = (d, f) => klZmWahl(d, f)
const Z = [{id:'%(a)s', name:'Wio', art:'konto', standard:true}, {id:'%(b)s', name:'Revolut', art:'konto', standard:false}]
console.log(JSON.stringify([
  fall({ok:true, zahlungsmittel:Z, firmen_std:{tradeify:'%(b)s'}}, 'Tradeify'),
  fall({ok:true, zahlungsmittel:Z, firmen_std:{tradeify:'%(b)s'}}, 'Apex Trader'),
  fall({ok:true, zahlungsmittel:Z, firmen_std:{tradeify:'ffffffff-ffff-ffff-ffff-ffffffffffff'}}, 'Tradeify'),
  fall({ok:true, zahlungsmittel:[{id:'%(b)s', name:'R', art:'wallet'}]}, 'X'),
  fall({ok:true, zahlungsmittel:[]}, 'X'), fall({ok:false}, 'X'), fall(null, 'X'),
  fall({ok:true, zahlungsmittel:[{id:'kaputt', name:'?'}]}, 'X')]))
""" % {"a": ZM_A, "b": ZM_B}
    r = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=20)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = None
    check(o is not None, f"klZmWahl läuft in Node {r.stderr[:200]}")
    if o:
        check(o[0]["vor"] == ZM_B and o[0]["firmaStd"] is True, "Firmen-Standard vorausgewählt (Tradeify → Revolut)")
        check(o[1]["vor"] == ZM_A and o[1]["firmaStd"] is False, "andere Firma → Standard der ID")
        check(o[2]["vor"] == ZM_A, "Firmen-Standard nicht (mehr) in der Liste → Standard der ID")
        check(o[3]["vor"] == ZM_B, "ohne Standard → erstes Zahlungsmittel")
        check(all(x["liste"] == [] and x["vor"] == "" for x in o[4:]), "leer / Fehler / kaputte IDs → keine Liste (Hinweis + „Weiter ohne“)")
elif not node:
    print("· node fehlt — klZmWahl nur als Quelltext geprüft")
g = re.search(r"window\.pa1Gekauft = async \(\{ user_id, firma, vorlage_id, anzahl, zahlungsmittel_id \} = \{\}\) => \{\n(.*?)\n  \}", HTML, re.S)
check(bool(g) and "zahlungsmittel_id: zm }" in g.group(1) and "/^[0-9a-f-]{36}$/i.test" in g.group(1), "pa1Gekauft schickt zahlungsmittel_id (nur UUID)")
h = re.search(r"    function hinzufuegen\(rids, opt\)\{.*?\n    \}\n", HTML, re.S)
hz = h.group(0) if h else ""
i_frage, i_pa1, i_fen = hz.find("await klZmFragen(b.z, b.n)"), hz.find("window.pa1Gekauft({"), hz.find("window._bulkKaufliste({")
check(h and 0 < i_frage < i_pa1 < i_fen, "Kaufliste: „Bezahlt mit?“ vor PA1 und vor dem Fenster")
check("if(!manuell){\n          const w = await klZmFragen" in hz, "langes Drücken (Fenster von Hand) fragt nicht doppelt")
check("if(!w){ klToast(" in hz and "laden(true); return }" in hz[i_frage:i_pa1], "Abbrechen → nichts gemeldet, kein PA1, kein Fenster")
check("zahlungsmittel_id: b.zm })" in hz and "zahlungsmittelId: b.zm || null" in hz, "Wahl geht an PA1 und ins Bulk-Fenster")
bk = re.search(r"    window\._bulkKaufliste = async kl => \{.*?openBulkModal\(\)", HTML, re.S)
check(bool(bk) and "window._zmVorwahl = kl && kl.zahlungsmittelId ? { sel: 'bulk-zm'" in bk.group(0), "Bulk-Fenster: Vorwahl vor dem Öffnen gesetzt (sonst null)")
fu = re.search(r"  async function zmAuswahlFuellen\(selId, feldId, uid\)\{.*?\n  \}\n", HTML, re.S)
fz = fu.group(0) if fu else ""
check("sel.value = vw.id; sel.dataset.manuell = '1'" in fz and "String(vw.uid) === String(uid)" in fz and "Date.now() - vw.at < 30000" in fz
      and "if(vw && vw.sel === selId) window._zmVorwahl = null" in fz, "bulk-zm übernimmt die Wahl als Hand-Wahl (gleiche ID, frisch, einmal)")
fr = re.search(r"  function klZmFragen\(z, n\)\{.*?\n  \}\n", HTML, re.S)
fq = fr.group(0) if fr else ""
check("Bezahlt mit?" in fq and "Kein Zahlungsmittel hinterlegt" in fq and "Weiter ohne" in fq and "data-kl-zm-ab" in fq and "'Escape'" in fq,
      "Popup: Titel, Hinweis „keins hinterlegt“ + Weiter ohne, Abbrechen, Esc")
check("data-modal" not in fq and "openModal" not in fq and "kl-zm-ov" in fq, "eigenes Popup, kein generischer Modal-Handler")
check(".kl-zm-ov{" in HTML and ".kl-zm-w.an{" in HTML, "CSS fürs Popup da")

print(f"\n{'ALLES GRÜN' if not FEHLER else f'{len(FEHLER)} FEHLER'}")
sys.exit(1 if FEHLER else 0)
