-- JA1 (Finn 02.12.2026, Freigabe: „füge die Trades so, dass alles passt. Auch die Consistency Rule so machen“) — nur Jacob · Apex 100k …0003 · HT
-- (accounts 7e3a65a5-73e5-4286-9458-c5a4cf12a026). Apex-Support (Ticket „Day is missing“): Wegen Thanksgiving wurden Do 26.11. und Fr 27.11.2026
-- zu EINEM Handelstag zusammengelegt (CME-Reporting): Tag 4 = 1.946,72 + 1.840,22 = 3.786,94 $, Consistency 76,16 %, 4/5 Tage.
-- Prophos teilt Tage nach dem CME-Handelstag des Trade-Endes (app.py _cme_handelstag: Chicago-Datum von ended_at + 7 h; sk_tage_je_tag,
-- wd_auto_tage, Frontend skApexRechnung). Es gibt keine „zählt nicht“-Marke und keine Feiertagsregel (HD1 von Finn zurückgestellt) — darum:
--   1) Plan 14ea7e24 (26.11., +1.946,72) Trade-Ende auf 26.11. 17:00 CT (= 23:00 UTC) → CME-Tag 27.11., zusammen mit Plan b738aa7f ein Tag.
--      Alt: ended_at 2026-11-26 12:41:50.514+00 (06:41:50 CT), result_notes null.
--   2) goal_wd_korrektur −1 → 0: die −1 (AX2, 30.11.) glich genau diesen Doppeltag aus — sonst stünde danach 3/5. Alt: −1.
-- Idempotent (WHERE auf den alten Wert). Rückweg: ended_at = '2026-11-26 12:41:50.514+00', result_notes = null, goal_wd_korrektur = -1.

update public.trade_plans
   set ended_at = '2026-11-26 23:00:00.514+00',
       result_notes = 'JA1 02.12.2026: Thanksgiving 26.11. zählt bei Apex zum Handelstag 27.11. (Support) — ended_at von 2026-11-26 12:41:50.514+00 verschoben'
 where id = '14ea7e24-2cdd-4cce-bc1a-24484e5fd888'
   and master_account_id = '7e3a65a5-73e5-4286-9458-c5a4cf12a026'
   and ended_at = '2026-11-26 12:41:50.514+00';

update public.accounts
   set goal_wd_korrektur = 0
 where id = '7e3a65a5-73e5-4286-9458-c5a4cf12a026'
   and goal_wd_korrektur = -1;
