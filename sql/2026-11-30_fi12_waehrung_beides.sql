-- ============================================================================
-- Prophos: ZAHLUNGSMITTEL MIT EURO UND DOLLAR (FI12, 30.11.2026) — NUR ANGELEGT, NICHT EINGESPIELT (wartet auf Finns OK zur Demo)
--
-- Finn 30.11.2026: „OKX kann ich Euro und Dollar hinzufügen, also beides … immer in Euro rechnen, aber den Euro kurz in Prophos in Dollar
-- umrechnen … in Prophos immer der Live-Wechselkurs.“
--
-- Ein Zahlungsmittel bleibt EIN Eintrag (kein Zwei-Konten-Modell): waehrung 'EUR+USD' = beides. Der Stand (FI9) hat schon die Spalte waehrung —
-- bei „beides“ je Währung ein Stand (gleicher Stichtag); gerechnet wird in € (USD-Teil zum Live-Kurs). Nichts an bestehenden Daten geändert.
-- Idempotent.
-- ============================================================================
begin;

alter table public.zahlungsmittel drop constraint if exists zahlungsmittel_waehrung_check;
alter table public.zahlungsmittel add constraint zahlungsmittel_waehrung_check
  check (waehrung in ('EUR', 'USD', 'EUR+USD', 'USDT', 'USDC', 'AED', 'GBP'));

-- je Zahlungsmittel × Währung × Stichtag höchstens ein Stand (bei „beides“: EUR- und USD-Stand am selben Tag)
create index if not exists zahlungsmittel_stand_zm_w on public.zahlungsmittel_stand (zahlungsmittel_id, waehrung, stichtag desc, created_at desc);

commit;

-- Kontrolle: select name, waehrung from public.zahlungsmittel where waehrung = 'EUR+USD';
-- Rückweg (nur wenn kein Zahlungsmittel 'EUR+USD' trägt):
--   alter table public.zahlungsmittel drop constraint if exists zahlungsmittel_waehrung_check;
--   alter table public.zahlungsmittel add constraint zahlungsmittel_waehrung_check check (waehrung in ('EUR','USD','USDT','USDC','AED','GBP'));
--   drop index if exists public.zahlungsmittel_stand_zm_w;
