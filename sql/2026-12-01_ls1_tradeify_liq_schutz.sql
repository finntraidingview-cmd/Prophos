-- LS1 Liq-Schutz für Tradeify-Winning-Days (Finn 01.12.2026: „bei Tradeify einbauen, dass Funded Accounts nicht mehr geblowt werden können“ — im Live-Programm
-- wird jedes Konto, das schon einen Payout hatte, zu einem eigenen Live-Konto; „ein Account, der mehr als 7,5k hat, nimmt keinen Stop Loss … aber wenn ein Account
-- schon einen Payout hatte, dann immer ein Stop Loss … 7,5k oder weniger: Stop Loss so, dass er sich [200 bis 500 $ vor Blow] einpendelt … auf allen
-- Winning-Day-Konten“).
--
-- wd_farmer_regeln.sl_wuerfel.liq_schutz.tradeify = { vor_liq: [200, 500], ohne_ab_plus: 7500 }   (app.py wd_sl_schutz, Schlüssel wie fdp_wd_schluessel)
--   · Konto mit ≥ 1 Payout                      → immer SL
--   · ohne Payout und Plus über Kontogröße > 7.500 $ → ohne SL
--   · sonst                                      → SL
--   SL = Abstand zur Liquidation (Tradeify WD: Kontogröße + 100 $, liq_regeln id 7) − Zufall 200–500 $ → Balance landet im Verlustfall 200–500 $ über der Liq.
-- Ersetzt für Tradeify den Zufalls-SL (50 % ohne SL) und gilt auch für Tradeify-Ausgleich-WDs. Tradeify CFD ist nicht betroffen (Schlüssel „sonst“).
-- ERST NACH dem Code einspielen (alter Code kennt den Schlüssel nicht und würfelt weiter). Idempotent; ein von Hand geänderter Eintrag bleibt.
-- Rückweg: update public.wd_farmer_regeln set sl_wuerfel = sl_wuerfel #- '{liq_schutz,tradeify}' where id = 1;
update public.wd_farmer_regeln
   set sl_wuerfel = jsonb_set(sl_wuerfel, '{liq_schutz}',
                              coalesce(sl_wuerfel->'liq_schutz', '{}'::jsonb) || '{"tradeify": {"vor_liq": [200, 500], "ohne_ab_plus": 7500}}'::jsonb),
       updated_at = now()
 where id = 1 and jsonb_typeof(sl_wuerfel) = 'object' and not coalesce(sl_wuerfel->'liq_schutz', '{}'::jsonb) ? 'tradeify';

-- Kontrolle:  select sl_wuerfel->'liq_schutz' from public.wd_farmer_regeln where id = 1;
