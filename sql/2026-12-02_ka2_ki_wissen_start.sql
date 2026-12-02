-- KA2 (02.12.2026, Finn): Start-Wissen für den KI-Kopf — nur Daten, Tabelle ki_wissen baut Slave 1 (firma, aufgabe, inhalt, version).
-- Schreibt je (firma, aufgabe) nur, wenn dort noch nichts steht. Inhalt = ki_kopf.START_WISSEN (gleicher Text).

insert into ki_wissen (firma, aufgabe, inhalt, version)
select 'Tradeify', 'challenge_bestanden', '1. Tradeify-Dashboard öffnen (bereits angemeldet).
2. Beim bestandenen Konto „Upgrade zu Funded“ wählen.
3. Immer die Variante Flex (5 Winning Days) wählen — nie Daily Payouts.
4. Seite neu laden.
5. Der neue Funded-Account erscheint unter „Accounts“ — Namen/Nummer im Bericht nennen.', 1
where not exists (select 1 from ki_wissen where firma = 'Tradeify' and aufgabe = 'challenge_bestanden');

insert into ki_wissen (firma, aufgabe, inhalt, version)
select 'FundedNext', 'challenge_bestanden', '1. FundedNext-Dashboard öffnen (bereits angemeldet) → „Inaktive Accounts“.
2. Den bestandenen Account öffnen → „Upgrade Account“.
3. FundedNext braucht ~2 Tage → spaeter melden (Merkzettel: Upgrade angestoßen am …).
4. Nach der Mail: Account → „Login Infos“.
5. Für die Login-Infos wird ein Code aus der Mail verlangt — Version 0: braucht_finn (Zugangsdaten überträgt später der Helfer).', 1
where not exists (select 1 from ki_wissen where firma = 'FundedNext' and aufgabe = 'challenge_bestanden');
