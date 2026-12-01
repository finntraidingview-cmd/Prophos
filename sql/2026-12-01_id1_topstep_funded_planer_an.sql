-- Topstep im Funded-Planer Futures einschalten (Finn 01.12.2026: „Soll ich Topstep im Funded-Planer jetzt anschalten?“ — „Ja, so umbauen, wie ich es vorher
-- besprochen habe“). Die Werte dazu stehen seit sql/2026-12-01_id1_topstep_ein_big_trade_id_deckel.sql (ein Big Trade, Ziel 13–18k, Deckel je ID 29.000,
-- mindestens +13.000, Hedge 900 € auf 4.500 $), der Code seit 355dd1c4 / .2399. Vorher an = false seit TS2 (11.11.2026).
-- Ab jetzt plant der Funded-Planer jedes Topstep-Funded-Konto (Express, 150k) der Planer-IDs als Nova (tsv2); HT-Pläne bestätigt er selbst (auto_bestaetigen).
-- Idempotent. Rückweg: an wieder false.
update public.funded_plan_regeln r
   set firmen = (
         select jsonb_agg(case when f->'namen' ? 'topstep' and f->>'tp_modus' = 'pump2' then jsonb_set(f, '{an}', 'true'::jsonb) else f end order by ord)
           from jsonb_array_elements(r.firmen) with ordinality x(f, ord)),
       updated_at = now()
 where r.id = 1
   and exists (select 1 from jsonb_array_elements(r.firmen) f where f->'namen' ? 'topstep' and f->>'tp_modus' = 'pump2' and coalesce((f->>'an')::boolean, false) = false);
