-- Atlas-Kette je Firma auf Kontoarten begrenzen (Finn 03.12.2026: „gerade nur Tradeify Phase 1 → Phase 2, nicht für Funded — Funded müssen wir erst
-- später noch mal an“). nur_typ null/leer = alle Kontoarten; app.py ki_nachlauf_rechnen überspringt Konten anderer Art. Idempotent.

alter table public.ki_firma_ablauf add column if not exists nur_typ text[];
update public.ki_firma_ablauf set nur_typ = array['phase1'] where firma = 'Tradeify CFD';

-- Kontrolle: select firma, nur_typ, aktiv from ki_firma_ablauf;   → Tradeify CFD · {phase1} · true
