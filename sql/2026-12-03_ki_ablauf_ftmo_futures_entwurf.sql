-- Atlas-Ablauf „FTMO Futures · bestanden → Funded aktivieren" — ENTWURF, aktiv = false (Finn diktiert die Regeln am 03.12.2026 am PC von Chris,
-- pc-c19p2l; die Schritte folgen nach dem ersten gemeinsamen Lauf). Vorlage: Lucid-Zeile aus sql/2026-12-03_ki_firma_ablauf.sql.
-- Grundregel 1 (Finn 03.12.2026 ~11:40 Dubai): „Wenn bei FTMO Futures ein Account gepasst wird, angenommen am Donnerstag, dann muss man immer warten
-- bis zum Freitag, bis man den Kontrakt zeichnen kann (weil die Accounts immer End of Day erst akkreditiert werden) … immer warten bis zum nächsten Tag."
-- min_minuten/max_minuten sind PLATZHALTER: die Tabelle kennt nur „Minuten nach Bestehen", die Regel heißt aber „frühestens am nächsten Kalendertag".
-- Solange das im Code (app.py ki_ablauf_warte_min) nicht als eigene Wartenart gebaut ist, bleibt die Zeile aus.
insert into public.ki_firma_ablauf (firma, ereignis, aktiv, min_minuten, max_minuten, lesezeichen, schritte, notiz, nummer_muster, freigabe)
values ('FTMO Futures', 'bestanden', false, 720, 2880, 'FTMO Futures', '',
        'ENTWURF Finn 03.12.2026 — Regel 1: nach dem Bestehen frühestens am NÄCHSTEN TAG aktivieren (Vertrag zeichnen), FTMO schreibt bestandene Konten erst End of Day gut. Schritte, Nummern-Muster und Freigabe fehlen noch.',
        null, 'sofort')
on conflict (firma, ereignis) do update set notiz = excluded.notiz, updated_at = now();
