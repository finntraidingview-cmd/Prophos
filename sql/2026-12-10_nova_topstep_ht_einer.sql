-- NV2 TOPSTEP BEI HT ÜBER NOVA + HÖCHSTENS EIN NOVA-TRADE GLEICHZEITIG (Finn 10.12.2026: „ich will, dass beim Topstep-Planer ab jetzt jeder Trade über
-- Nova läuft, auch bei HT-IDs … über Nova-Modell, also max. 1 Nova-Trade gleichzeitig“).
--
-- Stand davor (NV1, sql/2026-12-09_nova_topstep_prio2.sql): Topstep ist im Modell-Dropdown wählbar (Topstep V2 | Nova); Emins Gruppe fährt Nova, HT ohne
-- Feld = Topstep V2 ohne Hedge. Der Nova-Weg der Challenges ist der Prio-2-Weg (ah_tick, Marke hedge_art 'apex', apex_hedge.status 'mit') — und genau den
-- nimmt prophos_wd_wie aus dem Big Trade heraus (Apex-Challenges zählen nicht, Finn 03.11.2026). Folge: für Nova-Challenges gab es KEINE Sperre „nur einer
-- gleichzeitig“ — Befund 10.12.2026: bei HT liefen in 30 Tagen 24× zwei Topstep-Challenge-Trades derselben ID gleichzeitig (ohne Hedge egal, mit Nova nicht).
--
-- (1) prophos_nova: Nova = Weg tsv2 MIT Hedge (Fusion-Gegenhedge: hedge_eur > 0 oder orbit_v3), kein Winning Day. Trifft beide Nova-Arten:
--     Funded-Planer (orbit_v3) und Challenge-Planer (Prio-2-Weg). Topstep-Winning-Days (winning_day true) und Topstep V2 ohne Hedge zählen nicht.
-- (2) prophos_nova_laeuft: läuft bei dieser ID schon ein ANDERER Nova-Trade? „Läuft“ wie prophos_big_trade_laeuft (open bzw. gerade gesendet/geclaimt).
--     Ein Plan, der seit über 20 h „open“ steht, zählt nicht mehr (TopstepX schließt jede Position zum Handelsschluss — das ist ein hängender Plan,
--     der sonst die ganze ID für immer sperrte).
-- (3) Claim-Riegel trade_plans_big_trade_nova (läuft nach trade_plans_big_trade): je ID höchstens EIN Nova-Trade gleichzeitig. Sperre wie „je Firma nur
--     einer“ (Marke start_sperre art 'firma' über prophos_big_trade_sperre — der PC-Tab zeigt sie schon an: „Wartet: gleiche Firma läuft schon (Topstep)“),
--     neue Prüfung gestreut in 1–1,5 min, bis der andere zu ist. Protokoll in auto_plan_umplanung beim ersten Mal.
-- (4) prophos_big_trade_halten (Vorab-Frage des PC-Tabs vor Slave-Vorprüfung und Claim): dieselbe Nova-Prüfung vorn, damit ein wartender Nova-Plan
--     nicht jede Minute die Vorprüfung des Hedge-Terminals anstößt. Rest der Funktion unverändert (= Live-Stand 10.12.2026, pg_get_functiondef).
-- (5) HT: Topstep-Modell → orbit_prio2 (= Nova). Gleicher Weg wie die Einstellung Admin → Challenge-Planer → Topstep → Modell (app.py ap_modell_setzen).
--
-- Rückbau: (3) drop trigger trade_plans_big_trade_nova on public.trade_plans; (4) den Nova-Block in prophos_big_trade_halten löschen;
--          (5) update … set regeln = jsonb_set(regeln, '{firmen}', … modell entfernen) bzw. im Dropdown wieder „Topstep V2“ wählen.
-- Wiederholbar.

do $pruef$
begin
  perform 'public.prophos_big_trade_sperre(uuid, text, text, timestamptz)'::regprocedure;
  perform 'public.prophos_big_trade_halten(uuid)'::regprocedure;
exception when undefined_function then
  raise exception 'Erst sql/2026-11-03_zwei_orbit_firma_marktoeffnung.sql einspielen';
end $pruef$;

-- (1)
CREATE OR REPLACE FUNCTION public.prophos_nova(p_route text, p_hedge_eur numeric, p_orbit_v3 boolean, p_winning_day boolean)
 RETURNS boolean
 LANGUAGE sql
 IMMUTABLE
AS $function$
  select coalesce(p_route, '') = 'tsv2'
     and not coalesce(p_winning_day, false)
     and (coalesce(p_hedge_eur, 0) > 0 or coalesce(p_orbit_v3, false))
$function$;

-- (2)
CREATE OR REPLACE FUNCTION public.prophos_nova_laeuft(p_id uuid, p_user uuid)
 RETURNS TABLE(plan_id uuid, name text, seit timestamp with time zone)
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
  select p.id, p.master_name, coalesce(p.started_at, p.orbit_gesendet_at, p.start_um_gestartet_at, now())
    from public.trade_plans p
   where p.id <> p_id
     and p.user_id = p_user
     and public.prophos_nova(p.route, p.hedge_eur, p.orbit_v3, p.winning_day)
     and ((p.status = 'open' and coalesce(p.started_at, p.orbit_gesendet_at, p.start_um_gestartet_at, now()) > now() - interval '20 hours')
          or (p.status = 'planned' and coalesce(p.start_claim_art, '') <> 'verbrauch'   -- nur verbraucht (verpasst) = kein Start
              and (p.orbit_gesendet_at > now() - interval '10 minutes'
                   or (p.start_um_gestartet_at > now() - interval '2 minutes' and p.started_at is null))))
   order by 3 desc
   limit 1
$function$;
revoke all on function public.prophos_nova_laeuft(uuid, uuid) from public;
revoke all on function public.prophos_nova_laeuft(uuid, uuid) from anon, authenticated;   -- nur über Halten/Trigger

-- (3)
CREATE OR REPLACE FUNCTION public.trade_plans_big_trade_nova()
 RETURNS trigger
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare
  c record;
begin
  if new.status is distinct from 'planned' or not public.prophos_nova(new.route, new.hedge_eur, new.orbit_v3, new.winning_day) then
    return new;
  end if;
  if new.orbit_gesendet_at is not null or new.started_at is not null then
    return new;                                   -- Order schon gesendet — kein Eingriff
  end if;
  if coalesce(new.start_claim_art, '') = 'verbrauch' then
    return new;                                   -- verpasster Plan wird nur verbraucht (kein Start) — nie zurück in die Schlange
  end if;
  perform pg_advisory_xact_lock(hashtext('prophos_big_trade:' || new.user_id::text));   -- derselbe Schlüssel wie der Big-Trade-Riegel: Starts einer ID nacheinander
  select * into c from public.prophos_nova_laeuft(new.id, new.user_id);
  if c.plan_id is null then
    return new;
  end if;
  perform public.prophos_big_trade_sperre(new.id, 'firma',
    'Nova „' || coalesce(c.name, '?') || '" läuft schon bei Topstep — je Firma nur einer gleichzeitig (Nova: höchstens ein Trade je ID)',
    now() + interval '1 minute' + make_interval(secs => floor(random() * 30)));
  return null;
end $function$;
revoke all on function public.trade_plans_big_trade_nova() from public;
revoke all on function public.trade_plans_big_trade_nova() from anon, authenticated;

drop trigger if exists trade_plans_big_trade_nova on public.trade_plans;
create trigger trade_plans_big_trade_nova before update of start_um_gestartet_at on public.trade_plans
  for each row when (old.start_um_gestartet_at is null and new.start_um_gestartet_at is not null)
  execute function public.trade_plans_big_trade_nova();

-- (4) = Live-Stand 10.12.2026 + Nova-Block (zwischen den Marken NV2)
CREATE OR REPLACE FUNCTION public.prophos_big_trade_halten(p_plan uuid)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare
  pl public.trade_plans%rowtype;
  c record;
  f record;
  ziel timestamptz;
  bis timestamptz;
  mx integer;
  n integer;
  t text;
begin
  select * into pl from public.trade_plans where id = p_plan;
  if not found or pl.user_id is distinct from auth.uid() then
    return jsonb_build_object('frei', true, 'grund', 'kein eigener Plan');
  end if;
  -- NV2 (10.12.2026): höchstens ein Nova-Trade je ID gleichzeitig — auch der Prio-2-Weg der Challenges, den prophos_big_trade nicht zählt
  if pl.status = 'planned' and pl.started_at is null and pl.orbit_gesendet_at is null
     and public.prophos_nova(pl.route, pl.hedge_eur, pl.orbit_v3, pl.winning_day) then
    perform pg_advisory_xact_lock(hashtext('prophos_big_trade:' || pl.user_id::text));
    select * into c from public.prophos_nova_laeuft(pl.id, pl.user_id);
    if c.plan_id is not null then
      t := 'Nova „' || coalesce(c.name, '?') || '" läuft schon bei Topstep — je Firma nur einer gleichzeitig (Nova: höchstens ein Trade je ID)';
      ziel := public.prophos_big_trade_sperre(pl.id, 'firma', t, now() + interval '1 minute' + make_interval(secs => floor(random() * 30)));
      return jsonb_build_object('frei', false, 'laeuft', true, 'zweit', true, 'code', 'firma_laeuft', 'firma', 'Topstep', 'ziel', ziel,
                                'wer', coalesce(c.name, '?'), 'seit', c.seit, 'grund', t);
    end if;
  end if;
  -- /NV2
  if pl.status is distinct from 'planned' or not public.prophos_big_trade(pl.route, pl.hedge_eur, pl.orbit_v3, public.prophos_wd_wie(pl.winning_day, pl.mt5_baseline)) then
    return jsonb_build_object('frei', true);
  end if;
  if pl.started_at is not null or pl.orbit_gesendet_at is not null then
    return jsonb_build_object('frei', true, 'grund', 'Order schon gesendet — kein Eingriff');
  end if;
  perform pg_advisory_xact_lock(hashtext('prophos_big_trade:' || pl.user_id::text));
  select * into c from public.prophos_big_trade_laeuft(pl.id, pl.user_id);
  select * into f from public.prophos_big_trade_firma(pl.id, pl.user_id);
  if c.plan_id is null then
    if f.plan_id is null then
      return jsonb_build_object('frei', true);
    end if;
    t := 'Big Trade „' || coalesce(f.name, '?') || '" läuft schon bei ' || f.firma || ' — je Firma nur einer gleichzeitig';
    ziel := public.prophos_big_trade_sperre(pl.id, 'firma', t, now() + interval '1 minute' + make_interval(secs => floor(random() * 30)));
    return jsonb_build_object('frei', false, 'laeuft', true, 'zweit', true, 'code', 'firma_laeuft', 'firma', f.firma, 'ziel', ziel,
                              'wer', coalesce(f.name, '?'), 'seit', f.seit, 'grund', t);
  end if;
  mx := public.prophos_big_trade_max();
  if pl.route = 'polar' then
    mx := 1;
  end if;
  if mx > 1 then
    n := public.prophos_big_trade_anzahl(pl.id, pl.user_id);
    if n >= mx then
      ziel := greatest(now() + interval '1 minute' + make_interval(secs => floor(random() * 30)), coalesce(pl.start_um, now()));
      update public.trade_plans
         set start_um = ziel, start_um_gestartet_at = null,
             mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
               'art', 'zweit', 'text', 'schon ' || n || ' Big Trades in diesem Fenster (höchstens ' || mx || ')', 'at', now(), 'naechster', ziel,
               'versuche', case when mt5_baseline->'start_sperre'->>'art' = 'zweit' then coalesce((mt5_baseline->'start_sperre'->>'versuche')::int, 0) + 1 else 1 end))
       where id = pl.id;
      return jsonb_build_object('frei', false, 'laeuft', true, 'zweit', true, 'code', 'zweit_wartet', 'ziel', ziel, 'wer', coalesce(c.name, '?'), 'seit', c.seit,
                                'grund', 'schon ' || n || ' Big Trades in diesem Fenster (höchstens ' || mx || ')');
    end if;
    if f.plan_id is not null then
      t := 'Big Trade „' || coalesce(f.name, '?') || '" läuft schon bei ' || f.firma || ' — je Firma nur einer gleichzeitig';
      ziel := public.prophos_big_trade_sperre(pl.id, 'firma', t, now() + interval '1 minute' + make_interval(secs => floor(random() * 30)));
      return jsonb_build_object('frei', false, 'laeuft', true, 'zweit', true, 'code', 'firma_laeuft', 'firma', f.firma, 'ziel', ziel,
                                'wer', coalesce(f.name, '?'), 'seit', f.seit, 'grund', t);
    end if;
    bis := public.prophos_big_trade_markt_oeffnung(now());
    if bis is not null then
      t := 'Markteröffnung 09:28–09:35 New York (bis ' || to_char(bis at time zone 'Asia/Dubai', 'HH24:MI') || ' Dubai): kein weiterer Big Trade, solange „'
           || coalesce(c.name, '?') || '" läuft';
      ziel := public.prophos_big_trade_sperre(pl.id, 'markt', t, bis + make_interval(secs => 20 + floor(random() * 70)));
      return jsonb_build_object('frei', false, 'laeuft', true, 'zweit', true, 'code', 'markt_oeffnung', 'bis', bis, 'ziel', ziel,
                                'wer', coalesce(c.name, '?'), 'seit', c.seit, 'grund', t);
    end if;
    return jsonb_build_object('frei', true, 'zweit', true, 'grund', 'weiterer Big Trade erlaubt — Abstand zum laufenden prüft der Klick');
  end if;
  ziel := now() + interval '15 minutes' + make_interval(secs => 20 + floor(random() * 70));
  if pl.start_um is null or pl.start_um < ziel - interval '2 minutes' then
    update public.trade_plans set start_um = ziel, start_um_gestartet_at = null where id = pl.id;
    insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
    values (pl.id, pl.user_id, pl.master_firm, pl.richtung, pl.richtung, pl.start_um, ziel,
            '[Big Trade] „' || coalesce(c.name, '?') || '" läuft in diesem Fenster seit ' || to_char(c.seit at time zone 'Asia/Dubai', 'HH24:MI')
            || ' Dubai — Start (Neu starten/von Hand) wartet bis ' || to_char(ziel at time zone 'Asia/Dubai', 'HH24:MI:SS'), 'start');
  else
    ziel := pl.start_um;
    update public.trade_plans set start_um_gestartet_at = null where id = pl.id;
  end if;
  return jsonb_build_object('frei', false, 'laeuft', true, 'ziel', ziel, 'wer', coalesce(c.name, '?'), 'seit', c.seit,
                            'grund', 'Big Trade „' || coalesce(c.name, '?') || '" läuft noch in diesem Fenster');
end $function$;

-- (5) Hermann Technologies: Topstep → Nova (Firmen-Regel namen[0] = 'topstep'; alle anderen Felder und Firmen unberührt, Reihenfolge bleibt).
--     Genau wie POST /admin/auto-plan/modell (app.py admin_auto_plan_modell): dort setzt ap_waage_ohne_modell zusätzlich den Firmen-Schlüssel in
--     ausgleich.waage_ohne + ausgleich.waage_ohne_modell — eine Prio-2-Firma wiegt nicht in der Futures-Waage mit (ihre Trades sichert der Fusion-Hedge
--     einzeln, wie Apex); dieselbe Liste liest der DB-Claim-Riegel (prophos_waage_deckel_param). Schlüssel = ap_waage_schluessel → 'topstep'.
update public.auto_plan_regeln r
   set regeln = jsonb_set(jsonb_set(jsonb_set(r.regeln,
         '{firmen}', (
           select jsonb_agg(case when f->'namen'->>0 = 'topstep' then f || '{"modell": "orbit_prio2"}'::jsonb else f end order by ord)
             from jsonb_array_elements(r.regeln->'firmen') with ordinality as x(f, ord))),
         '{ausgleich,waage_ohne}', (
           select case when w @> '["topstep"]'::jsonb then w else w || '["topstep"]'::jsonb end
             from (select case when jsonb_typeof(r.regeln->'ausgleich'->'waage_ohne') = 'array' then r.regeln->'ausgleich'->'waage_ohne' else '["apex"]'::jsonb end as w) q)),
         '{ausgleich,waage_ohne_modell}', (
           select case when w @> '["topstep"]'::jsonb then w else w || '["topstep"]'::jsonb end
             from (select case when jsonb_typeof(r.regeln->'ausgleich'->'waage_ohne_modell') = 'array' then r.regeln->'ausgleich'->'waage_ohne_modell' else '[]'::jsonb end as w) q)),
       updated_at = now()
 where r.id = 1
   and jsonb_typeof(r.regeln->'ausgleich') = 'object'
   and exists (select 1 from jsonb_array_elements(r.regeln->'firmen') f where f->'namen'->>0 = 'topstep' and coalesce(f->>'modell', '') <> 'orbit_prio2');
