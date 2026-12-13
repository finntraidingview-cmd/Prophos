-- LIEGT BEI FINN / PASCAL (Finn 13.12.2026, Radar → Bestanden → Review: „ganz rechts, wo Status steht … kann ich quasi Finn oder
-- Pascal anklicken, und dann leuchtet er für die jeweiligen Personen“). Reine Anzeige wie review_notiz
-- (sql/2026-10-30_review_notiz.sql): kein Planer, kein Abhaken. Werte: 'finn', 'pascal', 'finn,pascal' oder null (keiner).
-- Gelesen über /admin/handarbeit (review_bei), geschrieben über PATCH /admin/wd-plaene (aktion review_bei).
alter table public.accounts add column if not exists review_bei text;
comment on column public.accounts.review_bei is 'Radar → Bestanden → Review: bei wem liegt das Konto gerade (finn, pascal, finn,pascal), nur Anzeige (13.12.2026)';
