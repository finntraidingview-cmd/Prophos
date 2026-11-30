#!/usr/bin/env python3
"""Selbsttest TA1 „Sprachnachrichten in der To-do-App“ (30.11.2026, Finn: „kannst du in die To-do-App auch Audios mit einbauen“).

Aufruf: python3 tools/selftest_ta1_todo_audio.py   → „ALLES GRÜN“ oder Exit 1.
Ohne Netz. Das App-Script wird in JavaScriptCore geparst (osascript -l JavaScript), dauerText läuft echt; der Rest prüft den Quelltext
von todo/index.html, der Edge Function supabase/functions/todo/index.ts und sql/2026-11-30_todo_audio.sql (Raum-Trennung, Bucket,
Push-Text, Aufräumen). Den Weg Aufnahme → Vorschau → Senden → Player hat der Boot-Test im Browser mit Test-Mikrofon geprüft."""
import os
import re
import subprocess
import sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = open(os.path.join(W, "todo", "index.html"), encoding="utf-8").read()
T = open(os.path.join(W, "supabase", "functions", "todo", "index.ts"), encoding="utf-8").read()
Q = open(os.path.join(W, "sql", "2026-11-30_todo_audio.sql"), encoding="utf-8").read()
FEHLER = []


def pruef(name, ok):
    print(("  ok  " if ok else "  FEHLER ") + name)
    if not ok:
        FEHLER.append(name)


JS = re.search(r"<script>\n(.*)</script>", H, re.S).group(1)
dt = re.search(r"const dauerText = .*?;\n", JS).group(0)
# 1) ganzes Script parsen, 2) dauerText rechnen
jsc = ("ObjC.import('Foundation'); var s = $.NSString.stringWithContentsOfFileEncodingError(" + repr(os.path.join(W, "todo", "index.html")) + ", 4, null).js;"
       "var m = s.match(/<script>\\n([\\s\\S]*)<\\/script>/); new Function(m[1]);"
       + dt + "JSON.stringify([dauerText(0), dauerText(3.4), dauerText(59.6), dauerText(120), dauerText(-5), dauerText(undefined)]);")
try:
    aus = subprocess.run(["osascript", "-l", "JavaScript", "-e", jsc], capture_output=True, text=True, timeout=60)
    R = aus.stdout.strip()
except Exception as e:  # noqa: BLE001
    R = ""
    print("  JSC:", type(e).__name__)
pruef("App-Script parst (JavaScriptCore)", R.startswith("["))
pruef(f"dauerText 0:00 / 0:03 / 1:00 / 2:00 / 0:00 / 0:00 ({R})", R == '["0:00","0:03","1:00","2:00","0:00","0:00"]')

# ── App ──
pruef("Mikro-Knopf im Chat und beim Anlegen, eigene Verdrahtung", 'id="det-mikro"' in H and 'id="neu-mikro"' in H
      and "mikroVerdrahten($('det-mikro'), 'chat');" in H and "mikroVerdrahten($('neu-mikro'), 'neu');" in H)
pruef("Tippen = Start/Stopp, Halten = loslassen stoppt", "HALTEN_AB = 450" in H and "if (!startetHier) return aufnahmeStopp();" in H
      and "Date.now() - druck >= HALTEN_AB" in H)
pruef("max. 2 min, danach automatisch Stopp", "TON_MAX = 120" in H and "if (aufnSek() >= TON_MAX) return aufnahmeStopp();" in H)
pruef("Format nach Gerät: mp4/aac zuerst (spielt überall), sonst webm/opus", "['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus']" in H)
pruef("doppelter Start/Stopp vor der Mikro-Freigabe: Generationszähler, alter Strom wird gestoppt", "const lauf = ++REC.lauf;" in H
      and "if (lauf !== REC.lauf || REC.ziel !== ziel){ strom.getTracks().forEach(t => t.stop()); return; }" in H and "else { REC.lauf++; REC.ziel = null;" in H)
pruef("start() abgesichert, Takt schreibt nur die Zeit (Knöpfe bleiben klickbar)", "try { REC.mr.start(1000); } catch(e){ return aus(" in H
      and "document.querySelectorAll('.aufn-zeit').forEach(z => { z.textContent = dauerText(aufnSek()); });" in H)
pruef("Neues To-do: unlesbare Aufnahme → Hinweis statt still ohne Ton", "if (NEU.ton && !ton){" in H)
pruef("Mikro-Freigabe sauber: verweigert/kein Mikro/kein Browser → Hinweis", "NotAllowedError" in H and "Kein Mikrofon gefunden" in H
      and "Dieser Browser kann hier nicht aufnehmen" in H)
pruef("Mikrofon nach der Aufnahme sofort frei (Tracks gestoppt)", "REC.strom.getTracks().forEach(t => t.stop());   // Mikro-Anzeige" in H)
pruef("Vorschau: abspielen, verwerfen, senden; Fehler behält die Aufnahme",
      "data-aufn=\"weg\"" in H and "if (CHAT_TON) return tonSenden();" in H and "if (!j){ CHAT_TON = ton; tonZeichnen(); return; }" in H)
pruef("Schließen während der Aufnahme verwirft sie", "function detailZu(){ if (REC.ziel === 'chat') aufnahmeStopp(true);" in H
      and "function neuZu(){ if (REC.ziel === 'neu') aufnahmeStopp(true);" in H)
pruef("Player im Verlauf (To-do, Chat-Blase) mit Dauer, ein Player für alle",
      "${t.audio ? `<div style=\"margin-top:10px\">${tonKnopf(t.audio, t.dauer)}</div>` : ''}" in H and "${m.audio ? tonKnopf(m.audio, m.dauer) : ''}" in H
      and "const SPIELER = new Audio()" in H)
pruef("Karte zeigt 🎤 Dauer", "<span class=\"pille chat\">🎤 ${dauerText(t.dauer)}</span>" in H)
pruef("Audio-Links je festem Schlüssel gemerkt (kein Neuzeichnen alle 15 s)", "x.audio = TON[x.ak] = TON[x.ak] || x.audio" in H)
pruef("Neues To-do nur mit Sprachnachricht anlegbar, nicht während der Aufnahme",
      "(!$('neu-text').value.trim() && !NEU.bild && !NEU.ton) || nimmt" in H)
pruef("URL im Player escaped", 'data-ton="${esc(url)}"' in H)

# ── Edge Function ──
pruef("eigener privater Bucket, Formate begrenzt, Größe begrenzt", 'const AUDIO = "todo-audio";' in T and "AUDIO_ARTEN" in T and "b64.length * 0.75 > AUDIO_MAX" in T)
pruef("nur data:audio/ angenommen", 'daten.startsWith("data:audio/")' in T)
pruef("Mime-Typ ohne codecs (data:audio/webm;codecs=opus;base64 → audio/webm)", '.split(";")[0].toLowerCase()' in T)
pruef("Raum-Trennung: Nachricht nur an To-do dieses Raums (todo() mit .eq raum), Liste nur Raum-Zeilen",
      'const t = await todo(); if (!t) return antwort({ fehler: "weg" }, 404);\n      const text = String(b.text || "").trim().slice(0, 2000);\n      const audio_pfad = await audioAblegen(b.audio, t.id);' in T
      and '.eq("id", b.id).eq("raum", R.raum)' in T and 'sb.from("todo_eintraege").select(feld).eq("raum", R.raum)' in T)
pruef("signierte Links nur für Pfade aus Zeilen dieses Raums", "const tonPfade = [...zeilen.map((z) => z.audio_pfad), ...nz.map((n) => n.audio_pfad)]" in T)
pruef("Push „🎤 Sprachnachricht“ (Chat und neues To-do ohne Text)", 'text || "🎤 Sprachnachricht"' in T and '(audio_pfad ? "🎤 Sprachnachricht" : "Siehe Bild")' in T)
pruef("Text oder Audio nötig", 'if (!text && !audio_pfad) return antwort({ fehler: "leer" }, 400);' in T)
pruef("Fehlgeschlagene Zeile → Datei wieder weg", T.count("if (audio_pfad) await sb.storage.from(AUDIO).remove([audio_pfad]);") == 3)
pruef("Löschen nimmt Audio des To-dos und seines Chats mit", "if (toene.length) await sb.storage.from(AUDIO).remove(toene);" in T)
pruef("Function vor dem SQL: Liste läuft ohne Audio weiter, nach 5 min neuer Versuch", "OHNE_AUDIO = true; OHNE_AUDIO_SEIT = Date.now(); [offen, zu] = await lesen(basis);" in T
      and "Date.now() - OHNE_AUDIO_SEIT > 300_000" in T)
pruef("Größe vor dem Dekodieren geprüft", T.index("b64.length * 0.75 > AUDIO_MAX") < T.index("const bin = atob(b64)"))

# ── SQL ──
pruef("SQL: Spalten + privater Bucket, nicht eingespielt", "NICHT EINGESPIELT" in Q and "add column if not exists audio_pfad" in Q
      and "'todo-audio', 'todo-audio', false" in Q and Q.count("audio_dauer int") == 2)
pruef("SQL-Mime-Liste deckt die Function", all(f"'{m}'" in Q for m in re.findall(r'"(audio/[a-z0-9-]+)":', T)))

print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} FEHLER: {FEHLER}")
sys.exit(1 if FEHLER else 0)
