-- ============================================================================
-- Prophos: ZAHLUNGSMITTEL-ART wallet | konto (FI3, 30.11.2026, nach Finns Ansage zu FI2)
--
-- Finn 30.11.2026: „Meta Wallet ist auch ein Zahlungsmittel, OKX-Accounts sind ein Zahlungsmittel, eine Krypto-Bank ist ein Zahlungsmittel. Die
-- Meta Wallet behält die klassische Meta-Wallet-Logik, die schon besteht … Es soll also EINMAL Zahlungsmittel geben, darin einmal die
-- Meta-Wallet-Struktur, wie sie schon besteht, und einmal die neue Struktur — sowas wie ein Bankkonto oder ein OKX-Account, die alle gleich
-- verwendet werden.“
--
--   art = 'wallet'  On-Chain-Wallet (id_wallets/wallet_tx, unverändert) — wallet_adresse Pflicht
--   art = 'konto'   alles mit Saldo aus Buchungen (Bankkonto, Revolut, OKX-Account, Krypto-Bank …) — gespeichert als bank_konten-Zeile
--                   (bank_konto_id), dieselben Buchungen und Kontoauszüge wie bisher
-- Genau ein Standard je ID bleibt (Index aus FI2), egal welcher Art. Stufe 2 bucht Konto-Käufe auf jedes Zahlungsmittel, auch eine Wallet.
--
-- Bestand (43 Zeilen, FI2): art aus der Verknüpfung abgeleitet — wallet_adresse → 'wallet', sonst 'konto'.
-- Rechte unverändert wie FI2 (RLS an, keine Policy, nur Service-Key). Idempotent.
-- ============================================================================
begin;

alter table public.zahlungsmittel add column if not exists art text;

update public.zahlungsmittel
   set art = case when wallet_adresse is not null then 'wallet' else 'konto' end
 where art is null;

alter table public.zahlungsmittel alter column art set default 'konto';
alter table public.zahlungsmittel alter column art set not null;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'zahlungsmittel_art_check' and conrelid = 'public.zahlungsmittel'::regclass) then
    alter table public.zahlungsmittel add constraint zahlungsmittel_art_check check (art in ('wallet', 'konto'));
  end if;
  -- eine Wallet ohne Adresse wäre nicht lesbar (Bestände kommen von der Chain) — die App legt sie immer mit Adresse an
  if not exists (select 1 from pg_constraint where conname = 'zahlungsmittel_wallet_mit_adresse' and conrelid = 'public.zahlungsmittel'::regclass) then
    alter table public.zahlungsmittel add constraint zahlungsmittel_wallet_mit_adresse check (art <> 'wallet' or wallet_adresse is not null);
  end if;
  -- und umgekehrt: ein Konto trägt nie eine Wallet-Adresse (Review FI3: eine ohne art gespeicherte Wallet bekäme sonst still den Default 'konto')
  if not exists (select 1 from pg_constraint where conname = 'zahlungsmittel_konto_ohne_adresse' and conrelid = 'public.zahlungsmittel'::regclass) then
    alter table public.zahlungsmittel add constraint zahlungsmittel_konto_ohne_adresse check (art <> 'konto' or wallet_adresse is null);
  end if;
end $$;

commit;

-- Kontrolle (Stand 30.11.2026: 24 wallet, 19 konto):
-- select art, count(*), count(*) filter (where wallet_adresse is not null) as mit_adresse, count(*) filter (where bank_konto_id is not null) as mit_konto
--   from public.zahlungsmittel group by 1;
-- Reihenfolge: zuerst den Code (Railway), dann diese Datei — beides geht auch umgekehrt, die Constraints fangen eine falsch eingeordnete Zeile ab.
-- Rückweg: alter table public.zahlungsmittel drop constraint if exists zahlungsmittel_konto_ohne_adresse, drop constraint if exists zahlungsmittel_wallet_mit_adresse,
--          drop constraint if exists zahlungsmittel_art_check, drop column if exists art;
