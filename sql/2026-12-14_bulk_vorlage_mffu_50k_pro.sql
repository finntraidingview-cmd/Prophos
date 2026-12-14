-- Neue Schablone „MyFundedFutures 50k Pro“ (Finn 14.12.2026: „wir müssen kurz neue schablone hinzufügen 50k Pro acc Myfundedfuture …
-- 50% consi rule. kosten sind 159$“, Screenshot Evaluation Rules: Profit Target 3K, Max Drawdown 2K).
-- Gleiches Muster wie „MyFundedFutures 150k Pro“ (id c12b963d): Challenge, Tradovate, Präfix MFFUEV, Name „<Größe> {ex} → Challenge“,
-- Daily/Max Loss je Trade = Max Drawdown (MFFU Pro hat kein Tageslimit), Max Profit je Trade = halbes Ziel (Consistency 50 %: 1.500 von 3.000).
-- purchase_cost zählt seit 06.12.2026 in $ (purchase_ccy trägt bei allen Schablonen noch das alte Etikett EUR, eur_usd_kurs wie die anderen).
-- Der Challenge-Planer plant MFFU bisher nur für 150k (auto_plan_regeln firmen 'myfundedfutures' groessen [150000]) — das bleibt hier unberührt.
-- Idempotent (nur, wenn es den Namen noch nicht gibt). Rückweg: delete from public.bulk_vorlagen where name = 'MyFundedFutures 50k Pro';
insert into public.bulk_vorlagen
  (firm, name, aktiv, wd_farm, plattform, sortierung, erst_morgen, account_size, account_type, eur_usd_kurs, max_drawdown, purchase_ccy,
   name_template, purchase_cost, muster_praefix, consistency_pct, starting_balance, max_daily_drawdown, max_loss_per_trade, max_profit_per_trade)
select 'MyFundedFutures', 'MyFundedFutures 50k Pro', true, false, 'Tradovate', 46, false, 50000, 'challenge', 1.0801, 2000, 'EUR',
       '50k {ex} → Challenge', 159, 'MFFUEV', 50, 50000, 2000, 2000, 1500
where not exists (select 1 from public.bulk_vorlagen where name = 'MyFundedFutures 50k Pro');
