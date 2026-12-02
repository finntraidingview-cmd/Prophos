-- KC2 (02.12.2026): KI-Aufträge „nur lesen“ (kontext.nur_lesen = true) laufen ganz ohne PC — nur die Prophos-Lese-Werkzeuge, kein Helfer, keine
-- PC-Sperre. Dafür darf pc_id leer sein, aber NUR bei nur_lesen; jeder andere Auftrag braucht weiter einen PC. Der Teil-Unique-Index „ein laufender
-- Auftrag je PC“ (pc_id where status = 'laeuft') lässt leere pc_id beliebig oft zu (NULL ≠ NULL) — nur_lesen blockiert also keinen PC und umgekehrt.
-- Idempotent. Nicht von Slaves einspielen.
alter table public.ki_auftraege alter column pc_id drop not null;
alter table public.ki_auftraege drop constraint if exists ki_auftraege_pc_oder_nur_lesen;
alter table public.ki_auftraege add constraint ki_auftraege_pc_oder_nur_lesen
  check (pc_id is not null or (kontext->>'nur_lesen' = 'true' and user_id is not null));

-- Kontrolle:
-- select is_nullable from information_schema.columns where table_name = 'ki_auftraege' and column_name = 'pc_id';   → YES
-- select conname from pg_constraint where conname = 'ki_auftraege_pc_oder_nur_lesen';   → 1 Zeile
