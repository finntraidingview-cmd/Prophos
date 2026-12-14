-- FALSCHER TRADE WEG: Artur (Emins Gruppe) · FTMO Futures 50k FTMO232547 → Funded (Finn 14.12.2026).
-- Finn: „Der 47er hat versehentlich einen Trade unter Radar … falscher P&L beim Master, weil ich beim Balance-Lesen von Hand das Konto gewechselt
-- habe … Den bitte einfach löschen, weil dieser Trade so nicht passiert ist.“
--
-- Befund: Plan e0af8c88-88da-4b19-bdb9-4b76806da773 (Funded-Planer, BUY 2 NQ, Start 18:39 Dubai). Puls klickte Senden, sah aber weder Fill noch
-- Position („Ergebnis UNKLAR“). Die Endlesung nahm die Balance des Nachbarkontos FTMO543557 (54.655,84) → master_pl +4.655,84. Echte Balance des
-- Kontos FTMO232547: 50.000,00 (TradingView, gelesen 18:46 Dubai) — der Master-Trade hat nie stattgefunden.
-- ACHTUNG: der Fusion-Gegenhedge dazu lief wirklich (Ticket 268564438, 6,46 Lot, 18:39:13–18:40:53 Dubai, +148,40 €). Mit dem Plan verschwindet
-- dieser Betrag aus den Gesamtkosten des Kontos.
--
-- Der Lösch-Trigger trade_plans_a03_geloescht legt die Zeile in trade_plans_geloescht ab (Rückweg von dort).

delete from public.trade_plans
 where id = 'e0af8c88-88da-4b19-bdb9-4b76806da773'
   and master_account_id = '37c9d1f1-b271-4ec0-b3b9-9bc5fa743725'
   and status = 'review';
