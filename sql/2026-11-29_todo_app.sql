-- To-do-App Finn + Pascal (Finn 29.11.2026: To-dos per WhatsApp gehen unter → eigene kleine App unter /todo/).
-- Eigenständig, hat mit dem Trading-Teil nichts zu tun. Finn: „kein Login" — deshalb liest und schreibt die App
-- NIE direkt in diese Tabellen, sondern nur über die Edge Function „todo", die einen Geräte-Schlüssel aus dem
-- persönlichen Link prüft und mit dem Service-Key arbeitet. Darum: RLS an, KEINE Policy → anon/authenticated
-- kommen an nichts heran (in den Screenshots stehen KYC-Daten).

create table if not exists public.todo_config (
  id            int primary key default 1 check (id = 1),   -- genau eine Zeile
  schluessel    text not null,                               -- Geräte-Schlüssel aus dem Link (#k=…)
  vapid_public  text,                                        -- Web-Push-Schlüsselpaar, legt die Function beim ersten Aufruf an
  vapid_private text
);

create table if not exists public.todo_eintraege (
  id           uuid primary key default gen_random_uuid(),
  fuer         text not null check (fuer in ('Finn','Pascal')),
  von          text not null check (von  in ('Finn','Pascal')),
  text         text not null,
  bild_pfad    text,                                         -- Pfad im Bucket todo-fotos (schon markiertes Bild)
  erstellt_at  timestamptz not null default now(),
  erledigt_at  timestamptz,
  erledigt_von text,
  erinnert_at  timestamptz
);
create index if not exists todo_eintraege_offen on public.todo_eintraege (fuer, erstellt_at desc) where erledigt_at is null;

create table if not exists public.todo_nachrichten (
  id          bigint generated always as identity primary key,
  todo_id     uuid not null references public.todo_eintraege(id) on delete cascade,
  von         text not null check (von in ('Finn','Pascal')),
  text        text not null,
  frage       boolean not null default false,                -- als Rückfrage markiert
  system      boolean not null default false,                -- „Finn hat abgehakt / erinnert" — keine Chat-Blase
  erstellt_at timestamptz not null default now()
);
create index if not exists todo_nachrichten_todo on public.todo_nachrichten (todo_id, id);

-- Wann wer ein To-do zuletzt geöffnet hat → „2 neu" in der Liste
create table if not exists public.todo_gelesen (
  todo_id    uuid not null references public.todo_eintraege(id) on delete cascade,
  wer        text not null check (wer in ('Finn','Pascal')),
  gelesen_at timestamptz not null default now(),
  primary key (todo_id, wer)
);

-- Push-Abos der Handys/Browser. Eigene Tabelle statt push_geraete: die gehört Prophos (anderer Service Worker, anderer Schlüssel).
create table if not exists public.todo_push_geraete (
  endpoint    text primary key,
  wer         text not null check (wer in ('Finn','Pascal')),
  abo         jsonb not null,
  erstellt_at timestamptz not null default now()
);

alter table public.todo_config        enable row level security;
alter table public.todo_eintraege     enable row level security;
alter table public.todo_nachrichten   enable row level security;
alter table public.todo_gelesen       enable row level security;
alter table public.todo_push_geraete  enable row level security;

-- Schlüssel wird hier gewürfelt und steht deshalb in keiner Datei im Repo
insert into public.todo_config (id, schluessel)
values (1, encode(extensions.gen_random_bytes(18), 'hex'))
on conflict (id) do nothing;

-- Fotos: privater Bucket, nur die Function (Service-Key) lädt hoch und stellt befristete Links aus
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('todo-fotos', 'todo-fotos', false, 3145728, array['image/jpeg','image/png'])
on conflict (id) do nothing;
