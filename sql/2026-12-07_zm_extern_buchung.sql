-- Externe Buchung an einem Zahlungsmittel (Finn 07.12.2026: „Transaktion hinzufügen … wie zum Beispiel jetzt bei den Binance-Accounts …
-- an externe Leute, nicht nur interne Zahlungsmethoden, wie zum Beispiel eine Quotenzahlung, 500“). Bisher gab es nur Transfers zwischen
-- Zahlungsmitteln derselben ID und Bank-Buchungen an Konten — für Geld, das an jemanden außerhalb geht (oder von außen kommt), fehlte der Weg,
-- und das Firmen-Binance (Wallet mit Stand von Hand) hatte gar keine Buchung.
-- Eine Zeile = eine Bewegung mit Vorzeichen (− raus, + rein) in der Währung des Zahlungsmittels, Gegenpartei als Text.
-- Wirkung im Saldo (zahlungsmittel_app): Konto und Wallet mit Stand von Hand (Firmen-Binance) = Stand + externe Buchungen NACH dem Stichtag;
-- Wallet mit Live-Stand von der Chain = nur zur Info (die Chain zeigt die Zahlung schon, nie doppelt).
begin;

create table if not exists public.zm_extern_buchung (
  id                uuid primary key default gen_random_uuid(),
  zahlungsmittel_id uuid not null references public.zahlungsmittel(id) on delete cascade,
  user_id           uuid not null,
  datum             date not null,
  betrag            numeric(16,2) not null check (betrag <> 0),   -- − = raus an extern, + = rein von extern
  waehrung          text not null,
  gegenpartei       text not null,                                -- z. B. „Quotenzahlung“, „Max Muster“
  notiz             text,
  angelegt_von      text,
  created_at        timestamptz not null default now()
);
create index if not exists zm_extern_buchung_zm_idx on public.zm_extern_buchung (zahlungsmittel_id);

-- nur Backend (Service-Key) — Vorfall 24.11.2026: jede neue Tabelle sofort mit RLS + revoke
alter table public.zm_extern_buchung enable row level security;
revoke all on public.zm_extern_buchung from anon, authenticated;

commit;

-- Rückweg:
-- drop table if exists public.zm_extern_buchung;
