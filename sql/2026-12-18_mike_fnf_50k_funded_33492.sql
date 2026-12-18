-- Mike · FundedNext Futures 50k Funded …3492 anlegen (Finn 18.12.2026)
-- Finn: „Mike hat den geschenkt bekommen, FundedNext Futures 50k Funded, ganz normale Regeln wie immer. FNFTFAMIKELILLIG33492".
-- Werte wie Mikes heute von Hand angelegtes Schwester-Konto 50k FNFTFAMIKELILLIG62123 → Funded (53b822d8…): Kaufpreis 0 (geschenkt), Max DD 1.500,
-- Auto-Planer an, Kapitel 2. Name nach der Namensregel „<Größe> <External ID> → <Phase>". Idempotent über die External ID.
-- Rückbau: delete from public.accounts where external_id = 'FNFTFAMIKELILLIG33492' and user_id = '32b854d1-866f-4e7e-ba0b-9bf63df2d993';
insert into public.accounts (id, user_id, firm, name, external_id, account_type, currency, balance, purchase_cost, max_drawdown, max_daily_drawdown,
                             max_loss_per_trade, max_profit_per_trade, auto_planer, wd_farm, kapitel_id)
select gen_random_uuid(), v.user_id, v.firm, '50k FNFTFAMIKELILLIG33492 → Funded', 'FNFTFAMIKELILLIG33492', v.account_type, v.currency, 0, 0, v.max_drawdown,
       v.max_daily_drawdown, v.max_loss_per_trade, v.max_profit_per_trade, v.auto_planer, v.wd_farm, v.kapitel_id
  from public.accounts v
 where v.id = '53b822d8-e805-4d11-82f6-9c1e9dfef5a3'
   and not exists (select 1 from public.accounts x where x.external_id = 'FNFTFAMIKELILLIG33492');
