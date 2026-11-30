#!/usr/bin/env python3
"""Selbsttest SV1 „Server je Firma vorauswählen + Schreibweise angleichen“ (30.11.2026, Finn: „Bei FundedNext ist es immer
FundedNext-Server 2 … automatisch der Server schon ausgewählt … als generelle Regel, dass man das Leerzeichen vergisst“).

Aufruf: python3 tools/selftest_sv1_server_firma.py   → „ALLES GRÜN“ oder Exit 1.
Ohne Netz. serverBekannt/serverForFirm/serverNormFirma laufen echt in JavaScriptCore (osascript -l JavaScript), dazu Quelltext-Prüfungen
aller Anlege-/Ändern-Wege (Konto hinzufügen, Ändern, Bulk + Schablone, Nachfolger inkl. Screenshot). Nur erfundene Konten."""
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


blk = re.search(r"  const _srvFirmaKey = .*?\n  window\._sv1 = ", H, re.S)
pruef("Helfer-Block gefunden", bool(blk))


def konto(firm, server):
    return {"firm": firm, "creds": {"server": server}}


KONTEN = ([konto("FundedNext", "FundedNext-Server 2")] * 5 + [konto("FTMO", "FTMO-Server 2")] * 5
          + [konto("FTMO", "FTMO-Server2")] * 3 + [konto("FTMO", "FTMO-Server3")] * 2 + [konto("FTMO", "FTMO-Server4")]
          + [konto("Blue Guardian", "BlueGuardian-Server")] * 4 + [konto("Blue Guardian", "BlueGuardian-ServerAccount")]
          + [konto("FundedNext Futures", "")] + [konto("FundedNext", "FundedNext Server 9")] + [konto("Fusion Markets", "FusionMarkets-Live")])
FAELLE = [
    ["vor", "FundedNext", None],
    ["vor", "fundednext", None],
    ["vor", "FTMO", None],
    ["vor", "Blue Guardian", None],
    ["vor", "Neue Firma", None],
    ["vor", "Preset Firma", None],
    ["norm", "FundedNext", "FundedNext-Server2"],
    ["norm", "FundedNext", "fundednext-server 2 "],
    ["norm", "FundedNext", "FundedNext-Server 3"],
    ["norm", "FTMO", "FTMO-Server 4"],
    ["norm", "FTMO", "ftmo-server3"],
    ["norm", "FTMO", "FTMO-Server5"],
    ["norm", "Blue Guardian", "BlueGuardian-Server"],
    ["norm", "Blue Guardian", "blueguardian-serveraccount"],
    ["norm", "Neue Firma", "Irgendein-Server 1"],
    ["norm", "", "FundedNext-Server2"],
    ["norm", "FundedNext", ""],
    ["norm", "Preset Firma", "preset-server 1"],
    ["norm", "FTMO", "FTMO-Server2"],
    ["norm", "FTMO", "ftmo-server2"],
]
if blk:
    js = ("var FIRM_PRESETS = {p: {server: 'Preset-Server 1'}}; function firmToPreset(f){ return /preset/i.test(f) ? 'p' : 'x' }\n"
          + blk.group(0).rsplit("\n  window._sv1 = ", 1)[0] + "\nvar K = " + json.dumps(KONTEN) + ", F = " + json.dumps(FAELLE) + ";\n"
          "JSON.stringify(F.map(function(f){ return f[0] === 'vor' ? serverForFirm(f[1], K) : serverNormFirma(f[1], f[2], K) }));")
    try:
        R = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60).stdout.strip() or "[]")
    except Exception as e:  # noqa: BLE001
        R = []
        print("  JSC:", type(e).__name__)
    erwartet = ["FundedNext-Server 2", "FundedNext-Server 2", "FTMO-Server 2", "BlueGuardian-Server", "", "Preset-Server 1",
                "FundedNext-Server 2", "FundedNext-Server 2", "FundedNext-Server 3", "FTMO-Server4", "FTMO-Server3", "FTMO-Server5",
                "BlueGuardian-Server", "BlueGuardian-ServerAccount", "Irgendein-Server 1", "FundedNext-Server2", "", "Preset-Server 1", "FTMO-Server2", "FTMO-Server 2"]
    namen = ["Vorauswahl FundedNext = häufigster (Server 2 mit Leerzeichen)", "Firma ohne Groß/Klein", "FTMO: häufigster (Mehrheit)",
             "Blue Guardian", "neue Firma ohne Konten/Preset → leer", "ohne Konten → Server aus den Firmen-Einstellungen",
             "FundedNext-Server2 → FundedNext-Server 2", "klein + Leerzeichen am Ende → bekannte Schreibweise",
             "unbekannter Server 3 bleibt", "FTMO-Server 4 (unbekannt) → FTMO-Server4",
             "ftmo-server3 → FTMO-Server3 (nicht Server2)", "unbekannter FTMO-Server5 bleibt", "bekannt bleibt bekannt",
             "seltene, aber bekannte Schreibweise bleibt eigene (ServerAccount ≠ Server)", "unbekannte Firma: nichts geändert",
             "ohne Firma: nichts geändert", "leer bleibt leer", "Preset-Server zählt als bekannt",
             "bekannte Minderheits-Form (bewiesen) bleibt wörtlich, Mehrheit überstimmt nie", "unbekannte Form → häufigste bekannte"]
    for i, (n, e) in enumerate(zip(namen, erwartet)):
        got = R[i] if i < len(R) else None
        pruef(f"{n} ({got!r})", got == e)
    pruef("Unicode-Leerzeichen-Server zählt nie (EM2)", "FundedNext Server 9" not in json.dumps(R, ensure_ascii=False))

# ── Verdrahtung ──
pruef("kein fest eingetragener FundedNext-Server im Code", not re.search(r"server\s*:\s*['\"]FundedNext-Server", H))
pruef("Speichern Neu (accountToRow) normalisiert", "row.cred_server   = serverNormFirma(a.firm, a.creds.server) || null" in H)
pruef("Speichern Ändern normalisiert", "cred_server:   serverNormFirma(acc.firm, acc.creds?.server) || null," in H)
pruef("Speichern Bulk/Schablone normalisiert (Firma je Konto)", "row.cred_server = serverNormFirma(firm, cred.server) || null" in H)
pruef("Bulk-Zeilen: gelesener Server normalisiert, Getipptes wörtlich, Verlassen normalisiert",
      "srv = a.srv || serverNormFirma(bl?.firma || bEl.firm?.value.trim(), zg.server || t.server) || std" in H
      and "box.querySelectorAll('[data-bcr-srv]').forEach(i => i.addEventListener('change'" in H)
pruef("Konto hinzufügen/ändern: Feld normalisiert beim Verlassen, Vorauswahl über serverForFirm",
      "accEls.credServer.addEventListener('change', () => {" in H and "serverForFirm(accEls.firm?.value.trim())" in H)
o = H.split("function openSuccessorWizard(")[1].split("function closeSuccessorWizard")[0]
pruef("Nachfolger: Server vorausgewählt vor sucBildLeeren (Bild darf ersetzen)",
      o.index("&& istEchoVorgaenger) sv.value = serverForFirm(acc.firm) || ''") < o.index("sucBildLeeren()") and "srv.dataset.bildWert = srv.value" in H)
pruef("Nachfolger: Screenshot-Server normalisiert, Feld normalisiert beim Verlassen",
      "server: serverNormFirma(firma, k.server)" in H and "document.getElementById('suc-cred-server')?.addEventListener('change'" in H)
pruef("bekannte Schreibweise bleibt wörtlich (kein Überstimmen, kein Pingpong mit mt5ServerHeilen)", "if(bekannt.some(x => x.name === roh)) return roh" in H)
pruef("Firmen-Einstellungen bleiben Rückfall (FIRM_PRESETS)", "if(ps && !n.has(ps)) n.set(ps, 0)" in H)
sql = open(os.path.join(WURZEL, "sql", "2026-11-30_sv1_fundednext_server2.sql"), encoding="utf-8").read()
pruef("SQL nur Vorschlag, Prüfschritt zuerst", "NICHT EINGESPIELT" in sql and sql.index("select id") < sql.index("update public.accounts"))

print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} FEHLER: {FEHLER}")
sys.exit(1 if FEHLER else 0)
