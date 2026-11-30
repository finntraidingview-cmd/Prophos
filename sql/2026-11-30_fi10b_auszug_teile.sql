-- ============================================================================
-- Prophos: KONTOAUSZUG MIT MEHREREN WÄHRUNGSTEILEN (FI10b, 30.11.2026)
--
-- Finns erster echter Auszug ist ein Revolut-PDF mit EUR- UND USD-Kontoauszug in einer Datei. bank_auszuege.teile hält je Währung Zeitraum und
-- Endsaldo ([{waehrung, von, bis, endsaldo, n}]); die Zeilen tragen ihre Währung selbst (zeilen[].waehrung). Leer = eine Währung wie bisher.
-- Ohne diese Spalte liest bank_auszug.py weiter (Endsaldo des ersten Teils). Idempotent, keine bestehenden Daten geändert.
-- ============================================================================
begin;

alter table public.bank_auszuege add column if not exists teile jsonb;

commit;

-- Kontrolle: select id, waehrung, teile from public.bank_auszuege where teile is not null order by created_at desc limit 5;
-- Rückweg:   alter table public.bank_auszuege drop column if exists teile;
