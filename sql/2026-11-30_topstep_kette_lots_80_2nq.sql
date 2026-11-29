-- Topstep-Kette: Lots-Würfel neu verteilt (Finn 30.11.2026: „das bitte ändern zu 80 % 2 NQ, 10 % 1 NQ, 10 % 3 NQ“).
-- Vorher kette.menge_gewichte {"1": 20, "2": 70, "3": 10}. Gilt für Trade 1 jedes Topstep-Tages — Ein-Trade-Tag (TS1) und
-- Zwei-Trade-Tag gleich, Reparatur-Tag liest denselben Würfel. Standard-Regel id 1 (alle Unternehmen; Emin hat 3 Topstep-Challenges).
-- Schon bestätigte Pläne behalten ihre Lots. Idempotent. Rückweg: menge_gewichte wieder {"1": 20, "2": 70, "3": 10}.
update public.auto_plan_regeln r
   set regeln = jsonb_set(r.regeln, '{firmen}', (
         select jsonb_agg(case when f.elem->'namen' ? 'topstep' and f.elem ? 'kette'
                               then jsonb_set(f.elem, '{kette,menge_gewichte}', '{"1": 10, "2": 80, "3": 10}'::jsonb)
                               else f.elem end
                          order by f.ord)
           from jsonb_array_elements(r.regeln->'firmen') with ordinality f(elem, ord))),
       updated_at = now()
 where r.id = 1
   and exists (select 1 from jsonb_array_elements(r.regeln->'firmen') e
                where e->'namen' ? 'topstep' and e ? 'kette'
                  and e->'kette'->'menge_gewichte' is distinct from '{"1": 10, "2": 80, "3": 10}'::jsonb);
