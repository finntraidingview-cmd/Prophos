-- WV1 VARIATION IM WD-WÜRFEL (Finn 27.12.2026: „ich will in den WD-Planer jetzt auch ein paar Variablen reinschmeißen“).
-- Eigene Spalte wie sl_wuerfel: wdHedgeSpeichern baut vorplan neu und ließe fremde Schlüssel fallen.
-- Gelesen vom Tab (prophos.html wdVariationLesen, ab .2557). Spalte null / an=false / Anteile ≠ 100 → Würfel wie bisher.
--   ziel:    Stufen nach Anteil (%). Stufe 1 (bis 1) = das Band der Firma aus vorplan.regeln.fu — die Untergrenze bleibt, nie darunter.
--            Jede weitere Stufe liegt zwischen dem Ende der vorigen und „bis“ × Band-Obergrenze.
--   kt:      Versatz auf die Stückzahl aus vorplan.regeln.kt, nach Anteil (%), nie unter 1.
--   pkt_max: TP-Abstand höchstens so viele Punkte — sonst mehr Kontrakte, bis er passt.
alter table public.wd_farmer_regeln add column if not exists variation jsonb;

update public.wd_farmer_regeln
   set variation = jsonb_build_object(
         'an', true,
         'ziel', jsonb_build_array(jsonb_build_object('anteil', 75, 'bis', 1),
                                   jsonb_build_object('anteil', 20, 'bis', 1.4),
                                   jsonb_build_object('anteil', 5,  'bis', 1.8)),
         'kt',   jsonb_build_array(jsonb_build_object('anteil', 70, 'plus', 0),
                                   jsonb_build_object('anteil', 15, 'plus', 1),
                                   jsonb_build_object('anteil', 5,  'plus', 2),
                                   jsonb_build_object('anteil', 10, 'plus', -1)),
         'pkt_max', 110),
       updated_at = now()
 where id = 1;

-- RÜCKWEG (Würfel wieder wie vorher): update public.wd_farmer_regeln set variation = null where id = 1;
