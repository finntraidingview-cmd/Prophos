-- KN2 Payout-Notiz je Payout-Zyklus (Finn 25.12.2026, Admin → Payouts: „Jeder einzelne Period soll immer nur die Notiz von dem jeweiligen Period haben. Ich
-- glaube, es ist aktuell gerade so pro Account“). Befund: accounts.payout_notiz (KN1, 19.11.2026) ist eine Notiz je KONTO — „kam an“, „auf Rise“ standen
-- noch an Konten, deren Payout längst erhalten war, und wären beim nächsten Payout wieder aufgetaucht.
-- Neu: payout_notiz_zyklus = Zahl der ERHALTENEN Payouts des Kontos (pending_payouts.status = 'received') in dem Moment, in dem die Notiz geschrieben wurde.
-- app.py _kasse_notizen_lesen zeigt die Notiz nur, solange diese Zahl noch stimmt; PATCH /admin/kasse-notiz schreibt sie mit. Offene Anfrage = derselbe
-- Zyklus (die Notiz wandert weiter von „anfragbar“ zu „unterwegs“), erhalten gebucht = nächster Zyklus, Feld leer.
-- null = Altbestand ohne Zyklus → wird gezeigt (wie vor KN2).
-- Reihenfolge: SQL vor dem Deploy (ohne Spalte liest das Backend wie vor KN2 je Konto). Idempotent.
alter table public.accounts add column if not exists payout_notiz_zyklus integer;

-- Bestand: wann eine alte Notiz geschrieben wurde, ist nicht gespeichert — sie wird dem HEUTE laufenden Zyklus zugeordnet (bleibt also sichtbar) und
-- verschwindet mit dem nächsten erhaltenen Payout. Nichts wird gelöscht.
update public.accounts a
   set payout_notiz_zyklus = (select count(*) from public.pending_payouts p where p.account_id = a.id and p.status = 'received')
 where a.payout_notiz is not null and a.payout_notiz_zyklus is null;

-- Kontrolle
-- select payout_notiz_zyklus, count(*) from public.accounts where payout_notiz is not null group by 1 order by 1;
