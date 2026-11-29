-- AX2 — Apex 100k …0003 (ID Jacob, HT, Konto 7e3a65a5): Winning Days in Prophos auf den Apex-Stand 4/5 (Finn 30.11.2026: „Pass Jacobs
-- Apex-Account so an, dass es in Prophos passt, aber deaktivier ihn, solange wir auf die Antwort vom Support warten.“ — deaktiviert hat der
-- Master schon: sql/2026-11-30_jacob_apex_0003_pause.sql, auto_planer = false).
--
-- BEFUND (nur gelesen, 30.11.2026):
--   · Apex-Dashboard: 4/5 Tage — Day 4 = +3.786,94 = Trade 26.11. (+1.946,72, 03:23–06:41 CT) + Trade 26./27.11. (+1.840,22, Ende 27.11. 08:26 CT);
--     laut CME „2026 Thanksgiving Day Notes“ gehört alles nach dem Pre-Open am Mi 25.11. zum Trade-Datum Fr 27.11. (Befund HD1, 28.11.2026).
--   · Prophos zählt WD-Konten im Automatik-Modus als |Auto-Tage ∪ Hand-Tage| + goal_wd_korrektur (app.py wd_auto_stand / wd_gezaehlte_tage,
--     prophos.html zielWdAuto). Die Auto-Tage kommen aus den Trades je CME-Tag (_cme_handelstag / tvV2Handelstag, kennen den Feiertag nicht)
--     → 23., 24., 25., 26., 27. = 5. Dass der 26. am 28.11. aus goal_wd_hand_tage entfernt wurde, ändert daran nichts: der Tag kommt aus dem Trade.
--   · Kleinste Daten-Änderung: goal_wd_korrektur = −1 → 5 − 1 = 4/5. Keine Trade-Daten werden angefasst.
--
-- WIRKT AUF (alle lesen wd_auto_stand bzw. zielWdAuto): Radar/Konto-Kachel „Winning Days 4/5“, Accounts-Zeile WD-Punkte, Account-Detail
--   Zyklus-Kopf „4/5 WD“, Funded-Planer/Railway-Stand (wd_stand), Admin-Konten-Liste.
-- WIRKT NICHT AUF die Striking-Rechnung (Konto hat striking_zyklus_start → Kasse → Payouts und Accounts-Zeile „Striking n/5 Tage“,
--   skApexRechnung): die zählt Tage ≥ 300 $ direkt aus den Trades je CME-Tag und zeigt weiter 5/5, höchster Tag 1.946,72 $, Consistency 39 %
--   statt Apex 76,16 %. Das ändert nur Code (Feiertags-Regel HD1, Finns Entscheidung) — keine ehrliche Daten-Änderung möglich.
-- Account-Detail, Spalte „Tag n/m“ je Trade: mit Korrektur −1 rechnet sie n = Position − 1 (23. und 24. stehen dann beide auf „1/5“, 26. „3/5“,
--   27. „4/5“). Nur diese Spalte; der Zyklus-Kopf zeigt 4/5.
--
-- LÖST SICH SELBST: Beim nächsten Payout-Antrag setzt Prophos goal_wd_korrektur wieder auf 0 (zielPayoutReset). Sagt Apex den 26.11. doch
-- als eigenen Tag zu → Rückweg: goal_wd_korrektur = 0 (dann 5/5).
--
-- Idempotent und eng: nur dieses Konto, nur im laufenden Zyklus (goal_wd_seit unverändert seit dem Payout vom 20.11.), nur wenn die Korrektur
-- noch nicht gesetzt ist. Prüfer-Pflicht (Zähl-Daten).

update public.accounts
   set goal_wd_korrektur = -1
 where id = '7e3a65a5-73e5-4286-9458-c5a4cf12a026'
   and goal_wd_seit = '2026-11-19T22:54:01.979224+00:00'
   and coalesce(goal_wd_korrektur, 0) = 0;

-- Kontrolle: goal_wd_korrektur = -1, goal_wd_hand_tage {2026-11-23,2026-11-24,2026-11-25,2026-11-27}, auto_planer false
-- select goal_wd_korrektur, goal_wd_hand_tage, auto_planer from public.accounts where id = '7e3a65a5-73e5-4286-9458-c5a4cf12a026';
