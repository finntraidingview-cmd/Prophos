-- SA1 (Finn 23.12.2026): Striking zählt ab dem Einschalten je Konto.
-- Mike · FundingPips 50k …1968 · Funded lief seit 09.12. ohne Add-on und kam erst am 23.12. in Striking
-- (7 Gewinntage, 35 % Consistency). Bei der Firma beginnen die Striking-Werte bei 0 — Prophos hätte sonst die
-- Tage vom 16.12. (+2.042 $) und 17.12. (+305 $) als 2/7 und als größten Tag mitgezählt.
-- striking_ab = ab wann Gewinntage / Consistency / Gewinne des Zyklus zählen (app.py fcp_konto_ab).
-- Leer = wie bisher (Anlegetag bzw. Tag nach dem letzten Payout). Die Balance bleibt unberührt.

alter table public.accounts add column if not exists striking_ab timestamptz;

comment on column public.accounts.striking_ab is
  'SA1: Striking (FundingPips Funded CFD) zählt Gewinntage und Consistency erst ab diesem Zeitpunkt; leer = ab Anlegetag / letztem Payout';

-- Mikes Konto: Start jetzt, zurück aus „Waiting for Payout“ (seit 17.12., Ziel war nach der alten Regel erreicht) —
-- mit Striking fehlen erst die 7 Gewinntage.
update public.accounts
   set striking_ab = now(),
       waiting_payout_since = null
 where id = 'da8f04c4-9735-46b0-8545-54eb3f6d14f5'
   and striking is true;
