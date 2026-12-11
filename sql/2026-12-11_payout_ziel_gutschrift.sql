-- 2026-12-11 — Abgehakter Payout wird dem Ziel-Konto gutgeschrieben (Finn 11.12.2026)
-- Vorfall: Mike · Apex 2.000 $ mit „Payout an: Revolut" abgehakt, das Revolut-Konto blieb bei 0 $. Beim Abhaken (Admin /admin/payout-erhalten
-- und Finanzen finReceiveConfirm) wurde das Ziel nie als Eingang vermerkt: bank_angekommen_at/bank_zahlungsmittel_id blieben leer, die
-- Payout-Buchung ohne Zahlungsmittel. Der Saldo zählt nur Payouts mit diesen beiden Feldern.
-- Lösung an EINER Stelle für beide Wege: Trigger an pending_payouts. Nur Ziel-Art „konto" (Wallets lesen ihren Bestand live on-chain).
-- Rückbau: drop trigger pending_payouts_z10_ziel_gutschrift, pending_payouts_z20_ziel_buchung on public.pending_payouts;
--          drop function public.pending_payouts_ziel_gutschrift(), public.pending_payouts_ziel_buchung();
--          Nachtrag zurück: update pending_payouts set bank_angekommen_at=null, bank_zahlungsmittel_id=null where id in (… siehe unten).

create or replace function public.pending_payouts_ziel_gutschrift()
returns trigger language plpgsql security definer set search_path to 'public' as $$
begin
  -- nur der Wechsel auf „erhalten"; ein von Hand gesetzter/zurückgenommener Bank-Eingang (payout-bank) bleibt unberührt
  if new.status = 'received' and old.status is distinct from 'received'
     and new.ziel_zahlungsmittel_id is not null and new.bank_angekommen_at is null and new.bank_zahlungsmittel_id is null
     and exists (select 1 from public.zahlungsmittel z where z.id = new.ziel_zahlungsmittel_id and z.user_id = new.user_id
                   and z.aktiv is not false and z.art = 'konto') then
    new.bank_angekommen_at := coalesce(new.received_at, (now() at time zone 'Europe/Berlin')::date);
    new.bank_zahlungsmittel_id := new.ziel_zahlungsmittel_id;
  end if;
  return new;
end $$;

drop trigger if exists pending_payouts_z10_ziel_gutschrift on public.pending_payouts;
create trigger pending_payouts_z10_ziel_gutschrift before update on public.pending_payouts
  for each row execute function public.pending_payouts_ziel_gutschrift();

-- Zahlungsmittel an die Payout-Buchung (received_tx_id kommt im Admin-Weg erst in einem zweiten Update)
create or replace function public.pending_payouts_ziel_buchung()
returns trigger language plpgsql security definer set search_path to 'public' as $$
begin
  if new.received_tx_id is not null and new.bank_zahlungsmittel_id is not null
     and (old.received_tx_id is distinct from new.received_tx_id or old.bank_zahlungsmittel_id is distinct from new.bank_zahlungsmittel_id) then
    update public.transactions t set zahlungsmittel_id = new.bank_zahlungsmittel_id
     where t.id = new.received_tx_id and t.kind = 'payout' and t.zahlungsmittel_id is null;
  end if;
  return new;
end $$;

drop trigger if exists pending_payouts_z20_ziel_buchung on public.pending_payouts;
create trigger pending_payouts_z20_ziel_buchung after update on public.pending_payouts
  for each row execute function public.pending_payouts_ziel_buchung();

-- NACHTRAG: alle schon abgehakten Payouts mit Ziel-Konto, seit es „Payout an" gibt (08.12.2026) — 8 Stück:
-- Mike Topstep 878 $ + Apex 2.000 $ → Revolut · Mike Tradeify 4.050 $ → Rise · Jacob FundedNext 1.229,95 $ + 750 $ → Rise ·
-- Chris FundedNext 1.250 $ → Rise + 476 $ → ether.fi · Aurel Tradeify 2.153,72 $ → Rise
update public.pending_payouts p
   set bank_angekommen_at = p.received_at, bank_zahlungsmittel_id = p.ziel_zahlungsmittel_id
  from public.zahlungsmittel z
 where z.id = p.ziel_zahlungsmittel_id and z.user_id = p.user_id and z.art = 'konto'
   and p.status = 'received' and p.bank_angekommen_at is null and p.bank_zahlungsmittel_id is null and p.received_at is not null;
