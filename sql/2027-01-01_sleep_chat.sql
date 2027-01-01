-- 01.01.2027 (Finn): kleiner öffentlicher Chat für die Spaß-Seite sleep.html
-- („Ready for Sleep“-Countdown für Boboo & Bobii). Die Seite läuft ohne Login
-- über pages.dev, deshalb darf die anon-Rolle hier lesen und anhängen –
-- aber NUR in dieser einen Tabelle und NUR lesen + einfügen. Ändern und
-- Löschen bleibt zu (keine Policy dafür), Längen sind per CHECK gedeckelt,
-- damit niemand die Tabelle mit Riesentexten füllt.

create table if not exists public.sleep_chat (
  id         bigint generated always as identity primary key,
  name       text not null check (char_length(name) between 1 and 20),
  text       text not null check (char_length(text) between 1 and 200),
  created_at timestamptz not null default now()
);

alter table public.sleep_chat enable row level security;

revoke all on public.sleep_chat from anon, authenticated;
grant select, insert on public.sleep_chat to anon, authenticated;

drop policy if exists sleep_chat_lesen on public.sleep_chat;
create policy sleep_chat_lesen on public.sleep_chat
  for select to anon, authenticated using (true);

drop policy if exists sleep_chat_schreiben on public.sleep_chat;
create policy sleep_chat_schreiben on public.sleep_chat
  for insert to anon, authenticated with check (true);
