-- Chris · FundingPips 50k …9091 (21099091, Phase 2) ist ein Flex-Konto mit Phasen-Ziel 8 % (Finn 30.11.2026: „Der Account ist auch ein
-- Flex-Account, also der ist noch nicht gepasst" — wie Mike …5253, sql/2026-11-03_mike_5253_ziel_zurueck.sql). Flex erkennt der Planer
-- schon am Max Drawdown (6.000 = 12 %), der Flex-50k-Block rechnet Phase 2 aber mit 5 % → Ziel 52.500, die Ziel-Wache hat das Konto am
-- 23.11. bei 52.538,68 als erreicht markiert → „Review". Richtig: 50.000 × 1,08 = 54.000.
-- Konto-Wert ziel_pct_konto geht vor allen Firmen-/Größen-/Flex-Regeln (Fix Z1, 03.11.). ziel_erreicht_at = null holt das Konto aus
-- „Review" zurück, der Auto-Planer plant den Rest. Name bleibt unverändert (Kontoname ist Schlüssel für Echo-Pläne).
update public.accounts
   set ziel_pct_konto = '{"phase2": 8}'::jsonb, ziel_usd = 54000,
       ziel_erreicht_at = null, ziel_erreicht_bal = null, updated_at = now()
 where id = 'fcd66841-295f-4f78-8b17-8017b44ea611'
   and account_type = 'phase2'
   and ziel_pct_konto is null;
