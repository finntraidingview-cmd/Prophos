-- ============================================================================
-- Prophos: ZAHLUNGSMITTEL je ID (FI2, Stufe 1 aus dem Konstrukt FI1, 30.11.2026)
--
-- Finn 30.11.2026: „Jeder einzelne Kunde hat einmal seine Meta Wallet. Dann kann man verschiedene Sachen hinzufügen … Die sind alle vom
-- Prinzip her gleich aufgebaut — wie Zahlungsmethoden bei Companies, wo man sagen kann: das ist das Default-Zahlungsmittel.“
-- Und auf die Rückfrage: „Gleicher Aufbau … Ich füge einfach ein Finanzmittel hinzu und benenne es, z. B. ‚Revolut-Account‘ — jeder Kunde
-- kann unendlich viele haben. Jedes ist genau gleich aufgebaut, eines ist das Default-Zahlungsmittel.“
--
--   zahlungsmittel   je ID beliebig viele: Name (frei), Währung, Kennung/Notiz (optional), genau eines Standard. KEINE Arten-Liste.
--                    Optional verknüpft mit einem vorhandenen Bankkonto (bank_konten) oder einer Wallet-Adresse (id_wallets) — nur als
--                    Verweis, die IBAN bzw. Adresse wird nicht kopiert. Archivieren statt löschen, sobald etwas darauf gebucht ist.
--   transactions.zahlungsmittel_id   neu, leer. Stufe 2 (Konto-Kauf bucht auf den Standard) füllt sie; alte Käufe bleiben leer
--                    (Finn 30.11.: keine Antwort → Vorschlag „lassen, nur neue Käufe zuordnen“). Jetzt schon angelegt, damit „Entfernen nur
--                    ohne Buchungen“ von Anfang an dieselbe Regel prüft und ein Zahlungsmittel mit Buchungen nie gelöscht werden kann (Fremdschlüssel).
--
-- Rechte wie bank_*: RLS an, KEINE Policy für Logins, Rechte entzogen → nur app.py (zahlungsmittel_app.py, Service-Key, Gate wie
-- Bankkonto: Finn + Pascal alle HT-IDs, ein Verwalter nur seine Gruppe).
-- Startbefüllung NUR für IDs der Gruppe Hermann Technologies (Gruppe ohne Verwalter); die Gruppe Emin wird nicht angefasst.
-- Keine Personendaten in dieser Datei. Idempotent: zweimal laufen lassen ändert nichts.
-- ============================================================================
begin;

create table if not exists public.zahlungsmittel (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid not null references auth.users(id) on delete cascade,      -- die ID (Kunde)
  name           text not null check (length(btrim(name)) between 1 and 80),    -- frei, z. B. „Revolut-Account“, „Meta Wallet“
  waehrung       text not null default 'EUR' check (waehrung in ('EUR','USD','USDT','USDC','AED','GBP')),
  kennung        text check (kennung is null or length(kennung) <= 120),         -- optional, z. B. letzte Stellen, Kartenname
  notiz          text check (notiz is null or length(notiz) <= 300),
  standard       boolean not null default false,
  aktiv          boolean not null default true,
  bank_konto_id  uuid references public.bank_konten(id) on delete set null,      -- optionaler Verweis (keine IBAN-Kopie)
  wallet_adresse text,                                                            -- optionaler Verweis: Adresse wie in id_wallets, klein
  angelegt_von   text,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now(),
  constraint zahlungsmittel_standard_nur_aktiv check (not standard or aktiv)      -- ein archiviertes ist nie Standard
);
create index if not exists zahlungsmittel_user_idx on public.zahlungsmittel (user_id);
-- genau EIN Standard je ID (ein zweiter scheitert hier statt still zwei Standards zu haben)
create unique index if not exists zahlungsmittel_ein_standard on public.zahlungsmittel (user_id) where standard;
-- je ID jedes Bankkonto / jede Wallet-Adresse höchstens einmal verknüpft (trägt auch die idempotente Startbefüllung)
create unique index if not exists zahlungsmittel_bank_einmal on public.zahlungsmittel (user_id, bank_konto_id) where bank_konto_id is not null;
create unique index if not exists zahlungsmittel_wallet_einmal on public.zahlungsmittel (user_id, wallet_adresse) where wallet_adresse is not null;

alter table public.zahlungsmittel enable row level security;
revoke all on public.zahlungsmittel from anon, authenticated;
grant all on public.zahlungsmittel to service_role;

-- Backup-Agent liest wie bei allen Tabellen mit (wie sql/2026-11-24_bk1_bankkonten.sql)
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'backup_reader') then
    execute 'grant select on public.zahlungsmittel to backup_reader';
    execute 'drop policy if exists backup_reader_select on public.zahlungsmittel';
    execute 'create policy backup_reader_select on public.zahlungsmittel for select to backup_reader using (true)';
  end if;
end $$;

-- Stufe 2 bucht hier hinein. Standard-Verhalten (no action): ein Zahlungsmittel mit Buchungen lässt sich nicht löschen (die App archiviert
-- dann). Bewusst NICHT restrict (Review FI2): restrict prüft sofort und ließe das Löschen eines ganzen Logins scheitern, obwohl dessen
-- transactions in derselben Anweisung mitgehen; no action prüft erst am Ende der Anweisung.
alter table public.transactions add column if not exists zahlungsmittel_id uuid
  references public.zahlungsmittel(id);
create index if not exists transactions_zahlungsmittel_idx on public.transactions (zahlungsmittel_id) where zahlungsmittel_id is not null;

-- ── STARTBEFÜLLUNG (nur HT-IDs) ──────────────────────────────────────────────
-- a) jedes Bankkonto einer HT-ID wird ein Zahlungsmittel: Name = Bank (sonst „Bankkonto“) · Zweck, Währung wie das Konto
insert into public.zahlungsmittel (user_id, name, waehrung, bank_konto_id, aktiv, angelegt_von)
select b.user_id,
       left(coalesce(nullif(btrim(b.bank), ''), 'Bankkonto') || ' · ' || b.zweck, 80),
       b.waehrung, b.id, b.aktiv, 'start-fi2'
  from public.bank_konten b
  join public.id_gruppe_mitglied m on m.user_id = b.user_id
  join public.id_gruppen g on g.id = m.gruppe_id and g.verwalter_user_id is null      -- Hermann Technologies
 where not exists (select 1 from public.zahlungsmittel z where z.user_id = b.user_id and z.bank_konto_id = b.id);

-- b) jede Wallet-ADRESSE einer HT-ID wird ein Zahlungsmittel (dieselbe Adresse auf mehreren Chains = eines). Name = Label der Wallet,
--    sonst „Meta Wallet“ (mehrere ohne Label: „Meta Wallet 2“, „… 3“ in der Reihenfolge des Anlegens). Währung USDT wie die Wallet-Ansicht.
--    Die Adresse steht klein geschrieben — nur ein Verweis zum Wiederfinden (Abgleich beidseitig mit lower()), keine Zieladresse zum Senden
--    (Solana/Tron unterscheiden Groß/Klein; die echte Adresse bleibt in id_wallets).
insert into public.zahlungsmittel (user_id, name, waehrung, wallet_adresse, angelegt_von)
select a.uid,
       left(coalesce(a.label, 'Meta Wallet' || case when a.nr_ohne > 1 then ' ' || a.nr_ohne else '' end), 80),
       'USDT', a.adresse, 'start-fi2'
  from (select w.uid, w.adresse, w.label, w.erst,
               row_number() over (partition by w.uid, (w.label is null) order by w.erst, w.adresse) as nr_ohne
          from (select m.user_id as uid, lower(btrim(iw.address)) as adresse,
                       max(nullif(btrim(iw.label), '')) as label, min(iw.created_at) as erst
                  from public.id_wallets iw
                  join public.id_gruppe_mitglied m on m.user_id::text = iw.person_uid
                  join public.id_gruppen g on g.id = m.gruppe_id and g.verwalter_user_id is null   -- Hermann Technologies
                 where coalesce(btrim(iw.address), '') <> ''
                 group by m.user_id, lower(btrim(iw.address))) w) a
 where not exists (select 1 from public.zahlungsmittel z where z.user_id = a.uid and z.wallet_adresse = a.adresse);

-- c) Standard je HT-ID, die noch keinen hat: das erste aktive Account-Kauf-Bankkonto (damit bezahlt HT heute die Käufe), sonst das
--    älteste aktive Zahlungsmittel. Finn stellt es in Admin → Finanzen → Zahlungsmittel mit „als Standard“ um.
update public.zahlungsmittel z set standard = true, updated_at = now()
  from (select distinct on (zz.user_id) zz.id
          from public.zahlungsmittel zz
          left join public.bank_konten b on b.id = zz.bank_konto_id
          join public.id_gruppe_mitglied m on m.user_id = zz.user_id
          join public.id_gruppen g on g.id = m.gruppe_id and g.verwalter_user_id is null
         where zz.aktiv
           and not exists (select 1 from public.zahlungsmittel s where s.user_id = zz.user_id and s.standard)
         order by zz.user_id, (b.zweck = 'Account-Kauf') desc nulls last, zz.created_at, zz.id) w
 where z.id = w.id;

commit;

-- Kontrolle:
-- select count(*) as zahlungsmittel, count(distinct user_id) as ids, count(*) filter (where standard) as standards,
--        count(*) filter (where bank_konto_id is not null) as aus_bank, count(*) filter (where wallet_adresse is not null) as aus_wallet
--   from public.zahlungsmittel;
-- select user_id from public.zahlungsmittel group by 1 having count(*) filter (where standard) <> 1;   -- muss leer sein
--
-- Rückweg: alter table public.transactions drop column if exists zahlungsmittel_id; drop table if exists public.zahlungsmittel;
