-- Blue Guardian Nano Funded: Consistency gegen den NETTO-Profit (Finn 18.12.2026)
--
-- Anlass: Artur · Blue Guardian 100k …9110 (Nano Funded, Emin-Gruppe). Dashboard der Firma: „Consistency 100 % — make 2,029.42 more to get
-- back within 50 % range". Rechnung der Firma: größter Tag 1.517,76 ÷ Netto-Profit 1.006,10 = 151 % (gedeckelt 100 %); nötig 1.517,76 ÷ 0,5 =
-- 3.035,52 → es fehlen 2.029,42 $. Prophos rechnete bisher gegen die Summe der Gewinn-Tage (3.807,89 $ → 39,9 % = „erfüllt") und stellte das
-- Konto am 07.12. auf Waiting for Payout, obwohl die Firma keinen Payout zulässt.
--
-- Fix (nur Einstellung, kein Code): flex.consistency_basis = "netto" an der Nano-Variante. Der Funded-CFD-Planer rechnet damit wie bei
-- FundedNext On Demand (app.py fcp_tw_netto / fcp_od_ende_min / fcp_cons_finn):
--   · Ziel bleibt wie bisher (800–1.200 $ je Zyklus).
--   · Tages-Deckel = 50 % × Ziel × 0,95 → bei 1.000 $ Ziel höchstens 475 $ je Tag (Finn: „dass die Tage nur noch 500 sind").
--   · Ist der größte Tag schon zu groß, wird das Ende auf größter Tag ÷ 50 % (+1 $) angehoben; fertig (Waiting) erst, wenn Netto-Profit ≥ Ziel
--     UND größter Tag ≤ 50 % des Netto-Profits.
-- Standard-Variante (Max DD 8.000) unverändert — sie hat keine Consistency. Emins Gruppe hat für Blue Guardian keine eigene Abweichung
-- (auto_plan_gruppe.funded_regeln.cfd.firmen = nur tradeifycfd), die Standard-Zeile gilt also für beide Unternehmen.
--
-- Rückbau: update public.funded_cfd_plan_regeln set firmen = (select jsonb_agg(case when f->'namen' ? 'blueguardian' then f #- '{flex,consistency_basis}' else f end) from jsonb_array_elements(firmen) f) where id = 1;

update public.funded_cfd_plan_regeln
   set firmen = (select jsonb_agg(case when f->'namen' ? 'blueguardian' and f ? 'flex'
                                       then jsonb_set(f, '{flex,consistency_basis}', '"netto"'::jsonb) else f end)
                   from jsonb_array_elements(firmen) f),
       updated_at = now()
 where id = 1;

-- Artur …9110 zurück in die Planung: Waiting for Payout stand seit 07.12. zu Unrecht (Consistency der Firma nicht erfüllt, es fehlen 2.029,42 $).
update public.accounts
   set waiting_payout_since = null
 where id = 'b2233c39-9076-4045-83de-d20034db8b72'
   and account_type = 'funded_cfd'
   and waiting_payout_since is not null;
