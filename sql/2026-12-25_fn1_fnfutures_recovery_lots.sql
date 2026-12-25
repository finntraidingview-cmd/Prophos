-- FN1 (Finn 25.12.2026): FundedNext Futures bekommt die normalen Recovery-Trades (Mindest-Gewinn je Zyklus 500 $, in jedem Zyklus) — Anlass Julian
-- FundedNext Futures 50k …42808, Zyklus 2 bei −1.949,08 $, gebraucht +2.449 $. Der Weg (app.py tradeify_zyklus_konto, Schlüssel fnfutures) liest die Menge
-- des Recovery-Trades aus recovery_lots[firma]; ohne Eintrag liefe er mit der Farmer-Spanne (2–3 MNQ) statt der Staffel vom 11.11.2026.
-- Gleiche Staffel wie Tradeify/Lucid/Apex: < 500 $ → 3 MNQ · 500 bis < 1.000 $ → 4 MNQ · 1.000 bis 2.000 $ → 7 MNQ · über 2.000 $ → 1 NQ.
-- max_mnq: FundedNext Futures steht nicht in firm_rules.json — 20 MNQ = die 2 NQ, die der Pump am 50k schon fährt (02.12.2026); die Staffel braucht höchstens 10.
-- Nur der Schlüssel fnfutures kommt dazu, die anderen Firmen bleiben unberührt.

update public.wd_farmer_regeln
   set recovery_lots = coalesce(recovery_lots, '{}'::jsonb) || jsonb_build_object(
         'fnfutures', jsonb_build_object('an', true,
                                         'stufen', jsonb_build_array(
                                           jsonb_build_object('ab', 0,    'ab_inkl', true,  'kt', 3, 'instr', 'mnq'),
                                           jsonb_build_object('ab', 500,  'ab_inkl', true,  'kt', 4, 'instr', 'mnq'),
                                           jsonb_build_object('ab', 1000, 'ab_inkl', true,  'kt', 7, 'instr', 'mnq'),
                                           jsonb_build_object('ab', 2000, 'ab_inkl', false, 'kt', 1, 'instr', 'nq')),
                                         'max_mnq', jsonb_build_object('50000', 20, '100000', 20, '150000', 20))),
       updated_at = now()
 where id = 1;
