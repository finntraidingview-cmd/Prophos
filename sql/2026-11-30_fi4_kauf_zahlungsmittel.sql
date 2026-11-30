-- ============================================================================
-- Prophos: KONTO-KAUF BUCHT AUF EIN ZAHLUNGSMITTEL (FI4 = Stufe 2 aus dem Konstrukt FI1, 30.11.2026)
--
-- Finn 30.11.2026 (FI1): „Wenn ich einen Account kaufe, wird immer mit dem Default gezahlt und das Geld ist abgezogen. Aber auch, dass ich beim
-- Accountkauf auswählen kann: das wurde diesmal mit dem gezahlt — dann wird die Transaktion dort hinzugefügt.“
--
-- 1) TRIGGER transactions_zahlungsmittel (BEFORE INSERT + UPDATE OF zahlungsmittel_id/user_id): jede neue Kauf-Buchung bekommt das Zahlungsmittel —
--    gewähltes (zahlungsmittel_id, muss zur selben ID gehören und aktiv sein), sonst der Standard der ID, sonst bleibt es leer (Kauf geht wie
--    heute, nie blockiert). Damit sind ALLE Anlege-Wege abgedeckt, ohne sie anzufassen: Account hinzufügen, Bulk/Screenshot, Kaufliste „Gekauft“,
--    Nachfolger, Reset, PA1-Knopf, /admin/konto-anlegen. Alte Käufe bleiben ohne Zahlungsmittel (nur neue Zeilen). SECURITY DEFINER, weil
--    zahlungsmittel für Logins gesperrt ist (RLS ohne Policy) und das Frontend Käufe der eigenen ID direkt einfügt. Bei jedem Insert/Update
--    (alle Buchungsarten) gilt: ein Zahlungsmittel einer fremden ID oder ein archiviertes wird verworfen (Update: alter Wert bleibt).
-- 2) RPC zahlungsmittel_standard_setzen(p_id) — Prüfer-Hinweis FI2: Standard-Wechsel atomar in EINER Transaktion statt zwei PATCHes. Nur für den
--    Service-Key (app.py prüft vorher die Rechte).
--
-- KEINE Doppelbuchung (Standard, Slave 4): Es wird nichts in bank_buchungen geschrieben. Die Bank-Buchungen (Kontoauszug/Hand/Sheet) bleiben die
-- Wahrheit des Konto-Saldos; Prophos-Käufe auf ein Konto, die NACH dem letzten Kontoauszug bzw. der letzten Bank-Buchung liegen, zieht die Anzeige
-- als „vorgemerkt“ ab (zahlungsmittel_app.py; Stichtag = jüngste Bank-Buchung aus Kontoauszug/Sheet) — sind die Auszug-Zeilen übernommen,
-- stehen die Käufe dort und fallen aus dem Vorgemerkten heraus.
-- Idempotent.
-- ============================================================================
begin;

create or replace function public.transactions_zahlungsmittel_setzen()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  -- Prüfer FI4: auch beim UPDATE (Policy „users can update own transactions“ erlaubte sonst, zahlungsmittel_id nachträglich auf ein
  -- Zahlungsmittel einer anderen ID zu setzen). Regel für jede Buchungsart: ein gesetztes Zahlungsmittel muss derselben ID gehören und aktiv sein.
  if tg_op = 'UPDATE' then
    if new.zahlungsmittel_id is not distinct from old.zahlungsmittel_id and new.user_id is not distinct from old.user_id then
      return new;
    end if;
    if new.zahlungsmittel_id is not null
       and not exists (select 1 from public.zahlungsmittel z where z.id = new.zahlungsmittel_id and z.user_id = new.user_id and z.aktiv) then
      new.zahlungsmittel_id := old.zahlungsmittel_id;   -- ungültig → unverändert lassen
    end if;
    return new;
  end if;
  -- INSERT: gewähltes Zahlungsmittel nur, wenn es dieser ID gehört und aktiv ist (sonst still verworfen — ein Kauf wird nie abgelehnt)
  if new.zahlungsmittel_id is not null
     and not exists (select 1 from public.zahlungsmittel z where z.id = new.zahlungsmittel_id and z.user_id = new.user_id and z.aktiv) then
    new.zahlungsmittel_id := null;
  end if;
  -- nur Konto-Käufe bekommen den Standard der ID
  if new.zahlungsmittel_id is null and new.kind = 'account_purchase' and new.user_id is not null then
    select z.id into new.zahlungsmittel_id
      from public.zahlungsmittel z
     where z.user_id = new.user_id and z.standard and z.aktiv
     limit 1;
  end if;
  return new;
end;
$$;

drop trigger if exists transactions_zahlungsmittel on public.transactions;
create trigger transactions_zahlungsmittel
  before insert or update of zahlungsmittel_id, user_id on public.transactions
  for each row execute function public.transactions_zahlungsmittel_setzen();

-- Standard atomar: alle anderen der ID ab, dieses an — eine Anweisungsfolge in einer Transaktion (Index „ein Standard je ID“ bleibt gültig,
-- weil zuerst abgeschaltet wird). → true, wenn das Zahlungsmittel jetzt Standard ist (false: gibt es nicht oder archiviert).
create or replace function public.zahlungsmittel_standard_setzen(p_id uuid)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
declare
  v_uid uuid;
begin
  select user_id into v_uid from public.zahlungsmittel where id = p_id and aktiv for update;
  if v_uid is null then
    return false;
  end if;
  -- Review FI4: alle Zeilen der ID sperren — zwei gleichzeitige Wechsel derselben ID warten aufeinander statt am Index zu scheitern
  perform 1 from public.zahlungsmittel where user_id = v_uid for update;
  update public.zahlungsmittel set standard = false, updated_at = now() where user_id = v_uid and standard and id <> p_id;
  update public.zahlungsmittel set standard = true, updated_at = now() where id = p_id and not standard;
  return true;
end;
$$;

revoke all on function public.zahlungsmittel_standard_setzen(uuid) from public, anon, authenticated;
grant execute on function public.zahlungsmittel_standard_setzen(uuid) to service_role;
revoke all on function public.transactions_zahlungsmittel_setzen() from public, anon, authenticated;

commit;

-- Kontrolle:
-- select tgname from pg_trigger where tgrelid = 'public.transactions'::regclass and tgname = 'transactions_zahlungsmittel';
-- select kind, count(*) filter (where zahlungsmittel_id is not null) as mit_zm, count(*) from public.transactions
--  where created_at > now() - interval '1 day' group by 1;
-- Rückweg: drop trigger if exists transactions_zahlungsmittel on public.transactions;
--          drop function if exists public.transactions_zahlungsmittel_setzen(); drop function if exists public.zahlungsmittel_standard_setzen(uuid);
