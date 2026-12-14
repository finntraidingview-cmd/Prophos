-- DREHEN STATT SPERREN am Start (Finn 14.12.2026: „Wenn angenommen wird: Plan ist jetzt Long, aber es läuft schon Short, wird das Ganze dann nicht
-- als Fehlstart gewertet, sondern die Richtung einfach umgedreht … dass dieser Fehlstart nicht mehr vorkommt“).
-- Ausmaß (auto_plan_umplanung, seit „eine Richtung je ID“ 03.12.2026): an 8 Handelstagen 104 Pläne am Start wegen Gegenrichtung gesperrt, 31 davon
-- nach 90 min aufgegeben (nie gestartet) — heute 13 gesperrt / 5 aufgegeben (Julian Tihar · Topstep …0209/…1053, Carsten · Topstep …1984 u. a.).
-- Bisher: Claim-Trigger trade_plans_gegenhedge lehnt den Start ab und rollt die Startzeit (gleiche Firma endlos, andere Firma bis 90 min, dann
-- „aufgegeben“ + Fehlstart). Jetzt, VOR dem Rollen: ist der Plan drehbar (prophos_plan_drehbar ohne Vorrang-Ausnahme — also auch Tradeify; nie
-- Hand-Richtung, Recoverer, geschützte Funded-Richtung, Verbrauchs-Claim) und ist die Gegenrichtung für ihn frei, dann
--   · Richtung umdrehen, Marke verbund_richtung {am_start: true}, alte start_sperre weg,
--   · Start in 45–120 s (gestreut), Claim ablehnen wie bisher → der PC-Tab liest den Plan frisch (suClaimFehlgriff: Claim trifft wegen der neuen
--     Startzeit keine Zeile) und startet ihn mit der NEUEN Richtung; das Panel prüft vor dem Klick ohnehin /richtung/frei (fail-closed),
--   · Protokoll „[Richtung gedreht]“ in auto_plan_umplanung. Die Hedge-Freigabe bleibt (die Hedge-Vorschau hängt nicht an der Richtung; die
--     Hedge-Seite wird beim Start aus plan.richtung abgeleitet — apex_hedge/tradeify_hedge tragen keine Richtung).
-- Nicht drehbar oder beide Richtungen gesperrt → alles wie bisher (rollen / aufgeben).
-- Technik: die LIVE-Funktion wird an zwei festen Stellen ergänzt (kein Abtippen der 10 kB) — bricht ab, wenn eine Stelle fehlt; idempotent über
-- die Marke „DREHEN STATT SPERREN“. Rückweg: den Block zwischen den Marken und die Variable flip wieder entfernen (Stand vorher: md5 cb26d8f2…).
do $mig$
declare
  d text := pg_get_functiondef('public.trade_plans_gegenhedge'::regproc);
  a1 text := E'  alle public.firmen_verbund;\nbegin\n';
  a2 text := E'  if coalesce((hart->>''frei'')::boolean, true) = false then\n    ziel := now() + make_interval(secs => 300 + floor(random() * 3300));\n';
  blk text := $blk$  if coalesce((hart->>'frei')::boolean, true) = false then
    -- DREHEN STATT SPERREN (Finn 14.12.2026) — Anfang
    flip := case new.richtung when 'buy' then 'sell' else 'buy' end;
    if coalesce(new.start_claim_art, '') <> 'verbrauch' and public.prophos_plan_drehbar(old, '{}'::text[])
       and coalesce((public.prophos_gegenrichtung_frei(new.id, flip)->>'frei')::boolean, true) then
      ziel := now() + make_interval(secs => 45 + floor(random() * 75));
      update public.trade_plans set richtung = flip, start_um = ziel,
             mt5_baseline = (coalesce(mt5_baseline, '{}'::jsonb) - 'start_sperre') || jsonb_build_object('verbund_richtung',
               jsonb_build_object('at', now(), 'von', new.richtung, 'nach', flip, 'verbund', 'Start-Riegel', 'alle', true, 'stufe', 1, 'am_start', true))
       where id = new.id and start_um_gestartet_at is null and status = 'planned';
      insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
      values (new.id, new.user_id, new.master_firm, new.richtung, flip, old.start_um, ziel,
              '[Richtung gedreht] ' || k || ': dein Konto ' || coalesce(hart->>'grund', 'läuft dort in Gegenrichtung') || ' — statt zu warten läuft der Plan jetzt '
              || case flip when 'buy' then 'LONG' else 'SHORT' end || ', Start ' || to_char(ziel at time zone 'Asia/Dubai', 'HH24:MI:SS'), 'start');
      return null;
    end if;
    -- DREHEN STATT SPERREN — Ende
    ziel := now() + make_interval(secs => 300 + floor(random() * 3300));
$blk$;
begin
  if position('DREHEN STATT SPERREN' in d) > 0 then
    raise notice 'schon eingespielt'; return;
  end if;
  if position(a1 in d) = 0 or position(a2 in d) = 0 then
    raise exception 'trade_plans_gegenhedge: Ankerstelle nicht gefunden — Funktion hat sich geändert, Migration anpassen';
  end if;
  d := replace(d, a1, E'  alle public.firmen_verbund;\n  flip text;\nbegin\n');
  d := replace(d, a2, blk);
  execute d;
end $mig$;
