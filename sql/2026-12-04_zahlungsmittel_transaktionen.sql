-- ============================================================================
-- Prophos: ZAHLUNGSMITTEL-JOURNAL — jede Transaktion jedes Kunden (ENTWURF, 04.12.2026)
--
-- !!! ENTWURF — NOCH NICHT AUSFÜHREN. Erst nach Finns OK zur Demo demo/zahlungsmittel.html. !!!
--
-- Finn 04.12.2026: „Jede einzelne Transaktion jedes Kunden tracken, damit die Buchhaltung darauf aufbauen kann.“
-- Grundsatz: jede Buchung hat Von, An, Betrag, Währung, Datum, Art, Notiz. Stand = Startstand + Buchungen.
--
-- Was es schon gibt (wird weiterbenutzt, nicht doppelt gebaut):
--   zahlungsmittel          (FI2/FI3)  je ID: Name, Art wallet|konto, Währung, ★ Standard
--   zahlungsmittel_stand    (FI9)      Startstand je Zahlungsmittel mit Stichtag  → bleibt der „Startstand“
--   transactions.zahlungsmittel_id (FI4) Kauf mit Zahlungsmittel                  → Kauf-Buchung per Trigger (unten)
--   zm_transfer             (FI14)     Transfer, aber NUR innerhalb einer ID und nur mit Bankkonto dahinter
--   zahlungsmittel_firma    (FI7)      Vorwahl je ID × Prop-Firma; Trigger transactions_zahlungsmittel wählt beim Kauf:
--                                      gewählt > Firmen-Vorwahl > ★ Standard > leer. Bleibt so — die Kauf-Buchung unten (Trigger
--                                      zm_buchung_aus_kauf, AFTER) übernimmt einfach das Zahlungsmittel, das dieser BEFORE-Trigger gesetzt hat.
--                                      Nachtrag 04.12.2026: Finn will die Vorwahl je Kunde × Firma auch in der neuen Übersicht pflegen
--                                      (Demo: Kunde anklicken) — dafür ist keine neue Tabelle nötig. Firmen-Zahlungsmittel (inhaber 'firma',
--                                      ohne user_id) haben keine Vorwahl je Firma, Käufe laufen immer über einen Kunden.
--
-- Was fehlt und hier dazukommt:
--   1. Firmen-Zahlungsmittel ohne Kunde (Binance-Firmenkonto, Rise): zahlungsmittel.inhaber = 'firma', user_id leer.
--   2. EIN Journal zm_buchungen für alle Arten: kauf | payout | transfer | einzahlung | auszahlung | korrektur.
--      Transfers dürfen über Kunden-Grenzen gehen (Binance-Firmenkonto → Kunde · Revolut).
--   4. Payout-Ziel (Nachtrag 04.12.2026, Finn: „Wenn man Payout anfragt, kann man immer gleich noch auswählen, auf welches Zahlungsmittel der
--      Payout kommt. Das muss auch standardmäßig sein“): pending_payouts.ziel_zahlungsmittel_id schon beim Anfragen, Vorwahl je ID × Firma in
--      zahlungsmittel_firma_payout (eigene Tabelle neben FI7, weil das Ziel ein anderes Zahlungsmittel sein kann als die Kaufquelle).
--      Bisher: FI6 bank_zahlungsmittel_id (erst beim Ankommen, nur Bank-Firmen) und ZM1 payout_eingang (ein Ziel je ID, ohne Firma).
--   5. BASISWÄHRUNG $ (Nachtrag 04.12.2026, Finn: „Wir machen nur Dollar … Man kann Zahlungsmitteln auch Euro geben, aber standardmäßig
--      Dollar … dieses Euro rechnen wir immer um“): zm_buchungen.betrag ist IMMER in $. Ein EUR-Zahlungsmittel bekommt den Betrag zum Kurs
--      der Buchung (kurs_eur = $ je €) umgerechnet; Summen über Zahlungsmittel nur in $ (zm_saldo.stand_usd). Neue Zahlungsmittel: USD.
--      USDT/USDC zählen 1:1 als $. Kurs: zm_kurs (Tageswert, vom Backend aus dem EZB-Kurs FI12 geschrieben), Rückfall 1,17.
--   3. View zm_saldo: Stand je Zahlungsmittel = jüngster Startstand + Σ Buchungen nach dessen Stichtag.
--
-- Bewusst einfach: der Stand hängt NICHT mehr an Bank-Auszügen/„vorgemerkt“ (FI9-Rechnung). Auszüge bleiben der Abgleich
-- (stimmt der Prophos-Stand mit der Bank?), nicht die Quelle. zm_transfer wird unten einmalig ins Journal übernommen und
-- danach nicht mehr beschrieben (Backend schreibt nur noch zm_buchungen).
--
-- Idempotent. Im Supabase SQL Editor ausführen (Projekt gxhkannmzpyuepxlepta).
-- ============================================================================
begin;

-- ── 1. Firmen-Zahlungsmittel ────────────────────────────────────────────────────────────────────────────────────────────────
-- Binance-Firmenkonto gehört Hermann Technologies, keinem Kunden. inhaber='firma' + firma (Gruppe), user_id darf dann leer sein.
alter table public.zahlungsmittel add column if not exists inhaber text not null default 'kunde';
alter table public.zahlungsmittel add column if not exists firma   text;                       -- z. B. 'Hermann Technologies'
alter table public.zahlungsmittel alter column user_id drop not null;
do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'zahlungsmittel_inhaber_check' and conrelid = 'public.zahlungsmittel'::regclass) then
    alter table public.zahlungsmittel add constraint zahlungsmittel_inhaber_check check (
      (inhaber = 'kunde' and user_id is not null) or (inhaber = 'firma' and firma is not null));
  end if;
end $$;
-- Rise (zahlt fast alles für Finn) und die Karte stehen als normale Zahlungsmittel-Art 'konto' — Name frei („Rise“, „Karte“).
-- Darum keine neue Art; die Währungsliste (EUR, USD, USDT, USDC, AED, GBP) bleibt wie in FI2.

-- Basiswährung $: neue Zahlungsmittel standardmäßig USD (EUR bleibt wählbar). Bestehende Zeilen bleiben, wie sie sind.
alter table public.zahlungsmittel alter column waehrung set default 'USD';

-- Kurs $ je € (ein Wert je Tag). Das Backend schreibt ihn aus dem EZB-Referenzkurs (FI12 kurs_heute, dort € je $ → hier 1/fx).
create table if not exists public.zm_kurs (
  tag         date primary key,
  usd_je_eur  numeric(12,6) not null check (usd_je_eur > 0),
  quelle      text,
  created_at  timestamptz not null default now()
);
alter table public.zm_kurs enable row level security;
revoke all on public.zm_kurs from anon, authenticated;
grant all on public.zm_kurs to service_role;
create or replace function public.zm_kurs_eur(p_tag date default null) returns numeric
language sql stable security definer set search_path = public as $$
  select coalesce((select k.usd_je_eur from public.zm_kurs k where k.tag <= coalesce(p_tag, current_date) order by k.tag desc limit 1), 1.17)
$$;
-- Betrag in Währung w → $ (EUR zum Kurs des Tages, alles andere 1:1)
create or replace function public.zm_in_usd(p_betrag numeric, p_waehrung text, p_tag date default null) returns numeric
language sql stable security definer set search_path = public as $$
  select round(abs(p_betrag) * case when upper(coalesce(p_waehrung, 'USD')) = 'EUR' then public.zm_kurs_eur(p_tag) else 1 end, 2)
$$;

-- zahlungsmittel_stand braucht für Firmen-Zahlungsmittel ebenfalls kein user_id
alter table public.zahlungsmittel_stand alter column user_id drop not null;

-- ── 2. Das Journal ─────────────────────────────────────────────────────────────────────────────────────────────────────────
-- Eine Zeile = eine Bewegung. von_zm / an_zm zeigen auf Zahlungsmittel; leer = außerhalb von Prophos:
--   kauf        von_zm = Zahlungsmittel des Kunden, an_zm leer (extern = Prop-Firma), transaction_id = der Kauf
--   transfer    von_zm und an_zm gesetzt (auch verschiedene Kunden / Firma)
--   einzahlung  an_zm gesetzt, von_zm leer (Geld kommt von außen, z. B. Payout, Kunde zahlt ein)
--   auszahlung  von_zm gesetzt, an_zm leer (Geld geht raus, z. B. Kundenzahlung am 1.)
--   korrektur   genau eine Seite gesetzt; an = +, von = −
create table if not exists public.zm_buchungen (
  id              uuid primary key default gen_random_uuid(),
  art             text not null check (art in ('kauf','payout','transfer','einzahlung','auszahlung','korrektur')),
  von_zm          uuid references public.zahlungsmittel(id) on delete restrict,
  an_zm           uuid references public.zahlungsmittel(id) on delete restrict,
  betrag          numeric(16,2) not null check (betrag > 0),                 -- IMMER in $ (Basiswährung)
  betrag_orig     numeric(16,2),                                             -- so eingegeben, falls nicht in $ (z. B. Kauf in €)
  waehrung_orig   text not null default 'USD',
  kurs_eur        numeric(12,6) not null default public.zm_kurs_eur(),       -- $ je € beim Buchen — die €-Seite bleibt damit fest
  datum           date not null,
  notiz           text check (notiz is null or length(notiz) <= 300),
  gegenseite      text check (gegenseite is null or length(gegenseite) <= 120),  -- extern frei: „FTMO“, „Bank Pascal“
  transaction_id  uuid unique references public.transactions(id) on delete cascade, -- nur art kauf: Kauf löschen = Buchung weg
  payout_id       uuid unique references public.pending_payouts(id) on delete cascade, -- nur art payout: „erhalten“ zurück = Buchung weg
  quelle          text not null default 'hand' check (quelle in ('hand','kauf','payout','dragdrop','fi14','auszug')),
  angelegt_von    text,
  created_at      timestamptz not null default now(),
  constraint zm_buchungen_seiten check (
    case art
      when 'kauf'       then von_zm is not null and an_zm is null
      when 'payout'     then von_zm is null     and an_zm is not null   -- von extern = Prop-Firma (gegenseite)
      when 'transfer'   then von_zm is not null and an_zm is not null and von_zm <> an_zm
      when 'einzahlung' then von_zm is null     and an_zm is not null
      when 'auszahlung' then von_zm is not null and an_zm is null
      when 'korrektur'  then (von_zm is null) <> (an_zm is null)
    end)
);
create index if not exists zm_buchungen_von_idx   on public.zm_buchungen (von_zm, datum desc) where von_zm is not null;
create index if not exists zm_buchungen_an_idx    on public.zm_buchungen (an_zm,  datum desc) where an_zm  is not null;
create index if not exists zm_buchungen_datum_idx on public.zm_buchungen (datum desc, created_at desc);

-- Zugriff wie alle zm-Tabellen: nur Backend (service_role) — das Gate sitzt in zahlungsmittel_app.py (K._gate)
alter table public.zm_buchungen enable row level security;
revoke all on public.zm_buchungen from anon, authenticated;
grant all on public.zm_buchungen to service_role;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'backup_reader') then
    execute 'grant select on public.zm_buchungen to backup_reader';
    execute 'drop policy if exists backup_reader_select on public.zm_buchungen';
    execute 'create policy backup_reader_select on public.zm_buchungen for select to backup_reader using (true)';
  end if;
end $$;

-- ── 3. Kauf → Buchung (Trigger auf transactions) ───────────────────────────────────────────────────────────────────────────
-- Wie bisher bekommt jeder Kauf ein Zahlungsmittel (FI4, ★ Standard vorausgewählt). Ist eines gesetzt, steht der Kauf als
-- Buchung im Journal; Zahlungsmittel geändert → Buchung zieht mit; Zahlungsmittel weg → Buchung weg.
create or replace function public.zm_buchung_aus_kauf() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.kind <> 'account_purchase' or new.zahlungsmittel_id is null then
    delete from public.zm_buchungen where transaction_id = new.id;
    return new;
  end if;
  insert into public.zm_buchungen (art, von_zm, betrag, betrag_orig, waehrung_orig, kurs_eur, datum, notiz, gegenseite, transaction_id, quelle, angelegt_von)
  values ('kauf', new.zahlungsmittel_id,
          public.zm_in_usd(new.amount, new.currency, (coalesce(new.occurred_at, now()) at time zone 'Asia/Dubai')::date),
          abs(new.amount), upper(coalesce(new.currency, 'USD')),
          public.zm_kurs_eur((coalesce(new.occurred_at, now()) at time zone 'Asia/Dubai')::date),
          (coalesce(new.occurred_at, now()) at time zone 'Asia/Dubai')::date,
          nullif(btrim(coalesce(new.account_name, '')), ''), new.account_firm, new.id, 'kauf', 'trigger')
  on conflict (transaction_id) do update
     set von_zm = excluded.von_zm, betrag = excluded.betrag, betrag_orig = excluded.betrag_orig, waehrung_orig = excluded.waehrung_orig,
         kurs_eur = excluded.kurs_eur, datum = excluded.datum, notiz = excluded.notiz, gegenseite = excluded.gegenseite;
  return new;
end $$;
drop trigger if exists zm_buchung_aus_kauf on public.transactions;
create trigger zm_buchung_aus_kauf
  after insert or update of zahlungsmittel_id, amount, currency, occurred_at, kind on public.transactions
  for each row execute function public.zm_buchung_aus_kauf();

-- Bestehende Käufe mit Zahlungsmittel einmalig übernehmen
insert into public.zm_buchungen (art, von_zm, betrag, betrag_orig, waehrung_orig, kurs_eur, datum, notiz, gegenseite, transaction_id, quelle, angelegt_von)
select 'kauf', t.zahlungsmittel_id, public.zm_in_usd(t.amount, t.currency, (t.occurred_at at time zone 'Asia/Dubai')::date),
       abs(t.amount), upper(coalesce(t.currency, 'USD')), public.zm_kurs_eur((t.occurred_at at time zone 'Asia/Dubai')::date),
       (t.occurred_at at time zone 'Asia/Dubai')::date,
       nullif(btrim(coalesce(t.account_name, '')), ''), t.account_firm, t.id, 'kauf', 'start-journal'
  from public.transactions t
 where t.kind = 'account_purchase' and t.zahlungsmittel_id is not null
on conflict (transaction_id) do nothing;

-- ── 3b. Payout-Ziel je ID × Firma + Payout → Buchung ───────────────────────────────────────────────────────────────────────
-- Vorwahl beim Anfragen: zahlungsmittel_firma_payout (ID × Firma) > payout_eingang (ZM1) > ★ standard > leer. Gebaut wie FI7.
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

-- Ziel schon beim Anfragen. Leer bleibt erlaubt (alte Zeilen, Kunde ohne Zahlungsmittel) — dann fragt „erhalten“ wie bisher.
alter table public.pending_payouts add column if not exists ziel_zahlungsmittel_id uuid references public.zahlungsmittel(id) on delete set null;

create or replace function public.pending_payouts_ziel_setzen() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  -- gewähltes Ziel nur, wenn es dieser ID gehört und aktiv ist (sonst verworfen — eine Anfrage wird nie abgelehnt, wie FI4)
  if new.ziel_zahlungsmittel_id is not null
     and not exists (select 1 from public.zahlungsmittel z where z.id = new.ziel_zahlungsmittel_id and z.user_id = new.user_id and z.aktiv) then
    new.ziel_zahlungsmittel_id := null;
  end if;
  if new.ziel_zahlungsmittel_id is null and new.user_id is not null then
    select z.id into new.ziel_zahlungsmittel_id
      from public.zahlungsmittel z
      left join public.zahlungsmittel_firma_payout f
        on f.zahlungsmittel_id = z.id and f.user_id = new.user_id and lower(btrim(f.firma)) = lower(btrim(coalesce(new.account_firm, '')))
     where z.user_id = new.user_id and z.aktiv
     order by (f.zahlungsmittel_id is not null) desc, z.payout_eingang desc, z.standard desc, z.created_at
     limit 1;
  end if;
  return new;
end $$;
drop trigger if exists pending_payouts_ziel on public.pending_payouts;
create trigger pending_payouts_ziel before insert on public.pending_payouts
  for each row execute function public.pending_payouts_ziel_setzen();

-- „Erhalten“ (status received) → Buchung „payout“ auf das Zahlungsmittel. Tatsächlich angekommen (FI6 bank_zahlungsmittel_id) schlägt das
-- Anfrage-Ziel. Zurück auf angefragt → Buchung weg. Betrag in $ (Payout in € wird umgerechnet).
create or replace function public.zm_buchung_aus_payout() returns trigger
language plpgsql security definer set search_path = public as $$
declare v_zm uuid := coalesce(new.bank_zahlungsmittel_id, new.ziel_zahlungsmittel_id);
        v_tag date := coalesce(new.bank_angekommen_at, new.received_at, (now() at time zone 'Asia/Dubai')::date);
begin
  if new.status <> 'received' or v_zm is null then
    delete from public.zm_buchungen where payout_id = new.id;
    return new;
  end if;
  insert into public.zm_buchungen (art, an_zm, betrag, betrag_orig, waehrung_orig, kurs_eur, datum, notiz, gegenseite, payout_id, quelle, angelegt_von)
  values ('payout', v_zm, public.zm_in_usd(new.amount, new.currency, v_tag), abs(new.amount), upper(coalesce(new.currency, 'USD')),
          public.zm_kurs_eur(v_tag), v_tag, new.account_name, new.account_firm, new.id, 'payout', 'trigger')
  on conflict (payout_id) do update
     set an_zm = excluded.an_zm, betrag = excluded.betrag, betrag_orig = excluded.betrag_orig, waehrung_orig = excluded.waehrung_orig,
         kurs_eur = excluded.kurs_eur, datum = excluded.datum, notiz = excluded.notiz, gegenseite = excluded.gegenseite;
  return new;
end $$;
drop trigger if exists zm_buchung_aus_payout on public.pending_payouts;
create trigger zm_buchung_aus_payout
  after insert or update of status, amount, currency, received_at, bank_angekommen_at, bank_zahlungsmittel_id, ziel_zahlungsmittel_id
  on public.pending_payouts for each row execute function public.zm_buchung_aus_payout();

-- ── 4. FI14-Transfers einmalig übernehmen (zm_transfer bleibt als Archiv stehen) ────────────────────────────────────────────
-- FI14 rechnete in € (fx_eur = € je $). In $: €-Betrag / fx_eur; Kurs der Buchung = 1 / fx_eur.
insert into public.zm_buchungen (id, art, von_zm, an_zm, betrag, betrag_orig, waehrung_orig, kurs_eur, datum, notiz, quelle, angelegt_von, created_at)
select t.id, 'transfer', t.von_zm, t.nach_zm,
       case when upper(t.waehrung) = 'EUR' then round(t.betrag / coalesce(nullif(t.fx_eur, 0), 1 / public.zm_kurs_eur(t.datum)), 2) else t.betrag end,
       t.betrag, upper(t.waehrung),
       coalesce(1 / nullif(t.fx_eur, 0), public.zm_kurs_eur(t.datum)),
       t.datum, t.notiz, 'fi14', coalesce(t.angelegt_von, 'start-journal'), t.created_at
  from public.zm_transfer t
on conflict (id) do nothing;

-- ── 5. Stand je Zahlungsmittel ─────────────────────────────────────────────────────────────────────────────────────────────
-- Startstand = jüngster Eintrag in zahlungsmittel_stand (gleicher Stichtag: zuletzt gesetzt, wie FI9 stand_aktiv).
-- Es zählen Buchungen NACH dem Stichtag (Startstand = Stand am Ende des Stichtags, z. B. Sonntag 06.12. abends).
-- Ohne Startstand: Stand = Σ aller Buchungen, start_fehlt = true (Anzeige „Start fehlt“).
create or replace view public.zm_saldo with (security_invoker = true) as
with start as (
  select distinct on (s.zahlungsmittel_id) s.zahlungsmittel_id, s.betrag, s.stichtag
    from public.zahlungsmittel_stand s
   order by s.zahlungsmittel_id, s.stichtag desc, s.created_at desc
),
bew as (   -- jede Buchung aus Sicht eines Zahlungsmittels, mit Vorzeichen, in SEINER Währung ($-Betrag, bei EUR / Kurs der Buchung)
  select b.von_zm as zm, b.datum, -b.betrag as usd, b.kurs_eur from public.zm_buchungen b where b.von_zm is not null
  union all
  select b.an_zm,         b.datum,  b.betrag,         b.kurs_eur from public.zm_buchungen b where b.an_zm is not null
)
select z.id as zahlungsmittel_id, z.user_id, z.inhaber, z.firma, z.name, z.waehrung,
       coalesce(st.betrag, 0)                                          as startstand,
       st.stichtag,
       (st.zahlungsmittel_id is null)                                  as start_fehlt,
       round(coalesce(st.betrag, 0) + coalesce(sum(case when upper(z.waehrung) = 'EUR' then bw.usd / bw.kurs_eur else bw.usd end), 0), 2) as stand,
       -- Summen über Zahlungsmittel nur in $: EUR-Stand zum heutigen Kurs
       round((coalesce(st.betrag, 0) + coalesce(sum(case when upper(z.waehrung) = 'EUR' then bw.usd / bw.kurs_eur else bw.usd end), 0))
             * case when upper(z.waehrung) = 'EUR' then public.zm_kurs_eur() else 1 end, 2)                                        as stand_usd,
       count(bw.usd)                                                   as n_buchungen
  from public.zahlungsmittel z
  left join start st on st.zahlungsmittel_id = z.id
  left join bew bw   on bw.zm = z.id and (st.stichtag is null or bw.datum > st.stichtag)
 where z.aktiv
 group by z.id, z.user_id, z.inhaber, z.firma, z.name, z.waehrung, st.betrag, st.stichtag, st.zahlungsmittel_id;

revoke all on public.zm_saldo from anon, authenticated;
grant select on public.zm_saldo to service_role;

commit;

-- ── Nach dem Ausführen prüfen ──────────────────────────────────────────────────────────────────────────────────────────────
-- select art, quelle, count(*) from public.zm_buchungen group by 1, 2 order by 1, 2;
-- select name, startstand, stichtag, stand, n_buchungen from public.zm_saldo order by stand desc limit 20;
--
-- ── Backend (nach OK, zahlungsmittel_app.py) ───────────────────────────────────────────────────────────────────────────────
-- POST/DELETE /admin/zahlungsmittel/buchung {art, von, an, betrag ($), datum, notiz, gegenseite?} — Betrag immer in $
--   ersetzt /transfer: kein „derselben ID“-Riegel mehr, kein Bankkonto nötig. Gate wie bisher K._gate.
-- GET /admin/zahlungsmittel/journal?zm=&user_id=&von=&bis= → Zeilen aus zm_buchungen + zm_saldo.
