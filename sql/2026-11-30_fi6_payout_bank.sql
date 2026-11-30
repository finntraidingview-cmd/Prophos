-- ============================================================================
-- Prophos: PAYOUT „AUF DER BANK ANGEKOMMEN“ (FI6 = Stufe 3 aus dem Konstrukt FI1, 30.11.2026)
--
-- Finn 30.11.2026 (FI1): „wenn ich einen Payout abhake bei Apex oder einen Payout anfrage bei Apex oder Topstep, dass ich einzeln sehe ‚es kam
-- jetzt auf die Bank‘“ und dazu: „Nur die Propfirms Apex und Topstep: nur da kommen die auf den Bankaccount … Rise kannst du weglassen, die
-- ziehen immer direkt aus der Wallet auf.“
--
--   payout_wege        Einstellung je Firma: Auszahlungsweg 'bank' (dritter Schritt „auf der Bank ✓“) oder 'keiner' (Standard für jede Firma
--                      ohne Zeile). Startwerte Apex Trader + Topstep = bank. Keine festen Namen im Code — eine weitere Firma = eine Zeile hier.
--   pending_payouts    + bank_angekommen_at (Tag des Eingangs) + bank_zahlungsmittel_id (auf welchem Konto der ID) — gesetzt per Klick im ID-Detail
--                      (Admin → Finanzen → Person aufklappen), nur für erhaltene Payouts einer Bank-Firma. Die Payout-Buchung (transactions,
--                      received_tx_id) bekommt dasselbe Zahlungsmittel. Saldo: wie bei Käufen (FI4) als „vorgemerkt“ bis zur nächsten Auszug-Buchung,
--                      nichts in bank_buchungen → keine Doppelbuchung.
-- Rechte wie die übrigen Finanz-Tabellen: RLS an, keine Policy für Logins, nur Service-Key (zahlungsmittel_app.py, Gate wie Bankkonto).
-- Idempotent.
-- ============================================================================
begin;

create table if not exists public.payout_wege (
  firma       text primary key,                                         -- wie accounts.firm / pending_payouts.account_firm
  weg         text not null default 'keiner' check (weg in ('bank', 'keiner')),
  updated_at  timestamptz not null default now()
);
alter table public.payout_wege enable row level security;
revoke all on public.payout_wege from anon, authenticated;
grant all on public.payout_wege to service_role;

insert into public.payout_wege (firma, weg) values ('Apex Trader', 'bank'), ('Topstep', 'bank')
on conflict (firma) do nothing;

alter table public.pending_payouts add column if not exists bank_angekommen_at date;
alter table public.pending_payouts add column if not exists bank_zahlungsmittel_id uuid references public.zahlungsmittel(id);

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'backup_reader') then
    execute 'grant select on public.payout_wege to backup_reader';
    execute 'drop policy if exists backup_reader_select on public.payout_wege';
    execute 'create policy backup_reader_select on public.payout_wege for select to backup_reader using (true)';
  end if;
end $$;

commit;

-- Kontrolle: select * from public.payout_wege;
-- select account_firm, count(*) filter (where bank_angekommen_at is not null) from public.pending_payouts group by 1;
-- Rückweg: alter table public.pending_payouts drop column if exists bank_zahlungsmittel_id, drop column if exists bank_angekommen_at;
--          drop table if exists public.payout_wege;
