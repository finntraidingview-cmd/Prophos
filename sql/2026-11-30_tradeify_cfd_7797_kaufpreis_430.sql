-- Tradeify CFD …7797 (drittes Konto des Kaufs vom 29.11.2026): Kaufpreis 340,00 aus der Schablone → 430,00 wie …7795/…7796
-- (Finn 30.11.2026: „Ja, auch 430"). Konto und automatische Kauf-Buchung.
update public.accounts
   set purchase_cost = 430, updated_at = now()
 where id = '7bab675f-27f7-4ee2-8b50-4fdd0a936e4d' and firm = 'Tradeify CFD' and purchase_cost = 340;

update public.transactions
   set amount = -430, updated_at = now()
 where id = '846ea2df-b4e6-4dd9-9c7a-d2544c841af4' and account_id = '7bab675f-27f7-4ee2-8b50-4fdd0a936e4d'
   and kind = 'account_purchase' and amount = -340;
