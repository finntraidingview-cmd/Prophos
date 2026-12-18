-- ============================================================================
-- Prophos: SUPPORT-FÄLLE JE ID (18.12.2026)
--
-- Finn 18.12.2026: „wir haben mittlerweile sehr viele Support-Anfragen … da vergisst man gerne Support-Anfragen, weil es zu viele werden.“
-- Je ID Support-Fälle: Fall öffnen (Konto wählen oder keins), Nachricht einfügen, die KI schreibt Titel + Stand + nächsten Schritt.
-- Jede weitere Nachricht („Update“) hängt am Fall, die KI schreibt den Stand neu. Fall schließen, wenn erledigt.
--
--   support_faelle        ein Fall je Anfrage. status: 'wir' (Support hat geantwortet, wir sind am Zug) · 'support' (wir warten) · 'zu'.
--                         titel/stand/naechster_schritt schreibt die KI (POST /admin/support, app.py); firma + konto_name sind Kopien für die
--                         Anzeige (das Konto darf später archiviert oder gelöscht werden — der Fall bleibt lesbar).
--   support_nachrichten   der Verlauf: jede eingefügte Nachricht, von 'wir' oder 'support'.
--
-- Rechte wie die Finanz-Tabellen (FI2): RLS an, keine Policy für Logins, nur Service-Key — wer welche ID sieht, entscheidet das Backend
-- (eigene ID, Verwalter seine Gruppe, Admin alle). Nichts an bestehenden Daten geändert. Idempotent.
-- ============================================================================
begin;

create table if not exists public.support_faelle (
  id                uuid primary key default gen_random_uuid(),
  user_id           uuid not null references auth.users(id) on delete cascade,
  account_id        uuid references public.accounts(id) on delete set null,
  firma             text check (firma is null or length(firma) <= 80),
  konto_name        text check (konto_name is null or length(konto_name) <= 160),
  titel             text not null check (length(titel) <= 160),
  stand             text check (stand is null or length(stand) <= 1200),
  naechster_schritt text check (naechster_schritt is null or length(naechster_schritt) <= 400),
  status            text not null default 'support' check (status in ('wir', 'support', 'zu')),
  schliessbar       boolean not null default false,
  erstellt_von      uuid,
  erstellt_at       timestamptz not null default now(),
  aktualisiert_at   timestamptz not null default now(),
  geschlossen_at    timestamptz
);
create index if not exists support_faelle_user on public.support_faelle (user_id, status);

create table if not exists public.support_nachrichten (
  id           uuid primary key default gen_random_uuid(),
  fall_id      uuid not null references public.support_faelle(id) on delete cascade,
  von          text not null check (von in ('wir', 'support')),
  text         text not null check (length(text) <= 20000),
  erstellt_von uuid,
  erstellt_at  timestamptz not null default now()
);
create index if not exists support_nachrichten_fall on public.support_nachrichten (fall_id, erstellt_at);

alter table public.support_faelle enable row level security;
alter table public.support_nachrichten enable row level security;
revoke all on public.support_faelle from anon, authenticated;
revoke all on public.support_nachrichten from anon, authenticated;
grant all on public.support_faelle to service_role;
grant all on public.support_nachrichten to service_role;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'backup_reader') then
    execute 'grant select on public.support_faelle to backup_reader';
    execute 'drop policy if exists backup_reader_select on public.support_faelle';
    execute 'create policy backup_reader_select on public.support_faelle for select to backup_reader using (true)';
    execute 'grant select on public.support_nachrichten to backup_reader';
    execute 'drop policy if exists backup_reader_select on public.support_nachrichten';
    execute 'create policy backup_reader_select on public.support_nachrichten for select to backup_reader using (true)';
  end if;
end $$;

commit;

-- Kontrolle: select f.titel, f.status, f.firma, f.konto_name, f.aktualisiert_at, (select count(*) from public.support_nachrichten n where n.fall_id = f.id) as nachrichten
--            from public.support_faelle f order by f.aktualisiert_at desc;
-- Rückweg:   drop table if exists public.support_nachrichten; drop table if exists public.support_faelle;
