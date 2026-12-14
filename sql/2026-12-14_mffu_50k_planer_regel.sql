-- MyFundedFutures 50k Pro im Challenge-Planer (Finn 14.12.2026: neue Schablone „50k Pro … 50% consi rule. kosten sind 159$“, Evaluation Rules:
-- Profit Target 3K, Max Drawdown 2K; auf die Frage nach den Planer-Werten: „ja 50k acc“ → Werte nach dem Muster der bestehenden 50k-Regeln gesetzt).
-- Bisher plante der Planer MFFU nur für 150k (groessen [150000]) — ein 50k-Konto hätte keinen Trade bekommen.
-- Eigene Werte je Größe (je_groesse, ohne Skalierung der 150k-Werte), alles andere erbt von der Firma (tvv2, Orbit Prio 2 = Gegenhedge, NQ,
-- Boden nachziehend, Lock Start + 100, Consistency 50 %, ein Trade je Tag):
--   dd_usd 2.000 · tp_max 1.500 (= 50 % vom Ziel 3.000, Consistency) · TP 1.450–1.480 (150k: 4.350–4.450 von 4.500; Lucid 50k: 1.150–1.180 von 1.200)
--   1 NQ (wie Lucid 50k / FTMO Futures 50k bei 2.000–3.000 $ Boden) · Puffer 10–15 wie MFFU 150k bei 1 NQ · Ziel 6 % (3.000 $)
--   kauf_eur 147 (= 159 $ ÷ 1,0801, wie 310 bei 150k) — der Hedge rechnet ohnehin mit dem Kaufpreis am Konto.
-- Idempotent (setzt groessen und je_groesse.50000 fest). Rückweg: groessen wieder [150000] und je_groesse entfernen:
--   update public.auto_plan_regeln set regeln = jsonb_set(regeln, '{firmen}', (select jsonb_agg(case when f->'namen'->>0 = 'myfundedfutures'
--     then (f - 'je_groesse') || jsonb_build_object('groessen', jsonb_build_array(150000)) else f end order by i)
--     from jsonb_array_elements(regeln->'firmen') with ordinality x(f, i))), updated_at = now() where id = 1;
update public.auto_plan_regeln
   set regeln = jsonb_set(regeln, '{firmen}', (
         select jsonb_agg(case when f->'namen'->>0 = 'myfundedfutures' then
                  f || jsonb_build_object(
                    'groessen', jsonb_build_array(50000, 150000),
                    'je_groesse', coalesce(f->'je_groesse', '{}'::jsonb) || jsonb_build_object('50000', jsonb_build_object(
                        'dd_usd', 2000,
                        'tp_max', 1500,
                        'kauf_eur', 147,
                        'phasen', jsonb_build_object('challenge', jsonb_build_object(
                            'sl', null,
                            'tp', jsonb_build_array(1450, 1480),
                            'menge', jsonb_build_array(1, 1),
                            'menge_schritt', 1,
                            'dd_usd', 2000,
                            'tp_max', 1500,
                            'ziel_pct', 6,
                            'puffer_je_menge', jsonb_build_object('1', jsonb_build_array(10, 15)))))))
                else f end order by i)
           from jsonb_array_elements(regeln->'firmen') with ordinality x(f, i))),
       updated_at = now()
 where id = 1;
