-- EP1 1-%-ADD-ON FÜR TRADEIFY CFD (Finn 09.12.2026: „Es gibt ja ein 1-%-Add-on bei FundedNext und FTMO — bitte das gleiche Add-on auch für Tradeify CFD,
-- gleiche Logik wie immer“). app.py FCP_SL_1PCT_FIRMEN nimmt tradeifycfd mit; hier der SL-Bereich für Konten mit Add-on 1 % Rule — wie FundedNext/FTMO 100k
-- [670, 780] $ (unter 1 % = 1.000 $). Der Deckel max_risiko_trade (1 % der Kontogröße, gesetzt beim Klick auf den Chip) gilt zusätzlich wie überall.
-- Rückbau: je_groesse.100000 - 'sl_1pct' bei tradeifycfd.
update public.funded_cfd_plan_regeln r
   set firmen = (select jsonb_agg(case when f->'namen'->>0 = 'tradeifycfd'
                                       then jsonb_set(f, '{je_groesse,100000,sl_1pct}', '[670, 780]'::jsonb)
                                       else f end order by o)
                   from jsonb_array_elements(r.firmen) with ordinality as x(f, o))
 where r.id = 1;
