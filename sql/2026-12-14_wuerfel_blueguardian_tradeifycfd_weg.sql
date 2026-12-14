-- Firmen-Würfel für Blue Guardian und Tradeify CFD aufgehoben (Finn 14.12.2026: „den Würfel wieder eins zu eins aufheben … mit der
-- gleichen Wahrscheinlichkeit wieder gehandelt wie bei den anderen Prop-Firmen“). Seit 03.12.2026 handelten Konten dieser zwei Firmen
-- nur an 55 % (HT) bzw. 50 % (Emins Gruppe) der Tage. Ohne Zeile gilt wieder nur der normale Würfel des Planers (HT 90 %, Firma je ID 95 %;
-- Emins Gruppe ohne eigene Zeile 100 %). Wirkt ab dem nächsten Planer-Lauf; der Wurf je Konto und Tag ist fest, heute kommen also die
-- Konten dazu, deren Wurf zwischen alter und neuer Schwelle liegt.
-- Rückweg:
--   insert into planer_handel_wuerfel (planer, gruppe, pct) values
--     ('firma:blueguardian', '', 55), ('firma:tradeifycfd', '', 55),
--     ('firma:blueguardian', '90c616f3-3ec1-49cb-b3ba-8a267d0a43df', 50), ('firma:tradeifycfd', '90c616f3-3ec1-49cb-b3ba-8a267d0a43df', 50);
delete from public.planer_handel_wuerfel where planer in ('firma:blueguardian', 'firma:tradeifycfd');
