-- Funded-Planer (Futures): MyFundedFutures 50k als neue Firma (Finn 18.12.2026)
--
-- Anlass: die ID „Finn" hat ihr erstes MFF-50k-Funded (…4024); der Funded-Planer kannte MyFundedFutures bisher gar nicht.
-- Finns Werte: „wir hedgen 600 gegen auf die 2K Max Drawdown … 2 NQ … pumpen den Account auf 7.500 bis 10.000 hoch … es wird ein Trade
-- gemacht: entweder blow oder hochgepumpt … zu 50 % gar kein SL, zu 50 % SL auf 2.000 bis 2.100 … Daily Loss gibt's nicht, Consistency
-- gibt's auch nicht … NQ wird ausschließlich gehandelt."
--
-- Umsetzung wie FundedNext Futures 50k (Ein-Trade-Weg: tp_modus pump2 mit pump2_pct 0 → ein Trade bis zum Ziel, fdp_pump_trade1):
--   dd 2.000 · ziel_gewinn 7.500–10.000 · ein_kontrakte 2 NQ (100 %) · ein_sl 2.000–2.100 bei 50 %, 50 % ohne SL (sl_kein_pct 50,
--   sl_hinter_liq: der SL liegt hinter der Liquidation) · Hedge 600 auf 2.000 $ Abstand · kein daily_usd · keine consistency_pct.
--   Fenster 03:00–16:00 Dubai und 10 % Ziel-Toleranz wie die anderen 50k-Firmen.
-- hedge_eur: Finn nannte „$600"; das Feld rechnet in € — eingetragen ist 600.
--
-- NICHT in dieser Zeile (kein Feld dafür im Funded-Planer Futures): Payout-Regel von MFF — ab dem Tag des ersten Trades 14 Tage Countdown,
-- danach 100 % abhebbar, 80 % Split. Steht hier nur als Notiz.
--
-- Rückbau: update public.funded_plan_regeln set firmen = (select jsonb_agg(f) from jsonb_array_elements(firmen) f where not (f->'namen' ? 'myfundedfutures')) where id = 1;

update public.funded_plan_regeln
   set firmen = firmen || jsonb_build_array(jsonb_build_object(
         'an', true, 'name', 'MyFundedFutures', 'namen', jsonb_build_array('myfundedfutures'), 'symbol', 'NQ', 'lock_usd', 100, 'tp_modus', 'pump2',
         'je_groesse', jsonb_build_object('50000', jsonb_build_object(
             'an', true, 'dd', 2000, 'ein_sl', jsonb_build_array(2000, 2100), 'ein_kontrakte', jsonb_build_object('2', 1),
             't1_von', '03:00', 't1_bis', '16:00', 'hedge_eur', 600, 'hedge_auf_usd', 2000, 'pump2_pct', 0, 'sl_kein_pct', 50,
             'sl_hinter_liq', true, 'ziel_gewinn', jsonb_build_array(7500, 10000), 'ziel_toleranz_pct', 10)))),
       updated_at = now()
 where id = 1
   and not exists (select 1 from jsonb_array_elements(firmen) f where f->'namen' ? 'myfundedfutures');
