-- KAUF ↔ META-WALLET-AUSGANG (06.12.2026, Finn: „wenn ich … Account manuell in Prophos mit Meta Wallet kaufe … und 2 Sekunden später geht halt das Geld
-- vom Meta Wallet raus, dann weiß man: das war der Accountkauf … die Transaktion in Prophos mit dem Meta Wallet verlinken.“)
--
-- Regel: Kauf (transactions.kind = account_purchase) mit einem Wallet-Zahlungsmittel (zahlungsmittel.art = wallet, Adresse A), Betrag B, angelegt um T.
-- Kandidaten = on-chain-Ausgänge (wallet_tx.dir = 'raus', Stablecoin) von Adresse A mit |Betrag| zwischen B·0,97 und B·1,03 + 1 (Gebühren), Zeit
-- zwischen min(T, Kauftag 00:00 UTC) − 30 min und T + 24 h, noch keinem Kauf zugeordnet.
--   · genau ein Kandidat UND dieser Ausgang passt zu keinem anderen offenen Kauf → automatisch verknüpft (wallet_tx_status = 'auto')
--   · sonst (mehrdeutig) → Vorschlag an beiden Seiten (transactions.wallet_tx_vorschlag / wallet_tx.kauf_vorschlag), bestätigen per RPC
--   · ein Ausgang gehört höchstens zu einem Kauf (eindeutiger Index auf transactions.wallet_tx_key)
-- Läuft per Trigger in beide Richtungen: neuer/geänderter Kauf sucht seinen Ausgang, neuer Ausgang (Meta-Wallet-Archiv schreibt wallet_tx) sucht
-- seinen Kauf — so wird auch nachträglich verknüpft, wenn der Ausgang erst später im Archiv landet.

begin;

alter table public.transactions add column if not exists wallet_tx_key text;
alter table public.transactions add column if not exists wallet_tx_status text;
alter table public.transactions add column if not exists wallet_tx_vorschlag text[];
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'transactions_wallet_tx_status_chk') then
    alter table public.transactions add constraint transactions_wallet_tx_status_chk check (wallet_tx_status is null or wallet_tx_status in ('auto', 'bestaetigt'));
  end if;
end $$;
create unique index if not exists transactions_wallet_tx_key_uniq on public.transactions (wallet_tx_key) where wallet_tx_key is not null;

alter table public.wallet_tx add column if not exists kauf_tx_id uuid;
alter table public.wallet_tx add column if not exists kauf_name text;
alter table public.wallet_tx add column if not exists kauf_vorschlag jsonb;
create index if not exists wallet_tx_raus_adr_idx on public.wallet_tx (lower(address), ts) where dir = 'raus';

-- Passt Ausgang w zum Kauf t? (REIN RECHNEND, auch für die Gegenprüfung)
create or replace function public.kauf_wallet_passt(p_betrag numeric, p_t timestamptz, p_tag date, w_betrag numeric, w_ts timestamptz, w_sym text)
returns boolean language sql immutable as $$
  select upper(coalesce(w_sym, '')) in ('USDT', 'USDC', 'USDT0', 'USDC.E')
     and abs(w_betrag) between abs(p_betrag) * 0.97 and abs(p_betrag) * 1.03 + 1
     and w_ts between least(p_t, p_tag::timestamptz) - interval '30 minutes' and p_t + interval '24 hours'
$$;

-- Einen Kauf abgleichen: verknüpfen, Vorschlag setzen oder Vorschlag leeren
create or replace function public.kauf_wallet_abgleichen(p_tx uuid)
returns void language plpgsql security definer set search_path = public as $$
declare
  t record; k text[]; w_key text; n_andere int;
begin
  select tr.id, tr.amount, tr.created_at, tr.occurred_at, tr.account_name, tr.wallet_tx_key, z.wallet_adresse
    into t
    from transactions tr join zahlungsmittel z on z.id = tr.zahlungsmittel_id
   where tr.id = p_tx and tr.kind = 'account_purchase' and z.art = 'wallet' and coalesce(z.wallet_adresse, '') <> '';
  if not found then
    update transactions set wallet_tx_vorschlag = null where id = p_tx and wallet_tx_vorschlag is not null;
    return;
  end if;
  if t.wallet_tx_key is not null then return; end if;

  select array_agg(w.tx_key order by w.ts) into k
    from wallet_tx w
   where lower(w.address) = lower(t.wallet_adresse) and w.dir = 'raus' and w.kauf_tx_id is null
     and kauf_wallet_passt(t.amount, t.created_at, t.occurred_at, w.amount, w.ts, w.sym)
     and not exists (select 1 from transactions x where x.wallet_tx_key = w.tx_key);

  if coalesce(array_length(k, 1), 0) = 1 then
    w_key := k[1];
    -- Gegenprüfung: passt derselbe Ausgang noch zu einem anderen offenen Wallet-Kauf derselben Adresse?
    select count(*) into n_andere
      from transactions x join zahlungsmittel z on z.id = x.zahlungsmittel_id, wallet_tx w
     where w.tx_key = w_key and x.id <> p_tx and x.kind = 'account_purchase' and x.wallet_tx_key is null
       and z.art = 'wallet' and lower(z.wallet_adresse) = lower(t.wallet_adresse)
       and kauf_wallet_passt(x.amount, x.created_at, x.occurred_at, w.amount, w.ts, w.sym);
    if n_andere = 0 then
      perform kauf_wallet_verknuepfen_intern(p_tx, w_key, 'auto');
      return;
    end if;
  end if;

  update transactions set wallet_tx_vorschlag = k where id = p_tx and wallet_tx_vorschlag is distinct from k;
  -- Vorschlag auch an den Ausgängen (für die Meta-Wallet-Liste): {tx_id, name}
  update wallet_tx w set kauf_vorschlag = (
      select jsonb_agg(e) from (
        select e from jsonb_array_elements(coalesce(w.kauf_vorschlag, '[]'::jsonb)) e where e->>'tx_id' <> p_tx::text
        union all select jsonb_build_object('tx_id', p_tx, 'name', coalesce(t.account_name, 'Kauf'))) s)
   where w.tx_key = any(coalesce(k, '{}'));
end $$;

-- Verknüpfen (intern, ohne Rechteprüfung): beide Seiten setzen, Vorschläge rundherum aufräumen und die Betroffenen neu bewerten
create or replace function public.kauf_wallet_verknuepfen_intern(p_tx uuid, p_key text, p_status text)
returns void language plpgsql security definer set search_path = public as $$
declare
  v_name text; v_alt text[]; r record;
begin
  select account_name, wallet_tx_vorschlag into v_name, v_alt from transactions where id = p_tx;
  update transactions set wallet_tx_key = p_key, wallet_tx_status = p_status, wallet_tx_vorschlag = null where id = p_tx;
  update wallet_tx set kauf_tx_id = p_tx, kauf_name = coalesce(v_name, 'Kauf'), kauf_vorschlag = null where tx_key = p_key;
  -- dieser Kauf aus den Vorschlägen anderer Ausgänge raus
  update wallet_tx w set kauf_vorschlag = nullif((select coalesce(jsonb_agg(e), '[]'::jsonb) from jsonb_array_elements(w.kauf_vorschlag) e where e->>'tx_id' <> p_tx::text), '[]'::jsonb)
   where w.tx_key = any(coalesce(v_alt, '{}')) and w.tx_key <> p_key;
  -- andere offene Käufe, denen dieser Ausgang vorgeschlagen war → neu bewerten (können jetzt eindeutig sein)
  for r in select id from transactions where wallet_tx_key is null and p_key = any(coalesce(wallet_tx_vorschlag, '{}')) and id <> p_tx loop
    perform kauf_wallet_abgleichen(r.id);
  end loop;
end $$;

-- Bestätigen / Lösen aus der Oberfläche: Besitzer der Buchung oder voller Admin
create or replace function public.kauf_wallet_bestaetigen(p_tx uuid, p_key text)
returns jsonb language plpgsql security definer set search_path = public as $$
declare
  t record; w record;
begin
  select tr.*, z.wallet_adresse, z.art as zm_art into t
    from transactions tr left join zahlungsmittel z on z.id = tr.zahlungsmittel_id where tr.id = p_tx;
  if not found then return jsonb_build_object('ok', false, 'error', 'Buchung nicht gefunden'); end if;
  if t.user_id is distinct from auth.uid() and not wd_admin() then return jsonb_build_object('ok', false, 'error', 'keine Berechtigung'); end if;
  if p_key is null then   -- lösen
    update wallet_tx set kauf_tx_id = null, kauf_name = null where tx_key = t.wallet_tx_key;
    update transactions set wallet_tx_key = null, wallet_tx_status = null where id = p_tx;
    return jsonb_build_object('ok', true);
  end if;
  if t.kind <> 'account_purchase' or t.zm_art is distinct from 'wallet' then return jsonb_build_object('ok', false, 'error', 'kein Wallet-Kauf'); end if;
  select * into w from wallet_tx where tx_key = p_key;
  if not found or w.dir <> 'raus' or lower(w.address) <> lower(t.wallet_adresse) then return jsonb_build_object('ok', false, 'error', 'Ausgang gehört nicht zu dieser Wallet'); end if;
  if w.kauf_tx_id is not null and w.kauf_tx_id <> p_tx then return jsonb_build_object('ok', false, 'error', 'Ausgang ist schon einem anderen Kauf zugeordnet'); end if;
  if t.wallet_tx_key is not null and t.wallet_tx_key <> p_key then
    update wallet_tx set kauf_tx_id = null, kauf_name = null where tx_key = t.wallet_tx_key;
    update transactions set wallet_tx_key = null where id = p_tx;
  end if;
  perform kauf_wallet_verknuepfen_intern(p_tx, p_key, 'bestaetigt');
  return jsonb_build_object('ok', true);
end $$;
revoke all on function public.kauf_wallet_bestaetigen(uuid, text) from public, anon;
grant execute on function public.kauf_wallet_bestaetigen(uuid, text) to authenticated;
revoke all on function public.kauf_wallet_abgleichen(uuid) from public, anon, authenticated;
revoke all on function public.kauf_wallet_verknuepfen_intern(uuid, text, text) from public, anon, authenticated;

-- Trigger 1: Kauf neu / Zahlungsmittel oder Betrag geändert → Ausgang suchen
create or replace function public.trg_kauf_wallet_tx() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if new.kind = 'account_purchase' and new.wallet_tx_key is null then
    begin perform kauf_wallet_abgleichen(new.id);
    exception when others then raise warning 'kauf_wallet_abgleichen(%): %', new.id, sqlerrm; end;   -- nie einen Kauf blockieren
  end if;
  return null;
end $$;
drop trigger if exists kauf_wallet_tx_abgleich on public.transactions;
create trigger kauf_wallet_tx_abgleich after insert or update of zahlungsmittel_id, amount on public.transactions
  for each row execute function public.trg_kauf_wallet_tx();

-- Trigger 2: neuer Ausgang im Archiv → offene Wallet-Käufe derselben Adresse, zu denen er passt, neu abgleichen
create or replace function public.trg_wallet_tx_kauf() returns trigger language plpgsql security definer set search_path = public as $$
declare r record;
begin
  if new.dir = 'raus' and new.kauf_tx_id is null then
    for r in select x.id from transactions x join zahlungsmittel z on z.id = x.zahlungsmittel_id
              where x.kind = 'account_purchase' and x.wallet_tx_key is null and z.art = 'wallet' and lower(z.wallet_adresse) = lower(new.address)
                and kauf_wallet_passt(x.amount, x.created_at, x.occurred_at, new.amount, new.ts, new.sym) loop
      begin perform kauf_wallet_abgleichen(r.id);
      exception when others then raise warning 'kauf_wallet_abgleichen(%): %', r.id, sqlerrm; end;
    end loop;
  end if;
  return null;
end $$;
drop trigger if exists wallet_tx_kauf_abgleich on public.wallet_tx;
create trigger wallet_tx_kauf_abgleich after insert on public.wallet_tx
  for each row execute function public.trg_wallet_tx_kauf();

-- Zahlungsmittel beim Kauf (Finn 06.12.2026: „Pflichtfeld“): Rückfall im bestehenden Trigger ergänzt — hat die ID genau EIN aktives Zahlungsmittel,
-- nimm es (wie die Vorwahl im Formular). Bleibt der Kauf trotzdem ohne, bricht nichts ab (Automatik-Wege), er steht dann in „Käufe ohne
-- Zahlungsmittel“ (ZM2) zum Nachtragen.
create or replace function public.transactions_zahlungsmittel_setzen()
returns trigger language plpgsql security definer set search_path to 'public' as $function$
declare
  v_firma text;
begin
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
  if new.zahlungsmittel_id is not null
     and not exists (select 1 from public.zahlungsmittel z where z.id = new.zahlungsmittel_id and z.user_id = new.user_id and z.aktiv) then
    new.zahlungsmittel_id := null;
  end if;
  if new.zahlungsmittel_id is null and new.kind = 'account_purchase' and new.user_id is not null then
    v_firma := nullif(btrim(coalesce(nullif(btrim(new.account_firm), ''), (select a.firm from public.accounts a where a.id = new.account_id))), '');
    if v_firma is not null then
      select f.zahlungsmittel_id into new.zahlungsmittel_id
        from public.zahlungsmittel_firma f
        join public.zahlungsmittel z on z.id = f.zahlungsmittel_id and z.user_id = new.user_id and z.aktiv
       where f.user_id = new.user_id and lower(btrim(f.firma)) = lower(v_firma)
       limit 1;
    end if;
    if new.zahlungsmittel_id is null and (select count(*) from public.zahlungsmittel z where z.user_id = new.user_id and z.aktiv) = 1 then
      select z.id into new.zahlungsmittel_id from public.zahlungsmittel z where z.user_id = new.user_id and z.aktiv;
    end if;
    if new.zahlungsmittel_id is null then
      select z.id into new.zahlungsmittel_id
        from public.zahlungsmittel z
       where z.user_id = new.user_id and z.standard and z.aktiv
       limit 1;
    end if;
  end if;
  return new;
end;
$function$;

commit;

-- Bestand einmal abgleichen (Käufe mit Wallet-Zahlungsmittel)
select public.kauf_wallet_abgleichen(tr.id)
  from public.transactions tr join public.zahlungsmittel z on z.id = tr.zahlungsmittel_id
 where tr.kind = 'account_purchase' and z.art = 'wallet' and tr.wallet_tx_key is null;
