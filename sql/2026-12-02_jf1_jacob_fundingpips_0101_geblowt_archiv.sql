-- JF1 (02.12.2026): Jacob · FundingPips 50k …0101 · Funded CFD · HT (accounts a28a3697-9b9c-47ed-a01a-8c29cf8ad51a, „50k 20680101 → Funded · Flex",
-- Besitzer 368076fd-67c1-460c-aa86-38d81ae69350, Gruppe Hermann Technologies) ist GEBLOWT. Finn 02.12.2026 auf „steht unter dem Boden (43.844 von 44.000).
-- Geblowt, archivieren?": „jo".
-- Beleg: accounts.tv_balance 43.844,19 $ (tv_balance_quelle mt5, gelesen 23.11.2026 03:13:57 UTC) < Boden 44.000 $ (50k − max_drawdown 6.000 $).
-- Der letzte Trade (Plan 5830b72c, SELL 0,40 Lot, 06.11.2026) endete mit −819,04 $ bei Balance 43.844,19 $ (bal_nach, Nachlesung pc-auzre5) — seitdem kein Trade.
-- Pläne: KEIN offener/geplanter/Review-Plan des Kontos (alle completed) → keine Plan-Änderung. Der Plan 5830b72c bleibt, wie er ist (abgeschlossen, P&L
-- −819,04 $ gelesen) — er ist nicht „blown" markiert, weil der Plan selbst kein Blow-Ende hatte; der Blow steht am Konto (Archiv reason blown).
-- Gleicher Schreibweg wie Radar „Abhaken → geblowt" / _konto_archiv_eintragen (Muster sql/2026-11-18_moritz_ftmo_4160_geblowt_archiv.sql): Archiv-Eintrag
-- beim Besitzer (user_settings 'archive', reason 'blown') + Echo-Löschauftrag über mt5_links (Login 20680101).
-- Guards: bricht ab, wenn das Konto nicht genau so existiert oder ein Plan des Kontos nicht abgeschlossen ist (laufender Trade / offener Hedge → NICHT
-- archivieren). Idempotent: Archiv nur, wenn noch nicht archiviert; Löschauftrag per on conflict. Nicht von Slaves einspielen.
-- Ändert: user_settings 0–1 Zeile neu (nur falls noch kein 'archive') + 1 Zeile aktualisiert · echo_loesch_auftraege 1 Zeile · trade_plans 0 · accounts 0.

begin;

do $$
begin
  if (select count(*) from public.accounts
      where id = 'a28a3697-9b9c-47ed-a01a-8c29cf8ad51a' and user_id = '368076fd-67c1-460c-aa86-38d81ae69350'
        and firm = 'FundingPips' and external_id = '20680101' and account_type = 'funded_cfd') <> 1 then
    raise exception 'JF1: Konto a28a3697 (Jacob FundingPips …0101 Funded CFD) nicht eindeutig — nichts geändert';
  end if;
  if exists (select 1 from public.trade_plans
             where master_account_id = 'a28a3697-9b9c-47ed-a01a-8c29cf8ad51a' and status not in ('completed', 'cancelled', 'canceled')) then
    raise exception 'JF1: auf dem Konto läuft/steht noch ein Plan (Trade oder Hedge) — NICHT archiviert';
  end if;
end $$;

insert into public.user_settings (user_id, key, value, updated_at)
select '368076fd-67c1-460c-aa86-38d81ae69350', 'archive', '{}'::jsonb, now()
where not exists (select 1 from public.user_settings where user_id = '368076fd-67c1-460c-aa86-38d81ae69350' and key = 'archive');

update public.user_settings s
set value = coalesce(s.value, '{}'::jsonb) || jsonb_build_object('a28a3697-9b9c-47ed-a01a-8c29cf8ad51a',
              jsonb_build_object('archived', true, 'reason', 'blown', 'at', now())),
    updated_at = now()
where s.user_id = '368076fd-67c1-460c-aa86-38d81ae69350' and s.key = 'archive'
  and not coalesce((s.value->'a28a3697-9b9c-47ed-a01a-8c29cf8ad51a'->>'archived')::boolean, false);

insert into public.echo_loesch_auftraege (mt5_login, grund, account_name, angelegt_am, erledigt_am, erledigt_info)
select ml.mt5_login::text, 'blown', '50k 20680101 → Funded · Flex', now(), null, null
from public.mt5_links ml where ml.account_id = 'a28a3697-9b9c-47ed-a01a-8c29cf8ad51a' and ml.mt5_login is not null
limit 1
on conflict (mt5_login) do update set grund = excluded.grund, account_name = excluded.account_name, angelegt_am = excluded.angelegt_am,
                                      erledigt_am = null, erledigt_info = null;

commit;

-- Kontrolle:
-- select value->'a28a3697-9b9c-47ed-a01a-8c29cf8ad51a' from user_settings where user_id = '368076fd-67c1-460c-aa86-38d81ae69350' and key = 'archive';
--   → {"archived": true, "reason": "blown", "at": …}
-- select mt5_login, grund, account_name, erledigt_am from echo_loesch_auftraege where mt5_login = '20680101';   → blown, erledigt_am null
-- select count(*) from trade_plans where master_account_id = 'a28a3697-9b9c-47ed-a01a-8c29cf8ad51a' and status <> 'completed';   → 0
