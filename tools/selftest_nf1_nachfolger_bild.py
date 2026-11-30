#!/usr/bin/env python3
"""Selbsttest NF1 „Nachfolger per Screenshot“ (30.11.2026, Finn: „Wenn ich auf Review drücke und Account-Nachfolger anlegen will, will ich
einfach nur einen Screenshot kurz machen und dann fertig“).

Aufruf: python3 tools/selftest_nf1_nachfolger_bild.py   → „ALLES GRÜN“ oder Exit 1.
Ohne Netz. Die reine Rechnung sucBildPlan läuft echt in JavaScriptCore (osascript -l JavaScript, kein Node auf dem Mac), der Rest prüft
den Quelltext: eigene Verdrahtung, derselbe Lese-Weg (/konten/bild-lesen, bbVerkleinern), Passwort nie in Liste/Meldung/Konsole.
Nur erfundene Werte (Login 1234…, Passwort „Beispiel-Pw“), keine echten Konten (Repo öffentlich)."""
import json
import os
import re
import subprocess
import sys

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = open(os.path.join(WURZEL, "prophos.html"), encoding="utf-8").read()
FEHLER = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        FEHLER.append(name)


# ── Markup ──
m = re.search(r'<div class="modal-bg" id="successorModal">.*?<div class="modal-foot">', H, re.S)
modal = m.group(0) if m else ""
pruef("Bild-Ablage im Nachfolger-Fenster, direkt unter External ID",
      'id="suc-bild-zone"' in modal and modal.index('id="suc-extid"') < modal.index('id="suc-bild-zone"') < modal.index('id="suc-payout-row"')
      and 'id="suc-bild-datei" accept="image/*" multiple hidden' in modal and 'id="suc-bild-liste"' in modal
      and 'class="bulk-bild-zone"' in modal and "<kbd>V</kbd>" in modal)

# ── Block ──
b = H.split("/* NACHFOLGER PER SCREENSHOT (NF1")[1].split("document.getElementById('successorCancel')?.addEventListener")[0] if "NACHFOLGER PER SCREENSHOT (NF1" in H else ""
pruef("Block vorhanden", bool(b))
pruef("derselbe Lese-Weg: /konten/bild-lesen mit sb-token, Stub-Token, bbVerkleinern",
      "`${WATCHER_HOME}/konten/bild-lesen`" in b and "'sb-token': tok" in b and "window._bbStubToken ||" in b
      and "window._bbVerkleinern(bilder[i])" in b and "window._bbVerkleinern = bbVerkleinern" in H)
pruef("eigene Verdrahtung: paste nur bei offenem successorModal, nicht unter einem anderen Fenster, Text bleibt Text",
      "!modal || !modal.classList.contains('open')) return" in b and "ziel.closest('.modal-bg') && !modal.contains(ziel)" in b
      and "if(text && ziel && ziel.closest('input, textarea, [contenteditable=\"true\"]')) return" in b)
pruef("schon genommenes paste (Lotse/Bulk) wird nicht doppelt verarbeitet", "if(ev.defaultPrevented || !modal" in b)
pruef("Schließen bricht das Lesen ab", "sucBildLeeren()   // NF1: laufendes Lesen abbrechen" in H.split("function closeSuccessorWizard(){")[1][:300])
pruef("Mail-Paste und Hand-Wahl der Plattform zählen als Hand", H.count("delete el.dataset.bildWert; found.push") == 1 and "delete extEl.dataset.bildWert;" in H
      and "delete p.dataset.bildWert;" in H and "if(ev.isTrusted) delete ev.target.dataset.bildWert" in b)
pruef("Ziehen/Ablegen und Datei-Wahl", "zone?.addEventListener('drop'" in b and "modal?.addEventListener('drop'" in b
      and "datei?.addEventListener('change'" in b)
pruef("Bilder eins nach dem anderen (jedes sieht, was das vorige eingetragen hat)", "if(sucBild.laeuft) return" in b and "await sucBildLesen(r)" in b)
pruef("beim Öffnen zurückgesetzt", "sucBildLeeren()   // NF1" in H.split("function openSuccessorWizard(")[1].split("function closeSuccessorWizard")[0])
pruef("Zugangsdaten-Block geht bei JEDEM gefüllten Zugangsdaten-Feld auf (nie unsichtbar speichern)", "Object.keys(plan.setzen).some(f => f.startsWith('suc-cred-'))" in b
      and "getElementById('suc-creds-block'); if(b) b.style.display = ''" in b)
pruef("Name folgt der neuen External ID", "if(plan.setzen['suc-extid']) sucNameVorschlag()" in b)

# ── Geheimhaltung ──
rend = b.split("function sucBildRender(){")[1].split("function sucBildEintragen(")[0]
pruef("Passwort nie in der Liste (nur ✓/fehlt/unsicher)", "k.passwort)" not in rend.replace("!k.passwort ?", "") and "escapeHtml(k.passwort" not in rend
      and "Passwort ✓" in rend)
pruef("kein console/print/Spur im Block", not re.search(r"console\.|\btrail\b|_spur|localStorage|sessionStorage", b))
pruef("Fehlermeldung nur aus msg/HTTP, nie aus den Kontodaten", "r.msg = String((e && e.message) || e)" in b and "d.konten" not in b.split("throw new Error")[1][:200])

# ── sucBildPlan echt in JavaScriptCore ──
fn = re.search(r"  function sucBildPlan\(konten, stand\)\{.*?\n  \}\n", b, re.S)
felder = re.search(r"const SUC_BILD_FELDER = (\[.*?\])", b)
pruef("sucBildPlan + Felder gefunden", bool(fn and felder))
FAELLE = {
    "leer": [[{"login": "1234 5678", "passwort": "Beispiel-Pw 7", "server": "Beispiel-Server", "plattform": "mt5", "groesse": 100000}], {}],
    "hand": [[{"login": "12345678", "passwort": "Neu-Pw", "server": "S2", "plattform": "MT5"}],
             {"suc-extid": {"wert": "99990000", "bildWert": None}, "suc-cred-password": {"wert": "Hand-Pw", "bildWert": None},
              "suc-cred-server": {"wert": "S1", "bildWert": "S1"}, "suc-cred-platform": {"wert": "MT5", "bildWert": "MT5"}}],
    "zweites": [[{"login": "", "passwort": "", "server": "Server-B", "plattform": "", "groesse": 50000}],
                {"suc-extid": {"wert": "12345678", "bildWert": "12345678"}, "suc-cred-server": {"wert": "Server-A", "bildWert": "Server-A"}}],
    "geaendert": [[{"login": "22223333", "server": "Server-C"}],
                  {"suc-extid": {"wert": "12345679", "bildWert": "12345678"}, "suc-cred-server": {"wert": "", "bildWert": "Server-A"}}],
    "mehrere": [[{"login": ""}, {"login": "11112222", "passwort": "P1"}, {"login": "33334444"}], {}],
    "nichts": [[], {}],
    "anderer": [[{"login": "87654321", "passwort": "Pw-B", "server": "S-B"}],
                {"suc-extid": {"wert": "12345678", "bildWert": "12345678"}, "suc-cred-login": {"wert": "12345678", "bildWert": "12345678"},
                 "suc-cred-password": {"wert": "Pw-A", "bildWert": "Pw-A"}}],
    "muell": [["x", None, {"login": "5555\u00006666"}], {}],
    "plattform": [[{"login": "1", "plattform": "Tradovate"}, ], {"suc-cred-platform": {"wert": "MT5", "bildWert": "MT5"}}],
}
if fn and felder:
    js = ("var SUC_BILD_FELDER = " + felder.group(1) + ";\n" + fn.group(0) + "\nvar F = " + json.dumps(FAELLE) + ", R = {};\n"
          "for (var n in F) R[n] = sucBildPlan(F[n][0], F[n][1]);\nJSON.stringify(R);")
    try:
        aus = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60)
        R = json.loads(aus.stdout.strip() or "{}")
    except Exception as e:  # noqa: BLE001
        R = {}
        print("  JSC:", type(e).__name__)
    s = lambda n: (R.get(n) or {}).get("setzen")  # noqa: E731
    pruef("leeres Fenster: Login → External ID + Login, Passwort (mit Leerzeichen) + Server + MT5",
          s("leer") == {"suc-extid": "12345678", "suc-cred-login": "12345678", "suc-cred-password": "Beispiel-Pw 7",
                        "suc-cred-server": "Beispiel-Server", "suc-cred-platform": "MT5"})
    pruef("von Hand Getipptes bleibt, Bild-/Vorbelegungs-Werte werden ersetzt",
          s("hand") == {"suc-cred-login": "12345678", "suc-cred-server": "S2", "suc-cred-platform": "MT5"})
    pruef("zweites Bild (Übersicht ohne Login): nur der neue Server, nichts geleert", s("zweites") == {"suc-cred-server": "Server-B"})
    pruef("Bild-Wert von Hand geändert → bleibt; leeres Feld → gefüllt",
          s("geaendert") == {"suc-cred-login": "22223333", "suc-cred-server": "Server-C"})
    pruef("mehrere Konten: das erste MIT Login, mehr = 1", s("mehrere") == {"suc-extid": "11112222", "suc-cred-login": "11112222", "suc-cred-password": "P1"}
          and (R.get("mehrere") or {}).get("mehr") == 1)
    pruef("anderes Konto als das erste Bild → nichts übernommen, Warnung", s("anderer") == {} and (R.get("anderer") or {}).get("anderer") is True)
    pruef("kein Konto → nichts gesetzt", s("nichts") == {} and (R.get("nichts") or {}).get("konto") is None)
    pruef("Unsinn weg, Steuerzeichen raus", s("muell") == {"suc-extid": "55556666", "suc-cred-login": "55556666"})
    pruef("Plattform-Vorbelegung darf ein Bild ersetzen", (s("plattform") or {}).get("suc-cred-platform") == "Tradovate")

print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} FEHLER: {FEHLER}")
sys.exit(1 if FEHLER else 0)
