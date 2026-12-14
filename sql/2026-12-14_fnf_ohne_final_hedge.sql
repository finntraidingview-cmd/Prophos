-- FUNDEDNEXT FUTURES OHNE FINAL-HEDGE (Finn 14.12.2026, nach Aaron …6376: „nur Final-Hedge machen bei Tradeify / Lucid“).
-- Rückbau von FNF1 (sql/2026-11-25_fnf1_fundednext_futures_150k.sql) nur im Final-Hedge-Teil: 'fundednextfutures' raus aus
-- auto_plan_regeln.regeln.tradeify_final_hedge.firmen. Damit stellt Railway (tfh_tick) keinen FNF-Final-Trade mehr auf Orbit V3 + Gegenhedge um, und die
-- DB-Riegel (prophos_final_hedge_firma → prophos_final_hedge_firmen) greifen für FNF nicht mehr. Planen, Kauf und Mengen von FNF bleiben unverändert.

-- 1. Schalter
update public.auto_plan_regeln
   set regeln = jsonb_set(regeln, '{tradeify_final_hedge,firmen}', coalesce(regeln->'tradeify_final_hedge'->'firmen', '[]'::jsonb) - 'fundednextfutures'),
       updated_at = now()
 where id = 1 and (regeln->'tradeify_final_hedge'->'firmen') ? 'fundednextfutures';

-- 2. schon markierte, nicht gestartete FNF-Challenge-Final-Pläne zurück auf Orbit V2 ohne Hedge (wie tfh_zurueck), Marke hedge_art raus
--    (Stand 14.12.2026 19:15 Dubai: Julian …6788, Simon …2449, Julian …8132)
update public.trade_plans
   set orbit_v3 = false, hedge_eur = null, hedge_faktor = null, multiplier = null, master_risk = null, slave_risk = null,
       mt5_baseline = (mt5_baseline - 'hedge_art')
         || jsonb_build_object('tradeify_hedge', coalesce(mt5_baseline->'tradeify_hedge', '{}'::jsonb)
              || jsonb_build_object('status', 'zurueck', 'zurueck_at', now(), 'grund', 'FNF ohne Final-Hedge (Finn 14.12.2026)'))
 where status = 'planned' and start_um_gestartet_at is null and master_firm ilike '%fundednext%futur%'
   and mt5_baseline->>'hedge_art' = 'tradeify_final';
