-- ============================================================================
-- Prophos: EIN KONTO MIT MEHREREN WÄHRUNGEN (FI10, 30.11.2026)
--
-- Finn 30.11.2026: „Es gibt oft ein Euro- und ein Dollar-Konto. Man lädt das Euro-Konto und das Dollar-Konto z. B. beides hoch, aber es wird
-- beides in eins genommen.“
--
-- Lösung (passt zu FI2–FI9, nichts umgebaut): jede Währung bleibt ein eigenes Konto-Zahlungsmittel mit eigenem Bankkonto, eigenem Stichtag-Stand
-- (FI9) und eigenen Käufen. Neu ist nur der Gruppenname: Zahlungsmittel derselben ID mit gleichem konto_gruppe (ohne Groß/Klein, Rand-Leerzeichen)
-- sind „ein Konto“ — der Monats-Abgleich nimmt ihre Auszüge zusammen. Leer = eigenes Konto. Idempotent, keine bestehenden Daten geändert.
-- ============================================================================
begin;

alter table public.zahlungsmittel add column if not exists konto_gruppe text;
alter table public.zahlungsmittel drop constraint if exists zahlungsmittel_konto_gruppe_check;
alter table public.zahlungsmittel add constraint zahlungsmittel_konto_gruppe_check
  check (konto_gruppe is null or length(btrim(konto_gruppe)) between 1 and 40);
create index if not exists zahlungsmittel_konto_gruppe_idx on public.zahlungsmittel (user_id, lower(btrim(konto_gruppe))) where konto_gruppe is not null;

commit;

-- Kontrolle: select user_id, konto_gruppe, name, waehrung from public.zahlungsmittel where konto_gruppe is not null order by 1, 2, 4;
-- Rückweg:   alter table public.zahlungsmittel drop constraint if exists zahlungsmittel_konto_gruppe_check, drop column if exists konto_gruppe;
