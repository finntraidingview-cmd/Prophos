-- 15.12.2026 (Finn: „kannst du 50 Standard-Schablone hinzufügen“): FundingPips 50k Phase 1 Standard (10 % Max-DD), Werte wie die 100k-Schablone
-- halbiert. Kaufpreis = Planer-Wert kauf_eur 50000 (240 €) — bei Abweichung zum echten Preis in der Schablone korrigieren.
insert into bulk_vorlagen (firm, name, aktiv, wd_farm, plattform, sortierung, erst_morgen, account_size, account_type, eur_usd_kurs,
  max_drawdown, purchase_ccy, name_template, purchase_cost, starting_balance, max_profit_per_trade)
select 'FundingPips', 'FundingPips 50k Phase 1', true, false, 'MT5', 41, false, 50000, 'phase1', 1.0801,
  5000, 'EUR', '50k Funding Pips {ex}', 240, 50000, 3000
where not exists (select 1 from bulk_vorlagen where name = 'FundingPips 50k Phase 1');

-- Nachtrag 15.12.2026 (Finn: „288$“): echter Kaufpreis 288 $
update bulk_vorlagen set purchase_cost = 288, purchase_ccy = 'USD', updated_at = now() where name = 'FundingPips 50k Phase 1';
