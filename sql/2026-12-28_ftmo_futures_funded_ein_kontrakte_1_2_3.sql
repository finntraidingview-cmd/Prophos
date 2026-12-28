-- FTMO Futures Funded 50k, Ein-Trade-Weg: Kontrakte 25 % 1 NQ · 50 % 2 NQ · 25 % 3 NQ statt 50/50 aus 1–2 NQ
-- (Finn 28.12.2026: „mach 25 % 1 NQ, 50 % 2 NQ und 25 % 3 NQ“). Trade 1 und Trade 2 des Zwei-Trade-Wegs bleiben 1–2 NQ (60/40).
-- Schon geplante Pläne bleiben. Zurück: denselben Befehl mit {"1": 0.5, "2": 0.5}.

update public.funded_plan_regeln set
  firmen = (
    select jsonb_agg(
      case when f->'namen'->>0 = 'ftmofutures'
        then jsonb_set(f, '{je_groesse,50000,ein_kontrakte}', '{"1": 0.25, "2": 0.5, "3": 0.25}'::jsonb)
        else f end order by o)
    from jsonb_array_elements(firmen) with ordinality t(f, o)),
  updated_at = now();
