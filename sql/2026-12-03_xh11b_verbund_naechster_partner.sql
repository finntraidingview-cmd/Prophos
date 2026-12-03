-- XH11b Regel-Fix (03.12.2026, Master-Auftrag XH11 Punkt 3). Ausgangslage: Nach dem Wiedereinschalten (35 neue BG/TCFD-Pläne) standen je ID
-- Gegenrichtungs-Paare über Blue Guardian / Tradeify CFD / Tradeify unter 180 min. Zwei Ursachen im Planer-Trigger trade_plans_verbund_richtung:
--  (a) MEHRDEUTIG = KEINE VORGABE: prophos_verbund_vorrang_richtung (Tradeify heute) und prophos_verbund_partner_richtung (± 180 min) gaben null
--      zurück, sobald die Partner BEIDE Richtungen hatten (Ina: Tradeify buy UND sell am selben Tag) → der neue BG/TCFD-Plan behielt seine
--      Würfel-Richtung, auch gegen den nächstgelegenen Partner (Ina BG sell 14:38 ↔ TCFD buy 16:18 = 100 min).
--      NEU: mehrdeutig → Richtung des zeitlich NÄCHSTGELEGENEN Partners (Partner-Regel: laufende/startende Pläne zuerst, dann der zeitlich nächste;
--      Vorrang-Regel: der zeitlich nächste Tradeify-Plan des deutschen Tages — dieselbe Regel wie die Einmal-Korrektur XH11).
--  (b) START VERSCHOBEN = NICHT NEU GEPRÜFT: der Trigger lief nur bei INSERT / UPDATE OF richtung. xh9_3 schob Amirs TCFD-Plan um +45 min auf 08:55,
--      168 min neben BG sell 06:07 — die Richtung wurde nicht neu geprüft.
--      NEU: Trigger auch bei UPDATE OF start_um. Ändert sich nur der Start (Richtung gleich) eines noch nicht gestarteten Auto-Plans (auch bestätigt —
--      HT bestätigt automatisch) oder Funded-CFD-Plans, wird die Richtung wie beim Anlegen neu bestimmt und ggf. gedreht (Protokoll + Marke).
--      Nicht bei: Hand-Werten, richtung_geschuetzt, Claim/Start/Orbit schon gesetzt, Start in der Vergangenheit, und nicht bei den Roll-Updates des
--      Claim-Triggers (die schreiben mt5_baseline.start_sperre — die warten auf eine laufende Gegenposition, drehen wäre dort falsch).
-- Unverändert: Vorrang-Firma (Tradeify) selbst wird nie gedreht; Drehung nur, wenn prophos_gegenrichtung_frei_konto die Zielrichtung frei gibt;
-- Hand-Drehungen (UPDATE OF richtung) prüfen wie bisher nur laufende Partner und lehnen nur eine Drehung weg von der Vorgabe ab.
-- Abhängige Werte: Echo-Hedge (mt5_baseline.echo_hedge / hedge_vorschau: q/lots/satz) und master_tp/master_sl sind Beträge ohne Richtung — wie beim
-- Anlegen reicht richtung + mt5_baseline.verbund_richtung (Marke). Idempotent (create or replace / drop trigger if exists).

create or replace function public.prophos_verbund_partner_richtung(p_id uuid, p_user uuid, p_firma text, p_start timestamptz, p_nur_laufend boolean default false)
returns text language plpgsql stable security definer set search_path to 'public' as $f$
declare
  kset text[] := public.prophos_gegen_firmen(p_firma);
  eigen text := public.prophos_firma_key(p_firma);
  r text;
begin
  if array_length(kset, 1) is null or array_length(kset, 1) < 2 or p_user is null then
    return null;
  end if;
  -- XH11b 03.12.2026: statt „genau eine Richtung, sonst null“ → Richtung des nächstgelegenen Partners (laufende/startende zuerst)
  select p.richtung into r
    from public.trade_plans p
   where p.user_id = p_user and (p_id is null or p.id <> p_id)
     and p.richtung in ('buy', 'sell')
     and public.prophos_firma_key(p.master_firm) = any (kset)
     and public.prophos_firma_key(p.master_firm) <> eigen
     and (p.status = 'open'
          or (p.status = 'review' and not (public.prophos_plan_gelesen(p.id) or public.prophos_plan_master_zu(p.id)))
          or (p.status = 'planned' and (not p_nur_laufend
                                        or greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes')))
     -- XH11b 03.12.2026 (Prüfer): eine laufende/startende Position gilt als fest bis zum Schließen — ihr Zeitpunkt ist „jetzt“, nicht ihr Start
     -- XH11c (Prüfer 03.12.2026): laufende/startende Partner zählen OHNE Zeitfenster bis zum Schließen (und kommen in der Sortierung zuerst)
     and (((p.status in ('open', 'review') or coalesce(greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes', false)) and abs(extract(epoch from greatest(coalesce(p.started_at, p.start_um, p.created_at), now()) - coalesce(p_start, now()))) < 180 * 60)   -- XH11c-2 (Prüfer): laufend zählt bis jetzt, aber nur für Starts ≤ 180 min nach „jetzt“
          or abs(extract(epoch from coalesce(p.started_at, p.start_um, p.created_at) - coalesce(p_start, now()))) < 180 * 60)
   order by ((p.status in ('open', 'review') or coalesce(greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes', false)) and abs(extract(epoch from greatest(coalesce(p.started_at, p.start_um, p.created_at), now()) - coalesce(p_start, now()))) < 180 * 60) desc,
            abs(extract(epoch from (case when (p.status in ('open', 'review') or coalesce(greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes', false)) then greatest(coalesce(p.started_at, p.start_um, p.created_at), now()) else coalesce(p.started_at, p.start_um, p.created_at) end) - coalesce(p_start, now()))),
            coalesce(p.started_at, p.start_um, p.created_at)
   limit 1;
  return r;
end $f$;

create or replace function public.prophos_verbund_vorrang_richtung(p_id uuid, p_user uuid, p_firma text, p_start timestamptz)
returns text language plpgsql stable security definer set search_path to 'public' as $f$
declare
  eigen text := public.prophos_firma_key(p_firma);
  vr text[];
  r text;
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
  -- XH11b 03.12.2026: Tradeify mit beiden Richtungen am Tag → Richtung des zeitlich nächsten Tradeify-Plans (vorher null = keine Vorgabe)
  select p.richtung into r
    from public.trade_plans p
   where p.user_id = p_user and (p_id is null or p.id <> p_id) and p.richtung in ('buy', 'sell')
     and public.prophos_firma_key(p.master_firm) = any (vr)
     and (p.status in ('planned', 'open')
          or (p.status = 'review' and not (public.prophos_plan_gelesen(p.id) or public.prophos_plan_master_zu(p.id))))
     and ((coalesce(p.started_at, p.start_um, p.created_at) at time zone 'Europe/Berlin')::date = tag
          or (p.status in ('open', 'review') or coalesce(greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes', false)))                                  -- XH11b (Prüfer): laufende Tradeify-Position zählt bis zum Schließen, auch vom Vortag
   order by ((p.status in ('open', 'review') or coalesce(greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes', false)) and abs(extract(epoch from greatest(coalesce(p.started_at, p.start_um, p.created_at), now()) - coalesce(p_start, now()))) < 180 * 60) desc,   -- XH11c-2 (Prüfer): offener Tradeify-Plan zuerst, solange er läuft — nur für Starts ≤ 180 min nach „jetzt“ (coalesce: NULL stünde vorn)
            abs(extract(epoch from (case when (p.status in ('open', 'review') or coalesce(greatest(p.start_um_gestartet_at, p.orbit_gesendet_at) > now() - interval '15 minutes', false)) then greatest(coalesce(p.started_at, p.start_um, p.created_at), now()) else coalesce(p.started_at, p.start_um, p.created_at) end) - coalesce(p_start, now()))),
            coalesce(p.started_at, p.start_um, p.created_at)
   limit 1;
  return r;
end $f$;

create or replace function public.trade_plans_verbund_richtung()
returns trigger language plpgsql security definer set search_path to 'public' as $f$
declare
  ziel text;
  vr text;
  schieb boolean := false;   -- XH11b: nur der Start hat sich geändert (Richtung gleich)
begin
  if new.status is distinct from 'planned' or new.richtung not in ('buy', 'sell') or new.hand_werte_at is not null
     or coalesce(btrim(new.master_firm), '') = '' then
    return new;
  end if;
  -- XH11c (Prüfer 03.12.2026): Hand-Drehung (z. B. Admin-Planer, ohne hand_werte_at) merken — Richtung geändert, ohne dass dasselbe Update die
  -- System-Marke verbund_richtung neu schreibt (XH11/Gruppe/Trigger setzen sie immer mit). Lehnt der Trigger die Drehung unten ab, wird die Marke mit zurückgenommen.
  if tg_op = 'UPDATE' and new.richtung is distinct from old.richtung
     and coalesce(array_length(public.prophos_gegen_firmen(new.master_firm), 1), 0) > 1   -- XH11c-2 (Prüfer): nur Verbund-Firmen
     and (new.mt5_baseline->'verbund_richtung') is not distinct from (old.mt5_baseline->'verbund_richtung') then
    new.mt5_baseline := coalesce(new.mt5_baseline, '{}'::jsonb) || jsonb_build_object('richtung_hand',
      jsonb_build_object('at', now(), 'von', old.richtung, 'nach', new.richtung));
  end if;
  if tg_op = 'UPDATE' and (new.richtung is not distinct from old.richtung) then
    -- XH11b 03.12.2026: Start verschoben (z. B. xh9_3 +45 min) → Richtung wie beim Anlegen neu prüfen
    if new.start_um is null or new.start_um is not distinct from old.start_um or new.start_um <= now()
       or not (coalesce(new.auto_plan, false) or coalesce(new.mt5_baseline->'funded_plan'->>'art', '') = 'cfd')
       or new.start_um_gestartet_at is not null or new.orbit_gesendet_at is not null or new.started_at is not null
       or (new.mt5_baseline->'start_sperre') is distinct from (old.mt5_baseline->'start_sperre')   -- Roll des Claim-Triggers: nicht drehen
       or new.mt5_baseline ? 'richtung_hand'                    -- XH11c: von Hand gedreht → beim Verschieben nie zurückdrehen
       or coalesce((new.mt5_baseline->'funded_plan'->>'richtung_geschuetzt')::boolean, false) then
      return new;
    end if;
    schieb := true;
  elsif not ((coalesce(new.auto_plan, false) and new.auto_bestaetigt_at is null)
             or coalesce(new.mt5_baseline->'funded_plan'->>'art', '') = 'cfd') then
    return new;
  end if;
  -- XH10a-Fix 2 S2: die Vorrang-Firma selbst wird nie gedreht
  if exists (select 1 from public.firmen_verbund v
              where v.an and public.prophos_firma_key(new.master_firm) = any (array(select public.prophos_firma_key(x) from unnest(v.vorrang) x))) then
    return new;
  end if;
  vr := public.prophos_verbund_vorrang_richtung(new.id, new.user_id, new.master_firm, coalesce(new.start_um, now()));
  if vr is not null then
    if tg_op = 'UPDATE' and not schieb then
      if new.richtung <> vr and old.richtung = vr then
        new.richtung := old.richtung;        -- Drehung weg von der Vorrang-Richtung abgelehnt
        new.mt5_baseline := case when old.mt5_baseline ? 'richtung_hand' then new.mt5_baseline || jsonb_build_object('richtung_hand', old.mt5_baseline->'richtung_hand')
                                else new.mt5_baseline - 'richtung_hand' end;   -- XH11c: abgelehnte Drehung = keine Hand-Marke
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
    new.richtung := old.richtung;      -- Drehung in die Gegenrichtung eines Verbund-Partners abgelehnt
    new.mt5_baseline := case when old.mt5_baseline ? 'richtung_hand' then new.mt5_baseline || jsonb_build_object('richtung_hand', old.mt5_baseline->'richtung_hand')
                                else new.mt5_baseline - 'richtung_hand' end;   -- XH11c: abgelehnte Drehung = keine Hand-Marke
    return new;
  end if;
  if coalesce((new.mt5_baseline->'funded_plan'->>'richtung_geschuetzt')::boolean, false)
     -- XH11b (03.12.2026): die Momentaufnahme „läuft jetzt eine Gegenposition“ sperrt nur Pläne, die in ≤ 180 min starten — spätere richten sich nach
     -- dem Plan-Bild (läuft die Position dann noch, hält der Start-Riegel den Start an)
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
  raise warning 'XH11b trade_plans_verbund_richtung (Plan %): %', new.id, sqlerrm;
  return new;
end $f$;

drop trigger if exists trade_plans_a00_verbund_richtung on public.trade_plans;
create trigger trade_plans_a00_verbund_richtung before insert or update of richtung, start_um on public.trade_plans
  for each row execute function public.trade_plans_verbund_richtung();

-- ════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
-- XH11b Teil 2 (03.12.2026, Prüfer-Befund an der DB): Der Planer legt ALLE Pläne einer ID in EINEM Insert an (Amir alle 00:57:00 UTC, Ina 00:56:53).
-- Der BEFORE-ROW-Trigger sieht die Zeilen derselben Anweisung nicht → nur 8 von 35 gedreht (nur gegen Pläne, die schon vorher standen).
-- NEU: AFTER INSERT … FOR EACH STATEMENT mit Übergangstabelle: nach dem Insert je ID die neuen Nicht-Vorrang-Verbund-Pläne in Zeitfolge ausrichten
-- (Vorrang = nächster Tradeify-Plan des Tages, sonst nächster Partner ± 180 min — dieselben Funktionen, jetzt sehen sie die ganze Gruppe).
-- Gedreht wird nur, was der Zeilen-Trigger beim Anlegen auch drehen dürfte (planned, Auto unbestätigt oder Funded CFD, keine Hand-Werte, nicht
-- richtung_geschuetzt, nicht gestartet) und nur, wenn prophos_gegenrichtung_frei_konto die Zielrichtung frei gibt. Kein Verschieben (das bleibt dem
-- Start-Riegel/Claim-Trigger). Das UPDATE OF richtung läuft durch den Zeilen-Trigger (Hand-Dreh-Weg: lehnt nur gegen laufende Partner ab).
create or replace function public.trade_plans_verbund_richtung_gruppe()
returns trigger language plpgsql security definer set search_path to 'public' as $f$
declare
  m record;
  vr text;
  ziel text;
  vfirmen text[];
  vvorrang text[];
begin
  select array(select public.prophos_firma_key(y) from unnest(v.firmen) y), array(select public.prophos_firma_key(y) from unnest(v.vorrang) y)
    into vfirmen, vvorrang
    from public.firmen_verbund v where v.an order by v.id limit 1;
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
     order by p.user_id, p.start_um, p.id
  loop
    -- frisch lesen: ein früherer Schritt dieser Schleife kann die Gruppe verändert haben
    select richtung into m.richtung from public.trade_plans where id = m.id;
    vr := public.prophos_verbund_vorrang_richtung(m.id, m.user_id, m.master_firm, m.start_um);
    ziel := coalesce(vr, public.prophos_verbund_partner_richtung(m.id, m.user_id, m.master_firm, m.start_um, false));
    continue when ziel is null or ziel = m.richtung;
    continue when m.start_um < now() + interval '180 minutes'     -- wie Zeilen-Trigger: Momentaufnahme nur für Starts in ≤ 180 min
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
  raise warning 'XH11b trade_plans_verbund_richtung_gruppe: %', sqlerrm;
  return null;
end $f$;

drop trigger if exists trade_plans_a01_verbund_richtung_gruppe on public.trade_plans;
create trigger trade_plans_a01_verbund_richtung_gruppe after insert on public.trade_plans
  referencing new table as neu for each statement execute function public.trade_plans_verbund_richtung_gruppe();

-- Kontrolle (nur lesen):
-- select pg_get_triggerdef(oid) from pg_trigger where tgname = 'trade_plans_a00_verbund_richtung';   -- erwartet: UPDATE OF richtung, start_um
-- select grund, um from public.auto_plan_umplanung where grund like '[Verbund Gegenrichtung]%' order by um desc limit 20;
-- Rückbau Teil 2: drop trigger trade_plans_a01_verbund_richtung_gruppe on public.trade_plans; drop function public.trade_plans_verbund_richtung_gruppe();
-- Rückbau: Funktionen = Stand vor XH11b (pg_get_functiondef vom 03.12.2026, ~05:20 Dubai: array_agg(distinct …) + „<> 1 → null“; Trigger-Funktion
-- ohne schieb-Zweig, Warnungstext „XH10a“); Trigger wieder „before insert or update of richtung“.
