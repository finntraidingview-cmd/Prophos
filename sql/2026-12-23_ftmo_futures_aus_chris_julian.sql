-- FTMO FUTURES KOMPLETT AUS bei Chris (7b1bc9a3…, pc-c19p2l) und Julian (f6e166c1…, pc-6qnjpu — NICHT Julian Tihar).
-- Finn 23.12.2026: „bei den beiden ID's bitte komplett ftmo future deaktiven“.
-- Anlass: Nach dem Tradovate-Login zeigt TradingView dort kein Konto (Chris 25 Fehlstarts in 24 h, Julian 1×).
-- Weg, alles vorhandene Riegel:
--   1. accounts.deaktiviert_at auf alle nicht archivierten FTMO-Futures-Konten (kein Planer, kein Farmer, keine Lesung, Claim gesperrt).
--   2. vorrat_matrix FTMO Futures → gesperrt (auch neue Konten werden nicht geplant). Vorher bei beiden „frei“.
--   3. Offene, nie gestartete Pläne: unbestätigt + mt5_baseline.puls_pause (Muster 2026-12-18_jona_pause_heute.sql). Nichts gelöscht.
-- Alle Konten dieses Laufs tragen denselben Zeitstempel, damit der Rückweg früher deaktivierte Konten (…764819) nicht mit anfasst.

begin;

update public.accounts a
   set deaktiviert_at = timestamptz '2026-12-23 03:00:00+00'
 where a.user_id in ('7b1bc9a3-94d3-4603-a232-c10fc2df3262', 'f6e166c1-d77c-45b0-8d0a-52dd22290112')
   and a.firm = 'FTMO Futures'
   and a.deaktiviert_at is null
   and not exists (select 1 from public.user_settings s
                    where s.user_id = a.user_id and s.key = 'archive'
                      and s.value->(a.id::text)->>'archived' = 'true');

update public.vorrat_matrix
   set status = 'gesperrt', geaendert_at = now()
 where user_id in ('7b1bc9a3-94d3-4603-a232-c10fc2df3262', 'f6e166c1-d77c-45b0-8d0a-52dd22290112')
   and firma = 'FTMO Futures';

update public.trade_plans
   set auto_bestaetigt_at = null,
       mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('puls_pause', jsonb_build_object(
         'at', to_char(now() at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
         'grund', 'FTMO Futures bei dieser ID aus (Finn 23.12.2026)',
         'bestaetigt_war', auto_bestaetigt_at is not null))
 where user_id in ('7b1bc9a3-94d3-4603-a232-c10fc2df3262', 'f6e166c1-d77c-45b0-8d0a-52dd22290112')
   and master_firm = 'FTMO Futures'
   and status = 'planned' and started_at is null
   and not (coalesce(mt5_baseline, '{}'::jsonb) ? 'puls_pause');

commit;

-- RÜCKWEG:
-- update public.accounts set deaktiviert_at = null
--  where user_id in ('7b1bc9a3-94d3-4603-a232-c10fc2df3262', 'f6e166c1-d77c-45b0-8d0a-52dd22290112')
--    and firm = 'FTMO Futures' and deaktiviert_at = timestamptz '2026-12-23 03:00:00+00';
-- update public.vorrat_matrix set status = 'frei', geaendert_at = now()
--  where user_id in ('7b1bc9a3-94d3-4603-a232-c10fc2df3262', 'f6e166c1-d77c-45b0-8d0a-52dd22290112') and firma = 'FTMO Futures';
