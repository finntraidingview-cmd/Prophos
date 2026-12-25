-- Finn 25.12.2026 („einfach alle löschen fertig“): die 10 heute (Weihnachten, CME zu) nicht gestarteten Winning-Day-Pläne ganz löschen,
-- statt sie nach der Marktöffnung (So 17:00 Chicago) starten zu lassen. Erkennbar an der Marke des Feiertags-Riegels
-- (sql/2026-12-25_cme_feiertag_start_riegel.sql). Die 7 in der Nacht gestarteten Pläne (status open) bleiben unberührt.
delete from public.trade_plans
 where status = 'planned' and started_at is null
   and mt5_baseline->'start_sperre'->>'art' = 'feiertag'
   and created_at < '2026-12-25 07:20:00+00';

-- Nachtrag 08:10 UTC: der Winning-Day-Tagesplan legte 5 der gelöschten Pläne nach Minuten wieder an (gleiche id, Konto stand dort weiter als
-- „planned“). Deshalb die Konten im Tagesplan 25.12. so markieren, wie der Block es bei einem gelöschten Plan selbst tut
-- (status weg · „Plan wurde gelöscht“) und zusätzlich heute raus (aktiv false) — dann die Pläne erneut löschen.
with ziel as (
  select id::text as pid from public.trade_plans
   where status = 'planned' and started_at is null and winning_day and start_um < '2026-12-28 00:00:00+00'
)
update public.wd_tagesplan w
   set konten = (select jsonb_agg(case when k->>'plan_id' in (select pid from ziel)
                                       then k || jsonb_build_object('status', 'weg', 'hinweis', 'Plan wurde gelöscht', 'aktiv', false, 'feiertag', '2026-12-25')
                                       else k end order by ord)
                   from jsonb_array_elements(w.konten) with ordinality as e(k, ord)),
       updated_at = now()
 where w.tag = '2026-12-25'
   and exists (select 1 from jsonb_array_elements(w.konten) k where k->>'plan_id' in (select pid from ziel));

delete from public.trade_plans
 where status = 'planned' and started_at is null and winning_day and start_um < '2026-12-28 00:00:00+00';
