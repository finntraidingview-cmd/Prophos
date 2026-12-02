-- XH7 (03.12.2026, Slave 1 im Auftrag Master): Blue Guardian UND Tradeify CFD in BEIDEN Planern (Challenge + Funded-CFD) PAUSIEREN — für alle
-- Unternehmen. Finn 03.12.: „die beiden Prop-Firms in beiden Planern einfach mal komplett direkt deaktivieren … erst mal jetzt alles komplett
-- deaktivieren, also die beiden Planer.“ Anlass: Cross-Hedge BG ↔ TCFD (Julian: TCFD …2456 + Funded …3018 gesperrt; XH1/XH3).
-- Pause mit Rückweg (unten), über die vorhandenen Schalter der STANDARD-Regel (= HT, gilt für jedes Unternehmen ohne eigene Abweichung).
-- Konten und laufende Trades (open/review) werden nicht angefasst. Idempotent.

-- ═══ 1) Challenge-Planer: Standard auto_plan_regeln id 1, regeln.firmen[*].planen = false für blueguardian + tradeifycfd ═══
-- Vorher (03.12. 02:52 Dubai): firmen[8] namen ["blueguardian"] planen=true, modell=null · firmen[10] namen ["tradeifycfd"] planen=true, modell=null.
-- Gruppen: einzige Gruppe mit Planer-Zeile = Emin (firmen_modell {"tradeify":"orbit_prio2","tradeifycfd":"aus","lucidtrading":"orbit_prio2",
-- "fundednextfutures":"orbit_prio2"}) — kein Eintrag 'blueguardian' → erbt den Standard (planen=false). Ein Modell-Eintrag ('orbit_v2'/'orbit_prio2')
-- würde planen=true erzwingen — für BG/TCFD gibt es keinen. Wirkt für alle Leser der Regel (Nachtlauf, Nachholen, Nachplanen, Wachen).
update public.auto_plan_regeln
   set regeln = jsonb_set(regeln, '{firmen}',
         (select jsonb_agg(case when f->'namen' ?| array['blueguardian', 'tradeifycfd'] then f || '{"planen": false}'::jsonb else f end order by i)
            from jsonb_array_elements(regeln->'firmen') with ordinality x(f, i))),
       updated_at = now()
 where id = 1
   and exists (select 1 from jsonb_array_elements(regeln->'firmen') f
                where f->'namen' ?| array['blueguardian', 'tradeifycfd'] and coalesce((f->>'planen')::boolean, true));

-- ═══ 2) Funded-CFD-Planer: Standard funded_cfd_plan_regeln id 1, firmen[*].an = false für Blue Guardian + Tradeify CFD ═══
-- Vorher: firmen[3] "Tradeify CFD" an=true · firmen[5] "Blue Guardian" an=true. Gruppe Emin: funded_regeln {"cfd":{"firmen":{"tradeifycfd":{"an":false}}}}
-- (XH4) — keine Abweichung an=true für BG/TCFD → erbt an=false. funded_plan_regeln (Futures) enthält beide Firmen nicht.
update public.funded_cfd_plan_regeln
   set firmen = (select jsonb_agg(case when f->'namen' ?| array['blueguardian', 'tradeifycfd'] then f || '{"an": false}'::jsonb else f end order by i)
                   from jsonb_array_elements(firmen) with ordinality x(f, i)),
       updated_at = now()
 where id = 1
   and exists (select 1 from jsonb_array_elements(firmen) f where f->'namen' ?| array['blueguardian', 'tradeifycfd'] and coalesce((f->>'an')::boolean, false));

-- ═══ 3) Geplante BG-/TCFD-Pläne aller Unternehmen herausnehmen (sichern, dann löschen mit Guard) ═══
-- Nur status 'planned', nie gestartet, kein Claim, nie an Orbit gesendet; Fusion-Hedge steht in derselben Zeile. Stand beim Schreiben 56–57 Pläne
-- (HT 34, Emin 22 inkl. 2 Funded-CFD-Pläne ohne Startzeit: Artur BG …9110, Emin BG …7100). Sicherung mit RLS (nur Service-Key).
create table if not exists public.xh7_bg_tcfd_plaene_20261203 as
  select t.* from public.trade_plans t
   where t.master_firm in ('Blue Guardian', 'Tradeify CFD') and t.status = 'planned'
     and t.started_at is null and t.start_um_gestartet_at is null and t.orbit_gesendet_at is null;
alter table public.xh7_bg_tcfd_plaene_20261203 enable row level security;
with weg as (
  delete from public.trade_plans t
   where t.id in (select id from public.xh7_bg_tcfd_plaene_20261203)
     and t.status = 'planned' and t.started_at is null and t.start_um_gestartet_at is null and t.orbit_gesendet_at is null
  returning t.id, t.user_id, t.master_firm, t.richtung, t.start_um
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, null, start_um, null,
       '[XH7] Blue Guardian + Tradeify CFD pausiert – Cross-Hedge (Plan herausgenommen, gesichert in xh7_bg_tcfd_plaene_20261203)', 'hand'
  from weg;

-- ═══ RÜCKWEG (Pause beenden) — nur auf Ansage ═══
-- update public.auto_plan_regeln set regeln = jsonb_set(regeln, '{firmen}', (select jsonb_agg(case when f->'namen' ?| array['blueguardian','tradeifycfd']
--   then f || '{"planen": true}'::jsonb else f end order by i) from jsonb_array_elements(regeln->'firmen') with ordinality x(f, i))), updated_at = now() where id = 1;
-- update public.funded_cfd_plan_regeln set firmen = (select jsonb_agg(case when f->'namen' ?| array['blueguardian','tradeifycfd']
--   then f || '{"an": true}'::jsonb else f end order by i) from jsonb_array_elements(firmen) with ordinality x(f, i)), updated_at = now() where id = 1;
-- (Emin/Tradeify CFD bleibt dann weiter über XH4 pausiert, bis dessen Rückweg eingespielt ist. Heutige Pläne nicht zurückholen — Nachtlauf plant neu.)

-- Kontrolle (nur lesen):
-- select f->'namen', f->'planen' from public.auto_plan_regeln r, jsonb_array_elements(r.regeln->'firmen') f where r.id = 1 and f->'namen' ?| array['blueguardian','tradeifycfd'];
-- select f->'name', f->'an' from public.funded_cfd_plan_regeln r, jsonb_array_elements(r.firmen) f where r.id = 1 and f->'namen' ?| array['blueguardian','tradeifycfd'];
-- select count(*) from public.trade_plans where master_firm in ('Blue Guardian','Tradeify CFD') and status = 'planned';   -- erwartet 0
