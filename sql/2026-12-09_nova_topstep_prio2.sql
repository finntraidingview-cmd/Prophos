-- NV1 NOVA FÜR TOPSTEP-CHALLENGES (Finn 09.12.2026: „Emins IDs werden in Zukunft auch Topstep nutzen … gleicher Autoplaner wie bei Hermann Technologies …
-- bei ihm wird immer gegengehedged, immer mit den Kaufkosten, auch in der Challenge … das Modell ändert sich eben zu Nova“).
--
-- Railway (app.py NV1): Topstep ist im Modell-Dropdown wählbar — orbit_v2 = Topstep V2 (ohne Hedge), orbit_prio2 = Nova. ah_tick nimmt seitdem auch tsv2:
-- dieselbe Marke hedge_art 'apex', dieselbe Rechnung (Kontowert aus den Kaufkosten ÷ Abstand, Fusion-Gegenhedge), dieselbe Bestätigung im Challenge-Planer.
--
-- (1) Kontoart-Riegel trade_plans_kontoart_weg: der Prio-2-Zweig erlaubte nur route tvv2 — jetzt tvv2 ODER tsv2. Sonst unverändert (= Live-Stand 09.12.2026,
--     pg_get_functiondef). Ohne (1) schlüge das Umstellen eines Nova-Plans am Riegel fehl („Challenge-/Phase-Konto … nur ohne Hedge“).
-- (2) Emins Gruppe: Topstep → orbit_prio2 (Nova). HT bleibt ohne Feld = Topstep V2.
--
-- Rückbau: (1) im Prio-2-Zweig wieder „coalesce(new.route, '') = 'tvv2'“; (2) update … set firmen_modell = firmen_modell - 'topstep'.

-- (1)
CREATE OR REPLACE FUNCTION public.trade_plans_kontoart_weg()
 RETURNS trigger
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare
  typ text;
  kname text;
  mit boolean;
  schalter boolean := false;
begin
  if new.master_account_id is null or coalesce(new.status, 'planned') <> 'planned' then
    return new;
  end if;
  select lower(coalesce(a.account_type, '')), a.name into typ, kname from public.accounts a where a.id = new.master_account_id;
  if typ is null then
    return new;
  end if;
  mit := public.prophos_hedge_weg(new.route, new.hedge_eur, new.orbit_v3, new.winning_day);
  if mit is null then
    return new;
  end if;
  if typ in ('funded', 'funded_cfd', 'winning_days') and not mit then
    raise exception 'Funded-Konto „%" nur mit Hedge: Weg % ohne Hedge ist für Challenges — im Trade-Popup Echo, Orbit V3, Winning Day oder Topstep (mit Hedge) wählen.',
      coalesce(kname, '?'), coalesce(new.route, '?')
      using errcode = 'check_violation', hint = 'hedge_kategorien_regel';
  end if;
  if coalesce(new.rest_hedge, false) and coalesce(new.route, '') = 'tvv2' and coalesce(new.orbit_v3, false) then
    return new;
  end if;
  -- ORBIT PRIO 2 (05.11.2026): Apex wie bisher ODER Marke hedge_art 'apex' (Railway ah_tick, nur Firmen mit Modell orbit_prio2)
  -- NV1 (09.12.2026): auch tsv2 = Nova (Topstep mit Modell orbit_prio2)
  if typ = 'challenge' and coalesce(new.route, '') in ('tvv2', 'tsv2') and coalesce(new.auto_plan, false) and coalesce(new.hedge_eur, 0) > 0
     and not coalesce(new.orbit_v3, false)
     and (public.prophos_firma_key(new.master_firm) = 'Apex Trader' or coalesce(new.mt5_baseline->>'hedge_art', '') = 'apex')
     and coalesce(new.mt5_baseline->'apex_hedge'->>'status', '') = 'mit' and public.prophos_apex_hedge_an() then
    return new;
  end if;
  if typ in ('challenge', 'phase1', 'phase2') and coalesce(new.route, '') = 'mt5' and coalesce(new.auto_plan, false)
     and new.slave_account_id is not null and public.prophos_ht_echo_hedge_an() then
    return new;
  end if;
  if typ in ('challenge', 'phase1', 'phase2') and coalesce(new.route, '') = 'tvv2' and coalesce(new.orbit_v3, false)
     and coalesce(new.auto_plan, false) and coalesce(new.mt5_baseline->'tradeify_hedge'->>'status', '') = 'mit'
     and public.prophos_final_hedge_firma(new.master_firm, new.mt5_baseline->>'hedge_art')
     and public.prophos_tradeify_final_hedge_an() then
    return new;
  end if;
  if typ in ('challenge', 'phase1', 'phase2') and mit and coalesce(new.route, '') in ('mt5', 'mt5v2', 'tvv2', 'tsv2') then
    select coalesce((s.value->>'an')::boolean, false) into schalter
      from public.user_settings s where s.user_id = new.user_id and s.key = 'tp_challenges_mit_hedge';
    if not coalesce(schalter, false) then
      raise exception 'Challenge-/Phase-Konto „%" nur ohne Hedge: Echo V2, Orbit V2 oder Topstep V2 wählen — oder im Trade-Popup oben „Challenges mit Hedge" einschalten.',
        coalesce(kname, '?')
        using errcode = 'check_violation', hint = 'hedge_kategorien_regel';
    end if;
  end if;
  return new;
end $function$;

-- (2) Gruppe „Emin“ (id_gruppen 90c616f3-3ec1-49cb-b3ba-8a267d0a43df), Topstep-Regel namen[0] = 'topstep'
update public.auto_plan_gruppe
   set firmen_modell = coalesce(firmen_modell, '{}'::jsonb) || '{"topstep": "orbit_prio2"}'::jsonb,
       updated_at = now()
 where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df';
