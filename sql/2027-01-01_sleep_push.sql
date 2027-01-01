-- 01.01.2027 (Finn): echtes Push für die Spaß-App sleep.html („Ready for Sleep“).
-- Die App soll melden, wenn der andere einschläft/aufwacht, einen Kuss schickt,
-- schreibt oder die Bettzeit setzt – auch wenn die App zu ist. Dafür braucht es
-- Web-Push-Abos der Geräte und einen Absender (Edge Function „sleep-push“).
--
-- sleep_push         = ein Abo je Gerät (Endpoint), gehört zu Boboo oder Bobii.
--                      Von außen NICHT lesbar (Endpoints sind wie Adressen):
--                      anon darf nur über sleep_push_save() eintragen.
-- sleep_push_config  = Schlüssel des Absenders (VAPID) und Merker, bis zu welcher
--                      Zeile schon gemeldet wurde. Nur die Edge Function
--                      (service role) liest das. Die Werte selbst stehen bewusst
--                      NICHT in dieser Datei – der private Schlüssel gehört nicht ins Repo.

create table if not exists public.sleep_push (
  endpoint   text primary key,
  name       text not null check (name in ('Boboo','Bobii')),
  tz         text,
  sub        jsonb not null,
  updated_at timestamptz not null default now()
);
alter table public.sleep_push enable row level security;
revoke all on public.sleep_push from anon, authenticated;

create table if not exists public.sleep_push_config (
  key   text primary key,
  value text not null
);
alter table public.sleep_push_config enable row level security;
revoke all on public.sleep_push_config from anon, authenticated;

create or replace function public.sleep_push_save(p_name text, p_sub jsonb, p_tz text default null)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  if p_name not in ('Boboo','Bobii')
     or coalesce(p_sub->>'endpoint','') !~ '^https://'
     or length(p_sub::text) > 2000
     or length(coalesce(p_tz,'')) > 60 then
    raise exception 'sleep_push_save: ungültige Angaben';
  end if;
  insert into public.sleep_push (endpoint, name, tz, sub)
  values (p_sub->>'endpoint', p_name, p_tz, p_sub)
  on conflict (endpoint) do update
    set name = excluded.name, tz = excluded.tz, sub = excluded.sub, updated_at = now();
end
$$;
revoke all on function public.sleep_push_save(text, jsonb, text) from public;
grant execute on function public.sleep_push_save(text, jsonb, text) to anon, authenticated;
