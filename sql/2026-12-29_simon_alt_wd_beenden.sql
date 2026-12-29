-- 29.12.2026 (Finn, Simon pc-pmqd8g): Winning Day Lucid 150k LFF15098351860004 vom 25.12. (Feiertag, Fusion-Hedge „Market closed")
-- stand 4 Tage auf „Läuft" und sperrte am 28.12. 73 Starts („2 $ vor der Liq — Puls bleibt im Konto"). Gleiches Muster wie Carsten
-- (sql/2026-12-29_carsten_alt_wd_beenden.sql). Finn 29.12. ~07:20 Dubai: „Einfach die Balance-Lesung machen und den so neu
-- benutzen, wie er ist."
-- Plan ohne Wertung beenden (master_pl 0, pl_quelle hand, kein Winning Day gezählt, keine Buchung, keine Nachlesung),
-- danach EIN Balance-Auftrag an den PC.

update trade_plans
set status = 'completed',
    master_pl = 0,
    slave_pl = null,
    pl_quelle = 'hand',
    ended_at = coalesce(ended_at, now()),
    completed_at = coalesce(completed_at, now()),
    result_notes = 'Alt-Trade vom 25.12. (Feiertag) ohne Wertung beendet — Finn 29.12.2026: Balance neu lesen, Konto neu benutzen wie es ist',
    mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb)
      || jsonb_build_object(
           'final', jsonb_build_object('today_pnl', null, 'datum', '2026-12-29', 'at', to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                                       'quelle', 'hand', 'grund', 'alt_trade_ohne_wertung', 'puls_aufgegeben', true),
           'live', coalesce(mt5_baseline->'live', '{}'::jsonb) || jsonb_build_object('offen', false))
where id = '4f8d61aa-384b-496a-b8c7-fb4ff3990c17'   -- Lucid 150k LFF15098351860004
  and status = 'open';

insert into order_signale (plan_id, user_id, params)
select 'konto:' || a.id, a.user_id,
       jsonb_build_object('aktion', 'konto_balance', 'account_id', a.id, 'external_id', a.external_id, 'firm', a.firm, 'name', a.name, 'von', 'besitzer')
from accounts a
where a.id = 'de39aa61-9a14-4000-a435-3afa3155468b'
  and not exists (select 1 from order_signale s where s.plan_id = 'konto:' || a.id and s.status not in ('fertig', 'fehler', 'verfallen'));
