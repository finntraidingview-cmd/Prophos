-- Apex Funded Futures: Ziel-Toleranz 10 % statt 1 % (Finn 08.12.2026: „ne mach 10%“) — 100k ab 10.800 $, 150k ab 13.500 $ Gewinn = erreicht → Winning Days.
update funded_plan_regeln r set firmen = (
  select jsonb_agg(case when f->>'name' = 'Apex Trader' then
           jsonb_set(jsonb_set(f, '{je_groesse,100000,ziel_toleranz_pct}', '10'), '{je_groesse,150000,ziel_toleranz_pct}', '10')
         else f end order by i)
  from jsonb_array_elements(r.firmen) with ordinality as t(f, i))
where r.id = 1;
