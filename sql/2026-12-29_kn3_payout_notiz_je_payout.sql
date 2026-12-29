-- KN3 Payout-Notiz je PAYOUT, nicht je Konto (Finn 29.12.2026, Admin → Payouts, Screenshot .2561: „wenn bei einem Payout-Acc eine Notiz steht, ich dann
-- Payout anfrage und der Account wieder unter Payouts angezeigt wird, steht immer noch die Notiz vom 1. Payout da“).
-- Befund: KN2 (25.12.) hat die Konto-Notiz erst beim ERHALTEN des Payouts ausgeblendet. Ein Winning-Days-Konto sammelt aber schon für den nächsten Payout,
-- während die alte Anfrage noch offen ist — Apex …6974710000001: Anfrage vom 18.12. offen, Konto wieder bei 4/5 in der Kasse, Notiz „Plane angenommen,
-- warten auf geld“ (gehört zum Payout vom 18.12.) stand an der neuen Zeile. Am 29.12. waren es 9 Konten.
-- Neu: die Notiz zieht beim ANFRAGEN mit zum Payout um — accounts.payout_notiz → pending_payouts.admin_notiz (Spalte aus PU3, 18.11.), das Konto-Feld ist
-- danach leer und gehört dem nächsten Payout. Als Trigger, weil Anfragen auf zwei Wegen entstehen (POST /admin/payout-anfragen und Finanzen im Browser).
-- payout_notiz_zyklus (KN2) wird nicht mehr gebraucht: der Zähler „erhaltene Payouts“ hätte eine frische Notiz für den nächsten Payout gelöscht, sobald
-- der vorige ankommt. Spalte bleibt stehen (alte Backend-Stände lesen sie noch), wird nur geleert.
-- Reihenfolge: SQL vor dem Deploy. Idempotent.

create or replace function public.pending_payouts_notiz_mitnehmen() returns trigger
language plpgsql security definer set search_path = public as $$
declare n text;
begin
  if new.account_id is null or new.admin_notiz is not null or coalesce(new.status, 'pending') <> 'pending' then
    return new;
  end if;
  -- eigener Block: scheitert das Leeren am Konto (fremder Trigger), bleibt die Notiz am Konto und die Anfrage wird trotzdem angelegt
  begin
    select nullif(btrim(payout_notiz), '') into n from public.accounts where id = new.account_id;
    if n is not null then
      update public.accounts set payout_notiz = null, payout_notiz_zyklus = null where id = new.account_id;
      new.admin_notiz := n;
    end if;
  exception when others then
    new.admin_notiz := null;
  end;
  return new;
end $$;

drop trigger if exists pending_payouts_notiz_mitnehmen on public.pending_payouts;
create trigger pending_payouts_notiz_mitnehmen before insert on public.pending_payouts
  for each row execute function public.pending_payouts_notiz_mitnehmen();

-- Bestand 1: Konten mit offener Anfrage — die Notiz gehört zu diesem Payout (alle 9 am 29.12. geprüft: „warten auf geld“, „Payout approved …“, „Support“ …)
-- → an die jüngste offene Anfrage, Konto-Feld leer. Offene Anfragen hatten am 29.12. keine einzige eigene admin_notiz.
with ziel as (
  select distinct on (p.account_id) p.id, p.account_id, a.payout_notiz
    from public.pending_payouts p join public.accounts a on a.id = p.account_id
   where p.status = 'pending' and p.admin_notiz is null and nullif(btrim(a.payout_notiz), '') is not null
   order by p.account_id, p.requested_at desc nulls last, p.created_at desc
), um as (
  update public.pending_payouts p set admin_notiz = z.payout_notiz from ziel z where p.id = z.id returning z.account_id
)
update public.accounts a set payout_notiz = null, payout_notiz_zyklus = null from um where a.id = um.account_id;

-- Bestand 2: Notizen eines längst erhaltenen Payouts (KN2 blendete sie nur aus: gemerkter Zyklus < erhaltene Payouts) — ohne den Zyklus-Filter kämen
-- sie wieder hoch → leeren.
update public.accounts a set payout_notiz = null, payout_notiz_zyklus = null
 where a.payout_notiz is not null and a.payout_notiz_zyklus is not null
   and a.payout_notiz_zyklus < (select count(*) from public.pending_payouts p where p.account_id = a.id and p.status = 'received');

-- Bestand 3: übrige Notizen (laufende Sammelphase) bleiben, der Zyklus-Merker fällt weg
update public.accounts set payout_notiz_zyklus = null where payout_notiz_zyklus is not null;

-- Kontrolle
-- select count(*) filter (where admin_notiz is not null) as anfragen_mit_notiz from public.pending_payouts where status = 'pending';
-- select count(*) from public.accounts a where a.payout_notiz is not null and exists (select 1 from public.pending_payouts p where p.account_id = a.id and p.status = 'pending');
