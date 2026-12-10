-- LÖSCH-PROTOKOLL FÜR trade_plans (10.12.2026, Prüflauf „Pläne gelöscht“).
--
-- Anlass: Pläne werden an rund 23 Stellen gelöscht (app.py Tages-Reset, Nachtlauf, WD-Admin, Gruppen-Planer, Topstep-Kette …, dazu der Browser direkt
-- über die RLS-Policy „users can delete own trade_plans“), aber nur zwei davon schreiben eine Tabellen-Spur (auto_plan_umplanung: „Konto archiviert“ und
-- Balance-Wache). Befund 10.12.2026: allein der Tages-Reset löschte vom 30.11. bis 09.12. in 8 Nächten 251 Pläne — die einzige Spur ist eine Railway-
-- Logzeile mit 8-stelligen IDs; 73 davon haben weder Fehlstart, Signal noch Umplanungs-Zeile, sind also in der DB ganz ohne Spur. Auf trade_plans
-- reagierte bisher nur trade_plans_a02_tagesrichtung_nachziehen auf DELETE (zieht die Tagesrichtung nach, protokolliert nichts).
--
-- Lösung an EINER Stelle statt an 23: jede gelöschte Zeile landet komplett (jsonb) mit Zeit und Nutzer/Rolle in trade_plans_geloescht.
-- Keine der Lösch-Stellen wird angefasst.
--
-- (1) Tabelle trade_plans_geloescht — bewusst OHNE Fremdschlüssel (das Protokoll muss gelöschte IDs/Konten überleben).
--     wer   = Nutzer-ID aus dem JWT (Browser), sonst die Rolle. Über den Service-Key (app.py) steht dort nur „service_role“ — welche Backend-Stelle es war,
--             ergibt sich aus zeile (auto_plan, planned_for, mt5_baseline) und der Uhrzeit.
--     rolle = Rolle aus dem JWT (authenticated / service_role), ohne JWT (SQL-Editor, Cron) die Datenbank-Rolle.
--     grund = was der Plan selbst noch wusste: Start-Fehler, Final-Grund, sonst die Claim-Art. Kann leer sein.
-- (2) RLS an, KEINE Policy für anon/authenticated und alle Rechte entzogen: nur die Service-Rolle (und SQL-Editor) liest.
--     Hinweis: der Event-Trigger backup_reader_neue_tabelle gibt neuen Tabellen von selbst das Leserecht für den Backup-Agenten — gewollt.
-- (3) Trigger trade_plans_a03_geloescht, AFTER DELETE je Zeile (wie a02; AFTER, damit nur wirklich Gelöschtes im Protokoll steht).
--     SECURITY DEFINER: sonst liefe der Insert bei Browser-Löschungen als „authenticated“ gegen die RLS der Protokoll-Tabelle.
--     Der ganze Rumpf steckt in einem eigenen Fehler-Block: ein Protokoll-Fehler gibt nur eine Warnung, das Löschen läuft IMMER durch.
--     request.jwt.claims kann leer ('') sein — ''::jsonb würde werfen, deshalb nullif + eigener Fehler-Block.
--
-- Größe: eine Zeile ist als jsonb rund 5,5 KB, bisher ~667 Löschungen gesamt — wenige MB. Aufräumen (z. B. älter als 60 Tage) ist hier NICHT eingebaut.
--
-- Abfrage zum Nachsehen:
--   select geloescht_at, wer, rolle, master_firm, planned_for, status, grund, left(plan_id::text, 8) as plan
--   from public.trade_plans_geloescht order by geloescht_at desc limit 50;
--
-- Rückbau: drop trigger if exists trade_plans_a03_geloescht on public.trade_plans;
--          drop function if exists public.trade_plans_geloescht_protokoll();
--          (Tabelle trade_plans_geloescht stehen lassen oder nach Sicherung: drop table public.trade_plans_geloescht;)
-- Wiederholbar.

create table if not exists public.trade_plans_geloescht (
  id                bigint generated always as identity primary key,
  geloescht_at      timestamptz not null default now(),
  plan_id           uuid,
  user_id           uuid,
  master_account_id uuid,
  master_firm       text,
  planned_for       date,
  status            text,
  start_um          timestamptz,
  wer               text,
  rolle             text,
  grund             text,
  zeile             jsonb
);

create index if not exists trade_plans_geloescht_at_idx   on public.trade_plans_geloescht (geloescht_at);
create index if not exists trade_plans_geloescht_plan_idx on public.trade_plans_geloescht (plan_id);
create index if not exists trade_plans_geloescht_user_idx on public.trade_plans_geloescht (user_id, geloescht_at);

alter table public.trade_plans_geloescht enable row level security;
-- Keine Policy = für anon/authenticated unsichtbar; die Service-Rolle umgeht RLS. Rechte zusätzlich entziehen (Supabase vergibt sie sonst per Default).
revoke all on public.trade_plans_geloescht from anon, authenticated;

create or replace function public.trade_plans_geloescht_protokoll()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  c jsonb;   -- JWT-Claims der Anfrage (PostgREST), null bei SQL-Editor/Cron
  b jsonb;   -- mt5_baseline, nur wenn es ein Objekt ist
  r text;    -- Rolle
begin
  begin
    begin
      c := nullif(current_setting('request.jwt.claims', true), '')::jsonb;
    exception when others then
      c := null;
    end;
    -- In einer SECURITY-DEFINER-Funktion ist current_user der Besitzer — deshalb die per SET ROLE gesetzte Rolle bzw. session_user nehmen.
    r := coalesce(c->>'role', nullif(nullif(current_setting('role', true), ''), 'none'), session_user);
    b := case when jsonb_typeof(OLD.mt5_baseline) = 'object' then OLD.mt5_baseline end;
    insert into public.trade_plans_geloescht
      (plan_id, user_id, master_account_id, master_firm, planned_for, status, start_um, wer, rolle, grund, zeile)
    values
      (OLD.id, OLD.user_id, OLD.master_account_id, OLD.master_firm, OLD.planned_for, OLD.status, OLD.start_um,
       coalesce(c->>'sub', r),
       r,
       coalesce(b->'start_fehler'->>'msg', b->'final'->>'grund', OLD.start_claim_art),
       to_jsonb(OLD));
  exception when others then
    -- Das Protokoll darf NIE ein Löschen blockieren (10.12.2026).
    raise warning 'trade_plans_geloescht: %', sqlerrm;
  end;
  return OLD;
end
$$;

-- Kein „drop trigger … create trigger“: ein Wiederholen soll den Trigger nicht kurz wegnehmen.
do $trg$
begin
  if not exists (select 1 from pg_trigger
                 where tgrelid = 'public.trade_plans'::regclass and tgname = 'trade_plans_a03_geloescht' and not tgisinternal) then
    create trigger trade_plans_a03_geloescht
      after delete on public.trade_plans
      for each row execute function public.trade_plans_geloescht_protokoll();
  end if;
end
$trg$;
