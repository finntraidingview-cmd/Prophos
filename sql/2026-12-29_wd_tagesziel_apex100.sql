-- Winning Days: Apex-100k-Tagesziel 320–330 → 320–400 $ (Finn 29.12.2026: „320–400 $“)
--
-- Letztes schmales Band nach sql/2026-12-29_wd_tagesziel_baender.sql + _2.sql (Ziel-Variation nur noch im Band, dafür
-- die Bänder je Firma breiter). Recoverer (Apex-WD nach Verlusttag) würfelt nicht aus dem Band — bleibt unberührt.

update wd_farmer_regeln
   set vorplan = jsonb_set(vorplan, '{regeln,fu,apex100}', '[320, 400]'::jsonb),
       updated_at = now();

-- Rückweg:
-- update wd_farmer_regeln set vorplan = jsonb_set(vorplan, '{regeln,fu,apex100}', '[320, 330]'::jsonb), updated_at = now();
