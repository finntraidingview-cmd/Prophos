-- MA1 Konto 3 (Finn 02.12.2026, wie sql/2026-12-02_ma1_marc_apex_0005.sql) — nur Marc · Apex 150k …0002 · HT (accounts 2aa6f1a9-ac0f-43a5-80d9-08e1f15c3a4d).
-- Apex-Dashboard 02.12.: Trader Probation (nur Gewinn nach 18.11. zählt), 1 Payout, Start 161.441,12, 7 Tage (150k: Tag zählt ab 350 $):
--   19.11. +1.466,72 · 20.11. +440,38 · 24.11. +458,38 · 25.11. −3.494,28 · 27.11. +2.366,90 · 30.11. −2.728,10 · 01.12. −2.593,10
--   → 4/5 Tage ≥ 350 $, Balance 157.358,02, kein Netto-Gewinn, nicht auszahlungsbereit.
-- Prophos-Trades ab 19.11. decken sich 1:1 (Pläne d8176b33, 5c43de6c, 20f09747, a54f7c86, 532acdc3, 619994f2, 87c4efcc); Striking (Start 161.441,12,
-- seit 19.11., Payout-Nr. 2, Probation, Schwelle 350 aus striking_regeln.apex.tag_schwelle) rechnet schon dasselbe. Grenze der WD-Zählung ebenfalls
-- 350 $ (app.py WD_GOOD_DAY_MIN apex 150000 über „150k“ im Namen, goal_min_profit leer). Abweichung nur: goal_wd_seit 09.11. → 11./12./17./18.11.
-- vor der Probation mitgezählt = 8/5, „Ziel voll“.
-- Fix: Zyklus-Start der WD-Zählung = Probation-Start wie striking_zyklus_seit (19.11. Dubai) → 19./20./24./27.11. = 4/5. Kein Trade geändert.
-- Alt (Rückweg): goal_wd_seit = '2026-11-09 22:42:40.721345+00'. Idempotent.

update public.accounts
   set goal_wd_seit = '2026-11-19 00:00:00+00'
 where id = '2aa6f1a9-ac0f-43a5-80d9-08e1f15c3a4d'
   and goal_wd_seit = '2026-11-09 22:42:40.721345+00';
