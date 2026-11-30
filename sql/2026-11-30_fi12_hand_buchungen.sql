-- ============================================================================
-- Prophos: HAND-TRANSAKTIONEN JE ZAHLUNGSMITTEL (FI12 Nachtrag 3, 30.11.2026) — NUR ANGELEGT, NICHT EINGESPIELT (wartet auf Finns OK zur Demo)
--
-- Finn 30.11.2026: „Wenn ich auf das Konto draufdrücke, will ich alle Transaktionen da sehen und auch Transaktionen manuell hinzufügen können.“
-- Formular „+ Transaktion“: Einzahlung | Auszahlung an Kunde | Umbuchung zu einem anderen Zahlungsmittel.
--
-- Bestand: Hand-Buchungen leben in bank_buchungen (POST /admin/bank/buchung), Arten seit BK4 fest mit Vorzeichen: Zahlung von HT (+), Zahlung an
-- HT (−), Payout (+), Account-Kauf (−). „Einzahlung“ = Zahlung von HT (keine Änderung nötig). Neu:
--   „Auszahlung an Kunde“ (−)  — Geld geht vom Konto an den Kunden selbst
--   „Umbuchung“ (+ oder −)      — zwei Zeilen (Ausgang hier, Eingang beim Ziel), über umbuchung_id verbunden; Löschen nimmt beide
-- Bestehende Zeilen bleiben unverändert. Idempotent.
-- ============================================================================
begin;

alter table public.bank_buchungen add column if not exists umbuchung_id uuid;
create index if not exists bank_buchungen_umbuchung_idx on public.bank_buchungen (umbuchung_id) where umbuchung_id is not null;

alter table public.bank_buchungen drop constraint if exists bank_buchungen_art_check;
alter table public.bank_buchungen add constraint bank_buchungen_art_check
  check (art in ('Zahlung von HT', 'Zahlung an HT', 'Payout', 'Account-Kauf', 'Auszahlung an Kunde', 'Umbuchung'));
alter table public.bank_buchungen drop constraint if exists bank_buchungen_vorzeichen_check;
alter table public.bank_buchungen add constraint bank_buchungen_vorzeichen_check
  check ((art in ('Zahlung von HT', 'Payout') and betrag > 0)
      or (art in ('Zahlung an HT', 'Account-Kauf', 'Auszahlung an Kunde') and betrag < 0)
      or (art = 'Umbuchung' and betrag <> 0 and umbuchung_id is not null));

commit;

-- Kontrolle: select art, count(*), sum(betrag) from public.bank_buchungen group by 1 order by 1;
-- Rückweg (nur ohne neue Arten in der Tabelle):
--   alter table public.bank_buchungen drop constraint if exists bank_buchungen_vorzeichen_check, drop constraint if exists bank_buchungen_art_check;
--   alter table public.bank_buchungen add constraint bank_buchungen_art_check check (art in ('Zahlung von HT','Zahlung an HT','Payout','Account-Kauf'));
--   alter table public.bank_buchungen add constraint bank_buchungen_vorzeichen_check check ((art in ('Zahlung von HT','Payout') and betrag > 0)
--     or (art in ('Zahlung an HT','Account-Kauf') and betrag < 0));
--   drop index if exists public.bank_buchungen_umbuchung_idx; alter table public.bank_buchungen drop column if exists umbuchung_id;
