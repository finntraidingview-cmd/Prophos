-- Topstep-Kette: Thanksgiving-Fenster zurück auf normal (Finn 30.11.2026: „jo zurückstellen“).
-- Teil 2 von sql/2026-11-26_topstep_thanksgiving_nachtfenster.sql setzte für den 26.11. t1_bis 07:00 · t2_ab 00:00 · t2_bis 07:00 (Berlin);
-- der dort vorgesehene Rückweg (Teil 3) wurde nie eingespielt → seit dem 27.11. kaum Trade 2 (27.11.: 5 gesunde Trade 1, 0 Trade 2).
-- Hier genau dieser Rückweg: t1_bis 11:00 · t2_ab 11:00 · t2_bis 19:30. Idempotent; schon bestätigte Pläne behalten ihre Startzeit.
update public.auto_plan_regeln r
   set regeln = jsonb_set(r.regeln, '{firmen}', (
         select jsonb_agg(case when f->'namen' ? 'topstep' and f ? 'kette'
                               then jsonb_set(f, '{kette}', (f->'kette') || '{"t1_bis":"11:00","t2_ab":"11:00","t2_bis":"19:30"}'::jsonb)
                               else f end order by ord)
           from jsonb_array_elements(r.regeln->'firmen') with ordinality x(f, ord))),
       updated_at = now()
 where r.id = 1
   and exists (select 1 from jsonb_array_elements(r.regeln->'firmen') e
                where e->'namen' ? 'topstep' and e ? 'kette'
                  and (e->'kette'->>'t1_bis', e->'kette'->>'t2_ab', e->'kette'->>'t2_bis') is distinct from ('11:00', '11:00', '19:30'));
