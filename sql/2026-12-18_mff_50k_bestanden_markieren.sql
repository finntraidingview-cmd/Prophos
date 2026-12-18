-- MFF 50k …4022 und …4020 (ID Finn) von Hand als bestanden markieren (Finn 18.12.2026: „Finn hat MFF acc gepasst, warum werden die nicht angezeigt“).
-- Befund: Beide stehen über dem Regel-Ziel 53.000 $ (53.388,84 / 53.020,26), die Ziel-Wache markierte sie aber nicht, weil ihre
-- 50-%-Consistency-Rechnung ein höheres Ziel ergab (größter Tag ÷ 50 %, auf den Dollar aufgerundet): …4022 Ziel 53.389 (0,16 $ fehlten),
-- …4020 Ziel 53.058 (37,74 $ fehlten). Der Planer legte deshalb für den 18.12. je einen Rest-Trade an; beim Start meldete Tradovate
-- „No active accounts found for this environment“ → Prophos deaktivierte die Konten (05:22 / 06:44 Dubai). MFF führt sie also nicht mehr als Eval.
-- Die Markierung ist jünger als die letzte Balance-Lesung (17.12.) — die Ziel-Wache nimmt sie deshalb nicht zurück (zw_markierung_juenger).
-- Rückbau: update accounts set ziel_erreicht_at = null, ziel_erreicht_bal = null, ziel_usd = null where id in (…);

update public.accounts
   set ziel_erreicht_at = now(), ziel_erreicht_bal = tv_balance, ziel_usd = 53000
 where id in ('41d19467-64d0-4035-993d-d4ecee30eebc', '21b86343-0405-4b9b-98f5-af0951727055')
   and ziel_erreicht_at is null;
