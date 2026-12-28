-- ZS2 (Finn 29.12.2026): „Funded-Trades sollen bis 10:00 Uhr New York gestartet werden … ganz egal, ob es der zweite Trade ist … 30 Minuten nach
-- Market Opening, und auch ein ganz normaler Funded-Trade … Die normalen Trades, die kann man so lassen, wie sie sind."
--
-- Baut auf ZS1 (sql/2026-12-29_start_zu_spaet_riegel.sql) auf:
--   • Funded-Konten (Futures, account_type 'funded'): harte Grenze 10:00 America/New_York, ohne Nachlauf. In New-York-Zeit gerechnet, also
--     ohne Umstellen bei Sommerzeit (Winter 19:00 Dubai, Sommer 18:00 Dubai). Einstellbar: auto_plan_regeln.zeiten.funded_start_bis_ny.
--   • alle anderen Pläne unverändert: zeiten.start_bis (20:00 Dubai) + 15 min Nachlauf.
--   • Neu für alle: auch eine vom automatischen Nachholen gesetzte Startzeit (start_fehler.neu_start, hand ≠ true) zählt als verschoben —
--     Julians Plan war um 18:48 Dubai nachgeholt worden; nach der Grenze soll auch das Nachholen nichts mehr starten.
--   • Von Hand gesetzte Startzeiten bleiben frei.
-- Funded CFD (funded_cfd) bleibt bei der normalen Grenze — die New-York-Öffnung betrifft die Futures-Funded.
--
-- Rückbau: sql/2026-12-29_start_zu_spaet_riegel.sql erneut einspielen.

create or replace function public.prophos_start_zu_spaet(p_jetzt timestamptz, p_funded boolean)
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
  ny_uhr text;
  ny_seit timestamptz;
begin
  select zeiten into z from public.auto_plan_regeln where id = 1;
  if z is null then
    return null;
  end if;
  -- wie ap_start_bis (app.py): mit fenster_tz gilt start_bis in dieser Zone, sonst in deutscher Zeit
  tz := coalesce(nullif(z->>'fenster_tz', ''), 'Europe/Berlin');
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

  if coalesce(p_funded, false) then
    -- ZS2: Funded bis 10:00 New York des Handelstages (Tag = Datum in der Fenster-Zone, vor dem Fenster-Anfang noch der Vortag)
    ny_uhr := coalesce(nullif(z->>'funded_start_bis_ny', ''), '10:00');
    begin
      ny_seit := ((lokal - make_interval(mins => a))::date + ny_uhr::time) at time zone 'America/New_York';
    exception when others then
      ny_seit := ((lokal - make_interval(mins => a))::date + time '10:00') at time zone 'America/New_York';
      ny_uhr := '10:00';
    end;
    if p_jetzt >= ny_seit then
      return jsonb_build_object('seit', ny_seit, 'bis', ny_uhr, 'tz', 'America/New_York', 'ort', 'New York', 'nachlauf_min', 0, 'funded', true);
    end if;
    return null;
  end if;

  if coalesce(z->>'start_bis', '') = '' then
    return null;
  end if;
  begin
    b := split_part(z->>'start_bis', ':', 1)::int * 60 + split_part(z->>'start_bis', ':', 2)::int;
    nachlauf := coalesce(nullif(z->>'start_bis_nachlauf_min', '')::int, 15);
  exception when others then
    return null;
  end;
  if m >= b + nachlauf then
    seit := date_trunc('day', lokal) + make_interval(mins => b);
  elsif m < a then
    seit := date_trunc('day', lokal) - interval '1 day' + make_interval(mins => b);
  else
    return null;
  end if;
  return jsonb_build_object('seit', seit at time zone tz, 'bis', to_char(seit, 'HH24:MI'), 'tz', tz, 'ort', split_part(tz, '/', 2),
                            'nachlauf_min', nachlauf, 'funded', false);
end $function$;

-- alte Ein-Argument-Form bleibt als Abkürzung (normale Trades)
create or replace function public.prophos_start_zu_spaet(p_jetzt timestamptz)
returns jsonb
language sql
stable security definer
set search_path to 'public'
as $function$
  select public.prophos_start_zu_spaet(p_jetzt, false)
$function$;

create or replace function public.trade_plans_start_zu_spaet()
returns trigger
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  s jsonb;
  ss jsonb := new.mt5_baseline->'start_sperre';
  sf jsonb := new.mt5_baseline->'start_fehler';
  naechster timestamptz;
  neu_start timestamptz;
  aus_sperre boolean := false;
  funded boolean;
begin
  if new.status is distinct from 'planned' or new.started_at is not null or new.orbit_gesendet_at is not null
     or coalesce(new.start_claim_art, '') = 'verbrauch' or old.start_um is null then
    return new;
  end if;
  funded := coalesce(nullif(new.konto_typ, ''), (select a.account_type from public.accounts a where a.id = new.master_account_id)) = 'funded';
  s := public.prophos_start_zu_spaet(now(), funded);
  if s is null then
    return new;
  end if;
  -- kommt die Startzeit aus einer Sperre oder vom automatischen Nachholen? (von Hand gesetzte Zeiten nie anfassen)
  begin
    naechster := (ss->>'naechster')::timestamptz;
  exception when others then
    naechster := null;
  end;
  begin
    neu_start := (sf->>'neu_start')::timestamptz;
  exception when others then
    neu_start := null;
  end;
  if naechster is not null and abs(extract(epoch from (naechster - old.start_um))) < 2 then
    aus_sperre := true;
  elsif neu_start is not null and coalesce(sf->>'hand', '') <> 'true' and abs(extract(epoch from (neu_start - old.start_um))) < 2 then
    aus_sperre := true;
  elsif exists (select 1 from public.auto_plan_umplanung u
                 where u.plan_id = new.id and u.quelle = 'start' and u.nach_start is not null
                   and abs(extract(epoch from (u.nach_start - old.start_um))) < 2) then
    aus_sperre := true;
  end if;
  if not aus_sperre then
    return new;
  end if;
  update public.trade_plans
     set start_um = null,
         mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
           'art', 'zu_spaet', 'status', 'aufgegeben', 'at', now(), 'start', old.start_um,
           'text', 'zu spät: seit ' || (s->>'bis') || ' ' || (s->>'ort') || ' startet kein verschobener '
                   || case when funded then 'Funded-Trade' else 'Trade' end || ' mehr — heute nicht mehr gestartet'
                   || case when coalesce(ss->>'text', '') <> '' then ' (wartete: ' || (ss->>'text') || ')' else '' end,
           'vorher', ss->>'art', 'versuche', coalesce((ss->>'versuche')::int, 0)))
   where id = new.id;
  return null;
end $function$;
