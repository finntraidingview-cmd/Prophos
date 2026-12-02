-- ST2 · Simon · FTMO …5167 Phase 1 · HT nachholen (Plan 28d41de8, Sell, Ketten-Neben-Trade Tag 1/2).
-- Ursache: Start 06:20 Dubai (02:20 UTC) lief ins Leere — „Copier-Panel auf diesem PC nicht erreichbar (ConnectionError)“ auf pc-pmqd8g.
-- Behoben: panel.py läuft wieder seit 07:33 MEZ (06:33 UTC), Port 8770 antwortet 200; Echo hat seitdem mehrere MT5-Trades der ID gestartet.
-- Neue Zeit 12:26:40 Dubai = 08:26:40 UTC: ≥ 60 min nach dem FTMO-Buy der ID um 11:14 (Gegenrichtung je ID × Firma), ≥ 5 min zu den übrigen
-- Starts (Apex 11:44, Tradeify 11:45, Lucid 12:08 / 12:43). Weg wie feedback-nachplanen-per-supabase (Finn 09.11.2026).
-- Rückweg: update public.trade_plans set start_um = '2026-12-02 02:20:00+00' where id = '28d41de8-22c4-4b57-aee7-d22acb0c6eb4' and status = 'planned' and started_at is null;
update public.trade_plans
   set start_um = '2026-12-02 08:26:40+00',
       start_um_gestartet_at = null,
       mt5_baseline = jsonb_set(coalesce(mt5_baseline, '{}'::jsonb), '{start_fehler,status}', '"neu"', true),
       updated_at = now()
 where id = '28d41de8-22c4-4b57-aee7-d22acb0c6eb4'
   and status = 'planned' and started_at is null and orbit_gesendet_at is null;
