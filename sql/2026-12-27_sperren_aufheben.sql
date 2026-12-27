-- Alle Pausen der letzten Tage aufheben (Finn 27.12.2026: „ab morgen quasi keine Sperre mehr für gar nichts. Jede einzelne ID
-- soll ganz normal handeln, so wie immer … jede Propfirm … alles soll gehandelt werden wie immer").
-- Aufgehoben werden nur die zeitweisen Pausen vom 23.–25.12. Die von Hand gepflegte Sperr-Matrix (vorrat_matrix, ältere Einträge)
-- und die Feiertags-Riegel (greifen nur an CME-Feiertagen, nächster: 01.01.2027) bleiben, wie sie sind.

-- 1) FTMO Futures wieder an, alle IDs (Rückweg aus sql/2026-12-23_ftmo_futures_pause.sql).
update public.auto_plan_regeln
   set regeln = jsonb_set(regeln, '{firmen}', (
         select jsonb_agg(case when f->'namen' ? 'ftmofutures' then f || '{"planen": true}'::jsonb else f end order by o)
           from jsonb_array_elements(regeln->'firmen') with ordinality as t(f, o))),
       updated_at = now()
 where id = 1;
update public.funded_plan_regeln
   set firmen = (select jsonb_agg(case when f->'namen' ? 'ftmofutures' then f || '{"an": true}'::jsonb else f end order by o)
                   from jsonb_array_elements(firmen) with ordinality as t(f, o)),
       updated_at = now()
 where id = 1;
update public.accounts a set wd_farm = true
  from public.ftmo_futures_pause_20261223_wd w where a.id = w.id and a.deaktiviert_at is null;

-- 2) FTMO Futures bei Chris und Julian wieder an (Rückweg aus sql/2026-12-23_ftmo_futures_aus_chris_julian.sql).
--    Anlass der Sperre war ein Login-Problem (TradingView zeigte nach dem Tradovate-Login kein Konto) — ob das behoben ist, ist ungeprüft.
update public.accounts set deaktiviert_at = null
 where user_id in ('7b1bc9a3-94d3-4603-a232-c10fc2df3262', 'f6e166c1-d77c-45b0-8d0a-52dd22290112')
   and firm = 'FTMO Futures' and deaktiviert_at = timestamptz '2026-12-23 03:00:00+00';
update public.vorrat_matrix set status = 'frei', geaendert_at = now()
 where user_id in ('7b1bc9a3-94d3-4603-a232-c10fc2df3262', 'f6e166c1-d77c-45b0-8d0a-52dd22290112') and firma = 'FTMO Futures';

-- 3) Die zwei am Feiertag pausierten Pläne von Julian (5eb821b6 FundedNext Futures, 2aee1e20 Lucid): Pause weg, Bestätigung wie vorher.
update public.trade_plans
   set auto_bestaetigt_at = case when (mt5_baseline->'puls_pause'->>'bestaetigt_war')::boolean then now() else auto_bestaetigt_at end,
       mt5_baseline = mt5_baseline - 'puls_pause'
 where id in ('5eb821b6-2d5c-484e-8bb4-ef9b3983eaff','2aee1e20-3e03-4e04-a2c8-3fabf7a927cd')
   and status = 'planned' and started_at is null and mt5_baseline ? 'puls_pause';

-- 4) accounts.handeln_ab = 28.12. läuft von selbst aus (Plantag 28.12. ist frei) — nichts zu tun.
