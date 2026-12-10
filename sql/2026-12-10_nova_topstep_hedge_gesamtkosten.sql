-- NV2 HEDGE-BETRAG BEI TOPSTEP-NOVA = GESAMTKOSTEN (Finn 10.12.2026)
-- Anlass: HT-Plan 1666d735 (150k …39898032, Balance 158.592 $) war mit 903 € Hedge vorgemerkt — der hochgerechnete Kontowert
-- (Kauf × Chance ÷ Chance frisch). Finn: „nope ist falsch … frisch wird genau der Kauf gehedgt, 237. Gewinnt der Account, verlieren
-- wir auf dem Live-Account auch noch 237 → Gesamtkosten 237 × 2 … immer die Gesamtkosten aufs Max Drawdown (4,5k)“.
--
-- (1) Firmen-Regel Topstep: hedge_wert = 'gesamtkosten'. ah_tick (app.py) hedgt dann Kauf + Hedge-Verluste − Hedge-Gewinne des Kontos
--     statt des Kontowerts. Steht am Standard (HT) und gilt damit auch für Emins Gruppe (Standard + Abweichung). Apex, Lucid usw. unverändert.
--     Wirkt erst mit dem app.py-Stand, der das Feld liest.
-- (2) Emins Nova-Trade 494253ae (10.12., Master −1.667,56 $): der Fusion-Hedge schloss mit +88,74 € (mt5_baseline.hedge.pl), das automatische
--     Ketten-Abhaken schrieb aber slave_pl = null. Wert nachtragen, sonst fehlt der Hedge-Gewinn in den Gesamtkosten (237 € statt 148 €).
--     Eine wd_hedge-Buchung in Finanzen entsteht dadurch NICHT — die macht nur das Abhaken im Radar.
--
-- Rückbau: (1) Feld wieder entfernen:
--   update auto_plan_regeln set regeln = jsonb_set(regeln, '{firmen}', (select jsonb_agg(case when lower(f->'namen'->>0) = 'topstep'
--     then f - 'hedge_wert' else f end order by o) from jsonb_array_elements(regeln->'firmen') with ordinality x(f, o))) where id = 1;
--   (2) update trade_plans set slave_pl = null where id::text like '494253ae%';

update auto_plan_regeln
   set regeln = jsonb_set(regeln, '{firmen}', (
         select jsonb_agg(case when lower(f->'namen'->>0) = 'topstep' then f || '{"hedge_wert":"gesamtkosten"}'::jsonb else f end order by o)
           from jsonb_array_elements(regeln->'firmen') with ordinality x(f, o))),
       updated_at = now()
 where id = 1;

update trade_plans
   set slave_pl = 88.74
 where id::text like '494253ae%' and status = 'completed' and slave_pl is null
   and (mt5_baseline->'hedge'->>'pl')::numeric = 88.74;
