-- Tradeify CFD …7795 und …7796 (angelegt 29.11.2026 mit dem 99k-Fehler GR1): Kaufpreis war 426,00 aus dem Formular, die Schablone
-- hätte 340,00 gesetzt. Finn 30.11.2026: „430 stimmt" → Kaufpreis und die automatische Kauf-Buchung auf 430,00.
-- Die Buchung trug noch den alten Namen „99k …" als Namens-Kopie → auf den heutigen Kontonamen.
-- Das dritte Konto desselben Batches (…7797, 340,00 aus der Schablone) bleibt unverändert — dazu hat Finn nichts gesagt.
update public.accounts
   set purchase_cost = 430, updated_at = now()
 where id in ('88ce92fe-ab0a-4943-87d8-fa8f74755b85', '0883da7c-a909-4832-b6b1-65ea392432a9')
   and firm = 'Tradeify CFD' and purchase_cost = 426;

update public.transactions t
   set amount = -430, account_name = a.name, updated_at = now()
  from public.accounts a
 where a.id = t.account_id
   and t.id in ('5a8248f5-1186-42ce-8d30-061b3ffad1b9', 'fa87c043-d09a-4981-9c0b-6b3fdb017ba4')
   and t.kind = 'account_purchase' and t.amount = -426;
