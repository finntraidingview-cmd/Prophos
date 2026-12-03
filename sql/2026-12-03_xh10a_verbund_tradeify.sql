-- XH10a (03.12.2026, Finn: „Tradeify, Blue Guardian und Tradeify CFD haben alle die gleiche Richtung“ — Tradeify und Tradeify CFD sind ein Dach).
-- Der Verbund aus XH5 (firmen_verbund) bekommt Tradeify (Futures, prophos_firma_key 'Tradeify') dazu. Damit gilt je ID für die Gegenrichtung:
-- Blue Guardian, Tradeify CFD und Tradeify sind EINE Firma — harter Riegel (prophos_gegenrichtung_frei_konto: Claim-/Start-Trigger, order_signale,
-- Panel /richtung/frei), Verbund-Lock, Planer-Trigger (neuer Auto-Plan übernimmt die Partner-Richtung ± 180 min), app.py-Spiegel (ap_verbund_liste
-- liest die Tabelle, Rückfall AP_VERBUND_STANDARD = alle drei) und Tab (firmGegenKey, Rückfall alle drei) — alles liest diese eine Zeile.
-- Gleiche Firma unverändert (Tradeify ↔ Tradeify: Pump Trade 2, ein finaler Tradeify, WD-Farmer, Orbit Prio 2 laufen wie bisher; Selbsttest).
-- Hedge-Seite (Fusion) unberührt (nur master_firm zählt).
-- Wirkung (Nachstellung seit 23.10., tools/selftest_xh5_firmen_verbund.py): 193 gegenläufige Überschneidungen über die drei Firmen; der Zweier-Verbund
-- ließ davon 145 (Tradeify ↔ BG/TCFD) noch durch, der Dreier-Verbund 0. Preis: mehr gerollte Starts (Nachtlauf-Simulation HT 79, Emin 17 gewartet).
-- Name neu → Lock-Schlüssel 'prophos_gegen_verbund:<Name>' wechselt mit (kein Zustand daran); app.py/Tab bilden den Schlüssel aus den Firmen.
-- Idempotent.

update public.firmen_verbund
   set name = 'Tradeify-Dach + Blue Guardian',
       firmen = array['Blue Guardian', 'Tradeify CFD', 'Tradeify'],
       notiz = coalesce(notiz, '') || ' | XH10a 03.12.2026: Tradeify (Futures) dazu — „Tradeify, Blue Guardian und Tradeify CFD haben alle die gleiche Richtung“ (Finn)',
       updated_at = now()
 where name = 'Blue Guardian + Tradeify CFD';

-- Falls die alte Zeile fehlt (frische DB): anlegen
insert into public.firmen_verbund (name, firmen, notiz)
select 'Tradeify-Dach + Blue Guardian', array['Blue Guardian', 'Tradeify CFD', 'Tradeify'], 'XH10a 03.12.2026: Tradeify-Dach + Blue Guardian'
 where not exists (select 1 from public.firmen_verbund where name = 'Tradeify-Dach + Blue Guardian');

-- Kontrolle:
-- select name, firmen, an from public.firmen_verbund;
-- select public.prophos_gegen_firmen('Tradeify') t, public.prophos_gegen_firmen('Blue Guardian') bg, public.prophos_gegen_firmen('Tradeify CFD') tc,
--        public.prophos_gegen_firmen('Lucid Trading') lucid, public.prophos_gegen_key('Tradeify') key;
--   erwartet: drei Mal {"Blue Guardian","Tradeify CFD",Tradeify} (Reihenfolge egal) | {"Lucid Trading"} | Tradeify-Dach + Blue Guardian
-- Rückweg (wieder nur BG + TCFD):
-- update public.firmen_verbund set name = 'Blue Guardian + Tradeify CFD', firmen = array['Blue Guardian', 'Tradeify CFD'], updated_at = now()
--  where name = 'Tradeify-Dach + Blue Guardian';
-- (app.py/Tab-Rückfall AP_VERBUND_STANDARD / _firmenVerbund nennen dann noch alle drei — greift nur, wenn die Tabelle nicht lesbar ist.)

-- ════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
-- XH10a-Fix (Prüfer-Stopp S1 zu 61078d4b, Master-Entscheidung 03.12.2026): Ein von BG/TCFD gesperrter Tradeify-Start (tvv2, WD auto_plan=false) rollte
-- im Claim-Trigger ohne Obergrenze (Fensterende/„aufgegeben“ gab es nur für CFD) — Nachstellung HT: Median 84 min, bis 427 min. Zwei Teile, beide als
-- Einstellung am Verbund:
--  (1) VORRANG IN DER PLANUNG: firmen_verbund.vorrang (Firmen-Schlüssel). Ein neuer Planer-Plan einer anderen Verbund-Firma übernimmt die Richtung der
--      Vorrang-Pläne derselben ID für den GANZEN deutschen Handelstag (geplant/laufend/ungelesen; auch bestätigte, WD-, Hand-Pläne zählen als Vorgabe).
--      Gibt es dort beide Richtungen, gilt wie bisher die ±180-min-Partner-Regel. Für den Verbund: vorrang = {Tradeify}.
--  (2) OBERGRENZE BEIM ROLLEN für Nicht-CFD-Pläne bei einer VERBUND-Sperre (der blockierende Plan ist eine ANDERE Firma): höchstens
--      firmen_verbund.max_roll_min (90) ab dem ersten gesperrten Versuch, dann NICHT starten — start_sperre {art richtung, verbund true, status
--      aufgegeben} + Protokoll „[Verbund] Gegenrichtung noch offen“ + 🟠-Alarm an die Master-IDs (app.py alarm_ereignisse). Nie gegen eine offene
--      Gegenposition starten. Sperren derselben Firma und CFD (Fensterende) bitgleich wie bisher.
-- XH10a-Fix 2 (Prüfer-Stopp zu cf576aab, 03.12.2026):
--  S1 Ein aufgegebener Plan wird im selben Update VERBRAUCHT (start_claim_art 'verbrauch', start_um_gestartet_at = jetzt, start_fehler schritt
--     riegel_aufgegeben mit dem [Verbund]-Grund) — er startet nie mehr (auch nicht am Folgetag), hält die Winning-Day-Kette der ID nicht auf,
--     zählt nicht als Fehlstart (kein puls_fehlstarts-Eintrag) und steht in „Braucht dich“; der Nachtlauf räumt ihn weg. Neu starten/nachholen
--     von Hand (neue Startzeit → der Riegel prüft neu). Der PC-Tab verbraucht einen Altbestand-„aufgegeben“ ebenso (prophos.html, verbundAufgegeben).
--  S2 Die Vorrang-Firma selbst (Tradeify) richtet sich im Planer-Trigger nie nach der Partner-Regel (bitgleich wie vor XH5).
-- Idempotent.

alter table public.firmen_verbund add column if not exists vorrang text[] not null default '{}';
alter table public.firmen_verbund add column if not exists max_roll_min int not null default 90;
update public.firmen_verbund set vorrang = array['Tradeify'], updated_at = now()
 where name = 'Tradeify-Dach + Blue Guardian' and vorrang is distinct from array['Tradeify'];

-- Vorrang-Richtung: Richtung der Vorrang-Pläne derselben ID am deutschen Tag von p_start (eindeutig) oder null
create or replace function public.prophos_verbund_vorrang_richtung(p_id uuid, p_user uuid, p_firma text, p_start timestamptz)
 returns text language plpgsql stable security definer set search_path to 'public' as $function$
declare
  eigen text := public.prophos_firma_key(p_firma);
  vr text[];
  rs text[];
  tag date := (coalesce(p_start, now()) at time zone 'Europe/Berlin')::date;
begin
  if p_user is null then
    return null;
  end if;
  select array(select public.prophos_firma_key(x) from unnest(v.vorrang) x) into vr
    from public.firmen_verbund v
   where v.an and eigen = any (array(select public.prophos_firma_key(y) from unnest(v.firmen) y)) and coalesce(array_length(v.vorrang, 1), 0) > 0
   order by v.id limit 1;
  if vr is null or eigen = any (vr) then
    return null;                                   -- kein Vorrang oder selbst Vorrang-Firma
  end if;
  select array_agg(distinct p.richtung) into rs
    from public.trade_plans p
   where p.user_id = p_user and (p_id is null or p.id <> p_id) and p.richtung in ('buy', 'sell')
     and public.prophos_firma_key(p.master_firm) = any (vr)
     and (p.status in ('planned', 'open')
          or (p.status = 'review' and not (public.prophos_plan_gelesen(p.id) or public.prophos_plan_master_zu(p.id))))
     and (coalesce(p.started_at, p.start_um, p.created_at) at time zone 'Europe/Berlin')::date = tag;
  if rs is null or array_length(rs, 1) <> 1 then
    return null;
  end if;
  return rs[1];
end $function$;
revoke all on function public.prophos_verbund_vorrang_richtung(uuid, uuid, text, timestamptz) from public, anon, authenticated;

-- Planer-Trigger (Stand XH5 inkl. H1) + Vorrang vor der Partner-Regel
create or replace function public.trade_plans_verbund_richtung()
 returns trigger language plpgsql security definer set search_path to 'public' as $function$
declare
  ziel text;
  vr text;
begin
  if new.status is distinct from 'planned' or new.richtung not in ('buy', 'sell') or new.hand_werte_at is not null
     or coalesce(btrim(new.master_firm), '') = ''
     or not ((coalesce(new.auto_plan, false) and new.auto_bestaetigt_at is null)
             or coalesce(new.mt5_baseline->'funded_plan'->>'art', '') = 'cfd') then
    return new;
  end if;
  if tg_op = 'UPDATE' and (new.richtung is not distinct from old.richtung) then
    return new;
  end if;
  -- XH10a-Fix 2 S2 (Prüfer-Stopp zu cf576aab, 03.12.2026): die Vorrang-Firma selbst (Tradeify) richtet sich nie nach BG/TCFD — sonst fiel sie über
  -- vorrang_richtung = null in die ±180-min-Partner-Regel (neuer Tradeify-Auto-Plan übernahm BG/TCFD-Richtung, Ausgleich-/Waage-Drehungen abgelehnt).
  -- Tradeify bitgleich wie vor XH5; der harte Riegel am Claim gilt für Tradeify weiter (nie gegen eine offene Gegenposition).
  if exists (select 1 from public.firmen_verbund v
              where v.an and public.prophos_firma_key(new.master_firm) = any (array(select public.prophos_firma_key(x) from unnest(v.vorrang) x))) then
    return new;
  end if;
  -- XH10a-Fix (1): Vorrang-Firma (Tradeify) gibt die Richtung für den ganzen Tag vor
  vr := public.prophos_verbund_vorrang_richtung(new.id, new.user_id, new.master_firm, coalesce(new.start_um, now()));
  if vr is not null then
    if tg_op = 'UPDATE' then
      if new.richtung <> vr and old.richtung = vr then
        new.richtung := old.richtung;        -- Drehung weg von der Vorrang-Richtung abgelehnt
      end if;
      return new;
    end if;
    ziel := vr;
  else
    ziel := public.prophos_verbund_partner_richtung(new.id, new.user_id, new.master_firm, coalesce(new.start_um, now()), tg_op = 'UPDATE');
  end if;
  if ziel is null or ziel = new.richtung then
    return new;
  end if;
  if tg_op = 'UPDATE' then
    new.richtung := old.richtung;      -- Drehung in die Gegenrichtung eines Verbund-Partners abgelehnt
    return new;
  end if;
  if coalesce((new.mt5_baseline->'funded_plan'->>'richtung_geschuetzt')::boolean, false)
     or coalesce((public.prophos_gegenrichtung_frei_konto(new.user_id, new.master_firm, ziel, new.id, new.master_account_id)->>'frei')::boolean, true) = false then
    return new;
  end if;
  insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
  values (new.id, new.user_id, new.master_firm, new.richtung, ziel, new.start_um, new.start_um,
          '[Verbund Gegenrichtung] ' || public.prophos_gegen_key(new.master_firm) || ': '
          || case when vr is not null then 'Vorrang-Firma derselben ID heute ' else 'derselbe ID läuft/startet ± 180 min ' end
          || upper(case ziel when 'buy' then 'long' else 'short' end) || ' — Richtung übernommen', 'bot');
  new.mt5_baseline := coalesce(new.mt5_baseline, '{}'::jsonb) || jsonb_build_object('verbund_richtung',
    jsonb_build_object('at', now(), 'von', new.richtung, 'nach', ziel, 'verbund', public.prophos_gegen_key(new.master_firm), 'vorrang', vr is not null));
  new.richtung := ziel;
  return new;
exception when others then
  raise warning 'XH10a trade_plans_verbund_richtung (Plan %): %', new.id, sqlerrm;
  return new;
end $function$;

-- XH10a-Fix 2 S1a: start_fehler-Marke für einen vom Verbund aufgegebenen (verbrauchten) Plan — Form wie sfMelden im PC-Tab, schritt
-- 'riegel_aufgegeben' (alle Tabs: kein Neu-Einplanen, sofort „Braucht dich“), quelle 'db', verbund true
create or replace function public.prophos_verbund_start_fehler(p_text text, p_start timestamptz)
 returns jsonb language sql stable as $function$
  select jsonb_build_object('schritt', 'riegel_aufgegeben', 'status', 'rot', 'unklar', false, 'verbund', true, 'quelle', 'db',
           'msg', left(coalesce(p_text, '[Verbund] Gegenrichtung noch offen — nicht gestartet'), 300),
           'at', now(), 'start', p_start, 'versuche', 0, 'uac_n', 0, 'uac', false, 'tab_n', 0, 'pc', null, 'login', null)
$function$;
revoke all on function public.prophos_verbund_start_fehler(text, timestamptz) from public, anon, authenticated;

-- Claim-Trigger (Live-Stand 03.12.2026) + Obergrenze bei Verbund-Sperre für Nicht-CFD (2). Gleiche Firma / CFD unverändert.
create or replace function public.trade_plans_gegenhedge()
 returns trigger language plpgsql security definer set search_path to 'public' as $function$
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
begin
  if new.status is distinct from 'planned' or coalesce(btrim(new.master_firm), '') = '' or new.richtung not in ('buy', 'sell') then
    return new;
  end if;
  cfd := coalesce(new.auto_plan, false) and new.route in ('mt5', 'mt5v2');
  -- XH10a-Fix 2 S1a (03.12.2026): der Verbrauch-Claim, den dieser Trigger beim Aufgeben selbst setzt (Update unten), läuft durch — die NEUE Marke
  -- trägt aufgegeben + verbund für genau diese Startzeit (die alte Zeile noch „wartet“). Ohne diese Zeile Rekursion. Ein Verbrauch startet nie etwas.
  if coalesce(new.start_claim_art, '') = 'verbrauch' and new.mt5_baseline->'start_sperre'->>'verbund' = 'true'
     and new.mt5_baseline->'start_sperre'->>'art' = 'richtung' and new.mt5_baseline->'start_sperre'->>'status' = 'aufgegeben'
     and new.start_um is not null and (new.mt5_baseline->'start_sperre'->>'start')::timestamptz = new.start_um then
    return new;
  end if;
  ss := coalesce(old.mt5_baseline->'start_sperre', '{}'::jsonb);
  -- aufgegeben gilt für genau diese Startzeit — CFD (Fensterende) wie bisher, dazu XH10a: Verbund-Sperre (ss.verbund) bei Nicht-CFD
  if (cfd or ss->>'verbund' = 'true') and ss->>'art' = 'richtung' and ss->>'status' = 'aufgegeben' and old.start_um is not null and (ss->>'start') is not null
     and (ss->>'start')::timestamptz = old.start_um then
    if coalesce(new.start_claim_art, '') = 'verbrauch' then
      return new;
    end if;
    -- XH10a-Fix 2 S1a: Verbund (Nicht-CFD) — ein Start-Claim auf einen schon aufgegebenen Plan (Altbestand vor diesem Fix, alter Tab) verbraucht
    -- ihn jetzt, statt ihn ungeclaimt stehen zu lassen (sonst hielt er die Winning-Day-Kette der ID an, suKetteFrei). CFD bitgleich (Tab verbraucht).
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
      -- XH10a-Fix (2): blockiert eine ANDERE Firma (Verbund), höchstens max_roll_min ab dem ersten gesperrten Versuch, dann aufgeben
      vb := exists (select 1 from public.trade_plans b where b.id::text = hart->>'plan'
                                                       and public.prophos_firma_key(b.master_firm) is distinct from k);
      if vb then
        select greatest(coalesce(min(v.max_roll_min), 90), 1) into max_min from public.firmen_verbund v   -- Fix 2: nie ≤ 0 (Gegenprüfung)
         where v.an and k = any (array(select public.prophos_firma_key(y) from unnest(v.firmen) y));
        erst := case when ss->>'art' = 'richtung' and ss->>'verbund' = 'true' and ss->>'status' = 'wartet' and (ss->>'erst') is not null
                           and (ss->>'naechster') is not null and old.start_um is not null and (ss->>'naechster')::timestamptz = old.start_um
                           and (ss->>'erst')::timestamptz > now() - interval '24 hours'
                     then (ss->>'erst')::timestamptz else coalesce(old.start_um, now()) end;
        ende := erst + make_interval(mins => max_min);
        if now() >= ende then
          txt := '[Verbund] Gegenrichtung noch offen — nicht gestartet (' || txt || '; nach ' || max_min || ' min aufgegeben, Versuch ' || n
                 || '). Nie gegen eine offene Gegenposition: neu starten/nachholen, sobald sie zu ist';
          -- XH10a-Fix 2 S1a: im selben Update VERBRAUCHEN (start_claim_art 'verbrauch' + Claim-Zeit) — der Plan startet nie mehr, hält die
          -- Winning-Day-Kette der ID nicht auf (suKetteFrei) und der Tab claimt ihn nicht alle 30–60 s neu. start_fehler (schritt riegel_aufgegeben,
          -- jeder Tab: nie von selbst neu einplanen) = „Braucht dich“-Zeile mit dem [Verbund]-Grund und Beleg gegen „Puls still“; kein
          -- puls_fehlstarts-Eintrag (kein Fehlstart). Der Nachtlauf räumt den Verbrauch weg (tr_ergebnis „nur verbraucht“).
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
-- Rückbau Fix: Claim-Trigger = Live-Stand vor XH10a (pg_get_functiondef vom 03.12.: ohne den else-Zweig „XH10a-Fix (2)“ und ohne „or ss->>'verbund'“
-- in der aufgegeben-Prüfung); Planer-Trigger = XH5-Stand (sql/2026-12-03_xh5_firmen_verbund.sql); update firmen_verbund set vorrang = '{}'.
-- Rückbau nur Fix 2: Claim-Trigger ohne die zwei „XH10a-Fix 2 S1a“-Blöcke und ohne start_claim_art/start_um_gestartet_at/start_fehler im Aufgeben-
-- Update (= Stand cf576aab); Planer-Trigger ohne den „S2“-Block; drop function public.prophos_verbund_start_fehler(text, timestamptz).
