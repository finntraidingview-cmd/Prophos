-- Andre: fünf Apex-/Topstep-Challenge-Pläne mit Fusion-Hedge neu ansetzen (Finn 28.12.2026: „kannst du die Trades bei
-- ihm neu planen"). Sie waren den ganzen Tag mit „MT5-Copier: kein MetaTrader-Konto für den Copier eingerichtet"
-- gescheitert (nichts gesendet, Schritt slave_verpasst) — Andres PC hatte als reiner Futures-PC keine Copier-Instanz.
-- Seit ~18:15 Dubai läuft dort die Platzhalter-Instanz config-50k4017976Phase1.json (Hedge 488579, magic 751001).
-- Der Nachhol-Takt (an_tick) hat seine 5 Versuche je Plan verbraucht, deshalb von Hand.
-- Zeiten gestreut bis vor Fensterende 20:00 Dubai, ≥ 5 min zu anderen Starts der ID (Platzhalter-Plan 19:00 Dubai),
-- gleiche Firma ≥ 25 min auseinander; alle fünf sind Long, also keine Gegenrichtung innerhalb der ID.
-- Guard: nur geplante, nie gestartete Pläne ohne gesendete Order.
update public.trade_plans p
   set start_um = z.neu,
       start_um_gestartet_at = null,
       start_claim_art = null,
       mt5_baseline = jsonb_set(coalesce(p.mt5_baseline, '{}'::jsonb), '{start_fehler}',
                        jsonb_build_object('status', 'neu', 'hand', true, 'neu_start', z.neu, 'neu_at', now(),
                                           'behoben', 'Copier-Instanz auf Andres PC eingerichtet — von Hand neu angesetzt (28.12.2026)')),
       updated_at = now()
  from (values
    ('a593a9b6-f495-4911-bcbf-5afc40e7935a'::uuid, '2026-12-28 14:34:17+00'::timestamptz),  -- Topstep …3174879  18:34 Dubai
    ('78265589-54a5-4939-89b7-678f3bb34e44'::uuid, '2026-12-28 14:41:43+00'::timestamptz),  -- Apex …0010        18:41 Dubai
    ('37e9ee88-36fa-44a5-9630-ed216e5ed9dd'::uuid, '2026-12-28 15:09:26+00'::timestamptz),  -- Apex …0004        19:09 Dubai
    ('8b67df00-2803-4133-a136-3aecb4e995af'::uuid, '2026-12-28 15:22:51+00'::timestamptz),  -- Topstep …0744119  19:22 Dubai
    ('056606d3-9ef7-4e93-808e-56e79ec5527e'::uuid, '2026-12-28 15:38:12+00'::timestamptz)   -- Apex …0008        19:38 Dubai
  ) as z(id, neu)
 where p.id = z.id
   and p.status = 'planned' and p.started_at is null and p.orbit_gesendet_at is null;

-- Platzhalter-Konto „50k 4017976 → Phase 1" (in Wahrheit ein Fusion-Markets-DEMO-Konto, nur angelegt, damit die
-- Copier-Instanz entsteht): der Auto-Planer hatte es sofort bestätigt für 19:00 Dubai eingeplant (1,2 Lot, MIT Hedge
-- auf dem echten Fusion-Konto 488579 — ein echter Hedge gegen ein Demo-Konto). Finn wollte es ohnehin „direkt
-- deaktivieren"; deshalb umkehrbar aus dem Auto-Start genommen: Haken Auto-Planer aus, Startzeit am Plan leer.
-- Konto NICHT archiviert, Plan NICHT gelöscht, Echo-Instanz unberührt (sie muss bleiben).
update public.accounts set auto_planer = false, updated_at = now()
 where id = '7808c88a-a302-4987-b526-61062ef4a0d7';
update public.trade_plans set start_um = null, start_um_gestartet_at = null, updated_at = now()
 where id = '45a5be75-dc43-4ecb-9493-9a2a039d3183'
   and status = 'planned' and started_at is null and orbit_gesendet_at is null;
