-- MFF-Kaufpreis je Größe (Finn 16.12.2026): auto_plan_regeln.regeln.firmen[myfundedfutures].kauf_eur stand als Zahl 310.
-- _ap_kw_kauf (app.py) liest eine Zahl als Preis der KLEINSTEN Größe (50k) und skaliert sie → 150k = 310 × 3 = 930 € Kaufpreis.
-- Folge: Kontowert MFF 150k …214017 bei +4.509 $ = 1.863 € statt ~620 €, letzter Trade mit 17,8 Lot Fusion-Hedge statt ~6.
-- Finn: „neues Konto ~330 $, ein Trade +4,5K kostet ~330 € Hedge → ~670 €, nicht 1,8K.“ 310 € ist der 150k-Preis, 147 € der 50k-Preis
-- (wie schon je_groesse.50000.kauf_eur) — als Dict je Größe, wie bei den anderen Firmen.
update public.auto_plan_regeln r
set regeln = jsonb_set(r.regeln, '{firmen}', (
  select jsonb_agg(case when f->'namen' ? 'myfundedfutures'
                        then jsonb_set(f, '{kauf_eur}', '{"50000": 147, "150000": 310}'::jsonb)
                        else f end order by i)
  from jsonb_array_elements(r.regeln->'firmen') with ordinality as x(f, i)))
where r.id = 1;
