-- ============================================================================
-- Prophos: STICHTAG-KONTOSTAND JE ZAHLUNGSMITTEL (FI9, 30.11.2026)
--
-- Finn 30.11.2026: „Ich möchte das jetzt einmal clean aufräumen. Der sauberste Weg ist, jeden einzelnen Kunden einmal zu fragen und mit
-- Kontoständen zu vergleichen, wie viel Geld ganz genau gerade auf seinem Konto drauf ist. Dann ab diesem Datum jede einzelne Transaktion
-- damit tracken.“
--
--   zahlungsmittel_stand   je Zahlungsmittel beliebig viele Stände (Betrag + Stichtag + Notiz „laut Kunde / Screenshot“). Es gilt der Stand mit
--                          dem jüngsten Stichtag (bei gleichem Tag der zuletzt gesetzte); ältere bleiben als Verlauf. Saldo = Stand + Bewegungen
--                          NACH dem Stichtag (zahlungsmittel_app.py) — alles davor (z. B. Sheet-Buchungen) bleibt sichtbar, zählt aber nicht.
-- Rechte wie die übrigen Finanz-Tabellen (FI2): RLS an, keine Policy für Logins, nur Service-Key. Nichts an bestehenden Daten geändert. Idempotent.
-- ============================================================================
begin;

create table if not exists public.zahlungsmittel_stand (
  id                uuid primary key default gen_random_uuid(),
  zahlungsmittel_id uuid not null references public.zahlungsmittel(id) on delete cascade,
  user_id           uuid not null references auth.users(id) on delete cascade,
  betrag            numeric(14, 2) not null,
  waehrung          text not null default 'EUR' check (length(btrim(waehrung)) between 2 and 10),
  stichtag          date not null,
  notiz             text check (notiz is null or length(notiz) <= 300),
  gesetzt_von       text,
  created_at        timestamptz not null default now()
);
create index if not exists zahlungsmittel_stand_zm on public.zahlungsmittel_stand (zahlungsmittel_id, stichtag desc, created_at desc);
create index if not exists zahlungsmittel_stand_user on public.zahlungsmittel_stand (user_id);

alter table public.zahlungsmittel_stand enable row level security;
revoke all on public.zahlungsmittel_stand from anon, authenticated;
grant all on public.zahlungsmittel_stand to service_role;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'backup_reader') then
    execute 'grant select on public.zahlungsmittel_stand to backup_reader';
    execute 'drop policy if exists backup_reader_select on public.zahlungsmittel_stand';
    execute 'create policy backup_reader_select on public.zahlungsmittel_stand for select to backup_reader using (true)';
  end if;
end $$;

commit;

-- Kontrolle: select zahlungsmittel_id, stichtag, betrag, waehrung, created_at from public.zahlungsmittel_stand order by 1, 2 desc, 5 desc;
-- Rückweg:   drop table if exists public.zahlungsmittel_stand;   (Saldo rechnet dann wieder wie vor FI9)
