-- Atlas-Ablauf „FTMO Futures · bestanden → Agreement zeichnen" — ENTWURF, aktiv = false (Finn diktiert am 03.12.2026 am PC von Chris, pc-c19p2l).
-- Vorlage: Lucid-Zeile aus sql/2026-12-03_ki_firma_ablauf.sql.
-- Regel 1 (Finn ~11:40 Dubai): „Wenn bei FTMO Futures ein Account gepasst wird, angenommen am Donnerstag, dann muss man immer warten bis zum Freitag,
--   bis man den Kontrakt zeichnen kann (weil die Accounts immer End of Day erst akkreditiert werden) … immer warten bis zum nächsten Tag."
-- Regel 2: „Der Tag beginnt ja Dubai-Zeit 3:00 nachts … von 3:00 nachts bis 12:00 Uhr. Innerhalb von dieser Zeit wird dann einmal die Prop Firm geöffnet."
-- Schritte: von Finn grob angesagt, im Lauf 7f9e833b (Chris …943996, 03.12. 11:49 Dubai) bestätigt; Schritt 5 „Confirm & Sign" kam erst im ersten Lauf
--   0e0b1531 zum Vorschein (Atlas blieb davor stehen). Ergebnis danach: „Under Review · Signature Submitted" — die neue Kontonummer steht dann NOCH NICHT da.
-- Noch offen, deshalb aus: (a) Wartenart „frühestens am nächsten Kalendertag 03:00–12:00 Dubai" (Tabelle kennt nur Minuten → min/max sind Platzhalter),
--   (b) Nummern-Muster und wann/wo die Funded-Nummer nach der Prüfung erscheint, (c) dauerhafte Freigabe fürs Zustimmen (bisher nur für …943996 angesagt).
insert into public.ki_firma_ablauf (firma, ereignis, aktiv, min_minuten, max_minuten, lesezeichen, schritte, notiz, nummer_muster, freigabe)
values ('FTMO Futures', 'bestanden', false, 720, 2880, 'FTMO Futures',
        'Ziel: beim bestandenen Konto das Agreement zeichnen. Zeitfenster: am Tag NACH dem Bestehen, zwischen 03:00 und 12:00 Uhr Dubai. Lesezeichen „FTMO Futures“ (nicht „FTMO“) öffnen. Unter „Account Overview“ steht beim Konto „Passed“. (1) Bei diesem Konto auf „Sign Agreement“. (2) „Continue to Agreement“. (3) Kästchen „I acknowledge and confirm this agreement“ anhaken. (4) „Sign Agreement“. (5) Dialog „Confirm Signing“: „Confirm & Sign“. Danach steht unter „Sim-Funded Agreements“: „Under Review“ / „Signature Submitted“ — die neue Kontonummer kommt erst nach der Prüfung durch FTMO. Tab schließen.',
        'ENTWURF Finn 03.12.2026 — erster Lauf Chris …943996 gezeichnet (Auftrag 7f9e833b). Offen: Wartenart „nächster Tag 03:00–12:00 Dubai“, Nummern-Muster, dauerhafte Freigabe fürs Zustimmen.',
        null, 'sofort')
on conflict (firma, ereignis) do update set schritte = excluded.schritte, notiz = excluded.notiz, updated_at = now();
