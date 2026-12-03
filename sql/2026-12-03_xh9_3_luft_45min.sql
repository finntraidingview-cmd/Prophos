-- XH9 Schritt 3 (03.12.2026): ≥ 45 min Luft vor dem ersten neuen BG-/TCFD-Start, damit der Prüfer die Pläne gegenrechnen kann.
-- Einspielen, sobald der Nachplan-Takt / fcp_tick nach Schritt 2 geplant hat (Kontrolle: Schritt 4 Abfrage C zeigt Pläne).
-- Verschiebt nur heute neu angelegte, geplante, ungestartete BG-/TCFD-Pläne, deren Start in < 45 min läge, um genau 45 min nach hinten
-- (Abstände untereinander bleiben). Protokoll „[XH9 Luft] …“ in auto_plan_umplanung; idempotent über dieses Protokoll.
-- Danach Schritt 4 erneut laufen lassen (Verbund-Paare, PC-Abstand) — der Verbund-Riegel am Start hält zusätzlich.

with ziel as (
  select t.id from public.trade_plans t
   where t.master_firm in ('Blue Guardian', 'Tradeify CFD') and t.status = 'planned'
     and t.created_at > timestamptz '2026-12-03 00:00+04'
     and t.start_um is not null and t.start_um < now() + interval '45 minutes'
     and t.start_um_gestartet_at is null and t.started_at is null and t.orbit_gesendet_at is null
     and coalesce(t.notes, '') <> 'XH5-Trockenprobe'
     and not exists (select 1 from public.auto_plan_umplanung u where u.plan_id = t.id and u.grund like '[XH9 Luft]%')
), u as (
  update public.trade_plans t set start_um = t.start_um + interval '45 minutes'
    from ziel where t.id = ziel.id and t.status = 'planned' and t.start_um_gestartet_at is null
  returning t.id, t.user_id, t.master_firm, t.richtung, t.start_um
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, richtung, start_um - interval '45 minutes', start_um,
       '[XH9 Luft] Blue Guardian/Tradeify CFD wieder an — 45 min nach hinten, damit der Prüfer vor dem ersten Start gegenrechnen kann', 'hand'
  from u;
