-- Tradeify „Dual Live“ (Finn 14.12.2026: „Der soll mit den gleichen Regeln behandelt werden wie ein Live-Account … Nur das einzige Ding hier:
-- wenn der Planer einen Trade machen sollte, muss er nicht auf Live drücken wie beim echten Live-Account, weil es ja noch ein Dual-Account ist.
-- Man muss hier weiterhin auf Demo bleiben, wenn er sich in Tradovate anmeldet.“ Anlass: Chris · Tradeify „Elite Dual 150k“, Tradovate S54068256,
-- Dashboard: „Elite Dual · Sim — select Simulated in Tradovate“, Balance 150.000 $, Drawdown Threshold 145.500 $).
--
-- accounts.dual_sim = true: Konto hat das Live-Add-on (accounts.echtgeld, alle Live-Regeln wie bei Jacob), lebt aber noch auf Tradovates
-- Demo/Simulated-Umgebung. Einzige Wirkung der Spalte: der PC-Tab schickt KEINE Marke '@umgebung=live' (tvUmgebungMarke) — Puls wählt „Demo“.
-- Zieht Tradeify das Konto auf echtes Live um: dual_sim = false setzen, dann verbindet Puls wieder mit „Live“.
-- Die Balance steht hier absolut (150.000 $) statt 0-basiert wie bei Jacob — die Live-Regel rechnet das um (tradeify_live.tl_netto: Lesung ≥ halbe
-- Kontogröße = Balance − Kontogröße).
-- Idempotent: add column if not exists; das Konto nur, wenn es die External ID bei Chris noch nicht gibt.
-- Rückweg: delete from public.accounts where user_id = '7b1bc9a3-94d3-4603-a232-c10fc2df3262' and external_id = 'S54068256';
--          alter table public.accounts drop column dual_sim;

alter table public.accounts add column if not exists dual_sim boolean not null default false;

comment on column public.accounts.dual_sim is
  '14.12.2026: Tradeify Dual Live — Live-Add-on (echtgeld), Konto lebt aber auf Tradovate Demo/Simulated. Puls verbindet mit „Demo“ statt „Live“.';

-- Chris · Tradeify Elite Dual 150k · S54068256 — ohne Gesamtkosten, Auto-Planer und WD-Farmer AUS (Finn macht den ersten Trade von Hand
-- und verschiebt das Konto selbst zu Winning Days)
insert into public.accounts
  (user_id, firm, name, external_id, account_type, currency, account_size, starting_balance, max_drawdown, purchase_cost,
   kapitel_id, auto_planer, wd_farm, echtgeld, dual_sim, notes)
select '7b1bc9a3-94d3-4603-a232-c10fc2df3262', 'Tradeify', '150k S54068256 → Funded · Elite Dual', 'S54068256', 'funded', 'USD', 150000, 150000, 4500, 0,
       2, false, false, true, true, 'Tradeify Dual Live (Dual-Sim): Live-Regeln, in Tradovate „Simulated/Demo“ wählen. Angelegt 14.12.2026.'
where not exists (
  select 1 from public.accounts
   where user_id = '7b1bc9a3-94d3-4603-a232-c10fc2df3262' and external_id = 'S54068256'
);
