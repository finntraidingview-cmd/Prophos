-- EP1b 1 % JE ID × FIRMA (Finn 09.12.2026: „Nicht der einzelne Account hat das 1 % hier, sondern die ganze Propfirm. Bei Artur hat die ganze Propfirm
-- Tradeify CFD … jeder einzelne Account bei Tradeify CFD hat 1 % Limit … wie bei Apex Striking“).
-- app.py (EP1b): addon_firma (user_id, 'tradeifycfd', 'eins_prozent', an) → Challenge-Planer SL über 1 % der Kontogröße → 67–78 % davon (100k 670–780 $),
-- Funded-CFD-Planer wie Konto-Add-on 1 % Rule (sl_1pct 670–780, Deckel 1 %). Schalter am Tradeify-CFD-Tacho im Muster-Portfolio (nur Admin).
-- Rückbau: update public.addon_firma set an = false where user_id = '6370fb87-29b0-4cf0-a896-616f6754e328' and firma = 'tradeifycfd' and addon = 'eins_prozent';
insert into public.addon_firma (user_id, firma, addon, an, updated_at)
values ('6370fb87-29b0-4cf0-a896-616f6754e328', 'tradeifycfd', 'eins_prozent', true, now())   -- Artur
on conflict (user_id, firma, addon) do update set an = true, updated_at = now();
