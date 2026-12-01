-- Daily Routine (Finn + Partnerin), Hosting auf dem Prophos-Link wie die To-do-App von Finn + Pascal (Finn 02.12.2026:
-- „ich brauche nur so ein Hosting, wie wir es … bei diesem To-Do von Finn plus Pascal gemacht haben“).
-- Seite: prophos.pages.dev/routine/ · Server: Supabase Edge Function „routine“ (supabase/functions/routine/index.ts).
-- Kein Supabase-Login: jede Person hat einen eigenen Schlüssel im persönlichen Link (#k=…), der Raum und Person bestimmt.
-- Die Tabellen haben RLS OHNE Regeln — nur die Function (Service-Key) kommt heran, nie der Browser direkt.
-- Getrennt vom Trading: eigene Tabellen routine_*, eigener Bucket, eigenes VAPID-Paar, keine Realtime-Kanäle.
-- Idempotent. Rückbau: drop table routine_push, routine_docs, routine_personen, routine_config; Bucket routine-fotos leeren + löschen.

create table if not exists public.routine_personen (
  schluessel uuid primary key default gen_random_uuid(),   -- steht im persönlichen Link, ist das „Login“
  raum       text not null,
  pid        text not null,                                 -- feste Kennung der Person in den Dokument-Pfaden
  name       text not null,
  besitzer   boolean not null default false,                -- Besitzer hat zusätzlich den festen Tages-Rhythmus
  angelegt_at timestamptz not null default now(),
  unique (raum, pid)
);
create table if not exists public.routine_docs (
  raum text not null,
  pfad text not null,                                       -- z. B. users/boboo/todos/t17…, users/bobii/days/2026-12-02, chat/m17…
  daten jsonb not null default '{}'::jsonb,
  geaendert_at timestamptz not null default now(),
  primary key (raum, pfad)
);
create table if not exists public.routine_push (
  endpoint text primary key,
  raum text not null,
  pid  text not null,
  abo  jsonb not null,
  erstellt_at timestamptz not null default now()
);
create table if not exists public.routine_config (
  id smallint primary key check (id = 1),
  vapid_public text,
  vapid_private text
);
insert into public.routine_config (id) values (1) on conflict (id) do nothing;

alter table public.routine_personen enable row level security;
alter table public.routine_docs     enable row level security;
alter table public.routine_push     enable row level security;
alter table public.routine_config   enable row level security;

-- Privater Bucket für die Foto-Beweise (nur die Function lädt hoch und stellt befristete Links aus)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('routine-fotos', 'routine-fotos', false, 2097152, array['image/jpeg', 'image/png', 'image/webp'])
on conflict (id) do nothing;

-- Die zwei Personen des ersten Raums. Die Schlüssel entstehen hier zufällig und stehen in keiner Datei.
insert into public.routine_personen (raum, pid, name, besitzer) values
  ('boboo-bobii', 'boboo', 'Boboo', true),
  ('boboo-bobii', 'bobii', 'Bobii', false)
on conflict (raum, pid) do nothing;

-- Links ausgeben (nur für Finn, nicht weitergeben außer an die jeweilige Person):
-- select name, 'https://prophos.pages.dev/routine/#k=' || schluessel as link from public.routine_personen where raum = 'boboo-bobii';
