-- SL2-N · Emin · Tradeify WD …0887 · Emin (Plan f424e15e, Sell, Winning-Day-Farmer) nachholen. — EINGESPIELT 02.12.2026 07:17 UTC.
-- Ursache: Start 10:02 Dubai (06:02 UTC) gesperrt „Winning Day ohne SL startet nicht (Liq-Schutz)“ — wd_sl stand auf „Rückfall ohne Würfel“, weil der Gruppen-Balance-Takt
-- das Konto nie las. Behoben mit SL2 (77b5a80d, Railway ab 07:14 UTC): Lesung 07:15:35 UTC auf pc-onkrbk → „Balance 153.475,02 $ gelesen“ (07:16:23 UTC).
-- wd_sl_nach_tick würfelt nur Pläne mit Start in der Zukunft (≥ 120 s) und ohne Claim → erst dieses Nachplanen macht den Plan zum Kandidaten.
-- Bleibt der Würfel aus, sperrt der Tab den Start wie bisher (fail-closed), es geht nichts ohne SL raus.
-- Neue Zeit 11:29:40 Dubai = 07:29:40 UTC: ≥ 5 min zu den übrigen Starts der ID (Tradeify CFD 11:21:30, BG 11:38), ≥ 60 min vor dem Tradeify-Buy 12:45 (Gegenrichtung je ID × Firma).
-- Rückweg: update public.trade_plans set start_um = '2026-12-02 06:02:00+00', start_um_gestartet_at = '2026-12-02 06:02:05.588+00' where id = 'f424e15e-9f08-436e-896a-393795959575' and status = 'planned' and started_at is null;
update public.trade_plans
   set start_um = '2026-12-02 07:29:40+00',
       start_um_gestartet_at = null,
       mt5_baseline = jsonb_set(coalesce(mt5_baseline, '{}'::jsonb), '{start_fehler,status}', '"neu"', true),
       updated_at = now()
 where id = 'f424e15e-9f08-436e-896a-393795959575'
   and status = 'planned' and started_at is null and orbit_gesendet_at is null;
