-- MyFundedFutures 50k Pro: ohne Hedge (normales Orbit-Modell) und 1–2 NQ, 90 % 1 NQ / 10 % 2 NQ
-- (Finn 14.12.2026: „bei den 50K-Schablonen … Trades ohne Hedge, also mit einem ganz normalen Orbit-Modell … 1–2 NQ, zu 90 % 1 NQ, zu 10 % 2 NQ“).
-- je_groesse.50000.modell = orbit_v2 geht dem Firmen-Modell (orbit_prio2, gilt weiter für 150k) vor — app.py ap_plan_modell liest das seit heute.
-- Puffer bei 2 NQ wie MFFU 150k (15–25). Rest der 50k-Regel unverändert (sql/2026-12-14_mffu_50k_planer_regel.sql).
-- Idempotent. Rückweg: modell aus je_groesse.50000 entfernen, menge [1,1], menge_gewichte entfernen.
update public.auto_plan_regeln
   set regeln = jsonb_set(regeln, '{firmen}', (
         select jsonb_agg(case when f->'namen'->>0 = 'myfundedfutures' and f->'je_groesse' ? '50000' then
                  jsonb_set(jsonb_set(f, '{je_groesse,50000,modell}', '"orbit_v2"'),
                            '{je_groesse,50000,phasen,challenge}',
                            (f->'je_groesse'->'50000'->'phasen'->'challenge') || jsonb_build_object(
                               'menge', jsonb_build_array(1, 2),
                               'menge_gewichte', jsonb_build_object('1', 90, '2', 10),
                               'puffer_je_menge', jsonb_build_object('1', jsonb_build_array(10, 15), '2', jsonb_build_array(15, 25))))
                else f end order by i)
           from jsonb_array_elements(regeln->'firmen') with ordinality x(f, i))),
       updated_at = now()
 where id = 1;
