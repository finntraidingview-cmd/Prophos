-- Review-Notiz automatisch auf den Folgetag (Finn 14.12.2026, Radar → Bestanden → Review: „bei FTMO Futures + FundedNext Futures ist
-- der Review immer erst 1 Tag später verfügbar — wenn ich am 15. bestehe, soll in der Notiz direkt 16. stehen, nur bei den 2 Firmen“).
-- Bisher tippte Finn das Datum bei jedem bestandenen Konto von Hand („15dez“, „15. dez“).
--
-- Warum ein Trigger und nicht im Frontend: accounts.ziel_erreicht_at wird von mehreren Stellen gesetzt (Ziel-Wache app.py zw_tick,
-- Balance-Dialog in prophos.html, Abhaken). Der Trigger greift bei allen, sobald ziel_erreicht_at von leer auf gesetzt wechselt.
-- Eine vorhandene Notiz (von Hand oder „Atlas: …“) wird nie überschrieben. Tag = Dubai-Tag des Bestehens + 1.
-- Reine Anzeige-Notiz, kein Planer, kein Riegel.

create or replace function public.accounts_review_notiz_folgetag()
returns trigger
language plpgsql
as $$
declare
  tag date;
  monate text[] := array['Jan','Feb','Mär','Apr','Mai','Jun','Jul','Aug','Sep','Okt','Nov','Dez'];
begin
  if new.ziel_erreicht_at is not null
     and (tg_op = 'INSERT' or old.ziel_erreicht_at is null)
     and new.firm in ('FTMO Futures', 'FundedNext Futures')
     and coalesce(btrim(new.review_notiz), '') = '' then
    tag := (new.ziel_erreicht_at at time zone 'Asia/Dubai')::date + 1;
    new.review_notiz := extract(day from tag)::int || '. ' || monate[extract(month from tag)::int];
  end if;
  return new;
end;
$$;

drop trigger if exists accounts_review_notiz_folgetag on public.accounts;
create trigger accounts_review_notiz_folgetag
  before insert or update of ziel_erreicht_at on public.accounts
  for each row execute function public.accounts_review_notiz_folgetag();
