-- Funded-Planer Futures · MyFundedFutures 50k: Hedge 600 $ = 555 € (Finn 18.12.2026: „600$")
-- Das Feld hedge_eur rechnet in Euro; eingetragen waren 600 (= 600 €). Umgerechnet mit dem Kurs 1,0801 $/€, der an den Konten steht: 600 ÷ 1,0801 = 555 €.
-- Rückbau: denselben Befehl mit 600.
update public.funded_plan_regeln
   set firmen = (select jsonb_agg(case when f->'namen' ? 'myfundedfutures' then jsonb_set(f, '{je_groesse,50000,hedge_eur}', '555'::jsonb) else f end)
                   from jsonb_array_elements(firmen) f),
       updated_at = now()
 where id = 1;
