"""Selbsttest MP1 (30.11.2026, Finn: „Ich glaube, es hat nicht funktioniert, dass es auch am PC hinzugefügt wurde“ — Konto am MacBook über
Review → Nachfolger für Marco angelegt, Echo am PC der ID kam nicht). Prüft im Text von prophos.html, dass der Echo-Nachzügler am PC-Tab
die Kontenliste aus der DB nachlädt, bevor er sucht: schlanke Abfrage (nur id, eigene ID, MT5, letzte 7 Tage), höchstens alle 3 min,
danach loadAccountsFromSupabase nur bei fehlender id, kein Dauer-Neuladen für Konten, die rowToAccount verwirft.

Aufruf: python3 tools/selftest_mp1_nachzuegler.py   → „ALLES GRÜN“ oder Exit 1."""
import os
import re
import sys

fehler = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        fehler.append(name)


html = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prophos.html"), encoding="utf-8").read()
a = html.index("async function mtcNachzueglerListeFrisch(seit)")
b = html.index("async function mtcNachzueglerEinrichten()")
frisch = html[a:b]
nachz = html[b:html.index("if(typeof MT5_LOCAL !== 'undefined' && MT5_LOCAL){", b)]

pruef("höchstens alle 3 min", "Date.now() - _mtcNachzDbAt < 180000" in frisch)
pruef("schlanke Abfrage: nur id, eigene ID, MT5, seit 7 Tagen, begrenzt",
      re.search(r"from\('accounts'\)\.select\('id'\)\.eq\('user_id', uid\)\.ilike\('cred_platform', 'mt5'\)\s*\.gte\('created_at'", frisch) is not None
      and ".limit(200)" in frisch)
pruef("Neuladen nur, wenn eine id in der Liste fehlt", "if(fehlt.length){" in frisch and "await loadAccountsFromSupabase()" in frisch)
pruef("kein Dauer-Neuladen für verworfene Konten", "_mtcNachzVergeblich.add(id)" in frisch and "!_mtcNachzVergeblich.has(id)" in frisch)
i_frisch, i_accs = nachz.find("await mtcNachzueglerListeFrisch(seit)"), nachz.find("const accs = (typeof accounts")
pruef("Nachzügler lädt ZUERST nach, liest DANACH die Liste", 0 < i_frisch < i_accs)
pruef("Fehler beim Nachladen bricht den Nachzügler nicht ab", "try{ await mtcNachzueglerListeFrisch(seit) }catch(_){}" in nachz)
pruef("Nachzügler läuft weiter nur am PC-Tab (MT5_LOCAL) und nie im Neben-Tab",
      "if(window._tabNebenSofort) return" in nachz and "if(typeof MT5_LOCAL === 'undefined' || !MT5_LOCAL || _mtcNachzLaeuft) return" in nachz)

print("ALLES GRÜN" if not fehler else f"{len(fehler)} FEHLER: {fehler}")
sys.exit(1 if fehler else 0)
