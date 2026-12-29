-- KN4 Payout-Notiz je Payout — zwei Lücken von KN3 (Finn 29.12.2026 abends, Admin → Payouts, Build .2563: „diese Notiz wurde beim letzten Payout
-- hingeschrieben, jetzt wieder ein neuer Payout-Zyklus, und diese Notiz steht immer noch da“ — Moritz Tradeify CFD …1227396 „Heute Abend 22:00“).
-- Befund 1: der KN3-Trigger nahm die Notiz nur bei status 'pending' mit. Payouts, die direkt als 'received' gebucht werden (Anfrage und Eingang am
--   selben Tag, z. B. …1227396 am 15.12.), ließen die Notiz am Konto stehen.
-- Befund 2: KN3 „Bestand 2“ räumte nur Notizen MIT Zyklus-Merker (KN2, ab 25.12.). Alle älteren Notizen hatten keinen Merker → 33 Konten standen noch
--   mit Notiz da, davon 20 aus einem früheren Payout.
-- Befund 3: …1227396 — beim Anfragen am 29.12. 16:11 UTC zog der Trigger die ALTE Notiz (vom Payout 15.12.) an die NEUE Anfrage.
-- Wann eine Notiz geschrieben wurde, steht nirgends in der DB → aus den Tages-Backups (~/Prophos-Backups/JJJJ-MM-TT/accounts.csv, 30.11.–29.12.,
-- Lauf ~06:30 Bangkok) je Konto der erste Tag, seit dem der heutige Text ununterbrochen steht („seit“). Regel für den Bestand: stand die Notiz
-- spätestens am Tag nach dem Eingang des letzten Payouts (oder ist der noch nicht da), gehört sie zu DIESEM Payout → pending_payouts.admin_notiz,
-- Konto-Feld leer. Später geschriebene („1. Jan“, „3. Jan“) und Notizen an Konten ohne Payout bleiben.
-- Idempotent: Teil 2/3 greifen nur, solange der Text am Konto noch derselbe ist.

-- 1) Trigger: Notiz zieht bei JEDEM neuen Payout um, egal mit welchem Status er angelegt wird
create or replace function public.pending_payouts_notiz_mitnehmen() returns trigger
language plpgsql security definer set search_path = public as $$
declare n text;
begin
  if new.account_id is null or new.admin_notiz is not null then
    return new;
  end if;
  -- eigener Block: scheitert das Leeren am Konto (fremder Trigger), bleibt die Notiz am Konto und der Payout wird trotzdem angelegt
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

-- 2) …1227396 (Moritz, Tradeify CFD): Notiz von der neuen Anfrage (29.12.) zurück an den Payout vom 15.12., zu dem sie gehört
with neu as (
  update public.pending_payouts set admin_notiz = null
   where account_id = 'fbe6db54-bd78-43df-90d5-04d802f42339' and status = 'pending' and admin_notiz = 'Heute Abend 22:00'
     and created_at >= '2026-12-29' returning account_id
)
update public.pending_payouts p set admin_notiz = 'Heute Abend 22:00' from neu
 where p.account_id = neu.account_id and p.status = 'received' and p.requested_at = '2026-12-15' and p.admin_notiz is null;

-- 3) Bestand: Notizen aus einem früheren Payout an diesen Payout hängen, Konto-Feld leeren
with h(id, txt, seit) as (values
  ('012585dd-e70a-4c1b-b00a-2f1cddcddebb','Montag Support','2026-12-20'::date),
  ('0371661b-6023-4dd9-b42e-39e6a24e05b3','Either FI','2026-12-26'::date),
  ('12785746-597a-4cc0-8848-be058990e8bc','Januar','2026-12-11'::date),
  ('1a169211-fbc8-472f-b5fd-6b0e0c9d39e5','Warten bis 1. Approved is','2026-12-14'::date),
  ('2bb11a51-e488-47a7-816d-acd026590388','Support am 23.12 geschrieben','2026-12-23'::date),
  ('3016cd88-4f66-419c-8071-352dd8d19527','noch ins im minus','2026-12-15'::date),
  ('397b817f-507a-46ff-a20a-b1b74400a5fa','wartet auf wallet Bestätigung rise','2026-12-15'::date),
  ('427e4e80-c9d5-4438-aeb8-f21258f19b28','4/5 - 18. Anfragen','2026-12-18'::date),
  ('43f9cd07-f845-4af0-8afd-cc2a941812e6','4/5 erst morgen anfragen','2026-12-18'::date),
  ('47bea405-f320-414e-882d-69c4371f077c','warten auf support','2026-12-19'::date),
  ('487b9708-d586-425c-a9bc-c49d5bab9f49','Interview am 16.12','2026-12-13'::date),
  ('5534a3d1-8922-419f-924c-b9c6b3e49bad','am 21 Fragen, ab da','2026-12-19'::date),
  ('562a1a8e-0886-48cd-a077-22406664035b','Interview','2026-12-13'::date),
  ('583e7c69-198b-436f-9572-08d71bc1f8c3','auf Rise','2026-12-07'::date),
  ('5a68669a-b8ae-494f-9ddd-6a80f5e14f37','Warten auf Chris','2026-12-05'::date),
  ('5c135d2f-6bdc-4234-a8c5-005f17154311','pending','2026-12-23'::date),
  ('6bcacd09-f1b8-48dc-8318-14a6fba2c777','pascal...','2026-12-22'::date),
  ('777515e8-cb07-44fe-b23c-b3bdcebd0639','8.','2026-12-07'::date),
  ('7c2b9ca5-df1f-406a-9d5b-eadbae471ee6','Either FI','2026-12-26'::date),
  ('7c82b717-9a37-4c83-82d5-2f5c57ae89a2','warten auf rise','2026-12-15'::date),
  ('7e3a65a5-73e5-4286-9458-c5a4cf12a026','Payout approved, warten bis geld gesendet','2026-12-20'::date),
  ('7e88d971-6613-4cc2-b658-8962a7e23fce','kam an','2026-12-22'::date),
  ('849f3958-558c-435e-9dbd-09f9eca65b11','Interview','2026-12-15'::date),
  ('86f0271d-6226-4d00-a1fe-9fc4d9cbfd0e','Wartet auf Rise','2026-12-13'::date),
  ('89966333-fa51-4924-8280-62c20b82b365','29.dez','2026-12-29'::date),
  ('98bb2efa-5cd1-409d-b5d4-e0c8ee662c73','Interview','2026-12-13'::date),
  ('aea4e619-357a-42e6-8563-bff6603e89e7','Angefragt','2026-11-30'::date),
  ('aeb8067e-5e88-440e-a01d-8277619914d3','warten','2026-12-20'::date),
  ('b2233c39-9076-4045-83de-d20034db8b72','bin Im support','2026-12-18'::date),
  ('bc198b23-fcda-4ca0-9aaa-c3dbbcedc03b','Warten auf Support','2026-12-07'::date),
  ('ca808494-23dc-4d52-b305-0d7dfbffe913','auf Rise','2026-12-07'::date),
  ('cd151a0a-69d5-46f5-90fd-c29c01e29b5b','25. Nov anragbar','2026-11-30'::date),
  ('ce8e742d-0674-4ec0-9b48-2e5200870bc9','Liegt auf seine Rise rum','2026-12-23'::date),
  ('d07ca657-6999-4a65-b8a6-9bf16614175e','?','2026-12-13'::date),
  ('d2277e5f-4f07-4bf2-a981-e02ff3b97d96','Wartet bis geld bei unserem Wallet is','2026-12-07'::date),
  ('d649dd79-ab79-42e8-8d12-6a3e710e4be4','1. Jan','2026-12-28'::date),
  ('d64eacbc-07a2-4770-8882-641a3a701e2e','Gebannt','2026-12-13'::date),
  ('e3ee55a1-405c-4921-92b8-c91e0deedd3d','?','2026-12-13'::date),
  ('ec807fce-bfd8-4aab-b4f8-f07802ce53e3','Konto noch im Minus','2026-12-13'::date),
  ('f7cb04cb-99fc-4010-bd77-4d30d20f8208','noch nicht','2026-12-18'::date),
  ('fda08ead-3104-4d24-8b4c-caba2f7109f9','8.','2026-12-07'::date),
  ('fbe6db54-bd78-43df-90d5-04d802f42339','Heute Abend 22:00','2026-12-15'::date),
  ('ffba6039-855a-415e-8955-239b35111137','Plane invite angenommen am 23.12.','2026-12-23'::date),
  ('a6bb93b0-5f2b-42c1-9d59-afbfb86efe3d','Warten','2026-12-16'::date),
  ('04ca66d4-9340-4f1b-9807-3627f2405446','Support','2026-12-20'::date),
  ('c3d30433-425c-45aa-b2c6-ffbfa4fdc062','Plane angenommen, warten auf geld','2026-12-24'::date),
  ('c197c79d-b633-4df9-8b71-8f64ef1dd136','Support','2026-12-20'::date),
  ('442f8ce5-8bf2-4df0-b8b1-1628f5ac591e','Warte auf den acc','2026-12-23'::date),
  ('803fb5e5-86bc-4b84-bd42-5b1c93788055','21.','2026-12-21'::date),
  ('b0dccc78-20eb-4615-88eb-b332a948091a','Warten','2026-12-16'::date),
  ('eaae300d-918e-4c2c-8a60-0e39e48a775e','<either FI warten bis es wirklich da is','2026-12-20'::date)
), ziel as (
  select a.id as account_id, a.payout_notiz, lp.id as payout_id
    from h join public.accounts a on a.id = h.id::uuid and a.payout_notiz = h.txt
    join lateral (select p.id, p.received_at from public.pending_payouts p where p.account_id = a.id
                   order by coalesce(p.requested_at, p.created_at) desc, p.created_at desc limit 1) lp on true
   where lp.received_at is null or h.seit <= lp.received_at::date + 1
), um as (
  update public.pending_payouts p set admin_notiz = coalesce(p.admin_notiz, z.payout_notiz) from ziel z where p.id = z.payout_id returning z.account_id
)
update public.accounts a set payout_notiz = null, payout_notiz_zyklus = null from um where a.id = um.account_id;

-- Kontrolle: übrige Kasse-Notizen (erwartet: nur Konten ohne Payout oder Notiz nach dem letzten Eingang)
-- select a.name, a.firm, a.payout_notiz from public.accounts a where nullif(btrim(a.payout_notiz), '') is not null order by 2, 1;
