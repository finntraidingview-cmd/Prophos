-- TOPSTEP-PAUSE FÜR HEUTE (14.12.2026 ~19:00 Dubai). Finn: „Tu mal das ganze Topstep komplett pausieren für heute.“
-- Anlass: Rolltag — TopstepX handelt NQH27 (~26.618), der Kurs-Feed läuft noch auf Dezember (~26.340). Der Fusion-Hedge ging bei
-- 16 Challenges + 2 Winning Days nach 24–40 s wieder zu (Level im März-Preis gegen Dezember-Feed), Master lief ungehedged.
-- Code-Fix .2503 ist gepusht, aber noch nicht live belegt — bis Finn den Kontrakt geklärt hat, startet heute kein Topstep-Plan mehr.
--
-- Muster wie die früheren Puls-Pausen (memory prophos-puls-pause-lehren), leichte Form für EINEN Tag:
--   alle geplanten, nicht gestarteten TopstepX-Pläne (route tsv2, alle IDs): unbestätigt + Marke mt5_baseline.puls_pause.
--   Die Marke sperrt Bestätigen, Auto-Bestätigen und das Auto-Nachholen (Railway). start_um bleibt stehen (liegt in der Vergangenheit) —
--   der Nachtlauf um 02:00 plant die Konten deshalb normal auf den neuen Tag. Der Auto-Planer selbst bleibt AN.
--   coalesce(… ? 'puls_pause', false), weil mt5_baseline NULL sein kann.
-- Stand beim Pausieren: 5 Pläne (3 Challenges 16:26/16:27/17:24 Dubai, 2 Winning Days 07:31/09:35 Dubai), kein Topstep-Plan läuft.

update public.trade_plans
   set auto_bestaetigt_at = null,
       hedge_freigabe_at = null,
       mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('puls_pause', jsonb_build_object(
           'at', '2026-12-14T15:00:00Z',
           'grund', 'Topstep-Pause 14.12.2026 (Rolltag: TopstepX auf NQH27, Kurs-Feed auf Dezember) — Finn',
           'start_um_war', start_um,
           'bestaetigt_war', (auto_bestaetigt_at is not null),
           'freigabe_war', hedge_freigabe_at,
           'stillgelegt_at', now()))
 where route = 'tsv2' and status = 'planned' and started_at is null and orbit_gesendet_at is null
   and not coalesce(mt5_baseline ? 'puls_pause', false);

-- RÜCKWEG (nur falls ein Plan heute doch noch laufen soll — sonst plant der Nachtlauf neu):
-- update public.trade_plans
--    set auto_bestaetigt_at = case when (mt5_baseline->'puls_pause'->>'bestaetigt_war')::boolean then now() else null end,
--        hedge_freigabe_at = (mt5_baseline->'puls_pause'->>'freigabe_war')::timestamptz,
--        start_um = now() + interval '10 minutes', start_um_gestartet_at = null,
--        mt5_baseline = mt5_baseline - 'puls_pause'
--  where route = 'tsv2' and status = 'planned' and mt5_baseline->'puls_pause'->>'at' = '2026-12-14T15:00:00Z';
