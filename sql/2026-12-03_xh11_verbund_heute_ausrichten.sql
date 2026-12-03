-- XH11 (03.12.2026, Master-Auftrag nach dem Wiedereinschalten BG/TCFD): EINMAL-KORREKTUR der heutigen Verbund-Pläne.
-- Befund: 25 Gegenrichtungs-Paare je ID über Blue Guardian / Tradeify CFD / Tradeify am selben deutschen Tag, davon mehrere < 180 min
-- (Amir TCFD buy 08:55 ↔ BG sell 06:07, Ina BG/TCFD/Tradeify gemischt). Der Start-Riegel fängt das hart ab, kostet aber gerollte/aufgegebene Starts.
-- Was die Datei tut (rechnet beim Einspielen auf dem DANN aktuellen Stand, nicht auf einem Schnappschuss):
--  Je ID × heutigem deutschen Tag (Europe/Berlin) werden die BEWEGLICHEN Pläne — Blue Guardian / Tradeify CFD (alle Nicht-Vorrang-Firmen des Verbunds),
--  planned, Auto-Plan (auch schon automatisch BESTÄTIGT — HT bestätigt selbst, Ina 03.12. waren alle bestätigt; Echo-Hedge echo_hedge/hedge_vorschau
--  rechnet Lots/Satz ohne Richtung), ohne Claim, ohne Hand-Werte, ohne richtung_geschuetzt, Start ≥ jetzt + 10 min — in Startreihenfolge ausgerichtet:
--   · Richtung = Richtung des zeitlich nächsten Tradeify-Plans (Vorrang-Firma) derselben ID am Tag; ohne Tradeify am Tag: die Richtung, die gegen die
--     schon festen Pläne (alles Nicht-Bewegliche + schon Ausgerichtete) ± 180 min frei ist — bevorzugt die des nächsten festen Plans, sonst die eigene.
--   · Steht in dieser Richtung ± 180 min ein fester Plan in Gegenrichtung: ist die andere Richtung dort frei, die nehmen (gemischter Tradeify-Tag);
--     sonst Start in 5-min-Schritten verschieben (abwechselnd später/früher, höchstens ± 360 min, nie vor jetzt + 10 min, gleicher deutscher Tag,
--     CFD-Startfenster prophos_cfd_fenster_ende), zuerst in der Ziel-, dann in der anderen Richtung, bis frei.
--     Findet sich nichts: Plan bleibt wie er ist (Start-Riegel fängt ab) und wird gemeldet.
--  Tradeify-Pläne, geclaimte, laufende und Hand-Pläne werden NIE angefasst (sie sind die festen Anker).
--  Drehen wie der Planer-Trigger trade_plans_verbund_richtung: nur richtung + Marke mt5_baseline.verbund_richtung (+ quelle xh11) — TP/SL sind Beträge,
--  die Hedge-Seite rechnet der Start aus der Richtung (wie bei jeder Trigger-Drehung). Protokoll je Änderung in auto_plan_umplanung (quelle 'bot').
--  Der Planer-Trigger feuert bei der Drehung mit: auf UPDATE zählen dort nur laufende Partner bzw. die eindeutige Vorrang-Richtung — er lehnt eine
--  Drehung nur ab, wenn sie gegen eine laufende Position ginge; das wird geprüft und als „nicht gedreht“ gemeldet.
-- Ausgabe: raise notice mit Zählern + Rest-Paaren < 180 min danach. Idempotent (ein zweiter Lauf ändert nichts mehr).
-- Rückbau: je Zeile in auto_plan_umplanung (grund '[XH11 …]') stehen von/nach Richtung und Start.

do $xh11$
declare
  tag date := (now() at time zone 'Europe/Berlin')::date;
  vfirmen text[];
  vvorrang text[];
  m record;
  tr text;
  pref text;
  ziel text;
  t_neu timestamptz;
  kand timestamptz;
  fenster timestamptz;
  k int;
  gefunden boolean;
  rv text;
  ab int;
  n_dreh int := 0;
  n_schieb int := 0;
  n_offen int := 0;
  n_abgelehnt int := 0;
  rest int;
  zeilen text := '';
begin
  select array(select public.prophos_firma_key(y) from unnest(v.firmen) y), array(select public.prophos_firma_key(y) from unnest(v.vorrang) y)
    into vfirmen, vvorrang
    from public.firmen_verbund v where v.an and coalesce(array_length(v.vorrang, 1), 0) > 0 order by v.id limit 1;
  if vfirmen is null then
    raise notice 'XH11: kein aktiver Verbund mit Vorrang — nichts zu tun';
    return;
  end if;

  create temp table x11 on commit drop as
  select p.id, p.user_id, public.prophos_firma_key(p.master_firm) f, p.master_firm, p.richtung r0, p.richtung r,
         coalesce(p.started_at, p.start_um) t0, coalesce(p.started_at, p.start_um) t,
         (not (public.prophos_firma_key(p.master_firm) = any (vvorrang)) and p.status = 'planned' and coalesce(p.auto_plan, false)
          and p.start_um_gestartet_at is null and p.orbit_gesendet_at is null and p.started_at is null
          and p.hand_werte_at is null and p.start_um > now() + interval '10 minutes'
          and not coalesce((p.mt5_baseline->'funded_plan'->>'richtung_geschuetzt')::boolean, false)) beweglich,
         false fertig, p.route
    from public.trade_plans p
   where public.prophos_firma_key(p.master_firm) = any (vfirmen) and p.richtung in ('buy', 'sell')
     and coalesce(p.started_at, p.start_um) is not null
     and (coalesce(p.started_at, p.start_um) at time zone 'Europe/Berlin')::date = tag
     and (p.status in ('planned', 'open')
          or (p.status = 'review' and not (public.prophos_plan_gelesen(p.id) or public.prophos_plan_master_zu(p.id))));

  for m in select * from x11 where beweglich order by user_id, t, id loop
    -- Vorrang: Richtung des zeitlich nächsten Tradeify-Plans derselben ID am Tag
    select x.r into tr from x11 x where x.user_id = m.user_id and x.f = any (vvorrang)
     order by abs(extract(epoch from x.t - m.t)), x.t limit 1;
    if tr is not null then
      ziel := tr;
    else
      -- ohne Tradeify: freie Richtung gegen die festen Pläne, bevorzugt die des nächsten festen Plans (± 180 min), sonst die eigene
      select x.r into pref from x11 x where x.user_id = m.user_id and x.id <> m.id and (not x.beweglich or x.fertig)
         and abs(extract(epoch from x.t - m.t)) < 180 * 60 order by abs(extract(epoch from x.t - m.t)) limit 1;
      pref := coalesce(pref, m.r);
      ziel := case when not exists (select 1 from x11 x where x.user_id = m.user_id and x.id <> m.id and (not x.beweglich or x.fertig)
                                                         and x.r <> pref and abs(extract(epoch from x.t - m.t)) < 180 * 60) then pref
                   when not exists (select 1 from x11 x where x.user_id = m.user_id and x.id <> m.id and (not x.beweglich or x.fertig)
                                                         and x.r = pref and abs(extract(epoch from x.t - m.t)) < 180 * 60)
                        then case pref when 'buy' then 'sell' else 'buy' end
                   else pref end;
    end if;
    t_neu := m.t;
    if exists (select 1 from x11 x where x.user_id = m.user_id and x.id <> m.id and (not x.beweglich or x.fertig)
                                    and x.r <> ziel and abs(extract(epoch from x.t - m.t)) < 180 * 60) then
      -- erst die andere Richtung ohne Verschieben, dann Verschieben (5-min-Schritte, ± 360 min) zuerst in der Ziel-, dann in der anderen Richtung
      if not exists (select 1 from x11 x where x.user_id = m.user_id and x.id <> m.id and (not x.beweglich or x.fertig)
                                          and x.r = ziel and abs(extract(epoch from x.t - m.t)) < 180 * 60) then
        ziel := case ziel when 'buy' then 'sell' else 'buy' end;
      else
        gefunden := false;
        fenster := least(public.prophos_cfd_fenster_ende(m.t0), m.t0 + interval '360 minutes');
        foreach ab in array array[15, 5] loop   -- 03.12.2026: erst mit 15 min Abstand zu anderen Plänen der ID, sonst 5 min (Prüfer-Auflage: nie dieselbe Minute)
        foreach rv in array array[ziel, case ziel when 'buy' then 'sell' else 'buy' end] loop
          for k in 1..144 loop
            kand := m.t0 + make_interval(mins => 5 * ((k + 1) / 2) * case when k % 2 = 1 then 1 else -1 end);
            continue when kand < now() + interval '10 minutes' or kand < m.t0 - interval '360 minutes' or kand > fenster
                       or (kand at time zone 'Europe/Berlin')::date <> tag;
            if not exists (select 1 from x11 x where x.user_id = m.user_id and x.id <> m.id and (not x.beweglich or x.fertig)
                                                and x.r <> rv and abs(extract(epoch from x.t - kand)) < 180 * 60)
               -- 03.12.2026: ≥ 15 min Abstand zu jedem anderen Verbund-Plan der ID (sonst klumpen Verschiebungen auf eine Minute)
               and not exists (select 1 from x11 x where x.user_id = m.user_id and x.id <> m.id and (not x.beweglich or x.fertig)
                                                    and abs(extract(epoch from x.t - kand)) < ab * 60) then
              t_neu := kand + make_interval(secs => floor(random() * 60));   -- gestreut (Jitter-Regel)
              ziel := rv;
              gefunden := true;
              exit;
            end if;
          end loop;
          exit when gefunden;
        end loop;
          exit when gefunden;
        end loop;
        if not gefunden then
          n_offen := n_offen + 1;
          zeilen := zeilen || E'\n  OFFEN ' || m.id || ' ' || m.master_firm || ' ' || m.r0 || ' '
                    || to_char(m.t0 at time zone 'Asia/Dubai', 'HH24:MI') || ' — keine freie Zeit, Start-Riegel fängt ab';
          update x11 set fertig = true where id = m.id;
          continue;
        end if;
      end if;
    end if;
    update x11 set r = ziel, t = t_neu, fertig = true where id = m.id;
  end loop;

  -- Anwenden (Wächter: nur, solange der Plan noch genau so steht)
  for m in select * from x11 where beweglich and (r <> r0 or t <> t0) order by user_id, t loop
    update public.trade_plans p
       set richtung = m.r, start_um = m.t,
           mt5_baseline = coalesce(p.mt5_baseline, '{}'::jsonb) || case when m.r <> m.r0 then jsonb_build_object('verbund_richtung',
             jsonb_build_object('at', now(), 'von', m.r0, 'nach', m.r, 'verbund', public.prophos_gegen_key(m.master_firm), 'quelle', 'xh11')) else '{}'::jsonb end
     where p.id = m.id and p.status = 'planned' and p.start_um_gestartet_at is null
       and p.richtung = m.r0 and p.start_um = m.t0;
    if not found then
      zeilen := zeilen || E'\n  ÜBERSPRUNGEN ' || m.id || ' (Plan hat sich inzwischen geändert)';
      continue;
    end if;
    if (select richtung from public.trade_plans where id = m.id) <> m.r then
      n_abgelehnt := n_abgelehnt + 1;      -- Planer-Trigger hat die Drehung abgelehnt (laufende Gegenposition) — Start ggf. trotzdem verschoben
      zeilen := zeilen || E'\n  NICHT GEDREHT ' || m.id || ' ' || m.master_firm || ' (Trigger: laufende Position)';
    end if;
    if m.r <> m.r0 and (select richtung from public.trade_plans where id = m.id) = m.r then n_dreh := n_dreh + 1; end if;
    if m.t <> m.t0 then n_schieb := n_schieb + 1; end if;
    insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
    select m.id, m.user_id, m.master_firm, m.r0, p.richtung, m.t0, p.start_um,
           '[XH11 Verbund heute] ' || public.prophos_gegen_key(m.master_firm) || ': '
           || case when p.richtung <> m.r0 then 'Richtung ' || upper(case m.r0 when 'buy' then 'long' else 'short' end) || ' → '
                                                 || upper(case p.richtung when 'buy' then 'long' else 'short' end) else '' end
           || case when p.start_um <> m.t0 then case when p.richtung <> m.r0 then ', ' else '' end || 'Start '
                   || to_char(m.t0 at time zone 'Asia/Dubai', 'HH24:MI') || ' → ' || to_char(p.start_um at time zone 'Asia/Dubai', 'HH24:MI') || ' Dubai'
                   else '' end
           || ' — ± 180 min keine Gegenrichtung im Verbund (Vorrang: nächster Tradeify-Plan)', 'bot'
      from public.trade_plans p where p.id = m.id;
  end loop;

  -- Kontrolle danach: Gegen-Paare < 180 min je ID im Verbund am Tag (alle Pläne, nicht nur bewegliche)
  select count(*) into rest
    from public.trade_plans a join public.trade_plans b on a.user_id = b.user_id and a.id < b.id and a.richtung <> b.richtung
   where a.id in (select id from x11) and b.id in (select id from x11)
     and a.status in ('planned', 'open', 'review') and b.status in ('planned', 'open', 'review')
     and a.richtung in ('buy', 'sell') and b.richtung in ('buy', 'sell')
     and public.prophos_firma_key(a.master_firm) <> public.prophos_firma_key(b.master_firm)   -- gleiche Firma (Tradeify ↔ Tradeify) ist erlaubt
     and abs(extract(epoch from coalesce(a.started_at, a.start_um) - coalesce(b.started_at, b.start_um))) < 180 * 60;
  raise notice 'XH11 %: gedreht %, verschoben %, keine freie Zeit %, Trigger abgelehnt % — Gegen-Paare < 180 min danach: % (darunter feste Anker untereinander)%',
    tag, n_dreh, n_schieb, n_offen, n_abgelehnt, rest, zeilen;
end $xh11$;

-- Kontrolle (nur lesen): Paare < 180 min je ID über den Verbund heute
-- select a.user_id, a.master_firm, a.richtung, to_char(a.start_um at time zone 'Asia/Dubai','HH24:MI'), b.master_firm, b.richtung, to_char(b.start_um at time zone 'Asia/Dubai','HH24:MI')
--   from trade_plans a join trade_plans b on a.user_id = b.user_id and a.id < b.id and a.richtung <> b.richtung
--  where public.prophos_firma_key(a.master_firm) = any (public.prophos_gegen_firmen('Tradeify')) and public.prophos_firma_key(b.master_firm) = any (public.prophos_gegen_firmen('Tradeify'))
--    and a.status in ('planned','open') and b.status in ('planned','open')
--    and (a.start_um at time zone 'Europe/Berlin')::date = (now() at time zone 'Europe/Berlin')::date and (b.start_um at time zone 'Europe/Berlin')::date = (now() at time zone 'Europe/Berlin')::date
--    and abs(extract(epoch from a.start_um - b.start_um)) < 180*60;
