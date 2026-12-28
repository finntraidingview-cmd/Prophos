-- Zwei Tradeify „Elite Dual 150k"-Konten für Jacob anlegen (Finn 28.12.2026, Screenshot Tradeify-Dashboard:
-- S20267476 und S11857645, beide „Elite Dual · Sim", Tradovate, Balance 150.000, Drawdown Threshold 145.500).
-- Muster 1:1 wie Marco · S15040429 (27.12.2026): Funded, echtgeld + dual_sim (Live-Regeln, Tradovate bleibt auf
-- Simulated/Demo), Balance zählt ab 0, Auto-Planer und WD-Farmer aus, bis Finn sie verschiebt.
-- Verlauf: zuerst irrtümlich bei Mike angelegt (ID war nicht genannt, meine Annahme), Finn: „ne bei Jacob meine ich"
-- → live per update auf Jacob umgehängt. Diese Datei legt direkt bei Jacob an und hängt Altbestand um.
-- Idempotent: legt je Kontonummer nur an, wenn es sie noch nicht gibt.
insert into public.accounts
  (user_id, name, firm, account_type, account_size, starting_balance, balance, currency, max_drawdown,
   external_id, echtgeld, dual_sim, wd_farm, auto_planer, kapitel_id, notes)
select '368076fd-67c1-460c-aa86-38d81ae69350', '150k ' || k.nr || ' → Funded · Elite Dual', 'Tradeify', 'funded',
       150000, 0, 0, 'USD', 4500, k.nr, true, true, false, false, 2,
       'Tradeify Dual Live (Dual-Sim): Live-Regeln, in Tradovate „Simulated/Demo“ wählen. Angelegt 28.12.2026.'
  from (values ('S20267476'), ('S11857645')) as k(nr)
 where not exists (select 1 from public.accounts a where a.external_id = k.nr);

-- Umhängen Mike → Jacob (nur falls die Konten noch bei Mike liegen)
update public.accounts
   set user_id = '368076fd-67c1-460c-aa86-38d81ae69350', updated_at = now()
 where external_id in ('S20267476', 'S11857645')
   and user_id = '32b854d1-866f-4e7e-ba0b-9bf63df2d993';
