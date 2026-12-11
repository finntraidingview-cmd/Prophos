-- 2026-12-11 — Payout-Gutschrift nur noch auf Revolut-Konten (Finn 11.12.2026: „dass es nirgendswo zum Kontostand hinzugefügt wird,
-- außer bei Revolut-Konten“ — Meta Wallet, ether.fi, Karten, Rise hat er selbst im Griff). Ersetzt die Regel „jedes Konto“ aus
-- sql/2026-12-11_payout_ziel_gutschrift.sql vom selben Tag und nimmt deren Nachtrag für Rise/ether.fi zurück.
-- Rückbau: Funktion aus der Datei von heute früh wieder einspielen.

create or replace function public.pending_payouts_ziel_gutschrift()
returns trigger language plpgsql security definer set search_path to 'public' as $$
begin
  if new.status = 'received' and old.status is distinct from 'received'
     and new.ziel_zahlungsmittel_id is not null and new.bank_angekommen_at is null and new.bank_zahlungsmittel_id is null
     and exists (select 1 from public.zahlungsmittel z where z.id = new.ziel_zahlungsmittel_id and z.user_id = new.user_id
                   and z.aktiv is not false and z.art = 'konto' and lower(coalesce(z.anbieter, '')) = 'revolut') then
    new.bank_angekommen_at := coalesce(new.received_at, (now() at time zone 'Europe/Berlin')::date);
    new.bank_zahlungsmittel_id := new.ziel_zahlungsmittel_id;
  end if;
  return new;
end $$;

-- Nachtrag zurück für alles, was kein Revolut ist (Rise: Mike 4.050 $, Jacob 1.229,95 $ + 750 $, Chris 1.250 $, Aurel 2.153,72 $ · ether.fi: Chris 476 $)
update public.transactions t set zahlungsmittel_id = null
  from public.pending_payouts p join public.zahlungsmittel z on z.id = p.bank_zahlungsmittel_id
 where t.id = p.received_tx_id and t.kind = 'payout' and t.zahlungsmittel_id = p.bank_zahlungsmittel_id
   and lower(coalesce(z.anbieter, '')) <> 'revolut';
update public.pending_payouts p set bank_angekommen_at = null, bank_zahlungsmittel_id = null
  from public.zahlungsmittel z
 where z.id = p.bank_zahlungsmittel_id and lower(coalesce(z.anbieter, '')) <> 'revolut';
