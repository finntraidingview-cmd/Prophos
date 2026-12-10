-- Finn 10.12.2026: „plan die lucid und tradeify trades nach“.
-- Beide Pläne der ID 48f272b4 sind heute früh NICHT gestartet (Vorcheck verpasst_slave: am PC pc-2zc2we war im
-- Fusion-Terminal der Algo-Handel aus). Algo ist seit 16:34 Dubai wieder an. Die Pläne stehen noch als planned da,
-- hängen aber mit start_um_gestartet_at + altem Vorcheck fest → neue Startzeit, Start-Marke und Vorcheck zurück
-- (derselbe Weg wie „Uhrzeit ändern“ im Planer, tpStartUmSetzen). Sonst nichts am Plan geändert.
--   b36a0f94 Tradeify 150k …1362 (Winning Day, SELL 3)   → 16:53 Dubai
--   16ce0d46 Lucid 150k …0006 (Challenge, finaler Trade) → 17:11 Dubai

update trade_plans
   set start_um = '2026-12-10 12:53:20+00', start_um_gestartet_at = null, mt5_baseline = mt5_baseline - 'vorcheck'
 where id::text like 'b36a0f94%' and status = 'planned' and planned_for = '2026-12-10'
   and mt5_baseline->'vorcheck'->>'status' = 'verpasst_slave';

update trade_plans
   set start_um = '2026-12-10 13:11:40+00', start_um_gestartet_at = null, mt5_baseline = mt5_baseline - 'vorcheck'
 where id::text like '16ce0d46%' and status = 'planned' and planned_for = '2026-12-10'
   and mt5_baseline->'vorcheck'->>'status' = 'verpasst_slave';
