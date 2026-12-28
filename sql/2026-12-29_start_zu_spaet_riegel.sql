-- ZS1 (Finn 29.12.2026, 01:00 Dubai): „Funded Trades werden richtig, richtig spät noch gestartet … die Final Trades müssen bis zu einer
-- gewissen Uhrzeit gestartet werden, und wenn es eben nicht der Fall ist, dann geht's nicht."
--
-- Vorfall: Julian Tihar · Lucid 150k …6330003 (Funded, Pump 3 NQ, Plan 4abc00bf). Geplant für 18:15 Dubai, um 18:48 nachgeholt, danach
-- hielt ihn die Sperre „schon 2 Big Trades in diesem Fenster" (trade_plans_big_trade, art zweit) fest: 263-mal um je ~1 Minute weiter-
-- geschoben, ohne Zeitgrenze. Als Finn kurz vor Marktschluss die laufenden Trades von Hand schloss, wurde der Slot frei und der Plan
-- startete um 00:59 Dubai — eine Stunde vor Marktschluss (−1.125,50 $, von Hand wieder geschlossen).
--
-- Ursache: zeiten.start_bis (20:00 Dubai, „alle Trades bis spätestens … gestartet", 07.10.2026) gilt nur beim PLANEN (app.py ap_start_bis).
-- Alle Start-Sperren (zweit, firma, markt, final_halten, ein_finaler, …) schieben start_um danach beliebig weit.
--
-- Fix an der Wurzel: ein Riegel am Start-Claim (start_um_gestartet_at), der VOR allen anderen läuft. Ist start_bis (+ Nachlauf) vorbei und
-- kommt die aktuelle Startzeit aus einer Sperre (start_sperre.naechster = start_um, oder letzte Umplanung quelle 'start' = start_um), dann
-- wird nicht mehr gestartet und nicht mehr weitergeschoben: start_um leer, Marke start_sperre art 'zu_spaet'. Der Plan bleibt „Geplant".
-- Eine von Hand gesetzte Startzeit („Neu starten", Zeit ändern) stammt nicht aus einer Sperre und startet weiter — auch spät.
-- Nachlauf: zeiten.start_bis_nachlauf_min, Standard 15 (ein Plan von 19:58 darf eine kurze Sperre noch abwarten).
--
-- Rückbau: drop trigger trade_plans_a00_a_zu_spaet on public.trade_plans;

create or replace function public.prophos_start_zu_spaet(p_jetzt timestamptz)
returns jsonb
language plpgsql
stable security definer
set search_path to 'public'
as $function$
declare
  z jsonb;
  tz text;
  lokal timestamp;
  m int;
  a int := 0;
  b int;
  nachlauf int;
  f jsonb;
  x int;
  seit timestamp;
begin
  select zeiten into z from public.auto_plan_regeln where id = 1;
  if z is null or coalesce(z->>'start_bis', '') = '' then
    return null;
  end if;
  -- wie ap_start_bis (app.py): mit fenster_tz gilt start_bis in dieser Zone, sonst in deutscher Zeit
  tz := coalesce(nullif(z->>'fenster_tz', ''), 'Europe/Berlin');
  begin
    b := split_part(z->>'start_bis', ':', 1)::int * 60 + split_part(z->>'start_bis', ':', 2)::int;
    nachlauf := coalesce(nullif(z->>'start_bis_nachlauf_min', '')::int, 15);
  exception when others then
    return null;
  end;
  -- Beginn des Tages = frühester Fenster-Anfang (02:00 Dubai); davor gehört die Uhrzeit noch zum alten Tag
  if jsonb_typeof(z->'fenster') = 'array' and jsonb_array_length(z->'fenster') > 0 then
    a := 1440;
    for f in select * from jsonb_array_elements(z->'fenster') loop
      begin
        x := split_part(f->>0, ':', 1)::int * 60 + split_part(f->>0, ':', 2)::int;
        a := least(a, x);
      exception when others then
        continue;
      end;
    end loop;
    if a >= 1440 then a := 0; end if;
  end if;
  lokal := p_jetzt at time zone tz;
  m := extract(hour from lokal)::int * 60 + extract(minute from lokal)::int;
  if m >= b + nachlauf then
    seit := date_trunc('day', lokal) + make_interval(mins => b);
  elsif m < a then
    seit := date_trunc('day', lokal) - interval '1 day' + make_interval(mins => b);
  else
    return null;
  end if;
  return jsonb_build_object('seit', seit at time zone tz, 'bis', to_char(seit, 'HH24:MI'), 'tz', tz, 'nachlauf_min', nachlauf);
end $function$;

create or replace function public.trade_plans_start_zu_spaet()
returns trigger
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  s jsonb;
  ss jsonb := new.mt5_baseline->'start_sperre';
  naechster timestamptz;
  aus_sperre boolean := false;
  ort text;
begin
  if new.status is distinct from 'planned' or new.started_at is not null or new.orbit_gesendet_at is not null
     or coalesce(new.start_claim_art, '') = 'verbrauch' or old.start_um is null then
    return new;
  end if;
  s := public.prophos_start_zu_spaet(now());
  if s is null then
    return new;
  end if;
  -- kommt die Startzeit aus einer Sperre? (von Hand gesetzte Zeiten nie anfassen)
  begin
    naechster := (ss->>'naechster')::timestamptz;
  exception when others then
    naechster := null;
  end;
  if naechster is not null and abs(extract(epoch from (naechster - old.start_um))) < 2 then
    aus_sperre := true;
  elsif exists (select 1 from public.auto_plan_umplanung u
                 where u.plan_id = new.id and u.quelle = 'start' and u.nach_start is not null
                   and abs(extract(epoch from (u.nach_start - old.start_um))) < 2) then
    aus_sperre := true;
  end if;
  if not aus_sperre then
    return new;
  end if;
  ort := split_part(s->>'tz', '/', 2);
  update public.trade_plans
     set start_um = null,
         mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
           'art', 'zu_spaet', 'status', 'aufgegeben', 'at', now(), 'start', old.start_um,
           'text', 'zu spät: seit ' || (s->>'bis') || ' ' || ort || ' startet kein verschobener Trade mehr — heute nicht mehr gestartet'
                   || case when coalesce(ss->>'text', '') <> '' then ' (wartete: ' || (ss->>'text') || ')' else '' end,
           'vorher', ss->>'art', 'versuche', coalesce((ss->>'versuche')::int, 0)))
   where id = new.id;
  return null;
end $function$;

drop trigger if exists trade_plans_a00_a_zu_spaet on public.trade_plans;
-- Name sortiert vor trade_plans_a00_feiertag: läuft als erster Riegel am Claim, vor jeder Sperre, die weiterschieben würde
create trigger trade_plans_a00_a_zu_spaet
  before update of start_um_gestartet_at on public.trade_plans
  for each row
  when (old.start_um_gestartet_at is null and new.start_um_gestartet_at is not null)
  execute function public.trade_plans_start_zu_spaet();
