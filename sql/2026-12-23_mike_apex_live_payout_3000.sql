-- Mike · Apex Live-Programm: letzter Payout 3.000 $ als „angefragt“ (Finn 23.12.2026: im Frontend gibt es dafür keine Option,
-- die Apex-Konten sind seit 22.12. archiviert). Ohne account_id, weil kein Live-Konto angelegt ist. Ziel: Mikes Revolut (USD) —
-- „Erhalten“ schreibt dort automatisch gut (pending_payouts_ziel_gutschrift). Zweiter Lauf legt nichts doppelt an.
-- Zurück: delete from public.pending_payouts where user_id = '32b854d1-866f-4e7e-ba0b-9bf63df2d993' and account_name = 'Apex Live' and status = 'pending';
insert into public.pending_payouts (user_id, account_name, account_firm, amount, currency, requested_at, status, notes, ziel_zahlungsmittel_id)
select z.user_id, 'Apex Live', 'Apex Trader', 3000, 'USD', date '2026-12-23', 'pending', 'Live-Programm · letzter Payout', z.id
from public.zahlungsmittel z
where z.id = '21f764a9-e2f1-4294-bfd3-af372e8df448' and z.user_id = '32b854d1-866f-4e7e-ba0b-9bf63df2d993' and z.anbieter = 'revolut' and z.aktiv
  and not exists (select 1 from public.pending_payouts p where p.user_id = z.user_id and p.account_name = 'Apex Live' and p.status = 'pending')
returning id, amount, status, requested_at;
