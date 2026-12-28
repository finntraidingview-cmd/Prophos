-- To-do-App: Kaufliste je ID (Finn 28.12.2026: „Ich möchte für Pascal einfach so eine Kaufliste machen, wo ich immer eintrage, welche IDs
-- er kaufen soll … immer eine ID anklicken und dann ganz kurz schreiben, was die ID an Accounts kriegen soll“).
-- Keine neue Tabelle: ein Kauf ist ein Eintrag mit art = 'kauf' und der ID in kunde — genau wie ein KYC (Abhaken, Erinnern, Chat je Eintrag
-- und die Rückmeldung beim Abhaken gibt es damit schon). Nur die Function „todo“ schreibt (RLS an, keine Policy).
-- VOR dem Deploy der Function einspielen. Zurück: nur möglich, solange kein Eintrag mit art = 'kauf' existiert.

alter table public.todo_eintraege drop constraint if exists todo_eintraege_art_check;
alter table public.todo_eintraege add constraint todo_eintraege_art_check check (art in ('todo', 'kyc', 'chat', 'kauf'));
create index if not exists todo_eintraege_kauf on public.todo_eintraege (raum, kunde) where art = 'kauf';
