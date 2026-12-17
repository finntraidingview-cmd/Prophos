-- 2026-12-17 — Payout-Gutschrift auf JEDES Konto-Zahlungsmittel (Finn 17.12.2026: „Es soll immer dann hinzugefügt werden, wenn ich irgendeine Buchung … auf das
-- jeweilige Zahlungsmittel hinzufüge, was meistens nur Revolut sein wird. Sobald es … abgehakt wird, also erledigt, soll es dazugerechnet werden“).
-- Löst die Revolut-Grenze aus sql/2026-12-11_payout_gutschrift_nur_revolut.sql ab. Meta Wallets (art 'wallet') bleiben draußen: ihr Bestand kommt live von der Chain.
-- Nur ab jetzt abgehakte Payouts, kein Nachtrag. Rückbau: Funktion aus der Datei vom 11.12. wieder einspielen.

create or replace function public.pending_payouts_ziel_gutschrift()
returns trigger language plpgsql security definer set search_path to 'public' as $$
begin
  if new.status = 'received' and old.status is distinct from 'received'
     and new.ziel_zahlungsmittel_id is not null and new.bank_angekommen_at is null and new.bank_zahlungsmittel_id is null
     and exists (select 1 from public.zahlungsmittel z where z.id = new.ziel_zahlungsmittel_id and z.user_id = new.user_id
                   and z.aktiv is not false and z.art = 'konto') then
    new.bank_angekommen_at := coalesce(new.received_at, (now() at time zone 'Europe/Berlin')::date);
    new.bank_zahlungsmittel_id := new.ziel_zahlungsmittel_id;
  end if;
  return new;
end $$;
