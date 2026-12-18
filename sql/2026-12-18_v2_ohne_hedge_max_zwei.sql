-- Orbit V2 ohne Hedge: je ID × Firma höchstens 2 Trades gleichzeitig (Finn 18.12.2026: „die Maxgrenze bei Orbit ohne Hedge, also
-- Orbit V2, 2 gleichzeitig pro Propfirm … bei einer ID maximal nur 2 Accounts ohne Hedge gleichzeitig laufen“).
-- Bisher gab es für Trades ohne Hedge gar keine Grenze (17.12.: bis zu 3 gleichzeitig je ID × Firma, 5 je ID). Die Waage bleibt unberührt.
-- Muster: Nova-Riegel (sql/2026-12-10_nova_topstep_ht_einer.sql) — Prüfung beim Claim (start_um_gestartet_at), derselbe Advisory-Lock je ID,
-- Sperre als start_sperre art 'firma' (die Karte kennt die Art), neue Prüfung nach 1–1,5 min, startet, sobald einer zu ist.
-- Gilt für tvv2/tsv2 OHNE Hedge (Apex-Challenge-Hedge, Nova, Big Trade, Winning Days zählen nicht — die haben eigene Riegel).
-- Nur Hermann Technologies: IDs einer Verwalter-Gruppe (Emin) bleiben außen vor („zwei Unternehmen getrennt“).
-- „Je ID × Firma“ ist meine Auslegung von Finns Satz; „je ID über alle Firmen“ wäre deutlich schärfer (17.12.: 16 statt 3 Starts hätten gewartet).
-- Schalter: puls_heim_regel.v2_max_je_id_firma (null oder 0 = aus).
-- Rückbau: drop trigger trade_plans_big_trade_v2 on public.trade_plans;  (Funktionen und Spalte dürfen stehen bleiben)

alter table public.puls_heim_regel add column if not exists v2_max_je_id_firma integer default 2;
update public.puls_heim_regel set v2_max_je_id_firma = 2 where v2_max_je_id_firma is null;

create or replace function public.prophos_v2_ohne(p_route text, p_hedge_eur numeric, p_orbit_v3 boolean, p_winning_day boolean, p_baseline jsonb)
returns boolean language sql immutable as $$
  select coalesce(p_route, '') in ('tvv2', 'tsv2')
     and not coalesce(public.prophos_hedge_weg(p_route, p_hedge_eur, p_orbit_v3, public.prophos_wd_wie(p_winning_day, p_baseline)), false)
$$;

-- Laufende V2-Trades ohne Hedge derselben ID × Firma (ohne den Plan selbst). „Läuft“ wie beim Nova-Riegel: open (höchstens 20 h alt —
-- ein vergessener Plan sperrt nicht ewig) oder gerade im Start (Order gesendet / Claim frisch).
create or replace function public.prophos_v2_ohne_laeuft(p_id uuid, p_user uuid, p_firma text)
returns table(anzahl integer, name text) language sql stable security definer set search_path to 'public' as $$
  select count(*)::int, (array_agg(p.master_name order by coalesce(p.started_at, p.orbit_gesendet_at, p.start_um_gestartet_at) desc))[1]
    from public.trade_plans p
   where p.id <> p_id
     and p.user_id = p_user
     and public.prophos_firma_key(p.master_firm) = public.prophos_firma_key(p_firma)
     and public.prophos_v2_ohne(p.route, p.hedge_eur, p.orbit_v3, p.winning_day, p.mt5_baseline)
     and ((p.status = 'open' and coalesce(p.started_at, p.orbit_gesendet_at, p.start_um_gestartet_at, now()) > now() - interval '20 hours')
          or (p.status = 'planned' and coalesce(p.start_claim_art, '') <> 'verbrauch'
              and (p.orbit_gesendet_at > now() - interval '10 minutes'
                   or (p.start_um_gestartet_at > now() - interval '2 minutes' and p.started_at is null))))
$$;

create or replace function public.trade_plans_big_trade_v2()
returns trigger language plpgsql security definer set search_path to 'public' as $$
declare
  mx integer;
  c record;
  ss jsonb;
  ziel timestamptz;
begin
  if new.status is distinct from 'planned' or not public.prophos_v2_ohne(new.route, new.hedge_eur, new.orbit_v3, new.winning_day, new.mt5_baseline) then
    return new;
  end if;
  if new.orbit_gesendet_at is not null or new.started_at is not null then
    return new;                                   -- Order schon gesendet — kein Eingriff
  end if;
  if coalesce(new.start_claim_art, '') = 'verbrauch' then
    return new;                                   -- verpasster Plan wird nur verbraucht (kein Start) — nie zurück in die Schlange
  end if;
  select v2_max_je_id_firma into mx from public.puls_heim_regel order by id limit 1;
  if coalesce(mx, 0) < 1 then
    return new;                                   -- Schalter aus
  end if;
  if exists (select 1 from public.id_gruppe_mitglied m join public.id_gruppen g on g.id = m.gruppe_id
              where m.user_id = new.user_id and g.verwalter_user_id is not null) then
    return new;                                   -- ID einer Verwalter-Gruppe (Emin): eigene Regeln, hier nicht
  end if;
  perform pg_advisory_xact_lock(hashtext('prophos_big_trade:' || new.user_id::text));   -- derselbe Schlüssel wie Big Trade/Nova: Starts einer ID nacheinander
  select * into c from public.prophos_v2_ohne_laeuft(new.id, new.user_id, new.master_firm);
  if coalesce(c.anzahl, 0) < mx then
    return new;
  end if;
  ss := new.mt5_baseline->'start_sperre';
  ziel := greatest(now() + interval '1 minute' + make_interval(secs => floor(random() * 30)), coalesce(old.start_um, now()));
  update public.trade_plans
     set start_um = ziel, start_um_gestartet_at = null,
         mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
           'art', 'firma', 'text', 'schon ' || c.anzahl || ' Trades ohne Hedge bei ' || public.prophos_firma_key(new.master_firm)
                                   || ' — je ID und Firma höchstens ' || mx || ' gleichzeitig (zuletzt „' || coalesce(c.name, '?') || '")',
           'at', now(), 'naechster', ziel,
           'versuche', case when ss->>'art' = 'firma' then coalesce((ss->>'versuche')::int, 0) + 1 else 1 end))
   where id = new.id;
  if coalesce(ss->>'art', '') <> 'firma' then
    insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
    values (new.id, new.user_id, new.master_firm, new.richtung, new.richtung, old.start_um, ziel,
            '[Zwei ohne Hedge je Firma] schon ' || c.anzahl || ' Trades ohne Hedge bei ' || public.prophos_firma_key(new.master_firm)
            || ' (höchstens ' || mx || ') — startet, sobald einer zu ist', 'start');
  end if;
  return null;
end $$;

drop trigger if exists trade_plans_big_trade_v2 on public.trade_plans;
create trigger trade_plans_big_trade_v2 before update of start_um_gestartet_at on public.trade_plans
  for each row when (old.start_um_gestartet_at is null and new.start_um_gestartet_at is not null)
  execute function public.trade_plans_big_trade_v2();
