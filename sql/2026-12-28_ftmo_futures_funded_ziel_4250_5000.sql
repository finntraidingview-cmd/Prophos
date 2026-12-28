-- FTMO Futures Funded 50k: Ziel-Gewinn 4.250–5.000 $ statt 4.000–4.250 $ (Finn 28.12.2026: „änder das auf 4250 - 5000“).
-- Das Niveau ist fest je Konto × Payout-Zyklus gewürfelt — laufende Zyklen bekommen damit ein neues Niveau in der neuen Spanne.
-- Schon geplante Pläne bleiben. Zurück: denselben Befehl mit [4000, 4250].

update public.funded_plan_regeln set
  firmen = (
    select jsonb_agg(
      case when f->'namen'->>0 = 'ftmofutures'
        then jsonb_set(f, '{je_groesse,50000,ziel_gewinn}', '[4250, 5000]'::jsonb)
        else f end order by o)
    from jsonb_array_elements(firmen) with ordinality t(f, o)),
  updated_at = now();
