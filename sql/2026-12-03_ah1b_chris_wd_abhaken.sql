-- AH1b (03.12.2026, Finn: „Ja, damit abhaken“): Chris · Tradeify 150k …2310 · HT (Plan b4815346, Winning Day, Orbit tvv2) mit den Werten am Plan
-- abhaken — Master +293,72 $, Fusion −92,83 € — wie das Popup „P&L von Hand“ im Radar: PATCH /admin/wd-plaene {aktion:'erledigt', master_pl 293.72,
-- slave_pl −92.83, konto_status 'none', pl_quelle 'hand'} (app.py admin_wd_plaene, Zweig „erledigt“). Was der Code dabei schreibt:
--   a) Plan (_wd_erledigt_upd): status completed, master_pl/slave_pl, completed_at, pl_quelle 'hand'. ended_at (02.12. 12:00 Dubai) steht schon,
--      mt5_baseline.final existiert schon → beides bleibt. Kein Blow (_ap_blow_beim_abhaken nur Challenge/Phasen; Konto ist winning_days).
--   b) _konto_typ: konto_typ steht schon auf winning_days → nichts.
--   c) _buchen (tvv2 = WD_HEDGE_BUCHUNG_ROUTEN): eine wd_hedge-Buchung −92,83 € (_wd_hedge_buchung) auf das Fusion-Konto der ID mit dem Hedge-Login
--      aus mt5_baseline.hedge.hedge_login 488579 → „Fusion Live ECHO“ (84715237…, live, external_id 488579, nicht archiviert; _wd_hedge_konto),
--      occurred_at = heutiges UTC-Datum, notes „Trade #b4815346 WD-Hedge · Chris · Fusion Live ECHO“, auto_generated. Idempotent über den Schlüssel.
--   d) _good_day: Konto winning_days, Tradeify-Schwelle WD_GOOD_DAY_MIN 250 $, 293,72 > 250 → Good Day: plan.winning_day = true (steht schon) und
--      Konto-Update _wd_good_day_konto_upd: das Konto hat goal_wd_korrektur (automatische Zählung) → goal_wd_hand_tage ∪ {CME-Tag des Trade-Endes
--      2026-12-02}, goal_manual_last = Berlin-heute, goal_kind 'winning_days', goal_manual true, goal_target 5 (goal_done_offset bleibt).
--      Nur, wenn goal_manual_last noch nicht heute ist (wie der Code). Der Stand = |Auto-Tage ∪ Hand-Tage| + Korrektur — ein Tag zählt nie doppelt.
--   Keine Balance-Fortschreibung: der Knopf schreibt keine Balance (tv_balance kommt nur aus Lesungen) — tv_balance bleibt 154.165,44 (02.12. 11:15 Dubai).
-- Idempotent: Plan nur aus 'review'; Buchung und Konto-Update nur, wenn der Plan danach completed ist und noch nichts gebucht/gezählt wurde.

begin;

-- a) Plan
update public.trade_plans
   set status = 'completed', master_pl = 293.72, slave_pl = -92.83, pl_quelle = 'hand', completed_at = now()
 where id = 'b4815346-943f-4948-9253-843bb63b8f0b' and status = 'review' and route = 'tvv2';

-- c) Fusion-P&L als wd_hedge buchen (Konto „Fusion Live ECHO“, Login 488579)
insert into public.transactions (user_id, account_id, account_name, account_firm, kind, amount, currency, occurred_at, notes, auto_generated)
select '7b1bc9a3-94d3-4603-a232-c10fc2df3262', a.id, a.name, coalesce(a.firm, 'Fusion Markets'), 'wd_hedge', -92.83, 'EUR',
       (now() at time zone 'UTC')::date, 'Trade #b4815346 WD-Hedge · Chris · ' || a.name, true
  from public.accounts a
 where a.id = '84715237-24f4-49ab-bef2-deb48fda5b5c'
   and exists (select 1 from public.trade_plans p where p.id = 'b4815346-943f-4948-9253-843bb63b8f0b' and p.status = 'completed')
   and not exists (select 1 from public.transactions x where x.kind = 'wd_hedge' and x.auto_generated and x.notes like 'Trade #b4815346 WD-Hedge%');

-- d) Good Day: Winning-Day-Zählung am Konto …2310 (automatische Zählung → CME-Tag 2026-12-02 in goal_wd_hand_tage)
update public.accounts
   set goal_wd_hand_tage = (select coalesce(jsonb_agg(d order by d), '[]'::jsonb)
                              from (select distinct d from (select jsonb_array_elements_text(coalesce(goal_wd_hand_tage, '[]'::jsonb)) d
                                                            union select '2026-12-02') u) x),
       goal_manual_last = (now() at time zone 'Europe/Berlin')::date,
       goal_kind = 'winning_days', goal_manual = true, goal_target = case when coalesce(goal_target, 0) > 0 then goal_target else 5 end
 where id = 'a6b193bb-d177-4010-bf15-ce58b6ada33d'
   and coalesce(left(goal_manual_last::text, 10), '') <> to_char(now() at time zone 'Europe/Berlin', 'YYYY-MM-DD')
   and exists (select 1 from public.trade_plans p where p.id = 'b4815346-943f-4948-9253-843bb63b8f0b' and p.status = 'completed' and p.master_pl = 293.72);

commit;

-- Kontrolle:
-- select status, master_pl, slave_pl, pl_quelle, winning_day, completed_at from public.trade_plans where id = 'b4815346-943f-4948-9253-843bb63b8f0b';
-- select amount, account_name, occurred_at, notes from public.transactions where kind = 'wd_hedge' and notes like 'Trade #b4815346 WD-Hedge%';
-- select goal_wd_hand_tage, goal_manual_last, goal_kind, goal_manual, goal_target, goal_done_offset, goal_wd_korrektur from public.accounts
--  where id = 'a6b193bb-d177-4010-bf15-ce58b6ada33d';
