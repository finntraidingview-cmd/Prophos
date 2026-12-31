-- Silvester 31.12.2026 (Finn: „bitte alle Pläne für heute löschen, keine neuen" / „nur noch die Trades auslaufen
-- lassen, keine neuen Trades mehr, heute ist 31. Dez"). Der 31.12. ist kein CME-Feiertag, deshalb greift
-- trade_plans_a00_feiertag heute NICHT von selbst — Sperre von Hand.
--
-- 1) Alle noch nicht gestarteten Pläne (status planned, alle Firmen/IDs/Gruppen) sichern und löschen.
--    Laufende Trades (open/review) bleiben unberührt und laufen aus.
-- 2) Riegel gegen neue Pläne: jeder Planer (Auto-Planer, Nachplanen, Funded-Planer, WD-Farmer, Hand) legt
--    Pläne als INSERT mit status planned an — der wird bis 31.12. 23:00 UTC (= 17:00 Chicago) still übersprungen.
--    Danach übernimmt die normale Feiertag-Sperre (Neujahr = 'voll', anschließend Wochenende).
--    Lehre 25.12.2026: handeln_ab allein hat nicht gehalten (WD-Farmer + neue Konten) — deshalb am INSERT.
-- Rückweg: drop trigger + function unten (läuft auch von selbst ab); Pläne liegen in silvester_20261231_plaene.

create table if not exists public.silvester_20261231_plaene as
  select * from public.trade_plans where false;
alter table public.silvester_20261231_plaene enable row level security;

-- Riegel zuerst, damit zwischen Löschen und Sperre kein Planer nachlegt
create or replace function public.trade_plans_silvester_sperre()
returns trigger language plpgsql set search_path to 'public' as $$
begin
  if new.status = 'planned' and now() < timestamptz '2026-12-31 23:00:00+00' then
    return null;   -- Silvester: kein neuer Plan, still überspringen (kein Fehler → keine Fehler-Flut in den Planern)
  end if;
  return new;
end $$;

drop trigger if exists trade_plans_a00_0_silvester_sperre on public.trade_plans;
create trigger trade_plans_a00_0_silvester_sperre
  before insert on public.trade_plans
  for each row execute function public.trade_plans_silvester_sperre();

-- sichern + löschen: nur planned ohne Start; ein Claim der letzten 5 min (Puls evtl. mitten im Klick) bleibt stehen
with weg as (
  delete from public.trade_plans
   where status = 'planned'
     and started_at is null
     and (start_um_gestartet_at is null or start_um_gestartet_at < now() - interval '5 minutes')
  returning *
)
insert into public.silvester_20261231_plaene select * from weg;

-- Aufräumen ab 01.01.2027:
-- drop trigger if exists trade_plans_a00_0_silvester_sperre on public.trade_plans;
-- drop function if exists public.trade_plans_silvester_sperre();
