-- Payout-Ziel schon bei der Anfrage (Finn 06.12.2026: „hier auch ab jetzt Pflichtfeld, dass man dann immer auswählen muss, auf welches Zahlungsmittel“).
-- Admin → Payouts → „Payout anfragen“ speichert das gewählte Zahlungsmittel der ID. Zählt weiter NICHT als Geld (pending bleibt pending);
-- angekommen wird wie bisher über bank_angekommen_at / bank_zahlungsmittel_id gebucht. Nur additiv.
alter table public.pending_payouts add column if not exists ziel_zahlungsmittel_id uuid references public.zahlungsmittel(id) on delete set null;
comment on column public.pending_payouts.ziel_zahlungsmittel_id is
  'Zahlungsmittel, auf das der Payout kommen soll — Pflichtauswahl beim Anfragen in Admin → Payouts (06.12.2026)';
