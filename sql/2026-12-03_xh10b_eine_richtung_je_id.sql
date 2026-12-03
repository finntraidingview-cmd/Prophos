-- XH10b (03.12.2026, Slave 7) — EINE Richtung je ID × deutschem Handelstag über ALLE Prop-Firmen der ID.
-- Finn 03.12.: „eine ID immer nur long oder immer nur short … weil wir nicht wissen, ob noch mehr Propfirms das prüfen … da wir eh so gut wie
-- alles gegenhedgen“. Rahmen Master: Master-Seite je ID × Tag eine Richtung, Fusion/Hedge-Seite unberührt, harter Riegel über alle Firmen,
-- Hand wird gesperrt/gerollt, nie gedreht. Präzisierung Finn: Waage/Ausgleich zählt nur UNGEHEDGTEN Einsatz.
-- Aufbauend auf dem LIVE-Stand XH5/XH10a/XH11/XH11b (per pg_get_functiondef geholt, 03.12.2026 ~09:30 Dubai). NUR DB — kein app.py nötig:
-- die Tagesrichtung wird in der DB bestimmt (keine Tabelle, kein Lauf). Das löst die drei Prüfer-MUSS zu 76dd00ac (S1-Entwurf mit app.py-Lauf):
--   MUSS 1 (feste Pläne falsch einsortiert): „drehbar“ ist EINE Funktion (prophos_plan_drehbar) — Trigger, Gruppen-Trigger und Ausrichten
--          benutzen dieselbe; alles, was nicht drehbar ist, ist Anker. WD-Farmer, Funded-Planer (Futures), Striking Apex sind jetzt drehbar.
--   MUSS 2 (vorher angelegte Pläne werden nie gedreht): prophos_tagesrichtung_ausrichten(user, tag) dreht die drehbaren geplanten Pläne
--          auf die Tagesrichtung — beim Einschalten einmal aufrufen (unten), danach automatisch nach jedem Insert (Gruppen-Trigger) und nach
--          jeder Änderung, die die Tagesrichtung verschieben kann — Richtung, Start, Status, Claim, Löschen (Trigger a02, Review 03.12.).
--   MUSS 3 (Anker fehlen): Stufe 1 = laufende Positionen der ID über alle Firmen (open, ungelesenes review, gerade geclaimt, Hand-Positionen
--          aus fremd_positionen) zur Zeit der Planung — damit auch Übernacht-Positionen beim Nachtlauf; es gibt keine früh festgelegte Zeile.
--
-- Tagesrichtung einer ID für einen Plan (prophos_id_tagesrichtung), erste Stufe mit Ergebnis gilt:
--   1  laufend: jüngste laufende Position der ID (alle Firmen, 72 h wie der Riegel) — nur für Pläne von heute/morgen (deutscher Tag)
--   2  feste Pläne desselben Tags (nicht drehbar: Recoverer, Topstep/tsv2, Vorrang-Firma Tradeify, richtung_geschuetzt,
--      schon gestartet/gelaufen): zuerst Vorrang-Firma, sonst zeitlich nächster. Widersprechen sich zwei feste Anker (z. B. Topstep long
--      und Recoverer short), gilt für jeden Plan der zeitlich nächste — der Riegel sperrt dann am Start (bekannt, Review 03.12.).
--   3  drehbare UNGEHEDGTE Pläne des Tags (Futures-Challenges tvv2/tsv2, mt5v2 — die zählen in der Waage): frühester Start
--   4  übrige drehbare Pläne des Tags (gehedgt: Echo mt5, Funded mit Hedge, WD …): frühester Start
--   kein Treffer → der Plan behält seine Richtung (er ist dann selbst der Anker).
--   Ein ungehedgter Plan folgt nie einem nur gehedgten (Stufe 4) — umgekehrt werden die gehedgten nachgezogen (Finn: Waage nur ungehedgt).
-- Hand-Richtung bleibt: hand_werte_at / mt5_baseline.richtung_hand (nach = aktuelle Richtung) → nie gedreht, nur Riegel; ein geplanter
-- Hand-Plan gibt dem Tag KEINE Richtung vor (Ausnahme laut Auftrag) — erst wenn er läuft (Stufe 1).
-- Drehung von außen (Ausgleich, Admin-Planer) weg von der Tagesrichtung wird wie bei XH5 abgelehnt (Richtung bleibt), außer der Hand-Merker
-- richtung_hand.nach steht schon auf der neuen Richtung oder es gibt nur gehedgte Anker und der Plan ist ungehedgt.
-- Harter Riegel (prophos_gegenrichtung_frei_konto, Claim-Trigger, order_signale, Panel): mit '*' über ALLE Firmen der ID inkl. Hand-Positionen;
-- Verbund-Sperre (andere Firma) für Nicht-CFD max. max_roll_min (90) wie XH10a, dann aufgegeben + verbraucht; jetzt auch bei Hand-Position
-- einer anderen Firma (nur mit '*'). Ein laufender Weg wird nie gebrochen: der Riegel greift nur beim Claim/Start/Signal mit Richtung.
--
-- EINSTELLUNG: Zeile „Alle Firmen je ID“ in firmen_verbund mit firmen ['*'], vorrang ['Tradeify'], max_roll_min 90 — hier AUS angelegt.
--   gruppe_id null = alle Unternehmen; je Unternehmen eigene Zeile mit gruppe_id (gilt vor der allgemeinen). Ohne eingeschaltete '*'-Zeile
--   ist alles bitgleich XH5/XH10a/XH11b (alle Funktionen fragen zuerst prophos_verbund_alle(user) und laufen sonst den alten Weg).
-- Einschalten (Master, nach Prüfer-OK):
--   update public.firmen_verbund set an = true where name = 'Alle Firmen je ID';
--   select public.prophos_tagesrichtung_ausrichten(null, null, 'einschalten');     -- heute + morgen ausrichten (MUSS 2); Zahl = in dieser Schleife
--                                                                                     -- gedrehte Pläne (Nachzüge über Trigger zählen nicht mit)
-- Kontrolle: Abschnitt „Kontrolle“ unten (Gegen-Paare je ID × Tag über alle Firmen).
-- Idempotent (create or replace / if not exists / where not exists). Rückbau unten.
-- Bekannt, NICHT hier (app.py/Tab, andere Slaves): Futures-Paare EXTERN derselben ID (ap_paare_legen, „Jacob Tradeify Long ↔ Topstep Short“)
--   werden mit '*' gleichgerichtet bzw. gesperrt; Admin-Planer-Text „Blue Guardian ↔ Tradeify CFD“ bei abgelehnter Drehung; Tab-Spiegel
--   firmGegenKey/ap_verbund_aus_zeilen ignorieren die '*'-Zeile (nur eine Firma) → Vorab-Prüfung im Tab nur Verbund, DB sperrt hart.

-- ═══ 1) Einstellung ═══
alter table public.firmen_verbund add column if not exists gruppe_id uuid;
insert into public.firmen_verbund (name, firmen, an, notiz, vorrang, max_roll_min)
select 'Alle Firmen je ID', array['*'], false,
       'XH10b 03.12.2026: eine Richtung je ID × Tag über alle Prop-Firmen (Finn) — an/aus; gruppe_id null = alle Unternehmen, sonst nur dieses',
       array['Tradeify'], 90
 where not exists (select 1 from public.firmen_verbund where name = 'Alle Firmen je ID');

-- ═══ 2) Bausteine ═══
-- Eingeschaltete '*'-Zeile, die für die ID gilt (eigenes Unternehmen vor „alle“) — sonst Null-Zeile (id is null).
create or replace function public.prophos_verbund_alle(p_user uuid)
returns public.firmen_verbund language sql stable security definer set search_path to 'public' as $$
  select v.* from public.firmen_verbund v
   where p_user is not null and v.an and '*' = any (v.firmen)
     and (v.gruppe_id is null or v.gruppe_id = public.prophos_gruppe_von(p_user))
   order by (v.gruppe_id is null), v.id
   limit 1
$$;

-- Schlüssel je ID: ['*'] / Name der '*'-Zeile, wenn sie für die ID gilt; sonst wie XH5 (Ein-Argument-Fassungen bleiben unverändert und
-- ignorieren '*', weil '*' nie ein Firmen-Schlüssel ist).
create or replace function public.prophos_gegen_firmen(p_firma text, p_user uuid)
returns text[] language sql stable security definer set search_path to 'public' as $$
  select case when (public.prophos_verbund_alle(p_user)).id is not null then array['*'] else public.prophos_gegen_firmen(p_firma) end
$$;
create or replace function public.prophos_gegen_key(p_firma text, p_user uuid)
returns text language sql stable security definer set search_path to 'public' as $$
  select coalesce((public.prophos_verbund_alle(p_user)).name, public.prophos_gegen_key(p_firma))
$$;

-- MUSS 1: EINE Definition „drehbar“ (Planer-Plan, geplant, nichts geclaimt/gesendet, keine Hand-Richtung, Richtung nicht fest).
-- Alles andere ist Anker. Recoverer, Topstep (tsv2: Polar/Kette) und Vorrang-Firma bleiben fest. Pump Trade 2 ist drehbar: seine Richtung
-- ist zufällig gewürfelt (app.py), nicht an Trade 1 gebunden (Review 03.12.).
create or replace function public.prophos_plan_drehbar(p public.trade_plans, p_vorrang text[] default '{}'::text[])
returns boolean language sql stable set search_path to 'public' as $$
  select p.status = 'planned' and p.richtung in ('buy', 'sell')
     and p.start_um_gestartet_at is null and p.orbit_gesendet_at is null and p.started_at is null
     and coalesce(p.start_claim_art, '') <> 'verbrauch'
     and p.hand_werte_at is null
     and coalesce(p.mt5_baseline->'richtung_hand'->>'nach', '') is distinct from p.richtung
     and coalesce(p.mt5_baseline->'funded_plan'->>'richtung_geschuetzt', 'false') <> 'true'
     and coalesce(p.mt5_baseline->>'wd_recoverer', '') in ('', 'false', 'null')
     and coalesce(p.route, '') <> 'tsv2'
     and not (public.prophos_firma_key(p.master_firm) = any (coalesce(p_vorrang, '{}'::text[])))
     and (coalesce(p.auto_plan, false)
          or coalesce(p.mt5_baseline->'funded_plan'->>'art', '') = 'cfd'
          or coalesce(p.notes, '') ~ '^(Winning-Day-Farmer|Funded-Planer|Striking Apex)')
$$;

-- Ungehedgt = zählt in der Waage (Finn 03.12.): Futures-Challenges ohne Hedge (tvv2/tsv2), Echo/Orbit V2 (mt5v2); Apex-/Tradeify-Hedge = gehedgt.
create or replace function public.prophos_plan_ungehedgt(p public.trade_plans)
returns boolean language sql stable set search_path to 'public' as $$
  select coalesce(p.auto_plan, false) and coalesce(p.route, '') in ('tvv2', 'tsv2', 'mt5v2')
     and coalesce(p.mt5_baseline->'funded_plan'->>'art', '') = ''
     and not (coalesce(p.mt5_baseline, '{}'::jsonb) ? 'apex_hedge') and not (coalesce(p.mt5_baseline, '{}'::jsonb) ? 'tradeify_hedge')
$$;

-- Tagesrichtung einer ID für einen Plan → {richtung, stufe, grund} oder null. p_eigen_richtung null = der Plan selbst zählt nicht mit
-- (Prüfung einer Drehung von außen); sonst nimmt er in Stufe 3/4 als Kandidat teil (frühester drehbarer Plan des Tags gibt die Richtung).
create or replace function public.prophos_id_tagesrichtung(p_id uuid, p_user uuid, p_start timestamptz, p_eigen_richtung text default null,
                                                           p_eigen_ungehedgt boolean default false, p_vorrang text[] default '{}'::text[])
returns jsonb language plpgsql stable security definer set search_path to 'public' as $function$
declare
  t0 timestamptz := coalesce(p_start, now());
  tag date := (coalesce(p_start, now()) at time zone 'Europe/Berlin')::date;
  heute date := (now() at time zone 'Europe/Berlin')::date;
  r text;
  s timestamptz;
  w text;
  hr text;
  hs timestamptz;
  hw text;
  st int;
  fid uuid;
begin
  if p_user is null then
    return null;
  end if;
  -- Stufe 1: laufend (gleiche Fälle wie der Riegel, alle Firmen) — Übernacht-Positionen zählen beim Nachtlauf für morgen
  if tag <= heute + 1 then
    select p.richtung, coalesce(p.started_at, p.start_um_gestartet_at, p.orbit_gesendet_at, p.created_at), p.master_name || ' (' || p.master_firm || ')'
      into r, s, w
      from public.trade_plans p
     where p.user_id = p_user and (p_id is null or p.id <> p_id) and p.richtung in ('buy', 'sell')
       and (p.status = 'open'
            or (p.status = 'review' and not (public.prophos_plan_gelesen(p.id) or public.prophos_plan_master_zu(p.id)))
            or (p.status = 'planned' and coalesce(p.start_claim_art, 'start') <> 'verbrauch'
                and greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes'))
       and coalesce(p.started_at, p.start_um_gestartet_at, p.orbit_gesendet_at, p.created_at) > now() - interval '72 hours'
       and not (p.status in ('planned', 'review') and public.prophos_plan_nichts_gesendet(p.id))
     order by 2 desc
     limit 1;
    if to_regclass('public.fremd_positionen') is not null then
      execute 'select f.richtung, f.seit, ''Hand-Position '' || coalesce(f.konto_name, ''?'') || '' ('' || coalesce(f.firma_key, ''?'') || '')''
                 from public.fremd_positionen f
                where f.user_id = $1 and f.richtung in (''buy'', ''sell'') and f.weg_at is null
                  and (f.seit > now() - interval ''72 hours'' or f.zuletzt_gesehen > now() - interval ''30 minutes'')
                order by f.seit desc limit 1'
        into hr, hs, hw using p_user;
      if hr is not null and (r is null or hs > s) then
        r := hr; s := hs; w := hw;
      end if;
    end if;
    if r is not null then
      return jsonb_build_object('richtung', r, 'stufe', 1, 'grund', 'läuft: ' || coalesce(w, '?'));
    end if;
  end if;
  -- Stufe 2: feste Pläne desselben deutschen Tags (Vorrang-Firma zuerst, dann zeitlich nächster)
  select p.richtung, p.master_name || ' (' || p.master_firm || ')' into r, w
    from public.trade_plans p
   where p.user_id = p_user and (p_id is null or p.id <> p_id) and p.richtung in ('buy', 'sell')
     and (coalesce(p.started_at, p.start_um, p.created_at) at time zone 'Europe/Berlin')::date = tag
     and (p.status in ('planned', 'open', 'review') or (p.status = 'completed' and p.started_at is not null))
     and not (p.status = 'planned' and coalesce(p.start_claim_art, '') = 'verbrauch')
     and not public.prophos_plan_drehbar(p, p_vorrang)
     -- Hand-Richtung ist die Ausnahme (Auftrag XH10b): ein GEPLANTER Hand-Plan bleibt, gibt dem Tag aber keine Richtung vor. Gestartete/gelaufene
     -- zählen immer (app.py setzt hand_werte_at auch bei „P&L von Hand“/Zeit-Korrektur — Review 03.12.)
     and not (p.status = 'planned' and (p.hand_werte_at is not null or coalesce(p.mt5_baseline->'richtung_hand'->>'nach', '') = p.richtung))
   order by (public.prophos_firma_key(p.master_firm) = any (coalesce(p_vorrang, '{}'::text[]))) desc,
            abs(extract(epoch from coalesce(p.started_at, p.start_um, p.created_at) - t0)),
            coalesce(p.started_at, p.start_um, p.created_at), p.id
   limit 1;
  if r is not null then
    return jsonb_build_object('richtung', r, 'stufe', 2, 'grund', 'fester Plan heute: ' || coalesce(w, '?'));
  end if;
  -- Stufe 3 (ungehedgt) und 4 (alle drehbaren): frühester Start des Tags, der Plan selbst zählt mit
  for st in 3 .. 4 loop
    r := null; s := null; w := null; fid := null;
    select p.richtung, coalesce(p.start_um, p.created_at), p.master_name || ' (' || p.master_firm || ')', p.id into r, s, w, fid
      from public.trade_plans p
     where p.user_id = p_user and (p_id is null or p.id <> p_id)
       and (coalesce(p.start_um, p.created_at) at time zone 'Europe/Berlin')::date = tag
       and public.prophos_plan_drehbar(p, p_vorrang)
       and (st = 4 or public.prophos_plan_ungehedgt(p))
     order by coalesce(p.start_um, p.created_at), p.id
     limit 1;
    if p_eigen_richtung in ('buy', 'sell') and (st = 4 or p_eigen_ungehedgt)
       and (r is null or t0 < s or (t0 = s and p_id is not null and p_id < fid)) then
      return jsonb_build_object('richtung', p_eigen_richtung, 'stufe', st, 'grund', 'erster drehbarer Plan des Tags (dieser)', 'selbst', true);
    end if;
    if r is not null then
      return jsonb_build_object('richtung', r, 'stufe', st, 'grund', 'erster ' || case st when 3 then 'ungehedgter ' else '' end
                                || 'Plan des Tags: ' || coalesce(w, '?'));
    end if;
  end loop;
  return null;
end $function$;

-- MUSS 2: drehbare geplante Pläne (ID/Tag; null = alle IDs mit '*' bzw. heute + morgen) auf die Tagesrichtung setzen. Frühester zuerst,
-- damit der Anker vor seinen Folgern steht. Nie im Riegel (Start < 180 min und Zielrichtung gesperrt → bleibt, Riegel rollt wie bisher).
create or replace function public.prophos_tagesrichtung_ausrichten(p_user uuid default null, p_tag date default null, p_quelle text default 'hand')
returns integer language plpgsql security definer set search_path to 'public' as $function$
declare
  heute date := (now() at time zone 'Europe/Berlin')::date;
  m record;
  pl public.trade_plans;
  alle public.firmen_verbund;
  vor text[];
  tr jsonb;
  ziel text;
  n int := 0;
begin
  for m in
    select p.id from public.trade_plans p
     where p.status = 'planned' and p.richtung in ('buy', 'sell') and p.start_um > now() + interval '2 minutes'
       and p.start_um_gestartet_at is null and p.orbit_gesendet_at is null and p.started_at is null
       and (p_user is null or p.user_id = p_user)
       and (p.start_um at time zone 'Europe/Berlin')::date between coalesce(p_tag, heute) and coalesce(p_tag, heute + 1)
     order by p.user_id, p.start_um, p.id
  loop
    select * into pl from public.trade_plans where id = m.id;      -- frisch (vorige Drehungen dieser Schleife zählen)
    alle := public.prophos_verbund_alle(pl.user_id);
    continue when alle.id is null;
    vor := array(select public.prophos_firma_key(x) from unnest(coalesce(alle.vorrang, '{}'::text[])) x);
    continue when not public.prophos_plan_drehbar(pl, vor);
    tr := public.prophos_id_tagesrichtung(pl.id, pl.user_id, pl.start_um, pl.richtung, public.prophos_plan_ungehedgt(pl), vor);
    ziel := tr->>'richtung';
    continue when ziel is null or ziel = pl.richtung;
    continue when pl.start_um < now() + interval '180 minutes'
              and coalesce((public.prophos_gegenrichtung_frei_konto(pl.user_id, pl.master_firm, ziel, pl.id, pl.master_account_id)->>'frei')::boolean, true) = false;
    update public.trade_plans
       set richtung = ziel,
           hedge_freigabe_at = null,      -- gedreht = neu freigeben (wie app.py bei Richtungswechsel, Review 03.12.)
           mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('verbund_richtung',
             jsonb_build_object('at', now(), 'von', pl.richtung, 'nach', ziel, 'verbund', alle.name, 'alle', true, 'stufe', (tr->>'stufe')::int,
                                'ausrichten', p_quelle))
     where id = pl.id and richtung = pl.richtung and status = 'planned'
       and start_um_gestartet_at is null and orbit_gesendet_at is null and started_at is null;
    if found then
      insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
      values (pl.id, pl.user_id, pl.master_firm, pl.richtung, ziel, pl.start_um, pl.start_um,
              '[Tagesrichtung] ' || alle.name || ': ' || upper(case ziel when 'buy' then 'long' else 'short' end)
              || ' für alle Firmen dieser ID am ' || to_char(pl.start_um at time zone 'Europe/Berlin', 'DD.MM.') || ' — ' || coalesce(tr->>'grund', '')
              || ' (' || p_quelle || ')', 'bot');
      n := n + 1;
    end if;
  end loop;
  return n;
end $function$;

-- ═══ 3) Planer-Trigger a00: '*' zuerst, sonst unverändert XH11b ═══
create or replace function public.trade_plans_verbund_richtung()
 returns trigger
 language plpgsql
 security definer
 set search_path to 'public'
as $function$
declare
  ziel text;
  vr text;
  schieb boolean := false;
  alle public.firmen_verbund;
  vor text[];
  tr jsonb;
begin
  if new.status is distinct from 'planned' or new.richtung not in ('buy', 'sell') or new.hand_werte_at is not null
     or coalesce(btrim(new.master_firm), '') = '' then
    return new;
  end if;
  -- ── XH10b: Verbund „alle Firmen“ für diese ID → Tagesrichtung ──
  alle := public.prophos_verbund_alle(new.user_id);
  if alle.id is not null then
    vor := array(select public.prophos_firma_key(x) from unnest(coalesce(alle.vorrang, '{}'::text[])) x);
    if tg_op = 'UPDATE' and new.richtung is distinct from old.richtung then
      -- eigene Ausrichtung (Gruppen-Trigger/Ausrichten setzen verbund_richtung neu), Hand-Merker vorab gesetzt, fester Plan → durchlassen
      if (new.mt5_baseline->'verbund_richtung') is distinct from (old.mt5_baseline->'verbund_richtung')
         or coalesce(new.mt5_baseline->'richtung_hand'->>'nach', '') = new.richtung
         or not public.prophos_plan_drehbar(old, vor) then
        return new;
      end if;
      tr := public.prophos_id_tagesrichtung(new.id, new.user_id, coalesce(new.start_um, now()), null, false, vor);
      if (tr->>'stufe')::int = 4 and tr->>'richtung' <> new.richtung and public.prophos_plan_ungehedgt(new) then
        return new;                     -- ungehedgt folgt nie nur gehedgten (Waage); die gehedgten zieht a02 nach
      end if;
      if tr is null or tr->>'richtung' = new.richtung then
        -- erlaubte Drehung von außen (Admin-Planer/Ausgleich) bleibt wie XH11c als Hand-Richtung stehen
        new.mt5_baseline := coalesce(new.mt5_baseline, '{}'::jsonb) || jsonb_build_object('richtung_hand',
          jsonb_build_object('at', now(), 'von', old.richtung, 'nach', new.richtung));
        return new;
      end if;
      new.richtung := old.richtung;     -- Drehung weg von der Tagesrichtung abgelehnt (Ausgleich/Admin-Planer), wie XH5
      return new;
    end if;
    if tg_op = 'UPDATE' then            -- Start verschoben: Richtung neu prüfen (XH11b-Bedingungen, nicht beim Rollen durch den Riegel)
      if new.start_um is null or new.start_um is not distinct from old.start_um or new.start_um <= now()
         or (new.mt5_baseline->'start_sperre') is distinct from (old.mt5_baseline->'start_sperre') then
        return new;
      end if;
      schieb := true;
    end if;
    if not public.prophos_plan_drehbar(new, vor) then
      return new;
    end if;
    tr := public.prophos_id_tagesrichtung(new.id, new.user_id, coalesce(new.start_um, now()), new.richtung, public.prophos_plan_ungehedgt(new), vor);
    ziel := tr->>'richtung';
    if ziel is null or ziel = new.richtung then
      return new;
    end if;
    if coalesce(new.start_um, now()) < now() + interval '180 minutes'
       and coalesce((public.prophos_gegenrichtung_frei_konto(new.user_id, new.master_firm, ziel, new.id, new.master_account_id)->>'frei')::boolean, true) = false then
      return new;                       -- Zielrichtung gerade gesperrt → nicht drehen, der Riegel entscheidet am Start
    end if;
    insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
    values (new.id, new.user_id, new.master_firm, new.richtung, ziel, case when schieb then old.start_um else new.start_um end, new.start_um,
            '[Tagesrichtung] ' || alle.name || ': ' || case when schieb then 'Start verschoben → Richtung neu geprüft: ' else '' end
            || upper(case ziel when 'buy' then 'long' else 'short' end) || ' für alle Firmen dieser ID heute — ' || coalesce(tr->>'grund', ''), 'bot');
    new.mt5_baseline := coalesce(new.mt5_baseline, '{}'::jsonb) || jsonb_build_object('verbund_richtung',
      jsonb_build_object('at', now(), 'von', new.richtung, 'nach', ziel, 'verbund', alle.name, 'alle', true, 'stufe', (tr->>'stufe')::int,
                         'schieb', schieb));
    new.richtung := ziel;
    new.hedge_freigabe_at := null;      -- gedreht = neu freigeben (wie app.py bei Richtungswechsel, Review 03.12.)
    return new;
  end if;
  -- ── bis hier XH10b; ab hier unverändert XH11b ──
  if tg_op = 'UPDATE' and new.richtung is distinct from old.richtung
     and coalesce(array_length(public.prophos_gegen_firmen(new.master_firm), 1), 0) > 1
     and (new.mt5_baseline->'verbund_richtung') is not distinct from (old.mt5_baseline->'verbund_richtung') then
    new.mt5_baseline := coalesce(new.mt5_baseline, '{}'::jsonb) || jsonb_build_object('richtung_hand',
      jsonb_build_object('at', now(), 'von', old.richtung, 'nach', new.richtung));
  end if;
  if tg_op = 'UPDATE' and (new.richtung is not distinct from old.richtung) then
    if new.start_um is null or new.start_um is not distinct from old.start_um or new.start_um <= now()
       or not (coalesce(new.auto_plan, false) or coalesce(new.mt5_baseline->'funded_plan'->>'art', '') = 'cfd')
       or new.start_um_gestartet_at is not null or new.orbit_gesendet_at is not null or new.started_at is not null
       or (new.mt5_baseline->'start_sperre') is distinct from (old.mt5_baseline->'start_sperre')
       or new.mt5_baseline ? 'richtung_hand'
       or coalesce((new.mt5_baseline->'funded_plan'->>'richtung_geschuetzt')::boolean, false) then
      return new;
    end if;
    schieb := true;
  elsif not ((coalesce(new.auto_plan, false) and new.auto_bestaetigt_at is null)
             or coalesce(new.mt5_baseline->'funded_plan'->>'art', '') = 'cfd') then
    return new;
  end if;
  if exists (select 1 from public.firmen_verbund v
              where v.an and public.prophos_firma_key(new.master_firm) = any (array(select public.prophos_firma_key(x) from unnest(v.vorrang) x))) then
    return new;
  end if;
  vr := public.prophos_verbund_vorrang_richtung(new.id, new.user_id, new.master_firm, coalesce(new.start_um, now()));
  if vr is not null then
    if tg_op = 'UPDATE' and not schieb then
      if new.richtung <> vr and old.richtung = vr then
        new.richtung := old.richtung;
        new.mt5_baseline := case when old.mt5_baseline ? 'richtung_hand' then new.mt5_baseline || jsonb_build_object('richtung_hand', old.mt5_baseline->'richtung_hand')
                                else new.mt5_baseline - 'richtung_hand' end;
      end if;
      return new;
    end if;
    ziel := vr;
  else
    ziel := public.prophos_verbund_partner_richtung(new.id, new.user_id, new.master_firm, coalesce(new.start_um, now()), tg_op = 'UPDATE' and not schieb);
  end if;
  if ziel is null or ziel = new.richtung then
    return new;
  end if;
  if tg_op = 'UPDATE' and not schieb then
    new.richtung := old.richtung;
    new.mt5_baseline := case when old.mt5_baseline ? 'richtung_hand' then new.mt5_baseline || jsonb_build_object('richtung_hand', old.mt5_baseline->'richtung_hand')
                                else new.mt5_baseline - 'richtung_hand' end;
    return new;
  end if;
  if coalesce((new.mt5_baseline->'funded_plan'->>'richtung_geschuetzt')::boolean, false)
     or (coalesce(new.start_um, now()) < now() + interval '180 minutes'
         and coalesce((public.prophos_gegenrichtung_frei_konto(new.user_id, new.master_firm, ziel, new.id, new.master_account_id)->>'frei')::boolean, true) = false) then
    return new;
  end if;
  insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
  values (new.id, new.user_id, new.master_firm, new.richtung, ziel, case when schieb then old.start_um else new.start_um end, new.start_um,
          '[Verbund Gegenrichtung] ' || public.prophos_gegen_key(new.master_firm) || ': '
          || case when schieb then 'Start verschoben → Richtung neu geprüft: ' else '' end
          || case when vr is not null then 'nächster Plan der Vorrang-Firma derselben ID heute ' else 'nächster Partner derselben ID ± 180 min ' end
          || upper(case ziel when 'buy' then 'long' else 'short' end) || ' — Richtung übernommen', 'bot');
  new.mt5_baseline := coalesce(new.mt5_baseline, '{}'::jsonb) || jsonb_build_object('verbund_richtung',
    jsonb_build_object('at', now(), 'von', new.richtung, 'nach', ziel, 'verbund', public.prophos_gegen_key(new.master_firm), 'vorrang', vr is not null,
                       'schieb', schieb));
  new.richtung := ziel;
  return new;
exception when others then
  raise warning 'XH10b trade_plans_verbund_richtung (Plan %): %', new.id, sqlerrm;
  return new;
end $function$;

-- ═══ 4) Gruppen-Trigger a01 (nach dem Planer-Insert): '*'-IDs ausrichten, übrige wie XH11b ═══
create or replace function public.trade_plans_verbund_richtung_gruppe()
 returns trigger
 language plpgsql
 security definer
 set search_path to 'public'
as $function$
declare
  m record;
  vr text;
  ziel text;
  vfirmen text[];
  vvorrang text[];
begin
  -- XH10b: je ID × Tag der neuen Pläne einmal ausrichten (zieht auch ältere drehbare Pläne nach, z. B. gehedgte hinter einem neuen ungehedgten)
  for m in
    select distinct p.user_id, (p.start_um at time zone 'Europe/Berlin')::date as tag
      from neu n join public.trade_plans p on p.id = n.id
     where p.status = 'planned' and p.start_um is not null and (public.prophos_verbund_alle(p.user_id)).id is not null
  loop
    perform public.prophos_tagesrichtung_ausrichten(m.user_id, m.tag, 'nach Planer-Insert');
  end loop;
  -- ab hier XH11b (nur IDs ohne '*'; die '*'-Zeile selbst ist kein Firmen-Verbund)
  select array(select public.prophos_firma_key(y) from unnest(v.firmen) y), array(select public.prophos_firma_key(y) from unnest(v.vorrang) y)
    into vfirmen, vvorrang
    from public.firmen_verbund v where v.an and not ('*' = any (v.firmen)) order by v.id limit 1;
  if vfirmen is null or array_length(vfirmen, 1) < 2 then
    return null;
  end if;
  for m in
    select p.id, p.user_id, p.master_firm, p.richtung, p.start_um, p.master_account_id
      from neu n join public.trade_plans p on p.id = n.id
     where p.status = 'planned' and p.richtung in ('buy', 'sell') and p.hand_werte_at is null and p.start_um is not null
       and public.prophos_firma_key(p.master_firm) = any (vfirmen)
       and not (public.prophos_firma_key(p.master_firm) = any (coalesce(vvorrang, '{}')))
       and ((coalesce(p.auto_plan, false) and p.auto_bestaetigt_at is null) or coalesce(p.mt5_baseline->'funded_plan'->>'art', '') = 'cfd')
       and p.start_um_gestartet_at is null and p.orbit_gesendet_at is null and p.started_at is null
       and not coalesce((p.mt5_baseline->'funded_plan'->>'richtung_geschuetzt')::boolean, false)
       and (public.prophos_verbund_alle(p.user_id)).id is null
     order by p.user_id, p.start_um, p.id
  loop
    select richtung into m.richtung from public.trade_plans where id = m.id;
    vr := public.prophos_verbund_vorrang_richtung(m.id, m.user_id, m.master_firm, m.start_um);
    ziel := coalesce(vr, public.prophos_verbund_partner_richtung(m.id, m.user_id, m.master_firm, m.start_um, false));
    continue when ziel is null or ziel = m.richtung;
    continue when m.start_um < now() + interval '180 minutes'
              and coalesce((public.prophos_gegenrichtung_frei_konto(m.user_id, m.master_firm, ziel, m.id, m.master_account_id)->>'frei')::boolean, true) = false;
    update public.trade_plans
       set richtung = ziel,
           mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('verbund_richtung',
             jsonb_build_object('at', now(), 'von', m.richtung, 'nach', ziel, 'verbund', public.prophos_gegen_key(m.master_firm), 'vorrang', vr is not null,
                                'gruppe', true))
     where id = m.id and richtung = m.richtung and status = 'planned' and start_um_gestartet_at is null;
    if found and (select richtung from public.trade_plans where id = m.id) = ziel then
      insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
      values (m.id, m.user_id, m.master_firm, m.richtung, ziel, m.start_um, m.start_um,
              '[Verbund Gegenrichtung] ' || public.prophos_gegen_key(m.master_firm) || ': Planer-Gruppe derselben ID — '
              || case when vr is not null then 'nächster Plan der Vorrang-Firma heute ' else 'nächster Partner ± 180 min ' end
              || upper(case ziel when 'buy' then 'long' else 'short' end) || ' — Richtung übernommen', 'bot');
    end if;
  end loop;
  return null;
exception when others then
  raise warning 'XH10b trade_plans_verbund_richtung_gruppe: %', sqlerrm;
  return null;
end $function$;

-- ═══ 5) Trigger a02: jede Änderung, die die Tagesrichtung verschieben kann (Richtung, Start, Status, Claim, Löschen), richtet den Tag
--        der ID neu aus — alter und neuer Tag (Review 03.12.: vorher nur Drehung ungehedgter Pläne). Nur oberste Ebene (pg_trigger_depth = 1):
--        Drehungen aus ausrichten selbst lösen nichts mehr aus. ═══
create or replace function public.trade_plans_tagesrichtung_nachziehen()
 returns trigger language plpgsql security definer set search_path to 'public' as $function$
declare
  u uuid;
  t_neu date;
  t_alt date;
begin
  if pg_trigger_depth() > 1 then
    return null;
  end if;
  if tg_op = 'UPDATE' and new.richtung is not distinct from old.richtung and new.start_um is not distinct from old.start_um
     and new.status is not distinct from old.status and new.start_um_gestartet_at is not distinct from old.start_um_gestartet_at then
    return null;
  end if;
  u := case when tg_op = 'DELETE' then old.user_id else new.user_id end;
  if u is null or (public.prophos_verbund_alle(u)).id is null then
    return null;
  end if;
  t_alt := (old.start_um at time zone 'Europe/Berlin')::date;
  if tg_op = 'UPDATE' then
    t_neu := (new.start_um at time zone 'Europe/Berlin')::date;
  end if;
  if t_neu is not null then
    perform public.prophos_tagesrichtung_ausrichten(u, t_neu, 'Änderung ' || lower(tg_op));
  end if;
  if t_alt is not null and t_alt is distinct from t_neu then
    perform public.prophos_tagesrichtung_ausrichten(u, t_alt, 'Änderung ' || lower(tg_op));
  end if;
  return null;
exception when others then
  raise warning 'XH10b trade_plans_tagesrichtung_nachziehen (Plan %): %', coalesce(new.id, old.id), sqlerrm;
  return null;
end $function$;
drop trigger if exists trade_plans_a02_tagesrichtung_nachziehen on public.trade_plans;
create trigger trade_plans_a02_tagesrichtung_nachziehen after update of richtung, start_um, status, start_um_gestartet_at or delete
  on public.trade_plans for each row execute function public.trade_plans_tagesrichtung_nachziehen();

-- ═══ 6) Harter Riegel über alle Firmen der ID (mit '*'; sonst bitgleich XH5) ═══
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
  k := public.prophos_gegen_key(p_firma, p_user);          -- XH10b: mit ID ('*' = „Alle Firmen je ID“); sonst XH5 (Verbund-Name/Firma)
  kset := public.prophos_gegen_firmen(p_firma, p_user);    -- XH10b: ['*'] = alle Firmen der ID; sonst XH5 (bitgleich)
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
         and ('*' = any (kset) or public.prophos_firma_key(p.master_firm) = any (kset))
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
      execute 'select f.seit, f.konto_name, f.symbol, f.menge, f.firma_key from public.fremd_positionen f
                where f.user_id = $1 and (''*'' = any ($2) or f.firma_key = any ($2)) and f.richtung = $3 and f.weg_at is null
                  and (f.seit > now() - interval ''72 hours'' or f.zuletzt_gesehen > now() - interval ''30 minutes'')
                order by f.seit desc limit 1'
        into h using p_user, kset, gegen;
      if h.seit is not null then
        return jsonb_build_object('frei', false, 'firma', k, 'richtung', r, 'plan', null, 'wer', 'Hand-Position', 'user_id', p_user, 'art', 'hand',
          'grund', 'Hand-Position „' || coalesce(h.konto_name, '?') || '“' || coalesce(' (' || h.symbol || coalesce(' × ' || h.menge::text, '') || ')', '')
                   || case when '*' = any (kset) then coalesce(' bei ' || h.firma_key, '') else '' end
                   || ' läuft dort seit ' || to_char(h.seit at time zone 'Asia/Dubai', 'DD.MM. HH24:MI') || ' Dubai '
                   || upper(case gegen when 'buy' then 'long' else 'short' end)
                   || ' — ' || upper(case r when 'buy' then 'long' else 'short' end) || ' wäre die Gegenrichtung (Selbst-Hedge). Gesperrt, bis die Position zu ist.')
          || case when '*' = any (kset) then jsonb_build_object('hand_firma', h.firma_key) else '{}'::jsonb end;   -- XH10b: nur mit '*'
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
             || case when '*' = any (kset) then ' [eine Richtung je ID: ' || k || ']'
                     when array_length(kset, 1) > 1 then ' [verbundene Firmen: ' || k || ']' else '' end);
end $function$;

-- Claim-Trigger: Live-Stand XH10a-Fix 2; geändert nur vb (Hand-Position einer anderen Firma zählt mit '*' als Verbund-Sperre) und max_min
-- (die '*'-Zeile der ID liefert max_roll_min). Alles andere bitgleich.
create or replace function public.trade_plans_gegenhedge()
 returns trigger
 language plpgsql
 security definer
 set search_path to 'public'
as $function$
declare
  k text;
  c record;
  ziel timestamptz;
  hart jsonb;
  txt text;
  cfd boolean;
  ss jsonb;
  erst timestamptz;
  ende timestamptz;
  n int;
  vb boolean;
  max_min int;
  alle public.firmen_verbund;
begin
  if new.status is distinct from 'planned' or coalesce(btrim(new.master_firm), '') = '' or new.richtung not in ('buy', 'sell') then
    return new;
  end if;
  cfd := coalesce(new.auto_plan, false) and new.route in ('mt5', 'mt5v2');
  if coalesce(new.start_claim_art, '') = 'verbrauch' and new.mt5_baseline->'start_sperre'->>'verbund' = 'true'
     and new.mt5_baseline->'start_sperre'->>'art' = 'richtung' and new.mt5_baseline->'start_sperre'->>'status' = 'aufgegeben'
     and new.start_um is not null and (new.mt5_baseline->'start_sperre'->>'start')::timestamptz = new.start_um then
    return new;
  end if;
  ss := coalesce(old.mt5_baseline->'start_sperre', '{}'::jsonb);
  if (cfd or ss->>'verbund' = 'true') and ss->>'art' = 'richtung' and ss->>'status' = 'aufgegeben' and old.start_um is not null and (ss->>'start') is not null
     and (ss->>'start')::timestamptz = old.start_um then
    if coalesce(new.start_claim_art, '') = 'verbrauch' then
      return new;
    end if;
    if not cfd then
      update public.trade_plans set start_claim_art = 'verbrauch', start_um_gestartet_at = now(),
             mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_fehler', public.prophos_verbund_start_fehler(ss->>'text', old.start_um))
       where id = new.id and start_um_gestartet_at is null;
    end if;
    return null;
  end if;
  k := public.prophos_firma_key(new.master_firm);
  perform pg_advisory_xact_lock(hashtext('prophos_firmen_abstand:' || k));
  hart := public.prophos_gegenrichtung_frei(new.id, new.richtung);
  if coalesce((hart->>'frei')::boolean, true) = false then
    ziel := now() + make_interval(secs => 300 + floor(random() * 3300));
    txt := k || ': dein Konto ' || coalesce(hart->>'grund', 'läuft dort in Gegenrichtung');
    n := coalesce((old.mt5_baseline->'start_sperre'->>'versuche')::int, 0) + 1;
    if cfd then
      erst := case when ss->>'art' = 'richtung' and ss->>'status' = 'wartet' and (ss->>'erst') is not null and (ss->>'naechster') is not null
                         and old.start_um is not null and (ss->>'naechster')::timestamptz = old.start_um
                         and (ss->>'erst')::timestamptz > now() - interval '24 hours'
                   then (ss->>'erst')::timestamptz else coalesce(old.start_um, now()) end;
      ende := public.prophos_cfd_fenster_ende(erst);
      if ziel > ende then
        txt := 'Riegel: Gegenrichtung Schwesterkonto — nicht gestartet (' || txt || '; Startfenster endete '
               || to_char(ende at time zone 'Asia/Dubai', 'HH24:MI') || ' Dubai, Versuch ' || n || ')';
        update public.trade_plans set
               mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
                 'art', 'richtung', 'status', 'aufgegeben', 'text', txt, 'at', now(), 'erst', erst, 'ende', ende, 'versuche', n, 'start', old.start_um))
         where id = new.id;
        insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
        values (new.id, new.user_id, new.master_firm, new.richtung, new.richtung, old.start_um, old.start_um, '[Gegenrichtung gleiche ID] ' || txt, 'start');
        return null;
      end if;
    else
      alle := public.prophos_verbund_alle(new.user_id);
      vb := exists (select 1 from public.trade_plans b where b.id::text = hart->>'plan'
                                                       and public.prophos_firma_key(b.master_firm) is distinct from k)
            -- XH10b: mit '*' ist auch eine Hand-Position einer ANDEREN Firma eine Verbund-Sperre (Obergrenze statt endlos rollen)
            or (alle.id is not null and hart->>'art' = 'hand' and hart->>'hand_firma' is not null
                and public.prophos_firma_key(hart->>'hand_firma') is distinct from k);
      if vb then
        select greatest(coalesce(min(v.max_roll_min), 90), 1) into max_min from public.firmen_verbund v   -- Fix 2: nie ≤ 0 (Gegenprüfung)
         where v.an and (k = any (array(select public.prophos_firma_key(y) from unnest(v.firmen) y)) or v.id = alle.id);
        erst := case when ss->>'art' = 'richtung' and ss->>'verbund' = 'true' and ss->>'status' = 'wartet' and (ss->>'erst') is not null
                           and (ss->>'naechster') is not null and old.start_um is not null and (ss->>'naechster')::timestamptz = old.start_um
                           and (ss->>'erst')::timestamptz > now() - interval '24 hours'
                     then (ss->>'erst')::timestamptz else coalesce(old.start_um, now()) end;
        ende := erst + make_interval(mins => max_min);
        if now() >= ende then
          txt := '[Verbund] Gegenrichtung noch offen — nicht gestartet (' || txt || '; nach ' || max_min || ' min aufgegeben, Versuch ' || n
                 || '). Nie gegen eine offene Gegenposition: neu starten/nachholen, sobald sie zu ist';
          update public.trade_plans set start_claim_art = 'verbrauch', start_um_gestartet_at = now(),
                 mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
                   'art', 'richtung', 'verbund', true, 'status', 'aufgegeben', 'text', txt, 'at', now(), 'erst', erst, 'ende', ende, 'versuche', n,
                   'start', old.start_um), 'start_fehler', public.prophos_verbund_start_fehler(txt, old.start_um))
           where id = new.id;
          insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
          values (new.id, new.user_id, new.master_firm, new.richtung, new.richtung, old.start_um, old.start_um, txt, 'start');
          return null;
        end if;
        if ziel > ende then
          ziel := ende + make_interval(secs => floor(random() * 60));   -- letzter Versuch kurz nach der Grenze (gestreut)
        end if;
        update public.trade_plans set start_um = ziel,
               mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
                 'art', 'richtung', 'verbund', true, 'status', 'wartet', 'text', txt, 'at', now(), 'erst', erst, 'ende', ende, 'naechster', ziel, 'versuche', n))
         where id = new.id;
        insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
        values (new.id, new.user_id, new.master_firm, new.richtung, new.richtung, old.start_um, ziel,
                '[Verbund] ' || txt || ' — Start frühestens ' || to_char(ziel at time zone 'Asia/Dubai', 'HH24:MI:SS') || ' (höchstens bis '
                || to_char(ende at time zone 'Asia/Dubai', 'HH24:MI') || ' Dubai)', 'start');
        return null;
      end if;
    end if;
    if old.start_um is null or old.start_um < ziel - interval '30 seconds' then
      update public.trade_plans set start_um = ziel,
             mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
               'art', 'richtung', 'text', txt, 'at', now(), 'naechster', ziel, 'versuche', n)
               || case when cfd then jsonb_build_object('status', 'wartet', 'erst', erst, 'ende', ende) else '{}'::jsonb end)
       where id = new.id;
      insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
      values (new.id, new.user_id, new.master_firm, new.richtung, new.richtung, old.start_um, ziel,
              '[Gegenrichtung gleiche ID] ' || txt || ' — Start frühestens ' || to_char(ziel at time zone 'Asia/Dubai', 'HH24:MI:SS'), 'start');
    end if;
    return null;
  end if;
  if old.start_um is not null and old.start_um < now() - interval '60 minutes' then
    return new;
  end if;
  select * into c from public.prophos_gegenhedge_konflikt(new.id, new.user_id, new.master_firm, new.richtung, coalesce(old.start_um, now()));
  if c.ziel is null then
    return new;
  end if;
  ziel := c.ziel + make_interval(secs => 20 + floor(random() * 20));
  if old.start_um is null or old.start_um < ziel - interval '30 seconds' then
    txt := k || ': ' || case when c.grund like 'Hand-Position%' then 'eine ' when c.wer = new.user_id then 'dein Konto '
                             else 'eine andere ID ' end || c.grund;
    update public.trade_plans set start_um = ziel,
           mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
             'art', 'richtung', 'text', txt, 'at', now(), 'naechster', ziel,
             'versuche', coalesce((mt5_baseline->'start_sperre'->>'versuche')::int, 0) + 1))
     where id = new.id;
    insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
    values (new.id, new.user_id, new.master_firm, new.richtung, new.richtung, old.start_um, ziel,
            case when c.grund like '%gegen den laufenden Trade gesperrt%' then '[Gegenrichtung gleiche ID] ' else '[Gegenhedge 90 s] ' end
            || txt || ' — Start frühestens ' || to_char(ziel at time zone 'Asia/Dubai', 'HH24:MI:SS'),
            'start');
  end if;
  return null;
end $function$;

-- Claims derselben ID serialisieren: mit '*' Lock je ID über alle Firmen; ohne '*' bitgleich XH5 (Lock je Verbund-Name).
create or replace function public.trade_plans_gegen_verbund_lock()
 returns trigger
 language plpgsql
 security definer
 set search_path to 'public'
as $function$
declare
  v text;
  alle public.firmen_verbund;
begin
  if coalesce(btrim(new.master_firm), '') = '' or new.richtung not in ('buy', 'sell') then
    return new;
  end if;
  alle := public.prophos_verbund_alle(new.user_id);
  v := coalesce(alle.name || ':' || new.user_id::text, public.prophos_gegen_key(new.master_firm));
  if v is distinct from public.prophos_firma_key(new.master_firm) then
    perform pg_advisory_xact_lock(hashtext('prophos_firmen_abstand:' || public.prophos_firma_key(new.master_firm)));
    perform pg_advisory_xact_lock(hashtext('prophos_gegen_verbund:' || v));
  end if;
  return new;
exception when others then
  raise warning 'XH10b trade_plans_gegen_verbund_lock (Plan %): %', new.id, sqlerrm;
  return new;
end $function$;

-- ═══ 7) Rechte: nur intern (Trigger/Riegel laufen als Owner). Prüfer-KANN 4 zu 76dd00ac: 2-Arg-Schlüssel nicht per RPC für fremde IDs ═══
revoke all on function public.prophos_verbund_alle(uuid) from public, anon, authenticated;
revoke all on function public.prophos_gegen_firmen(text, uuid) from public, anon, authenticated;
revoke all on function public.prophos_gegen_key(text, uuid) from public, anon, authenticated;
revoke all on function public.prophos_plan_drehbar(public.trade_plans, text[]) from public, anon, authenticated;
revoke all on function public.prophos_plan_ungehedgt(public.trade_plans) from public, anon, authenticated;
revoke all on function public.prophos_id_tagesrichtung(uuid, uuid, timestamptz, text, boolean, text[]) from public, anon, authenticated;
revoke all on function public.prophos_tagesrichtung_ausrichten(uuid, date, text) from public, anon, authenticated;

-- ═══ Kontrolle (nur lesen) ═══
-- select name, firmen, an, gruppe_id, vorrang, max_roll_min from public.firmen_verbund order by id;
-- Gegen-Paare je ID × deutschem Tag über alle Firmen (heute + morgen, nicht abgebrochen) — Ziel nach dem Einschalten: nur Hand/feste Pläne:
-- select p.user_id, (coalesce(p.started_at, p.start_um) at time zone 'Europe/Berlin')::date tag,
--        string_agg(distinct p.richtung, '/') richtungen, count(*) plaene,
--        string_agg(p.master_firm || ' ' || p.richtung || ' ' || to_char(coalesce(p.started_at, p.start_um) at time zone 'Asia/Dubai', 'HH24:MI')
--                   || case when public.prophos_plan_drehbar(p, array['Tradeify']) then '' else ' (fest)' end, ' · ' order by p.start_um) liste
--   from public.trade_plans p
--  where p.richtung in ('buy', 'sell') and (p.status in ('planned', 'open', 'review') or (p.status = 'completed' and p.started_at is not null))
--    and (coalesce(p.started_at, p.start_um) at time zone 'Europe/Berlin')::date between (now() at time zone 'Europe/Berlin')::date
--                                                                                   and (now() at time zone 'Europe/Berlin')::date + 1
--  group by 1, 2 having count(distinct p.richtung) > 1 order by 2, 1;
-- select * from public.auto_plan_umplanung where grund like '[Tagesrichtung]%' order by um desc limit 50;

-- ═══ Rückbau ═══
-- Ausschalten genügt (alles wieder XH5/XH10a/XH11b): update public.firmen_verbund set an = false where name = 'Alle Firmen je ID';
-- Ganz zurück: drop trigger trade_plans_a02_tagesrichtung_nachziehen on public.trade_plans; Funktionen trade_plans_verbund_richtung,
--   trade_plans_verbund_richtung_gruppe (sql/2026-12-03_xh11b_verbund_naechster_partner.sql), prophos_gegenrichtung_frei_konto
--   (sql/2026-12-03_xh5_firmen_verbund.sql), trade_plans_gegenhedge (sql/2026-12-03_xh10a_verbund_tradeify.sql, Fix 2),
--   trade_plans_gegen_verbund_lock (xh5) neu einspielen; dann drop function public.trade_plans_tagesrichtung_nachziehen(),
--   public.prophos_tagesrichtung_ausrichten(uuid, date, text), public.prophos_id_tagesrichtung(uuid, uuid, timestamptz, text, boolean, text[]),
--   public.prophos_plan_ungehedgt(public.trade_plans), public.prophos_plan_drehbar(public.trade_plans, text[]),
--   public.prophos_gegen_key(text, uuid), public.prophos_gegen_firmen(text, uuid), public.prophos_verbund_alle(uuid);
--   delete from public.firmen_verbund where name = 'Alle Firmen je ID'; alter table public.firmen_verbund drop column gruppe_id;
