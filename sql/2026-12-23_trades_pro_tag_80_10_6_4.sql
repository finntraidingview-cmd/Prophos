-- Trades pro Tag (WS2): ein Trade deutlich häufiger (Finn 23.12.2026: „1 Trade hoch auf 80 … 2 Trades auf 10, 3 und 4 Trades auf die
-- letzten Prozent noch aufteilen“ — wie bei der Range: mit sehr hoher Wahrscheinlichkeit am Optimum, hier = ein Trade).
-- Anteile für 1/2/3/4 Trades: 60/22/10/8 → 80/10/6/4. Gilt für alle Firmen der Liste tagesteilung.firmen
-- (Challenge CFD sowie Tradeify und Lucid), ab dem nächsten Planer-Lauf; schon gewürfelte Tage bleiben.
--
-- Zurück: anteile wieder [60,22,10,8] (Stand 21.12.2026, sql/2026-12-21_planer_variation_stufe1.sql).

update auto_plan_regeln
   set regeln = jsonb_set(regeln, '{tagesteilung,anteile}', '[80,10,6,4]'::jsonb),
       updated_at = now()
 where id = 1;
