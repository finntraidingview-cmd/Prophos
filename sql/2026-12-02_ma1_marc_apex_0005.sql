-- MA1 (Finn 02.12.2026: „die Trades, die gezählt wurden, reinpacken und die anderen eben nicht … auch die Winning Days … erst dann [Payout]
-- anfragen, wenn es auch in Apex möglich ist“) — nur Marc · Apex 100k …0005 · HT (accounts 6f7f4acd-3d1b-41f3-bf3b-c9f234889f35).
-- Apex-Dashboard 02.12.: letzter Payout 10.11., Trader Probation (nur Gewinn nach 18.11. zählt), Start 112.344,96, 6 Tage:
--   20.11. +418,38 · 24.11. +423,38 · 25.11. −2.120,62 · 27.11. −2.848,10 · 30.11. +2.151,90 · 01.12. +2.291,90 → 4/5 Tage ≥ 300 $,
--   Balance 112.661,80, Consistency 723,36 %, Ineligible.
-- Prophos-Trades ab 19.11. decken sich 1:1 (Pläne 1e4b8616, bbc2633d, 616f29eb, 0e4b1316, 453546ee, 11324b80); Striking (striking_zyklus_start
-- 112.344,96, seit 19.11., Probation) rechnet schon dasselbe. Abweichung nur in der WD-Zählung (wd_auto_stand): Zyklus ab goal_wd_seit 09.11.
-- → 9 Tage (10./11./16./17./18.11. vor der Probation mitgezählt) = 9/5, „Ziel voll“ in Kasse → Payouts.
-- Fix: Zyklus-Start der WD-Zählung = Probation-Start wie striking_zyklus_seit (19.11. Dubai). Hand-Tage vor dem Zyklus zählen dann nicht
-- (wd_gezaehlte_tage) → 20./24./30.11. + 01.12. = 4/5. Kein Trade geändert.
-- Alt (Rückweg): goal_wd_seit = '2026-11-09 22:42:36.596939+00'. Idempotent.

update public.accounts
   set goal_wd_seit = '2026-11-19 00:00:00+00'
 where id = '6f7f4acd-3d1b-41f3-bf3b-c9f234889f35'
   and goal_wd_seit = '2026-11-09 22:42:36.596939+00';
