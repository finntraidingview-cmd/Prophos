-- Zeitschluss der CFD-Tagesteilung: „Schluss nach Start" von 2–120 auf 2–300 Minuten
-- (Finn 21.12.2026: mehr Variation im Planer, Spanne am Trade-Ende aufweiten).
-- Betrifft nur neu angelegte Pläne; bereits gewürfelte zschluss.nach_min bleiben.
-- Erlaubter Bereich laut app.py: 1–600 min.
update auto_plan_regeln
   set regeln = jsonb_set(regeln, '{tagesteilung,schluss_min}', '[2,300]'::jsonb),
       updated_at = now()
 where id = 1
   and regeln #> '{tagesteilung,schluss_min}' = '[2,120]'::jsonb;
