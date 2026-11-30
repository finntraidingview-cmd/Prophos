-- ============================================================================
-- Prophos: STANDARD-ZAHLUNGSMITTEL JE PROP-FIRMA (FI7, 30.11.2026)
--
-- Finn 30.11.2026: „Bitte noch ein bisschen Advanced hinzufügen, dass ich unter Finanzen nicht nur eine Standardzahlungsmethode hinzufügen kann,
-- sondern auch für jede einzelne Propfirma eine Standardzahlungsmethode, weil manche brauchen es halt eh — und die gruppieren.“
--
--   zahlungsmittel_firma   je ID × Firma höchstens EIN Zahlungsmittel (Primärschlüssel user_id + firma). Firma wie accounts.firm geschrieben;
--                          verglichen wird ohne Groß/Klein und Rand-Leerzeichen. Fällt das Zahlungsmittel weg, geht die Zeile mit (cascade).
--   Trigger transactions_zahlungsmittel (aus FI4, hier ersetzt): Reihenfolge beim Konto-Kauf
--       gewähltes Zahlungsmittel (gleiche ID, aktiv) > Firmen-Standard der ID > allgemeiner Standard der ID > leer.
--     Die Firma kommt aus der Kauf-Buchung selbst (transactions.account_firm — alle Anlege-Wege schreiben sie: insertAutoTransaction,
--     /admin/konto-anlegen, Reset, PA1), sonst aus dem Konto (accounts.firm über account_id).
--     Prüfer-Rest FI4: Update mit geänderter user_id und Zahlungsmittel, das der neuen ID nicht gehört → leer (nicht der alte Wert der alten ID).
-- Rechte wie die übrigen Finanz-Tabellen: RLS an, keine Policy für Logins, nur Service-Key (zahlungsmittel_app.py). Idempotent.
-- ============================================================================
begin;

create table if not exists public.zahlungsmittel_firma (
  user_id           uuid not null references auth.users(id) on delete cascade,
  firma             text not null check (length(btrim(firma)) between 1 and 80),
  zahlungsmittel_id uuid not null references public.zahlungsmittel(id) on delete cascade,
  updated_at        timestamptz not null default now(),
  primary key (user_id, firma)
);
-- ein Standard je ID × Firma auch bei anderer Schreibweise („FTMO“ / „ftmo “)
create unique index if not exists zahlungsmittel_firma_norm on public.zahlungsmittel_firma (user_id, lower(btrim(firma)));
create index if not exists zahlungsmittel_firma_zm on public.zahlungsmittel_firma (zahlungsmittel_id);

alter table public.zahlungsmittel_firma enable row level security;
revoke all on public.zahlungsmittel_firma from anon, authenticated;
grant all on public.zahlungsmittel_firma to service_role;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'backup_reader') then
    execute 'grant select on public.zahlungsmittel_firma to backup_reader';
    execute 'drop policy if exists backup_reader_select on public.zahlungsmittel_firma';
    execute 'create policy backup_reader_select on public.zahlungsmittel_firma for select to backup_reader using (true)';
  end if;
end $$;

create or replace function public.transactions_zahlungsmittel_setzen()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  v_firma text;
begin
  -- UPDATE (Prüfer FI4): ein gesetztes Zahlungsmittel muss derselben ID gehören und aktiv sein — sonst bleibt der alte Wert; hat sich die ID
  -- geändert (Prüfer-Rest FI4), wird es leer statt den Wert der alten ID mitzunehmen
  if tg_op = 'UPDATE' then
    if new.zahlungsmittel_id is not distinct from old.zahlungsmittel_id and new.user_id is not distinct from old.user_id then
      return new;
    end if;
    if new.zahlungsmittel_id is not null
       and not exists (select 1 from public.zahlungsmittel z where z.id = new.zahlungsmittel_id and z.user_id = new.user_id and z.aktiv) then
      new.zahlungsmittel_id := case when new.user_id is not distinct from old.user_id then old.zahlungsmittel_id else null end;
    end if;
    return new;
  end if;
  -- INSERT: gewähltes Zahlungsmittel nur, wenn es dieser ID gehört und aktiv ist (sonst verworfen — ein Kauf wird nie abgelehnt)
  if new.zahlungsmittel_id is not null
     and not exists (select 1 from public.zahlungsmittel z where z.id = new.zahlungsmittel_id and z.user_id = new.user_id and z.aktiv) then
    new.zahlungsmittel_id := null;
  end if;
  if new.zahlungsmittel_id is null and new.kind = 'account_purchase' and new.user_id is not null then
    -- FI7: Firmen-Standard der ID (Firma aus der Buchung, sonst vom Konto)
    v_firma := nullif(btrim(coalesce(nullif(btrim(new.account_firm), ''), (select a.firm from public.accounts a where a.id = new.account_id))), '');
    if v_firma is not null then
      select f.zahlungsmittel_id into new.zahlungsmittel_id
        from public.zahlungsmittel_firma f
        join public.zahlungsmittel z on z.id = f.zahlungsmittel_id and z.user_id = new.user_id and z.aktiv
       where f.user_id = new.user_id and lower(btrim(f.firma)) = lower(v_firma)
       limit 1;
    end if;
    -- sonst der allgemeine Standard der ID
    if new.zahlungsmittel_id is null then
      select z.id into new.zahlungsmittel_id
        from public.zahlungsmittel z
       where z.user_id = new.user_id and z.standard and z.aktiv
       limit 1;
    end if;
  end if;
  return new;
end;
$$;

drop trigger if exists transactions_zahlungsmittel on public.transactions;
create trigger transactions_zahlungsmittel
  before insert or update of zahlungsmittel_id, user_id on public.transactions
  for each row execute function public.transactions_zahlungsmittel_setzen();
revoke all on function public.transactions_zahlungsmittel_setzen() from public, anon, authenticated;

-- Prüfer FI6: pending_payouts ist für den Besitzer per RLS schreibbar — ein Login könnte bank_zahlungsmittel_id auf ein Zahlungsmittel einer
-- anderen ID setzen. Regel wie bei transactions: nur ein Zahlungsmittel derselben ID; sonst Update = alter Wert (bei geänderter ID leer),
-- Insert = leer. Archivierte bleiben erlaubt (ein schon angekommener Payout darf auf einem später archivierten Konto stehen bleiben).
create or replace function public.pending_payouts_zahlungsmittel_pruefen()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  if new.bank_zahlungsmittel_id is null then
    return new;
  end if;
  if tg_op = 'UPDATE' and new.bank_zahlungsmittel_id is not distinct from old.bank_zahlungsmittel_id
     and new.user_id is not distinct from old.user_id then
    return new;
  end if;
  if not exists (select 1 from public.zahlungsmittel z where z.id = new.bank_zahlungsmittel_id and z.user_id = new.user_id) then
    new.bank_zahlungsmittel_id := case when tg_op = 'UPDATE' and new.user_id is not distinct from old.user_id
                                       then old.bank_zahlungsmittel_id else null end;
  end if;
  return new;
end;
$$;

drop trigger if exists pending_payouts_zahlungsmittel on public.pending_payouts;
create trigger pending_payouts_zahlungsmittel
  before insert or update of bank_zahlungsmittel_id, user_id on public.pending_payouts
  for each row execute function public.pending_payouts_zahlungsmittel_pruefen();
revoke all on function public.pending_payouts_zahlungsmittel_pruefen() from public, anon, authenticated;

commit;

-- Kontrolle: select user_id, firma, zahlungsmittel_id from public.zahlungsmittel_firma order by 1, 2;
-- Rückweg: drop trigger if exists pending_payouts_zahlungsmittel on public.pending_payouts;
--          drop function if exists public.pending_payouts_zahlungsmittel_pruefen();
--          drop table if exists public.zahlungsmittel_firma; danach sql/2026-11-30_fi4_kauf_zahlungsmittel.sql erneut einspielen (Trigger ohne Firmen-Stufe).
