-- Winning Days: Tagesziel-Bänder breiter, hohe Tage (400/500 $) weg (Finn 29.12.2026)
--
-- Anlass: Carsten 29.12. — Tradeify-WDs mit 472 $ und 538 $ Ziel (Band war 285–300 $, die Variation WV1 vom 27.12. erlaubte
-- 20 % bis ×1,4 und 5 % bis ×1,8, dazu 15 % freier Wurf bis ×1,8). Finn: „einfach das Tagesziel von 280 auf 380 erhöhen.
-- Fertig, mehr nicht. Dass man so hohe Tage wie 400, 500 kriegt, einfach wegmachen.“ Danach: „bei Topstep 165–220 $“,
-- „FTMO Futures 220–300 $“.
--
-- 1) Bänder:  Tradeify 285–300 → 280–380 $ · Topstep 160–165 → 165–220 $ · FTMO Futures 220–240 → 220–300 $
--    (WD-Linien 250 / 150 / 200 $ bleiben darunter). Alle anderen Firmen unverändert.
-- 2) Ziel-Variation: nur noch Stufe 1 (= das Band der Firma). Der freie Wurf zieht damit ebenfalls nur im Band
--    (wdVarZiel: Obergrenze × letzte Stufe = × 1). Gilt für ALLE Firmen — die Variation hat keine Werte je Firma.
--    Stückzahl-Variation (kt), pkt_max und frei_pct bleiben unverändert.
-- Schon gewürfelte Ziele über dem Band ohne Plan werden beim nächsten Abgleich neu gewürfelt (tpOk in wdKontoWuerfel);
-- laufende Pläne bleiben, wie sie sind.

update wd_farmer_regeln
   set vorplan   = jsonb_set(jsonb_set(jsonb_set(vorplan,
                     '{regeln,fu,tradeify}',    '[280, 380]'::jsonb),
                     '{regeln,fu,topstep}',     '[165, 220]'::jsonb),
                     '{regeln,fu,ftmofutures}', '[220, 300]'::jsonb),
       variation = jsonb_set(variation, '{ziel}', '[{"bis": 1, "anteil": 100}]'::jsonb),
       updated_at = now();

-- Rückweg (Stand vor dem 29.12.2026):
-- update wd_farmer_regeln
--    set vorplan   = jsonb_set(jsonb_set(jsonb_set(vorplan,
--                      '{regeln,fu,tradeify}',    '[285, 300]'::jsonb),
--                      '{regeln,fu,topstep}',     '[160, 165]'::jsonb),
--                      '{regeln,fu,ftmofutures}', '[220, 240]'::jsonb),
--        variation = jsonb_set(variation, '{ziel}', '[{"bis": 1, "anteil": 75}, {"bis": 1.4, "anteil": 20}, {"bis": 1.8, "anteil": 5}]'::jsonb),
--        updated_at = now();
