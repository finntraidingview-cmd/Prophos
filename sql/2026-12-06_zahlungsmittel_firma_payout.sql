-- ZAHLUNGSMITTEL LIVE (06.12.2026, Finn: „genau die Demo … mit den Zahlungsmethoden, ETC, alles, was wir besprochen haben, bitte einmal live schalten“)
-- Fenster „Zahlungsmittel je Firma“ hat zwei Spalten: „Kauf mit“ = bestehendes FI7 zahlungsmittel_firma (unverändert) und „Payout an“ = NEU hier.
-- Payout an je ID × Firma ist ein eigenes Feld, weil der Payout woanders ankommen kann als die Kaufquelle (Finn 04.12.2026). Leer = beim Anfragen wählen.
-- Wird im Fenster „Payout anfragen“ (Admin → Payouts) als Vorwahl genutzt (vor dem Payout-Eingang der ID); Pflichtfeld bleibt pending_payouts.ziel_zahlungsmittel_id.
-- Gleicher Aufbau und gleiche Rechte wie FI7 (nur service_role über Railway, backup_reader liest).

begin;

create table if not exists public.zahlungsmittel_firma_payout (
  user_id           uuid not null references auth.users(id) on delete cascade,
  firma             text not null check (length(btrim(firma)) between 1 and 80),
  zahlungsmittel_id uuid not null references public.zahlungsmittel(id) on delete cascade,
  updated_at        timestamptz not null default now(),
  primary key (user_id, firma)
);
create unique index if not exists zahlungsmittel_firma_payout_norm on public.zahlungsmittel_firma_payout (user_id, lower(btrim(firma)));
create index if not exists zahlungsmittel_firma_payout_zm on public.zahlungsmittel_firma_payout (zahlungsmittel_id);

alter table public.zahlungsmittel_firma_payout enable row level security;
revoke all on public.zahlungsmittel_firma_payout from anon, authenticated;
grant all on public.zahlungsmittel_firma_payout to service_role;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'backup_reader') then
    execute 'grant select on public.zahlungsmittel_firma_payout to backup_reader';
    execute 'drop policy if exists backup_reader_select on public.zahlungsmittel_firma_payout';
    execute 'create policy backup_reader_select on public.zahlungsmittel_firma_payout for select to backup_reader using (true)';
  end if;
end $$;

commit;
