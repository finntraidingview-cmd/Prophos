-- To-do-App: zweiter Raum Finn + Emin (Finn 30.11.2026: „bau das gleich für mich und Emin").
-- Statt die App zu kopieren, bekommt sie Räume: jede Zeile in todo_config ist ein Raum mit eigenem Schlüssel und
-- eigenen zwei Personen. Der Schlüssel im Link entscheidet, welchen Raum ein Handy sieht — Emin kommt mit seinem
-- Schlüssel nie an die To-dos von Finn + Pascal (zwei getrennte Unternehmen) und umgekehrt.
-- Das VAPID-Paar bleibt in Zeile 1 und gilt für alle Räume (ein Service Worker, eine Adresse).

alter table public.todo_config drop constraint if exists todo_config_id_check;
alter table public.todo_config alter column id drop default;
alter table public.todo_config
  add column if not exists raum  text,
  add column if not exists leute text[],
  add column if not exists kurz  text;          -- Name der App auf dem Home-Bildschirm

update public.todo_config set raum = 'finn-pascal', leute = array['Finn','Pascal'], kurz = 'To-dos' where id = 1;
insert into public.todo_config (id, schluessel, raum, leute, kurz)
values (2, encode(extensions.gen_random_bytes(18), 'hex'), 'finn-emin', array['Finn','Emin'], 'To-dos Emin')
on conflict (id) do nothing;
alter table public.todo_config alter column raum set not null, alter column leute set not null;
create unique index if not exists todo_config_raum on public.todo_config (raum);
create unique index if not exists todo_config_schluessel on public.todo_config (schluessel);

-- Die festen Namens-Prüfungen (Finn/Pascal) fallen weg: wer in einem Raum schreiben darf, prüft die Function gegen leute.
alter table public.todo_eintraege    drop constraint if exists todo_eintraege_fuer_check, drop constraint if exists todo_eintraege_von_check;
alter table public.todo_nachrichten  drop constraint if exists todo_nachrichten_von_check;
alter table public.todo_gelesen      drop constraint if exists todo_gelesen_wer_check;
alter table public.todo_push_geraete drop constraint if exists todo_push_geraete_wer_check;

alter table public.todo_eintraege    add column if not exists raum text not null default 'finn-pascal';
alter table public.todo_push_geraete add column if not exists raum text not null default 'finn-pascal';
drop index if exists public.todo_eintraege_offen;
create index if not exists todo_eintraege_raum_offen on public.todo_eintraege (raum, erstellt_at desc) where erledigt_at is null;

-- Dasselbe Gerät (derselbe Browser) kann in beiden Räumen angemeldet sein → Schlüssel ist Gerät + Raum
alter table public.todo_push_geraete drop constraint if exists todo_push_geraete_pkey;
alter table public.todo_push_geraete add primary key (endpoint, raum);
