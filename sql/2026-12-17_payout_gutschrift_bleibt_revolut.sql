-- 2026-12-17 — Payout-Gutschrift bleibt NUR auf Revolut-Konten (Finn 17.12.2026: „es soll ja auch eigentlich nur als Zahlungsmittel Revolut geben … wenn Payout als
-- Zahlungsmittel Revolut hat und ich ihn dann abhake, dann sollte diese Summe eben auch zu dem Revolut hinzugefügt werden“). Gleiche Funktion wie
-- sql/2026-12-11_payout_gutschrift_nur_revolut.sql; eine Fassung „jedes Konto“ (81b818fe) war am 17.12. nur wenige Minuten eingespielt, ohne Buchung.
-- Der Saldo selbst zählt seit d47316ee jeden gutgeschriebenen Payout, egal welche Firma (zahlungsmittel_app.py _payouts_der_ids).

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
