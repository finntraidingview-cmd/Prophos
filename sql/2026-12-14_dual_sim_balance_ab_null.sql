-- Chris · Tradeify Elite Dual 150k S54068256: Balance 0-basiert wie Jacobs Live-Konten (Finn 14.12.2026, Konto zu Winning Days verschoben).
-- Das Dual-Sim-Konto zeigt in Tradovate absolut (153.658,52 $); alle Live-Rechnungen erwarten „ab 0“. Der PC-Tab rechnet ab Build .2495 jede
-- Lesung an der Schreibstelle um (tvKontoBalanceSchreiben); hier einmalig der Bestand: Startwert 0 (wie Jacob), Lesung 153.658,52 → 3.658,52.
-- Idempotent (nur solange die Lesung noch absolut ist). Rückweg: starting_balance = 150000, tv_balance = tv_balance + 150000.
update public.accounts
   set starting_balance = 0,
       tv_balance = case when tv_balance >= 75000 then tv_balance - 150000 else tv_balance end,
       tv_equity  = case when tv_equity  >= 75000 then tv_equity  - 150000 else tv_equity  end
 where id = 'c4c3f0f9-af51-46bc-9cc0-6e8db447a0e5' and dual_sim is true;
