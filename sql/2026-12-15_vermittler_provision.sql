-- ============================================================
-- VERMITTLER-PROVISION (15.12.2026)
-- Vermittler besorgen Finn Kunden-IDs und bekommen Provision. Jeder Vermittler
-- loggt sich per Supabase-Magic-Link auf prophos.pages.dev/partner ein und sieht
-- NUR seine IDs, deren Profit und seine Provision. Admin (wd_admin()) legt
-- Vermittler an, ordnet IDs zu und bucht Auszahlungen. Demo: demo/provision-dashboard.html.
--
-- Finn 15.12.2026: Provisionsbasis = Netto-Profit gesamt = Σ aller transactions
-- der ID (Payouts, Käufe, Hedge, Live-P&L), OHNE Datumsgrenze ab Zuordnung.
-- Provision = max(Profit, 0) × satz — im Minus gibt es keine Provision.
-- ============================================================

-- 1) Vermittler. user_id wird beim ersten Login über die E-Mail verknüpft,
--    weil Auth-User nur per Magic-Link entstehen (der Browser kann keine anlegen).
create table if not exists public.vermittler (
  id            uuid primary key default gen_random_uuid(),
  user_id       uuid unique references auth.users(id) on delete set null,
  email         text not null,
  name          text not null,
  standard_satz numeric(5,4) not null default 0.10 check (standard_satz between 0 and 1),
  aktiv         boolean not null default true,
  angelegt_at   timestamptz not null default now(),
  notiz         text
);
create unique index if not exists vermittler_email_uq on public.vermittler (lower(email));

-- 2) Zuordnung Kunden-ID ↔ Vermittler, je ID genau EIN Vermittler, eigener Satz
create table if not exists public.vermittler_ids (
  kunde_user_id uuid primary key references auth.users(id) on delete cascade,
  vermittler_id uuid not null references public.vermittler(id) on delete cascade,
  satz          numeric(5,4) not null check (satz between 0 and 1),
  -- Anzeigename für den Vermittler — Kunden-E-Mails sieht er nie
  anzeige       text not null,
  angelegt_at   timestamptz not null default now()
);
create index if not exists vermittler_ids_vermittler_idx on public.vermittler_ids(vermittler_id);

-- 3) Ausgezahlte Provisionen (Admin bucht, Vermittler liest)
create table if not exists public.vermittler_auszahlung (
  id            uuid primary key default gen_random_uuid(),
  vermittler_id uuid not null references public.vermittler(id) on delete cascade,
  betrag        numeric(12,2) not null check (betrag > 0),
  am            date not null default current_date,
  notiz         text,
  angelegt_at   timestamptz not null default now()
);
create index if not exists vermittler_auszahlung_vm_idx on public.vermittler_auszahlung(vermittler_id);

-- ── Hilfsfunktionen ──────────────────────────────────────────
create or replace function public.mein_vermittler_id()
returns uuid language sql stable security definer set search_path to '' as $$
  select v.id from public.vermittler v where v.user_id = auth.uid() and v.aktiv;
$$;

-- Vor dem Magic-Link: nur bekannte Vermittler- und Admin-Adressen bekommen einen
-- Link, sonst legt Supabase für jede getippte Adresse einen neuen Auth-User an.
create or replace function public.partner_login_erlaubt(p_email text)
returns boolean language sql stable security definer set search_path to '' as $$
  select exists (select 1 from public.vermittler v where lower(v.email) = lower(trim(p_email)) and v.aktiv)
      or exists (select 1 from public.admin_voll a join auth.users u on u.id = a.user_id
                  where lower(u.email) = lower(trim(p_email)));
$$;

-- Nach dem Login: Vermittler-Zeile mit dem Auth-User verknüpfen (E-Mail aus dem JWT)
create or replace function public.vermittler_verknuepfen()
returns uuid language plpgsql security definer set search_path to '' as $$
declare v_id uuid;
begin
  update public.vermittler v set user_id = auth.uid()
   where v.user_id is null and v.aktiv and lower(v.email) = lower(auth.jwt() ->> 'email')
  returning v.id into v_id;
  return coalesce(v_id, public.mein_vermittler_id());
end $$;

-- ── RLS ──────────────────────────────────────────────────────
alter table public.vermittler            enable row level security;
alter table public.vermittler_ids        enable row level security;
alter table public.vermittler_auszahlung enable row level security;

drop policy if exists vermittler_admin on public.vermittler;
drop policy if exists vermittler_ids_admin on public.vermittler_ids;
drop policy if exists vermittler_auszahlung_admin on public.vermittler_auszahlung;
drop policy if exists vermittler_selbst_lesen on public.vermittler;
drop policy if exists vermittler_ids_selbst_lesen on public.vermittler_ids;
drop policy if exists vermittler_auszahlung_selbst_lesen on public.vermittler_auszahlung;

-- Admin (admin_voll) darf alles
create policy vermittler_admin on public.vermittler for all to authenticated
  using (public.wd_admin()) with check (public.wd_admin());
create policy vermittler_ids_admin on public.vermittler_ids for all to authenticated
  using (public.wd_admin()) with check (public.wd_admin());
create policy vermittler_auszahlung_admin on public.vermittler_auszahlung for all to authenticated
  using (public.wd_admin()) with check (public.wd_admin());

-- Vermittler: nur lesen, nur eigene Zeilen
create policy vermittler_selbst_lesen on public.vermittler for select to authenticated
  using (user_id = auth.uid());
create policy vermittler_ids_selbst_lesen on public.vermittler_ids for select to authenticated
  using (vermittler_id = public.mein_vermittler_id());
create policy vermittler_auszahlung_selbst_lesen on public.vermittler_auszahlung for select to authenticated
  using (vermittler_id = public.mein_vermittler_id());

-- ── Profit je zugeordneter ID ────────────────────────────────
-- Vermittler bekommen KEIN Leserecht auf transactions/accounts: diese Funktion
-- liefert nur Summen, gefiltert auf den eigenen Vermittler (Admin sieht alle).
drop function if exists public.vermittler_profit();
create function public.vermittler_profit()
returns table (
  kunde_user_id uuid, vermittler_id uuid, anzeige text, satz numeric,
  payouts numeric, kosten numeric, sonstiges numeric, profit numeric,
  konten int, provision numeric
)
language sql stable security definer set search_path to '' as $$
  select z.kunde_user_id, z.vermittler_id, z.anzeige, z.satz,
         coalesce(sum(t.amount) filter (where t.kind = 'payout'), 0),
         coalesce(-sum(t.amount) filter (where t.kind = 'account_purchase'), 0),
         coalesce(sum(t.amount) filter (where t.kind not in ('payout','account_purchase')), 0),
         coalesce(sum(t.amount), 0),
         (select count(*)::int from public.accounts a where a.user_id = z.kunde_user_id),
         round(greatest(coalesce(sum(t.amount), 0), 0) * z.satz, 2)
    from public.vermittler_ids z
    left join public.transactions t on t.user_id = z.kunde_user_id
   where public.wd_admin() or z.vermittler_id = public.mein_vermittler_id()
   group by z.kunde_user_id, z.vermittler_id, z.anzeige, z.satz;
$$;

-- Admin: alle Prophos-IDs mit Name, Gruppe, Profit und Zuordnung (für „IDs zuordnen“)
create or replace function public.vermittler_kunden_liste()
returns table (user_id uuid, name text, gruppe text, profit numeric, konten int,
               vermittler_id uuid, satz numeric)
language sql stable security definer set search_path to '' as $$
  select u.id,
         coalesce(nullif(u.raw_user_meta_data ->> 'name', ''), split_part(u.email, '@', 1)),
         (select g.name from public.id_gruppe_mitglied m join public.id_gruppen g on g.id = m.gruppe_id
           where m.user_id = u.id limit 1),
         coalesce((select sum(t.amount) from public.transactions t where t.user_id = u.id), 0),
         (select count(*)::int from public.accounts a where a.user_id = u.id),
         z.vermittler_id, z.satz
    from auth.users u
    left join public.vermittler_ids z on z.kunde_user_id = u.id
   where public.wd_admin()
     and not exists (select 1 from public.vermittler v where v.user_id = u.id)
   order by 2;
$$;

create or replace function public.partner_bin_admin()
returns boolean language sql stable security definer set search_path to '' as $$
  select public.wd_admin();
$$;

revoke all on function public.mein_vermittler_id()          from public, anon;
revoke all on function public.vermittler_verknuepfen()      from public, anon;
revoke all on function public.vermittler_profit()           from public, anon;
revoke all on function public.vermittler_kunden_liste()     from public, anon;
revoke all on function public.partner_bin_admin()           from public, anon;
grant execute on function public.mein_vermittler_id()       to authenticated;
grant execute on function public.vermittler_verknuepfen()   to authenticated;
grant execute on function public.vermittler_profit()        to authenticated;
grant execute on function public.vermittler_kunden_liste()  to authenticated;
grant execute on function public.partner_bin_admin()        to authenticated;
grant execute on function public.partner_login_erlaubt(text) to anon, authenticated;
grant select, insert, update, delete on public.vermittler, public.vermittler_ids, public.vermittler_auszahlung to authenticated;
