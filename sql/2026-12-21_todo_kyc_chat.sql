-- To-do-App: KYC-Liste je Kunde + ein Chat je Raum (Finn 21.12.2026: „Füge mal da noch KYCs ein, wo jeder einzelne Kunde
-- ist … Bei Chris steht das und das KYC an. Wenn er einen Call mit dem gemacht hat, kann er die abhaken, und ich bekomme
-- eine Rückmeldung, wann die KYCs gemacht wurden. Mache in die To-do-App auch noch so einen Chat rein“).
-- Keine neuen Tabellen: ein KYC ist ein Eintrag mit art = 'kyc' und dem Kunden in kunde (Abhaken, Erinnern, Chat je Eintrag
-- und die Benachrichtigung beim Abhaken gibt es damit schon). Der Raum-Chat ist GENAU EIN Eintrag je Raum mit art = 'chat',
-- seine Nachrichten liegen wie jeder Chat in todo_nachrichten. Nur die Function „todo“ schreibt (RLS an, keine Policy).

alter table public.todo_eintraege
  add column if not exists art   text not null default 'todo',
  add column if not exists kunde text;

do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'todo_eintraege_art_check') then
    alter table public.todo_eintraege add constraint todo_eintraege_art_check check (art in ('todo', 'kyc', 'chat'));
  end if;
end $$;

-- Ein Chat je Raum: zwei Handys, die gleichzeitig die erste Nachricht schicken, dürfen nicht zwei Chats anlegen
create unique index if not exists todo_eintraege_ein_chat on public.todo_eintraege (raum) where art = 'chat';
create index if not exists todo_eintraege_kyc on public.todo_eintraege (raum, kunde) where art = 'kyc';
