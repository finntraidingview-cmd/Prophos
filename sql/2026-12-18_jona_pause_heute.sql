-- JONA: HEUTE KEIN TRADE MEHR (18.12.2026 ~17:30 Dubai, Finn: „bitte bei jona kein trade heute mehr machen“ + „den planer bei jona
-- bitte komplett ausstellen für heute, keine balance lesung oder nix“). Jona = fcd47013-9bc8-4278-8768-5f8dec5fafcf.
-- Gleicher Handgriff wie 2026-10-14_schluss_fuer_heute.sql, nur für diese eine ID: geplante, noch nicht gestartete Pläne auf
-- unbestätigt + Marke mt5_baseline.puls_pause — PC-Tab und DB-Claim-Guard starten sie nie, „bestätigen“ macht sie nicht wieder scharf,
-- das Nachholen (an_tick) fasst nur bestätigte an. Nichts gelöscht: die Pläne belegen ihre Konten weiter, der Nachplan-Takt legt also
-- nichts Neues an. Der beendete Trade (FundedNext …59390, Review) bleibt unberührt.
-- Betroffen: Lucid …0017 (17:40), FundedNext …26486 (18:12), Lucid …0020 (18:50 Dubai).
update public.trade_plans
   set auto_bestaetigt_at = null,
       mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('puls_pause', jsonb_build_object(
         'at', to_char(now() at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
         'grund', 'Jona: heute kein Trade mehr (Finn 18.12.2026)',
         'bestaetigt_war', auto_bestaetigt_at is not null))
 where user_id = 'fcd47013-9bc8-4278-8768-5f8dec5fafcf'
   and status = 'planned' and start_um_gestartet_at is null and started_at is null and orbit_gesendet_at is null
   and not (mt5_baseline ? 'puls_pause');

-- RÜCKWEG: nicht nötig — der Nachtlauf räumt unbestätigte, nie gestartete Auto-Pläne des Vortags selbst weg und plant den neuen Tag.
-- Nur falls Jona noch HEUTE wieder traden soll:
-- update public.trade_plans set auto_bestaetigt_at = now(), mt5_baseline = mt5_baseline - 'puls_pause'
--  where user_id = 'fcd47013-9bc8-4278-8768-5f8dec5fafcf' and status = 'planned' and mt5_baseline->'puls_pause'->>'grund' like 'Jona: heute kein Trade%';

-- NACHTRAG 16:45 Dubai (Finn: „den planer bei jona bitte komplett ausstellen für heute, keine balance lesung oder nix“):
-- 1. Alle Konten der ID bekommen handeln_ab = 19.12.2026 — der vorhandene Riegel „erst morgen handeln“ (10.12.2026): alle Planer
--    (ap/gp/fdp/fcp + WD-Plan-Anlage) lassen sie heute sichtbar aus, ab dem 19.12. gilt er von selbst nicht mehr. Kein Haken umgestellt,
--    nichts zurückzustellen. Vorher hatte kein Konto der ID einen Wert in handeln_ab.
-- 2. Die drei stillgelegten Pläne gelöscht (nie gestartet, nie gesendet) — sonst liest der Balance-Takt geplante Pläne mit alter
--    Balance nach (Quelle B). Mit dem Riegel aus 1. plant niemand sie heute neu.
update public.accounts set handeln_ab = date '2026-12-19'
 where user_id = 'fcd47013-9bc8-4278-8768-5f8dec5fafcf' and (handeln_ab is null or handeln_ab < date '2026-12-19');
delete from public.trade_plans
 where user_id = 'fcd47013-9bc8-4278-8768-5f8dec5fafcf' and status = 'planned'
   and start_um_gestartet_at is null and started_at is null and orbit_gesendet_at is null
   and mt5_baseline->'puls_pause'->>'grund' like 'Jona: heute kein Trade%';
-- RÜCKWEG noch heute: update public.accounts set handeln_ab = null where user_id = 'fcd47013-9bc8-4278-8768-5f8dec5fafcf' and handeln_ab = date '2026-12-19';
