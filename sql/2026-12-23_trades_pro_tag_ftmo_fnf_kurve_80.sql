-- Planer-Variation, Nachzug (Finn 23.12.2026: „FTMO Futures und FundedNext Futures gehört auch dazu, zu den mehreren Trades pro Tag“ und
-- „nicht mehr zu 90 % … Mach das auf: zu 80 % sind wir in den oberen 85 % drin. Dann ein bisschen runterfahren“).
--
-- (A) Trades pro Tag (WS2) zusätzlich für FTMO Futures und FundedNext Futures — damit laufen alle vier Tagesbild-Firmen (Tradeify, Lucid,
--     FundedNext Futures, FTMO Futures) mit 1–4 Trades (Anteile 80/10/6/4, sql/2026-12-23_trades_pro_tag_80_10_6_4.sql).
--     Voraussetzung im Code (app.py tt_folge_rechnen, gleicher Commit): bei FTMO Futures bleiben alle SL eines Tages zusammen unter dem
--     Daily Loss 1.000 $ minus Puffer 100 $ — vorher hätte ein Folge-Trade wieder den vollen SL 700–800 $ bekommen.
-- (B) Tagesziel-Kurve Futures flacher: oberstes Band 85–100 % der Range mit 80 % (vorher 90–100 % mit 85 %), darunter 10 / 5 / 3 / 2 %.
--     Der freie 15-%-Wurf kommt wie bisher obendrauf. Verlust-Kurve unverändert (Standard im Code).
--
-- Zurück: (A) ftmofutures/fundednextfutures wieder aus tagesteilung.firmen nehmen; (B) Schlüssel variation.gewinn löschen
--         (update auto_plan_regeln set regeln = regeln #- '{variation,gewinn}' where id = 1) = wieder der Standard 85/8/4/2/1.

update auto_plan_regeln
   set regeln = jsonb_set(
                  jsonb_set(regeln, '{tagesteilung,firmen}',
                            '["fundednext", "fundingpips", "the5ers", "ftmo", "blueguardian", "tradeifycfd", "tradeify", "lucidtrading", "fundednextfutures", "ftmofutures"]'::jsonb),
                  '{variation,gewinn}',
                  '[[85, 100, 80], [65, 85, 10], [40, 65, 5], [20, 40, 3], [0, 20, 2]]'::jsonb),
       updated_at = now()
 where id = 1;
