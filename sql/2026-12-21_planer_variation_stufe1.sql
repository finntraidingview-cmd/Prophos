-- Planer-Variation, Stufe 1 (Finn 21.12.2026: „alle neuen Regeln ready machen und in den Planer reinschicken, damit ab morgen …
-- mit mehr Variation“). Stufe 1 = nur die Teile, die über bereits laufende, erprobte Schalter gehen — kein neuer Code:
--
-- (A) Range-Würfel Challenge CFD (RV1, seit 11.11.2026 live): Anteil „kleiner Tag“ 25 % → 40 %, Faktor-Spanne 10–100 % → 5–100 %.
--     Entspricht der besprochenen flacheren CFD-Kurve (Tagesziel im Schnitt rund 70 % vom Optimum); an kleinen Tagen werden TP, SL und
--     Lots je einzeln frei in der Spanne gewürfelt. Mindestabstand 10 Punkte und die Deckel von rv_anwenden bleiben.
-- (B) Trades pro Tag (WS2, seit 11.11.2026 auf zwei Test-IDs: 130 Pläne in 30 Tagen, kein Fehlstart): Anteile 65/21/10/4 → 60/22/10/8
--     (1/2/3/4 Trades; ein 5. Trade braucht Code) und Test-IDs geleert = gilt für alle HT-IDs. Firmen-Liste bleibt, wie sie ist (nur CFD).
--
-- Zurück: pct 25 / von 10 bzw. anteile [65,21,10,4] und test_ids wieder auf die zwei IDs
-- (1c96cf0f-5aa6-46c6-8073-617e083e4378, 5409e926-09bc-4789-9c99-f8584d87a89a).

update planer_range_wuerfel
   set pct = 40, von = 5, bis = 100, updated_at = now()
 where planer = 'challenge_cfd' and gruppe = '';

update auto_plan_regeln
   set regeln = jsonb_set(jsonb_set(regeln, '{tagesteilung,anteile}', '[60,22,10,8]'::jsonb),
                          '{tagesteilung,test_ids}', '[]'::jsonb),
       updated_at = now()
 where id = 1;
