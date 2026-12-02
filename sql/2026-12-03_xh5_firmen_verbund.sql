-- XH5 (03.12.2026, Slave 1 im Auftrag Master): VERBUNDENE FIRMEN — Blue Guardian + Tradeify CFD zählen je ID für die Gegenrichtung als EINE Firma.
-- Anlass: Julian (Emins Gruppe) — Tradeify CFD …2456 (P1) und das Funded …3018 derselben Person gesperrt, weil BG …4068 long und TCFD …2456
-- gleichzeitig short liefen (XH1: 51 solche Überschneidungen seit 23.10., HT 30, Emin 21). Finn 03.12.: „bei HT ID müssen wir das so umbauen,
-- dass die beiden Propfirms nie wieder gehedged werden“.
-- Modell über Einstellung (keine Code-Sonderregel): Tabelle firmen_verbund (Gruppen von Firmen-Schlüsseln, gilt für alle Unternehmen).
-- Wirkung NUR auf die Gegenrichtung derselben ID; Firmen-Abstand, Waage, Ein-finaler usw. bleiben je Firma. Gleiche Firma: bitgleich wie bisher
-- (kset = [eigene Firma] ohne Verbund). Hedge-Seite (Fusion) unberührt (nur master_firm zählt).
-- Idempotent (create … if not exists / create or replace / on conflict). Rückbau unten.

-- ═══ 1) Einstellung ═══
create table if not exists public.firmen_verbund (
  id bigint generated always as identity primary key,
  name text not null unique,
  firmen text[] not null,                 -- Firmen-Schlüssel wie prophos_firma_key (z. B. 'Blue Guardian', 'Tradeify CFD')
  an boolean not null default true,
  notiz text,
  updated_at timestamptz not null default now()
);
alter table public.firmen_verbund enable row level security;
drop policy if exists firmen_verbund_lesen on public.firmen_verbund;
create policy firmen_verbund_lesen on public.firmen_verbund for select to authenticated using (true);   -- Tab liest (keine Geheimnisse); schreiben nur Service-Key
insert into public.firmen_verbund (name, firmen, notiz)
values ('Blue Guardian + Tradeify CFD', array['Blue Guardian', 'Tradeify CFD'],
        'XH5 03.12.2026: je ID nie gegenläufig gleichzeitig (Tradeify sperrte Julians TCFD-Konten wegen Cross-Hedge mit Blue Guardian)')
on conflict (name) do nothing;

-- ═══ 2) Schlüssel ═══
-- Firmen-Schlüssel aller Firmen, die für die Gegenrichtung mit p_firma EINE Firma sind (ohne Verbund: nur die eigene).
create or replace function public.prophos_gegen_firmen(p_firma text)
returns text[] language sql stable security definer set search_path to 'public' as $$
  select coalesce(
    (select array(select distinct public.prophos_firma_key(x) from unnest(v.firmen) x)
       from public.firmen_verbund v
      where v.an and public.prophos_firma_key(p_firma) = any (array(select public.prophos_firma_key(y) from unnest(v.firmen) y))
      order by v.id limit 1),
    array[public.prophos_firma_key(p_firma)])
$$;
-- Anzeige-/Lock-Schlüssel: Verbund-Name, sonst der Firmen-Schlüssel.
create or replace function public.prophos_gegen_key(p_firma text)
returns text language sql stable security definer set search_path to 'public' as $$
  select coalesce(
    (select v.name from public.firmen_verbund v
      where v.an and public.prophos_firma_key(p_firma) = any (array(select public.prophos_firma_key(y) from unnest(v.firmen) y))
      order by v.id limit 1),
    public.prophos_firma_key(p_firma))
$$;

-- ═══ 3) Harter Riegel: prophos_gegenrichtung_frei_konto mit Verbund ═══
-- Einzige Änderungen gegenüber dem Live-Stand (02.12.2026): k = prophos_gegen_key, Vergleich prophos_firma_key(master_firm) = any(kset),
-- Hand-Positionen f.firma_key = any(kset). Darüber laufen Claim-Trigger trade_plans_gegenhedge (Start +5–60 min rollend, CFD bis Fensterende),
-- Start-Trigger trade_plans_gegenrichtung_start, order_signale_gegenrichtung und Panel POST /richtung/frei (fail-closed).
create or replace function public.prophos_gegenrichtung_frei_konto(p_user uuid, p_firma text, p_richtung text, p_ausser_plan uuid default null::uuid, p_ausser_konto uuid default null::uuid)
 returns jsonb
 language plpgsql
 stable security definer
 set search_path to 'public'
as $function$
declare
  r text;
  gegen text;
  k text;
  kset text[];
  g record;
  h record;
begin
  r := lower(btrim(coalesce(p_richtung, '')));
  r := case when r in ('buy', 'long', 'kauf') then 'buy' when r in ('sell', 'short', 'verkauf') then 'sell' else null end;
  gegen := case r when 'buy' then 'sell' when 'sell' then 'buy' else null end;
  if p_user is null or gegen is null or coalesce(btrim(p_firma), '') = '' then
    return jsonb_build_object('frei', true, 'grund', 'keine Richtung/Firma');
  end if;
  k := public.prophos_gegen_key(p_firma);          -- XH5: Verbund-Name oder Firmen-Schlüssel
  kset := public.prophos_gegen_firmen(p_firma);    -- XH5: ohne Verbund = [eigene Firma] (bitgleich)
  select x.id, x.master_name, x.user_id, x.status, x.seit, x.art
    into g
    from (
      select p.id, p.master_name, p.user_id, p.status,
             coalesce(p.started_at, p.start_um_gestartet_at, p.orbit_gesendet_at, p.created_at) as seit,
             case when p.status in ('open', 'review') then p.status
                  when (p.mt5_baseline ? 'puls_unklar' and p.mt5_baseline->'puls_unklar' is distinct from 'null'::jsonb)
                       or (jsonb_typeof(p.mt5_baseline->'start_fehler') = 'object'
                           and p.mt5_baseline->'start_fehler'->>'unklar' = 'true'
                           and p.mt5_baseline->'start_fehler'->>'status' is distinct from 'behoben') then 'unklar'
                  else 'startet' end as art
        from public.trade_plans p
       where (p_ausser_plan is null or p.id <> p_ausser_plan)
         and p.user_id = p_user
         and (p_ausser_konto is null or p.master_account_id is null or p.master_account_id is distinct from p_ausser_konto)
         and p.richtung = gegen
         and public.prophos_firma_key(p.master_firm) = any (kset)
         and (
           (p.status in ('open', 'review')
            and not (p.status = 'review' and (public.prophos_plan_gelesen(p.id) or public.prophos_plan_master_zu(p.id)))
            and coalesce(p.started_at, p.start_um_gestartet_at, p.orbit_gesendet_at, p.created_at) > now() - interval '72 hours')
           or (p.status = 'planned'
               and ((p.mt5_baseline ? 'puls_unklar' and p.mt5_baseline->'puls_unklar' is distinct from 'null'::jsonb)
                    or (jsonb_typeof(p.mt5_baseline->'start_fehler') = 'object'
                        and p.mt5_baseline->'start_fehler'->>'unklar' = 'true'
                        and p.mt5_baseline->'start_fehler'->>'status' is distinct from 'behoben')))
           or (p.status = 'planned'
               and coalesce(p.start_claim_art, 'start') <> 'verbrauch'
               and greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes'
               and not (jsonb_typeof(p.mt5_baseline->'start_fehler') = 'object'
                        and coalesce(p.mt5_baseline->'start_fehler'->>'unklar', 'false') <> 'true'
                        and p.mt5_baseline->'start_fehler'->>'status' is distinct from 'behoben'
                        and coalesce(p.mt5_baseline->'start_fehler'->>'at', '') ~ '^\d{4}-\d{2}-\d{2}'
                        and (p.mt5_baseline->'start_fehler'->>'at')::timestamptz >= greatest(p.start_um_gestartet_at, p.orbit_gesendet_at)))
         )
         and not (p.status in ('planned', 'review') and public.prophos_plan_nichts_gesendet(p.id))
    ) x
   order by x.seit desc
   limit 1;
  if g.id is null then
    if to_regclass('public.fremd_positionen') is not null then
      execute 'select f.seit, f.konto_name, f.symbol, f.menge from public.fremd_positionen f
                where f.user_id = $1 and f.firma_key = any ($2) and f.richtung = $3 and f.weg_at is null
                  and (f.seit > now() - interval ''72 hours'' or f.zuletzt_gesehen > now() - interval ''30 minutes'')
                order by f.seit desc limit 1'
        into h using p_user, kset, gegen;
      if h.seit is not null then
        return jsonb_build_object('frei', false, 'firma', k, 'richtung', r, 'plan', null, 'wer', 'Hand-Position', 'user_id', p_user, 'art', 'hand',
          'grund', 'Hand-Position „' || coalesce(h.konto_name, '?') || '“' || coalesce(' (' || h.symbol || coalesce(' × ' || h.menge::text, '') || ')', '')
                   || ' läuft dort seit ' || to_char(h.seit at time zone 'Asia/Dubai', 'DD.MM. HH24:MI') || ' Dubai '
                   || upper(case gegen when 'buy' then 'long' else 'short' end)
                   || ' — ' || upper(case r when 'buy' then 'long' else 'short' end) || ' wäre die Gegenrichtung (Selbst-Hedge). Gesperrt, bis die Position zu ist.');
      end if;
    end if;
    return jsonb_build_object('frei', true, 'firma', k, 'richtung', r);
  end if;
  return jsonb_build_object('frei', false, 'firma', k, 'richtung', r, 'plan', g.id, 'wer', 'dein Konto', 'user_id', p_user, 'art', g.art,
    'seit', g.seit,
    'grund', '„' || coalesce(g.master_name, 'Konto') || '“ '
             || case g.art when 'review' then 'ist dort zu Ende, aber noch nicht gelesen'
                           when 'unklar' then 'hat dort einen UNKLAREN Start (Order liegt vielleicht)'
                           when 'startet' then 'startet dort gerade'
                           else 'läuft dort' end
             || coalesce(' (seit ' || to_char(g.seit at time zone 'Asia/Dubai', 'HH24:MI') || ' Dubai)', '')
             || ' ' || upper(case gegen when 'buy' then 'long' else 'short' end)
             || ' — ' || upper(case r when 'buy' then 'long' else 'short' end) || ' wäre die Gegenrichtung (Selbst-Hedge). Gesperrt, bis '
             || case g.art when 'review' then 'die Endlesung da ist'
                           when 'unklar' then 'die UNKLAR-Marke gelöst ist (in der Plattform nachsehen, auf der Karte lösen)'
                           when 'startet' then 'der Start durch ist und er zu und gelesen ist'
                           else 'er zu und gelesen ist' end
             || case when array_length(kset, 1) > 1 then ' [verbundene Firmen: ' || k || ']' else '' end);
end $function$;

-- ═══ 4) Gleichzeitige Claims im Verbund serialisieren ═══
-- trade_plans_gegenhedge / _gegenrichtung_start sperren je Firma (advisory lock 'prophos_firmen_abstand:<Firma>'). Zwei gleichzeitige Claims
-- derselben ID bei BG und TCFD hätten sich so nicht gesehen. Dieser Trigger läuft alphabetisch VOR beiden ('trade_plans_gegen_' < 'trade_plans_gegenh')
-- und nimmt — nur für Firmen in einem Verbund — erst den Firmen-Lock (dieselbe Reihenfolge wie überall: Firma, dann Verbund), dann den Verbund-Lock.
create or replace function public.trade_plans_gegen_verbund_lock()
 returns trigger language plpgsql security definer set search_path to 'public' as $function$
declare
  v text;
begin
  if coalesce(btrim(new.master_firm), '') = '' or new.richtung not in ('buy', 'sell') then
    return new;
  end if;
  v := public.prophos_gegen_key(new.master_firm);
  if v is distinct from public.prophos_firma_key(new.master_firm) then
    perform pg_advisory_xact_lock(hashtext('prophos_firmen_abstand:' || public.prophos_firma_key(new.master_firm)));
    perform pg_advisory_xact_lock(hashtext('prophos_gegen_verbund:' || v));
  end if;
  return new;
exception when others then
  raise warning 'XH5 trade_plans_gegen_verbund_lock (Plan %): %', new.id, sqlerrm;
  return new;   -- nie einen Claim am Lock scheitern lassen; der Riegel selbst prüft danach
end $function$;
drop trigger if exists trade_plans_gegen_verbund_lock on public.trade_plans;
-- Gleiche Auslöser wie trade_plans_gegenhedge (Claim: start_um_gestartet_at null → gesetzt) und trade_plans_gegenrichtung_start (started_at).
create trigger trade_plans_gegen_verbund_lock before update of start_um_gestartet_at, started_at on public.trade_plans
  for each row when ((old.start_um_gestartet_at is null and new.start_um_gestartet_at is not null)
                     or (old.started_at is null and new.started_at is not null))
  execute function public.trade_plans_gegen_verbund_lock();

-- ═══ 5) Planer (alle Schreiber: Nachtlauf, Nachholen, Nachplanen, Funded-Planer, Ausgleich) ═══
-- Ein NEUER unbestätigter Auto-Plan (planned, ohne hand_werte_at) einer Verbund-Firma übernimmt die Richtung, wenn bei derselben ID ein Plan
-- einer ANDEREN Firma desselben Verbunds in ± 180 min (p90 der Haltedauer, XH1) startet bzw. läuft und alle diese Partner dieselbe Richtung haben.
-- Gleiche Firma bleibt frei gemischt (Finn 09.10.2026). Partner in beiden Richtungen → nichts entschieden (die Runtime-Sperre hält).
-- Spätere Drehungen (Ausgleich/Waage/Hand) eines Verbund-Plans in die Gegenrichtung eines LAUFENDEN/geclaimten Partners werden abgelehnt
-- (Richtung bleibt); bloß geplante Partner legen beim Drehen nichts fest (der Start-Wächter im Tab darf zur laufenden Richtung drehen).
-- Hand-Pläne und bestätigte Pläne werden nie gedreht. Protokoll in auto_plan_umplanung („[Verbund Gegenrichtung] …“).
drop function if exists public.prophos_verbund_partner_richtung(uuid, uuid, text, timestamptz);
create or replace function public.prophos_verbund_partner_richtung(p_id uuid, p_user uuid, p_firma text, p_start timestamptz, p_nur_laufend boolean default false)
 returns text language plpgsql stable security definer set search_path to 'public' as $function$
declare
  kset text[] := public.prophos_gegen_firmen(p_firma);
  eigen text := public.prophos_firma_key(p_firma);
  rs text[];
begin
  if array_length(kset, 1) is null or array_length(kset, 1) < 2 or p_user is null then
    return null;
  end if;
  select array_agg(distinct p.richtung) into rs
    from public.trade_plans p
   where p.user_id = p_user and (p_id is null or p.id <> p_id)
     and p.richtung in ('buy', 'sell')
     and public.prophos_firma_key(p.master_firm) = any (kset)
     and public.prophos_firma_key(p.master_firm) <> eigen
     and (p.status = 'open'
          or (p.status = 'review' and not (public.prophos_plan_gelesen(p.id) or public.prophos_plan_master_zu(p.id)))
          -- Prüfer XH5: beim Drehen (p_nur_laufend) zählen nur laufende/geclaimte Partner — ein bloß geplanter Partner überstimmt den Start-Wächter nicht
          or (p.status = 'planned' and (not p_nur_laufend
                                        or greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes')))
     and (p_nur_laufend and p.status in ('open', 'review')
          or abs(extract(epoch from coalesce(p.started_at, p.start_um, p.created_at) - coalesce(p_start, now()))) < 180 * 60);
  if rs is null or array_length(rs, 1) <> 1 then
    return null;     -- kein Partner oder beide Richtungen
  end if;
  return rs[1];
end $function$;

create or replace function public.trade_plans_verbund_richtung()
 returns trigger language plpgsql security definer set search_path to 'public' as $function$
declare
  ziel text;
begin
  -- Planer-Pläne: unbestätigter Challenge-Auto-Plan ODER Funded-CFD-Planer (auto_plan false, vom Planer selbst bestätigt, mt5_baseline.funded_plan)
  if new.status is distinct from 'planned' or new.richtung not in ('buy', 'sell') or new.hand_werte_at is not null
     or coalesce(btrim(new.master_firm), '') = ''
     or not ((coalesce(new.auto_plan, false) and new.auto_bestaetigt_at is null)
             or coalesce(new.mt5_baseline->'funded_plan'->>'art', '') = 'cfd') then
    return new;
  end if;
  if tg_op = 'UPDATE' and (new.richtung is not distinct from old.richtung) then
    return new;
  end if;
  ziel := public.prophos_verbund_partner_richtung(new.id, new.user_id, new.master_firm, coalesce(new.start_um, now()), tg_op = 'UPDATE');
  if ziel is null or ziel = new.richtung then
    return new;
  end if;
  if tg_op = 'UPDATE' then
    new.richtung := old.richtung;      -- Drehung in die Gegenrichtung eines Verbund-Partners abgelehnt
    return new;
  end if;
  -- Prüfer XH5 H1 (03.12.2026): nicht drehen, wenn der Funded-CFD-Planer die Richtung an einen laufenden Trade DERSELBEN Firma gebunden hat
  -- (funded_plan.richtung_geschuetzt) oder die Ziel-Richtung bei dieser ID gerade gesperrt ist (laufender Trade in Gegenrichtung) — sonst
  -- stünde der Plan gegen die eigene Firma und rollte am Start, bis deren Trade zu ist
  if coalesce((new.mt5_baseline->'funded_plan'->>'richtung_geschuetzt')::boolean, false)
     or coalesce((public.prophos_gegenrichtung_frei_konto(new.user_id, new.master_firm, ziel, new.id, new.master_account_id)->>'frei')::boolean, true) = false then
    return new;
  end if;
  insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
  values (new.id, new.user_id, new.master_firm, new.richtung, ziel, new.start_um, new.start_um,
          '[Verbund Gegenrichtung] ' || public.prophos_gegen_key(new.master_firm) || ': derselbe ID läuft/startet ± 180 min '
          || upper(case ziel when 'buy' then 'long' else 'short' end) || ' bei der verbundenen Firma — Richtung übernommen', 'bot');
  new.mt5_baseline := coalesce(new.mt5_baseline, '{}'::jsonb) || jsonb_build_object('verbund_richtung',
    jsonb_build_object('at', now(), 'von', new.richtung, 'nach', ziel, 'verbund', public.prophos_gegen_key(new.master_firm)));
  new.richtung := ziel;
  return new;
exception when others then
  raise warning 'XH5 trade_plans_verbund_richtung (Plan %): %', new.id, sqlerrm;
  return new;   -- der Planer darf nie am Verbund-Check scheitern; die Runtime-Sperre hält trotzdem
end $function$;
-- nur intern (Trigger); nicht über die REST-API abfragbar (Prüfer XH5: sonst Richtung fremder IDs lesbar)
revoke all on function public.prophos_verbund_partner_richtung(uuid, uuid, text, timestamptz, boolean) from public, anon, authenticated;
drop trigger if exists trade_plans_a00_verbund_richtung on public.trade_plans;
create trigger trade_plans_a00_verbund_richtung before insert or update of richtung on public.trade_plans
  for each row execute function public.trade_plans_verbund_richtung();

-- ═══ Kontrolle (nur lesen) ═══
-- select public.prophos_gegen_firmen('Blue Guardian'), public.prophos_gegen_firmen('Tradeify CFD'), public.prophos_gegen_firmen('FTMO'), public.prophos_gegen_key('Tradeify CFD');
--   → {"Blue Guardian","Tradeify CFD"} | {"Blue Guardian","Tradeify CFD"} | {FTMO} | Blue Guardian + Tradeify CFD

-- ═══ Rückbau ═══
-- Ausschalten ohne Rückbau: update public.firmen_verbund set an = false, updated_at = now() where name = 'Blue Guardian + Tradeify CFD';
-- drop trigger if exists trade_plans_a00_verbund_richtung on public.trade_plans; drop trigger if exists trade_plans_gegen_verbund_lock on public.trade_plans;
-- prophos_gegenrichtung_frei_konto: Stand vor XH5 = k := prophos_firma_key(p_firma); Vergleich prophos_firma_key(p.master_firm) = k; f.firma_key = $2 (k).

-- ═══ TROCKENPROBE vor dem Einspielen (Prüfer XH5, 03.12.2026) — außerhalb eines Handelsfensters als EIN Block ausführen, endet mit rollback ═══
-- Spielt diese Datei in einer Transaktion ein, prüft und rollt alles zurück. Test-ID = erste ID mit aktivem BG- UND TCFD-Konto (nur gelesen);
-- die zwei Test-Pläne hängen an echten Konten dieser ID (wie der Planer), sind 'planned', auto_plan, ohne Claim und liegen 3 Tage in der Zukunft
-- (startet nie; rollback entfernt sie samt Protokoll). Läuft bei der Test-ID gerade ein BG/TCFD-Trade „buy“, dreht H1 bewusst nicht — dann andere ID nehmen.
-- begin;
-- set local lock_timeout = '3s';
-- \i sql/2026-12-03_xh5_firmen_verbund.sql          -- bzw. den Dateiinhalt (ohne diesen Kommentar) hier einfügen
-- select public.prophos_gegen_firmen('Blue Guardian') bg, public.prophos_gegen_firmen('Tradeify CFD') tcfd, public.prophos_gegen_firmen('FTMO') ftmo,
--        public.prophos_gegen_key('Tradeify CFD') key_tcfd;
--   -- erwartet: {"Blue Guardian","Tradeify CFD"} | {"Blue Guardian","Tradeify CFD"} | {FTMO} | Blue Guardian + Tradeify CFD
-- select public.prophos_gegenrichtung_frei_konto(u.user_id, 'FTMO', 'buy') ftmo_frei
--   from (select user_id from public.accounts where firm = 'FTMO' limit 1) u;
--   -- erwartet: firma "FTMO", kein „[verbundene Firmen …]“ im Grund (gleich wie vor XH5)
-- create temp table xh5_probe on commit drop as
--   select a.user_id, (array_agg(a.id) filter (where a.firm = 'Blue Guardian'))[1] bg, (array_agg(a.id) filter (where a.firm = 'Tradeify CFD'))[1] tc
--     from public.accounts a where a.firm in ('Blue Guardian', 'Tradeify CFD') and a.deaktiviert_at is null
--    group by 1 having count(*) filter (where a.firm = 'Blue Guardian') > 0 and count(*) filter (where a.firm = 'Tradeify CFD') > 0
--    order by 1 limit 1;
-- insert into public.trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
-- select 'aaaaaaaa-0000-4000-8000-000000000a01'::uuid, user_id, tc, 'Tradeify CFD', 'XH5-Probe TCFD', 'sell', 'planned', true, 'mt5',
--        now() + interval '3 days', (now() + interval '3 days')::date, 'XH5-Trockenprobe' from xh5_probe;
-- insert into public.trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
-- select 'aaaaaaaa-0000-4000-8000-000000000a02'::uuid, user_id, bg, 'Blue Guardian', 'XH5-Probe BG', 'buy', 'planned', true, 'mt5',
--        now() + interval '3 days 1 hour', (now() + interval '3 days')::date, 'XH5-Trockenprobe' from xh5_probe;
-- select id, master_firm, richtung, mt5_baseline->'verbund_richtung' verbund from public.trade_plans
--  where id in ('aaaaaaaa-0000-4000-8000-000000000a01', 'aaaaaaaa-0000-4000-8000-000000000a02');
--   -- erwartet: TCFD sell; BG sell (von buy gedreht), verbund_richtung {von: buy, nach: sell}
-- select grund from public.auto_plan_umplanung where plan_id = 'aaaaaaaa-0000-4000-8000-000000000a02';
--   -- erwartet: 1 Zeile „[Verbund Gegenrichtung] Blue Guardian + Tradeify CFD: …“
-- update public.trade_plans set richtung = 'buy' where id = 'aaaaaaaa-0000-4000-8000-000000000a02' returning richtung;
--   -- erwartet: buy (der Partner ist nur geplant, nicht laufend — Drehen bleibt erlaubt)
-- rollback;
