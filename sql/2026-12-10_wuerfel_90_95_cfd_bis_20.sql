-- Finn 10.12.2026: „Erhöhe die Frequenz von den Trades … Prozentsätze einen Tick höher, vielleicht 90 und 95 %“
-- und „Trades bis Dubai-Zeit 20 Uhr starten können“.
--
-- Befund vorher (Nachtlauf 10.12., 247 Kandidaten HT): 107 geplant, 52 Pause-Tag Konto-Würfel (85 %),
-- 22 Pause-Tag Firmen-Würfel (90 %), 39 „PC aus“. Die Würfel kosten also rund 30 % der Kandidaten.
--
-- 1) Konto-Würfel 85 → 90 (alle fünf Planer), Firmen-Würfel je ID 90 → 95. Nur die Standard-Zeilen (gruppe = '').
--    NICHT angefasst (eigene Ansagen): topstep_ein_trade 75, firma:blueguardian / firma:tradeifycfd 55 (Emin 50).
-- 2) CFD-Startende 18:00 → 20:00 Dubai. Futures stehen schon auf start_bis 20:00 (Fenster 02:00–20:00 Dubai).
--
-- Rückbau:
--   update planer_handel_wuerfel set pct = 85 where gruppe = '' and planer in ('challenge_cfd','challenge_futures','funded_cfd','funded_futures','winning_days');
--   update planer_handel_wuerfel set pct = 90 where gruppe = '' and planer = 'firma_je_id';
--   update auto_plan_regeln set zeiten = jsonb_set(zeiten, '{cfd_bis,uhr}', '"18:00"') where id = 1;

update planer_handel_wuerfel set pct = 90, updated_at = now()
 where gruppe = '' and planer in ('challenge_cfd','challenge_futures','funded_cfd','funded_futures','winning_days') and pct = 85;

update planer_handel_wuerfel set pct = 95, updated_at = now()
 where gruppe = '' and planer = 'firma_je_id' and pct = 90;

update auto_plan_regeln set zeiten = jsonb_set(zeiten, '{cfd_bis,uhr}', '"20:00"')
 where id = 1 and zeiten->'cfd_bis'->>'uhr' = '18:00';
