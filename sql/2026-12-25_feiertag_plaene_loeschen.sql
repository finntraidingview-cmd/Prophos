-- Finn 25.12.2026 („einfach alle löschen fertig“): die 10 heute (Weihnachten, CME zu) nicht gestarteten Winning-Day-Pläne ganz löschen,
-- statt sie nach der Marktöffnung (So 17:00 Chicago) starten zu lassen. Erkennbar an der Marke des Feiertags-Riegels
-- (sql/2026-12-25_cme_feiertag_start_riegel.sql). Die 7 in der Nacht gestarteten Pläne (status open) bleiben unberührt.
delete from public.trade_plans
 where status = 'planned' and started_at is null
   and mt5_baseline->'start_sperre'->>'art' = 'feiertag'
   and created_at < '2026-12-25 07:20:00+00';
