-- ST2/AU3 · Emins Gruppe: zwei verwaiste Echo-Pläne nachholen (Start 23:26 UTC scheiterte bei beiden zur selben Minute an „TypeError: Failed to fetch“). — EINGESPIELT 02.12.2026 07:05 UTC.
-- PCs laufen wieder: mt5_live pc-onkrbk / pc-na1q6b Herzschlag 1–5 s alt (02.12.2026 07:04 UTC).
-- Emin · Tradeify CFD …3019 P1 (buy, baaf2180): 11:21:30 Dubai = 07:21:30 UTC — ≥ 5 min zu den übrigen Starts der ID (Tradeify 10:52, BG 11:38, Tradeify 12:45), keine andere Tradeify-CFD-Order der ID.
-- Ahmad · Blue Guardian …4035 P1 (buy, fef98ee6): 12:53:10 Dubai = 08:53:10 UTC — ≥ 60 min nach dem BG-Sell der ID um 11:46 (Gegenrichtung je ID × Firma), ≥ 5 min zu The5%ers 12:02.
-- Weg wie feedback-nachplanen-per-supabase: start_um neu, Claim zurück, start_fehler.status neu; Guard planned + nie gestartet/gesendet.
-- Rückweg: update public.trade_plans set start_um = '2026-12-01 23:06:00+00' where id = 'baaf2180-1293-4ce3-acc5-c7ee2adf477d' and status = 'planned' and started_at is null;
--           update public.trade_plans set start_um = '2026-12-01 23:24:00+00' where id = 'fef98ee6-e462-4e8e-be68-d43b7bb10931' and status = 'planned' and started_at is null;
update public.trade_plans
   set start_um = v.neu, start_um_gestartet_at = null,
       mt5_baseline = jsonb_set(coalesce(mt5_baseline, '{}'::jsonb), '{start_fehler,status}', '"neu"', true), updated_at = now()
  from (values ('baaf2180-1293-4ce3-acc5-c7ee2adf477d'::uuid, '2026-12-02 07:21:30+00'::timestamptz),
               ('fef98ee6-e462-4e8e-be68-d43b7bb10931'::uuid, '2026-12-02 08:53:10+00'::timestamptz)) v(id, neu)
 where trade_plans.id = v.id and trade_plans.status = 'planned' and trade_plans.started_at is null and trade_plans.orbit_gesendet_at is null;
