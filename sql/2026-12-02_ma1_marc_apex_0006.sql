-- MA1 Konto 2 (Finn 02.12.2026, wie sql/2026-12-02_ma1_marc_apex_0005.sql) — nur Marc · Apex 100k …0006 · HT (accounts 171fd292-de0a-4daf-93b6-8289069178eb).
-- Apex-Dashboard 02.12.: Trader Probation (nur Gewinn nach 18.11. zählt), 0 Payouts, Start 112.288,54, 6 Tage:
--   19.11. +360,84 · 20.11. +379,38 · 23.11. +2.210,88 · 24.11. −2.811,12 · 25.11. −2.198,78 · 01.12. −2.776,28 → 3/5 Tage ≥ 300 $,
--   Balance 107.453,46, kein Netto-Gewinn, nicht auszahlungsbereit.
-- Prophos-Trades ab 19.11. decken sich 1:1 (Pläne a846ed6e, e6e6a38f, de797a50, 754a74f3, 4f2db1c1, eea86b8d); Striking (Start 112.288,54,
-- seit 19.11., Payout-Nr. 1, Probation) rechnet schon dasselbe. Abweichung nur in der WD-Zählung: goal_wd_seit leer → Zyklus ab Konto-Anlage
-- → 09./11./17./18.11. (Funded-Planer + Farmer vor der Probation) mitgezählt = 7/5, „Ziel voll“.
-- Fix: Zyklus-Start der WD-Zählung = Probation-Start wie striking_zyklus_seit (19.11. Dubai) → 19./20./23.11. = 3/5. Kein Trade geändert.
-- Alt (Rückweg): goal_wd_seit = null. Idempotent.

update public.accounts
   set goal_wd_seit = '2026-11-19 00:00:00+00'
 where id = '171fd292-de0a-4daf-93b6-8289069178eb'
   and goal_wd_seit is null;
