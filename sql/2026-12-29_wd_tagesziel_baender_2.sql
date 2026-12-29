-- Winning Days: Tagesziel-Bänder der übrigen Firmen breiter (Finn 29.12.2026)
--
-- Fortsetzung von sql/2026-12-29_wd_tagesziel_baender.sql (Tradeify/Topstep/FTMO Futures breiter, Ziel-Variation nur noch
-- im Band): ohne die Stufen über dem Band sähe sonst jeder Winning Day gleich aus (10–20 $ Spanne).
-- Finn: „lucid 280-380$“, „lucid 50k 170-250“, „FundedNext Futures 150k 270-350“, „FundedNext Futures 50k 220-270“,
-- „apex 150k 370-450 (außer es sind eben recovery trades)“, „Tradeify Live 270-333“.
--
--   Lucid               285–300 → 280–380 $      Lucid 50k              170–190 → 170–250 $
--   FundedNext Futures  270–290 → 270–350 $      FundedNext Futures 50k 220–240 → 220–270 $
--   Apex                370–390 → 370–450 $      Tradeify Live          270–290 → 270–333 $
-- „fnfutures“ und „apex“ gelten für alle Größen ohne eigenen Schlüssel (eigene: fnfutures50, apex100 — Apex 100k bleibt 320–330 $).
-- Recoverer (Apex-WD nach Verlusttag) und Tradeify-Ausgleich würfeln nicht aus dem Band — die bleiben unberührt.

update wd_farmer_regeln
   set vorplan = jsonb_set(jsonb_set(jsonb_set(jsonb_set(jsonb_set(jsonb_set(vorplan,
                   '{regeln,fu,lucid}',        '[280, 380]'::jsonb),
                   '{regeln,fu,lucid50}',      '[170, 250]'::jsonb),
                   '{regeln,fu,fnfutures}',    '[270, 350]'::jsonb),
                   '{regeln,fu,fnfutures50}',  '[220, 270]'::jsonb),
                   '{regeln,fu,apex}',         '[370, 450]'::jsonb),
                   '{regeln,fu,tradeifylive}', '[270, 333]'::jsonb),
       updated_at = now();

-- Rückweg:
-- update wd_farmer_regeln
--    set vorplan = jsonb_set(jsonb_set(jsonb_set(jsonb_set(jsonb_set(jsonb_set(vorplan,
--                    '{regeln,fu,lucid}',        '[285, 300]'::jsonb),
--                    '{regeln,fu,lucid50}',      '[170, 190]'::jsonb),
--                    '{regeln,fu,fnfutures}',    '[270, 290]'::jsonb),
--                    '{regeln,fu,fnfutures50}',  '[220, 240]'::jsonb),
--                    '{regeln,fu,apex}',         '[370, 390]'::jsonb),
--                    '{regeln,fu,tradeifylive}', '[270, 290]'::jsonb),
--        updated_at = now();
