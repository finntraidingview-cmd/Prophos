-- ============================================================================
-- Prophos: TRANSFER ZWISCHEN ZAHLUNGSMITTELN (FI14, 30.11.2026) — NUR ANGELEGT, NICHT EINGESPIELT
--
-- Finn 30.11.2026: „Wenn ich Geld von Revolut auf sein OKX schicke, will ich von Konten Transaktionen transferieren können … so und so viel Euro
-- wurden geschickt, und so und so viel Dollar kam raus.“
--
-- Ein Transfer verbindet zwei Zahlungsmittel DERSELBEN ID: Konto ↔ Konto, Konto ↔ Wallet, Wallet ↔ Wallet. Gesendet (Betrag + Währung der Quelle)
-- und angekommen (Betrag + Währung des Ziels) stehen getrennt, die Differenz in € (Gebühr/Kursdifferenz) wird beim Buchen mitgeschrieben.
--
-- WARUM DIE WALLET-SEITE NICHTS BUCHT (kein Doppelzählen): Der Stand eines On-Chain-Wallets kommt live von der Chain (wallet_snapshots / Live-Abfrage),
-- jede Bewegung steht ohnehin in wallet_tx. Kommt der Transfer on-chain an, ist er schon im Live-Stand. Darum schreibt ein Transfer nur auf
-- KONTO-Seiten eine bank_buchungen-Zeile (art 'Umbuchung', umbuchung_id = zm_transfer.id, wie die FI12-Umbuchung). Auf der Wallet-Seite ist er nur
-- eine Zuordnung (wallet_tx_von / wallet_tx_nach = tx_key der on-chain-Bewegung, falls gefunden) — er ändert keinen Saldo.
--
-- Löschen: zm_transfer weg → seine bank_buchungen weg (Trigger); eine Umbuchungs-Zeile über die Bank-Seite gelöscht (bank_app nimmt alle Zeilen
-- derselben umbuchung_id) → der Transfer geht mit (Trigger). Beides in derselben Transaktion.
-- Buchen: RPC zm_transfer_buchen schreibt Transfer + Bank-Zeilen in EINER Transaktion (alles oder nichts). Nur Service-Key (Backend).
-- Idempotent.
-- ============================================================================
begin;

create table if not exists public.zm_transfer (
  id            uuid primary key default gen_random_uuid(),
  user_id       uuid not null,
  von_zm        uuid not null references public.zahlungsmittel(id) on delete restrict,
  nach_zm       uuid not null references public.zahlungsmittel(id) on delete restrict,
  datum         date not null,
  betrag        numeric(16,2) not null check (betrag > 0),        -- gesendet, in waehrung (Quelle)
  waehrung      text not null,
  betrag_an     numeric(16,2) not null check (betrag_an > 0),     -- angekommen, in waehrung_an (Ziel)
  waehrung_an   text not null,
  fx_eur        numeric(12,6),                                     -- € je $ beim Buchen (EZB-Referenzkurs)
  gebuehr_eur   numeric(16,2),                                     -- gesendet − angekommen, in €
  notiz         text,
  wallet_tx_von text,                                              -- tx_key in wallet_tx (on-chain-Ausgang), falls zugeordnet
  wallet_tx_nach text,                                             -- tx_key in wallet_tx (on-chain-Eingang), falls zugeordnet
  angelegt_von  text,
  created_at    timestamptz not null default now(),
  constraint zm_transfer_zwei check (von_zm <> nach_zm)
);
create index if not exists zm_transfer_von_idx on public.zm_transfer (von_zm);
create index if not exists zm_transfer_nach_idx on public.zm_transfer (nach_zm);
create index if not exists zm_transfer_user_idx on public.zm_transfer (user_id);

-- nur Backend (Service-Key) — Vorfall 24.11.2026: jede neue Tabelle sofort mit RLS + revoke
alter table public.zm_transfer enable row level security;
revoke all on public.zm_transfer from anon, authenticated;

-- Transfer weg → seine Bank-Zeilen weg
create or replace function public.zm_transfer_nach_loeschen() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  delete from public.bank_buchungen where umbuchung_id = old.id;
  return old;
end $$;
drop trigger if exists zm_transfer_loeschen on public.zm_transfer;
create trigger zm_transfer_loeschen after delete on public.zm_transfer
  for each row execute function public.zm_transfer_nach_loeschen();

-- Bank-Zeile eines Transfers weg (Bank-Seite löscht das ganze Paar) → Transfer weg
create or replace function public.bank_buchung_transfer_mitloeschen() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if old.umbuchung_id is not null then
    delete from public.zm_transfer where id = old.umbuchung_id;
  end if;
  return old;
end $$;
drop trigger if exists bank_buchung_transfer_mitloeschen on public.bank_buchungen;
create trigger bank_buchung_transfer_mitloeschen after delete on public.bank_buchungen
  for each row when (old.umbuchung_id is not null) execute function public.bank_buchung_transfer_mitloeschen();

-- Buchen in EINER Transaktion: Transfer-Zeile + Bank-Zeilen der Konto-Seiten (p_von_konto / p_nach_konto null = Wallet-Seite, nichts gebucht)
create or replace function public.zm_transfer_buchen(
  p_user uuid, p_von uuid, p_nach uuid, p_datum date,
  p_betrag numeric, p_waehrung text, p_betrag_an numeric, p_waehrung_an text,
  p_fx numeric, p_gebuehr numeric, p_notiz text,
  p_von_konto uuid, p_nach_konto uuid, p_text_von text, p_text_nach text,
  p_wallet_tx_von text, p_wallet_tx_nach text, p_angelegt text
) returns uuid
language plpgsql security definer set search_path = public as $$
declare v_id uuid;
begin
  if not exists (select 1 from public.zahlungsmittel where id = p_von and user_id = p_user)
     or not exists (select 1 from public.zahlungsmittel where id = p_nach and user_id = p_user) then
    raise exception 'zm_transfer: Zahlungsmittel gehören nicht zu derselben ID';
  end if;
  insert into public.zm_transfer (user_id, von_zm, nach_zm, datum, betrag, waehrung, betrag_an, waehrung_an, fx_eur, gebuehr_eur, notiz,
                                  wallet_tx_von, wallet_tx_nach, angelegt_von)
  values (p_user, p_von, p_nach, p_datum, round(p_betrag, 2), p_waehrung, round(p_betrag_an, 2), p_waehrung_an, p_fx, round(p_gebuehr, 2), p_notiz,
          p_wallet_tx_von, p_wallet_tx_nach, p_angelegt)
  returning id into v_id;
  if p_von_konto is not null then
    insert into public.bank_buchungen (konto_id, datum, betrag, art, quelle, umbuchung_id, text, angelegt_von)
    values (p_von_konto, p_datum, -round(p_betrag, 2), 'Umbuchung', 'hand', v_id, left(p_text_von, 300), p_angelegt);
  end if;
  if p_nach_konto is not null then
    insert into public.bank_buchungen (konto_id, datum, betrag, art, quelle, umbuchung_id, text, angelegt_von)
    values (p_nach_konto, p_datum, round(p_betrag_an, 2), 'Umbuchung', 'hand', v_id, left(p_text_nach, 300), p_angelegt);
  end if;
  return v_id;
end $$;
revoke all on function public.zm_transfer_buchen(uuid, uuid, uuid, date, numeric, text, numeric, text, numeric, numeric, text, uuid, uuid, text, text, text, text, text)
  from public, anon, authenticated;
revoke all on function public.zm_transfer_nach_loeschen() from public, anon, authenticated;
revoke all on function public.bank_buchung_transfer_mitloeschen() from public, anon, authenticated;

commit;

-- Kontrolle: select count(*), sum(gebuehr_eur) from public.zm_transfer;
-- Rückweg:
--   drop trigger if exists bank_buchung_transfer_mitloeschen on public.bank_buchungen;
--   drop function if exists public.bank_buchung_transfer_mitloeschen();
--   drop function if exists public.zm_transfer_buchen(uuid, uuid, uuid, date, numeric, text, numeric, text, numeric, numeric, text, uuid, uuid, text, text, text, text, text);
--   drop table if exists public.zm_transfer;   -- Trigger zm_transfer_loeschen + Funktion zm_transfer_nach_loeschen gehen mit der Tabelle bzw. danach:
--   drop function if exists public.zm_transfer_nach_loeschen();
--   Hinweis: die Bank-Zeilen bestehender Transfers bleiben dann als normale Umbuchung (umbuchung_id) stehen.
