-- Bulk-Schablone „FTMO 200k Phase 1" (Finn 30.11.2026: „ich brauch eine Vorlage für 200k FTMO, nimm alle Werte
-- von 100k FTMO und verdoppel sie einfach").
-- Kopie von „FTMO 100k Phase 1": alle Geld-Werte × 2 (Größe, Startbalance, Max DD, Daily DD, Verlust/Gewinn je Trade,
-- Kaufpreis). NICHT verdoppelt: goal_target = 4 Handelstage (ein Tage-Ziel, kein Geld-Wert).
-- Idempotent: legt nur an, wenn es die Schablone noch nicht gibt.
insert into public.bulk_vorlagen
  (name, firm, account_type, account_size, starting_balance, max_drawdown, max_daily_drawdown,
   max_loss_per_trade, max_profit_per_trade, purchase_cost, purchase_ccy, wd_farm, goal_kind, goal_target,
   name_template, plattform, muster_titel, muster_praefix, aktiv, sortierung, consistency_pct)
select 'FTMO 200k Phase 1', firm, account_type, account_size * 2, starting_balance * 2, max_drawdown * 2, max_daily_drawdown * 2,
       max_loss_per_trade * 2, max_profit_per_trade * 2, purchase_cost * 2, purchase_ccy, wd_farm, goal_kind, goal_target,
       '200k FTMO {ex}', plattform, muster_titel, muster_praefix, aktiv, sortierung + 1, consistency_pct
from public.bulk_vorlagen
where name = 'FTMO 100k Phase 1'
  and not exists (select 1 from public.bulk_vorlagen where name = 'FTMO 200k Phase 1');
