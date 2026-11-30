-- TR1e Live-Add-on: Riegel in der Datenbank (Prüfer-Stopp zu 804e3e8b, Finn 30.11.2026 „Live-Add-on bei Jacob hinzufügen“).
-- Befund: accounts.echtgeld (Live-Add-on = echtes Geld, Puls verbindet Tradovate mit „Live“) war für jeden Login an seinen eigenen Konten schreibbar
-- (Policy „users can update own accounts“, Spaltenrecht UPDATE für authenticated, kein Trigger). „Nur Tradeify-Futures-Funded“ galt nur im Frontend.
-- Ausschalten eines Echtgeld-Kontos durch einen Kunden-Login ließe es über den normalen Demo-Weg und den Pump-Planer laufen; Einschalten auf einem
-- Demo-Konto erzeugte Fehlstarts.
--
-- Weg (sauberer als Spaltenrechte entziehen — das Tabellenrecht UPDATE für authenticated überdeckt ein Spaltenrecht, und alle anderen Spalten brauchen es):
--   1) Trigger accounts_echtgeld_riegel: Browser-Logins (Rolle anon/authenticated) können echtgeld weder ändern noch beim Anlegen auf true setzen —
--      der alte Wert bleibt (bzw. false), ohne Fehler, damit normales Speichern eines Kontos nie scheitert.
--   2) RPC konto_live_setzen(konto, an): SECURITY DEFINER, nur für Admins (public.wd_admin() = Tabelle admin_voll: „Finn + Pascal“, „Pascal“) —
--      läuft als Eigentümer, darum lässt der Trigger ihn durch; auch für Konten anderer IDs (Jacobs Konten aus Admin → Alle Accounts).
--      Einschalten nur bei Tradeify-Futures (firm ilike '%tradeify%' and not ilike '%cfd%') mit account_type 'funded'.
--   3) RPC konten_live(): {admin, ids} — welche Konten Live haben (Admin: alle, sonst nur eigene) und ob der Login schalten darf (Chip nur für Admins).
-- Service-Key (Railway) und SQL-Konsole (Rolle postgres) bleiben unberührt.
-- Idempotent. Rückweg: drop trigger accounts_echtgeld_riegel on public.accounts; drop function public.accounts_echtgeld_riegel();
--                      drop function public.konto_live_setzen(uuid, boolean); drop function public.konten_live();

create or replace function public.accounts_echtgeld_riegel()
returns trigger
language plpgsql
set search_path to ''
as $$
begin
  if current_user in ('anon', 'authenticated') then
    if tg_op = 'INSERT' then
      new.echtgeld := false;
    elsif new.echtgeld is distinct from old.echtgeld then
      new.echtgeld := old.echtgeld;
    end if;
  end if;
  return new;
end;
$$;

drop trigger if exists accounts_echtgeld_riegel on public.accounts;
create trigger accounts_echtgeld_riegel
  before insert or update on public.accounts
  for each row execute function public.accounts_echtgeld_riegel();

create or replace function public.konto_live_setzen(p_konto uuid, p_an boolean)
returns boolean
language plpgsql
security definer
set search_path to ''
as $$
declare
  k record;
  neu boolean;
begin
  if not public.wd_admin() then
    raise exception 'Live-Add-on schalten nur Admin (Finn + Pascal)' using errcode = '42501';
  end if;
  select id, firm, account_type, echtgeld into k from public.accounts where id = p_konto;
  if not found then
    raise exception 'Konto nicht gefunden' using errcode = 'P0002';
  end if;
  if coalesce(p_an, false) and not (k.firm ilike '%tradeify%' and k.firm not ilike '%cfd%' and k.account_type = 'funded') then
    raise exception 'Live nur für Tradeify-Futures-Funded (Konto: %, %)', k.firm, k.account_type using errcode = '22023';
  end if;
  update public.accounts set echtgeld = coalesce(p_an, false) where id = p_konto returning echtgeld into neu;
  return neu;
end;
$$;

create or replace function public.konten_live()
returns jsonb
language sql
stable
security definer
set search_path to ''
as $$
  select jsonb_build_object(
    'admin', public.wd_admin(),
    'ids', coalesce((select jsonb_agg(a.id) from public.accounts a
                      where a.echtgeld and (public.wd_admin() or a.user_id = auth.uid())), '[]'::jsonb));
$$;

revoke all on function public.konto_live_setzen(uuid, boolean) from public, anon;
grant execute on function public.konto_live_setzen(uuid, boolean) to authenticated;
revoke all on function public.konten_live() from public, anon;
grant execute on function public.konten_live() to authenticated;
revoke all on function public.accounts_echtgeld_riegel() from public, anon, authenticated;

-- Kontrolle:
-- select tgname from pg_trigger where tgrelid = 'public.accounts'::regclass and tgname = 'accounts_echtgeld_riegel';
-- select external_id, echtgeld from public.accounts where echtgeld;   -- weiter Jacobs 3 Konten
