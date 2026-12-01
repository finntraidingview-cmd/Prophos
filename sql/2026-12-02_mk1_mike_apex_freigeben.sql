-- MK1 (Finn 02.12.2026 auf „So lassen oder freigeben?“ zu Mikes Apex-PA-Konten: „freigeben“). Anlass NL2: Mike · Apex PA 100k …0006 (Funded),
-- …0002 und …0004 (Winning Days) tauchten seit 19.11. in keinem Planer-Lauf auf — Apex-Funded war für Mike aus (AP4: an_ids nur Marco + Chris),
-- WD-Haken (wd_farm) aus.
--
-- Weg je Konto (verglichen mit Marco/Chris = Funded-Planer über an_ids und Marc/Jacob = Striking nach Payout/Trader Probation):
--   …0006 (88df28b8, Funded): kein Payout, Zyklus 1 vor dem ersten Payout → wie Marco/Chris: Mike in funded_plan_regeln.firmen[Apex].an_ids.
--     Betrifft nur dieses Konto (der Funded-Planer liest nur account_type funded; Mikes übrige Apex-Funded sind archiviert).
--     Balance 99.967,60 (Lesung 19.11. 04:31, nach dem letzten Trade 04:30), Liq 97.000 (Peak 100.000 − 3.000) → Abstand ≈ 2.968 $.
--   …0004 (bc198b23, WD): kein Payout, Ziel Zyklus 1 am 17.11. erreicht, WD-Phase → wie Marcos Apex-WD …0004: wd_farm = true (WD-Farmer).
--     Balance 112.332,98 (Lesung 19.11. 16:27, nach dem letzten Trade 16:26), Liq fest 100.100 → Abstand ≈ 12.233 $.
--   …0002 (2bb11a51, WD): NICHT freigegeben — zwei Payouts (08.11., 22.11. erhalten), Balance zuletzt 19.11. VOR dem zweiten Payout gelesen →
--     Stand und Zyklus-Start (Striking/Probation wie Marc/Jacob) unklar. Erst Balance lesen + Weg entscheiden.
-- Keine Regel-Werte, keine anderen IDs.
--
-- ALTE WERTE (Rückweg):
--   funded_plan_regeln.firmen[Apex Trader].an_ids = ["1c96cf0f-5aa6-46c6-8073-617e083e4378" (Marco), "7b1bc9a3-94d3-4603-a232-c10fc2df3262" (Chris)]
--   accounts bc198b23-fcda-4ca0-9aaa-c3dbbcedc03b .wd_farm = false
-- Zurück:
--   update public.funded_plan_regeln set firmen = (select jsonb_agg(case when f->>'name' = 'Apex Trader'
--     then jsonb_set(f, '{an_ids}', (f->'an_ids') - '32b854d1-866f-4e7e-ba0b-9bf63df2d993') else f end order by o) from jsonb_array_elements(firmen) with ordinality x(f, o)) where id = 1;
--   update public.accounts set wd_farm = false where id = 'bc198b23-fcda-4ca0-9aaa-c3dbbcedc03b';

-- 1) Mike (32b854d1) in an_ids der Apex-Regel des Funded-Planers — idempotent (nur, wenn noch nicht drin), Reihenfolge der Firmen bleibt
update public.funded_plan_regeln
   set firmen = (select jsonb_agg(case when f->>'name' = 'Apex Trader' and not coalesce(f->'an_ids', '[]'::jsonb) ? '32b854d1-866f-4e7e-ba0b-9bf63df2d993'
                                       then jsonb_set(f, '{an_ids}', coalesce(f->'an_ids', '[]'::jsonb) || '["32b854d1-866f-4e7e-ba0b-9bf63df2d993"]'::jsonb)
                                       else f end order by o)
                   from jsonb_array_elements(firmen) with ordinality x(f, o)),
       updated_at = now()
 where id = 1
   and exists (select 1 from jsonb_array_elements(firmen) f where f->>'name' = 'Apex Trader'
               and not coalesce(f->'an_ids', '[]'::jsonb) ? '32b854d1-866f-4e7e-ba0b-9bf63df2d993');

-- 2) Mike · Apex PA 100k …0004 (WD) in den WD-Farmer — idempotent
update public.accounts set wd_farm = true
 where id = 'bc198b23-fcda-4ca0-9aaa-c3dbbcedc03b' and wd_farm is distinct from true;

-- Prüfen:
--   select f->'an_ids' from public.funded_plan_regeln, jsonb_array_elements(firmen) f where id = 1 and f->>'name' = 'Apex Trader';   -- 3 IDs
--   select external_id, wd_farm from public.accounts where id in ('bc198b23-fcda-4ca0-9aaa-c3dbbcedc03b','2bb11a51-e488-47a7-816d-acd026590388');
