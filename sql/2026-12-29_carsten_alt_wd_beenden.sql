-- 29.12.2026 (Finn, Carsten pc-8uf5j1): drei Winning-Day-Pläne vom 25.12. (Feiertag, Fusion-Hedge „Market closed", TP als
-- Tagesorder verfallen) standen 4 Tage auf „Läuft". Tradeify …2663 und Apex …0001 liegen auf zwei Tradovate-Logins, der
-- $-Rest bis TP kreuzte sich bei ~28.209 — das Heimkonto kippte bei 4 NQ-Punkten Bewegung, jeder Kipp ein Logout + Login,
-- dazu 157 gesperrte Starts in 24 h („0 $ vor dem TP — Puls bleibt im Konto").
-- Finn 29.12. ~06:50 Dubai: „Bei diesen Konten ist kein Trade mehr aktiv. Einmal Balance lesen und mit der neuen Balance
-- weiterarbeiten. Das einfach vergessen."
-- Deshalb: Pläne ohne Wertung beenden (wie der Ein-Klick-Weg im Radar: master_pl 0, pl_quelle hand, KEIN Winning Day
-- gezählt, keine Buchung), final.puls_aufgegeben = keine Nachlesung mehr; danach je Konto EIN Balance-Auftrag an den PC.

update trade_plans
set status = 'completed',
    master_pl = 0,
    slave_pl = null,
    pl_quelle = 'hand',
    ended_at = coalesce(ended_at, now()),
    completed_at = coalesce(completed_at, now()),
    result_notes = 'Alt-Trade vom 25.12. (Feiertag) ohne Wertung beendet — Finn 29.12.2026: kein Trade mehr aktiv, Balance neu lesen',
    mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb)
      || jsonb_build_object(
           'final', jsonb_build_object('today_pnl', null, 'datum', '2026-12-29', 'at', to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                                       'quelle', 'hand', 'grund', 'alt_trade_ohne_wertung', 'puls_aufgegeben', true),
           'live', coalesce(mt5_baseline->'live', '{}'::jsonb) || jsonb_build_object('offen', false))
where id in ('2aa84cca-bdbf-4260-9449-a5dba2769aa5',   -- Tradeify 150k FTDFYSLX150946692663
             '70f3e781-03fb-499e-bde0-833d29979b94',   -- Tradeify 150k FTDFYSLX150360726621
             'f7c32e9e-7c8b-4386-97ab-808c2e8e1fb5')   -- Apex 100k PAAPEX6974710000001
  and status = 'open';

-- je Konto ein Balance-Auftrag (derselbe wie „↻ Balance lesen"), nur wenn keiner offen ist
insert into order_signale (plan_id, user_id, params)
select 'konto:' || a.id, a.user_id,
       jsonb_build_object('aktion', 'konto_balance', 'account_id', a.id, 'external_id', a.external_id, 'firm', a.firm, 'name', a.name, 'von', 'besitzer')
from accounts a
where a.id in ('aa984235-3386-490b-9864-2cdb77b536be', '36dd4286-14ca-45cb-842d-c5e5a6342682', 'c3d30433-425c-45aa-b2c6-ffbfa4fdc062')
  and not exists (select 1 from order_signale s where s.plan_id = 'konto:' || a.id and s.status not in ('fertig', 'fehler', 'verfallen'));
