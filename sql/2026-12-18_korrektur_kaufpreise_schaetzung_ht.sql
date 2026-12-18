-- Korrektur Kaufpreise Schablone: je HT-ID eine Buchung über −1.000 $ in den Finanzen (Finn 18.12.2026)
-- Anlass: der Import buchte bis .2531 den Schablonenpreis statt des eingetippten Preises; die eingetippten Preise wurden nie gespeichert,
-- der Fehler lässt sich je Kauf nicht nachrechnen. Finn hat ihn „grob überschlagen“ und entschieden (Rückfrage am 18.12.): Abzug, 1.000 $
-- je ID, nur als Buchung in den Finanzen (kein Zahlungsmittel). Das ist eine SCHÄTZUNG, keine nachgerechnete Einzelkorrektur — steht so im
-- Buchungstext. Nur IDs der Gruppe „Hermann Technologies“ mit mindestens einem gebuchten Konto-Kauf; die archivierte ID „Finn“
-- (b55d7ab4…) und IDs ohne Käufe bekommen keine Buchung. Idempotent über den Buchungstext.
-- Rückbau: delete from public.transactions where kind = 'manual' and notes = 'Korrektur Kaufpreise Schablone, Schätzung Finn 18.12.2026';
insert into public.transactions (user_id, kind, amount, currency, occurred_at, notes, auto_generated)
select m.user_id, 'manual', -1000, 'USD', date '2026-12-18', 'Korrektur Kaufpreise Schablone, Schätzung Finn 18.12.2026', false
  from public.id_gruppe_mitglied m
  join public.id_gruppen g on g.id = m.gruppe_id and g.name = 'Hermann Technologies'
 where m.user_id <> 'b55d7ab4-5246-4101-abca-f729c71d17ec'::uuid
   and exists (select 1 from public.transactions t where t.user_id = m.user_id and t.kind = 'account_purchase')
   and not exists (select 1 from public.transactions x where x.user_id = m.user_id and x.kind = 'manual'
                    and x.notes = 'Korrektur Kaufpreise Schablone, Schätzung Finn 18.12.2026');
