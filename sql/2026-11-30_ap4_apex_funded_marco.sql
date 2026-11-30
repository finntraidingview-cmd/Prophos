-- AP4 Funded-Planer Apex für einzelne IDs wieder einschalten (Finn 30.11.2026: „Bei den Funded-Planern, Marco, kannst du bei Apex wieder
-- einschalten.“ — dann „Chris auch einschalten.“).
-- Apex bleibt im Funded-Planer global aus (an=false seit der Pause 20.11.2026, sql/2026-11-20_apex_pause.sql). Neu: Feld `an_ids` in der
-- Apex-Firmen-Regel = Liste freigegebener IDs; der Funded-Planer (app.py fdp_an_ids, ab dem AP4-Code-Commit) plant Apex-Konten vom Typ
-- funded NUR für diese IDs. Alle anderen IDs bleiben gesperrt. Striking (addon_firma) und wd_farm werden NICHT angefasst.
-- Reihenfolge: erst den Code ausliefern, dann diese Datei einspielen (ohne Code ist an_ids wirkungslos, schadet aber nicht).
-- Idempotent: hängt die beiden IDs an eine schon vorhandene Liste an, ohne Doppelte.
--   Marco  = 1c96cf0f-5aa6-46c6-8073-617e083e4378 (HT)
--   Chris  = 7b1bc9a3-94d3-4603-a232-c10fc2df3262 (HT)
update public.funded_plan_regeln
   set firmen = (
         select jsonb_agg(
                  case when f->'namen' ? 'apex' then
                    f || jsonb_build_object('an_ids', (
                      select coalesce(jsonb_agg(distinct x), '[]'::jsonb)
                        from (select jsonb_array_elements_text(coalesce(f->'an_ids', '[]'::jsonb)) as x
                              union select '1c96cf0f-5aa6-46c6-8073-617e083e4378'
                              union select '7b1bc9a3-94d3-4603-a232-c10fc2df3262') ids))
                  else f end
                  order by o)
           from jsonb_array_elements(firmen) with ordinality as t(f, o)),
       updated_at = now()
 where id = 1;

-- Prüfen: select f->'an', f->'an_ids' from public.funded_plan_regeln r, jsonb_array_elements(r.firmen) f where r.id = 1 and f->'namen' ? 'apex';
-- Rückweg (Freigabe wieder weg, Apex für alle aus wie seit 20.11.):
-- update public.funded_plan_regeln set firmen = (select jsonb_agg(case when f->'namen' ? 'apex' then f - 'an_ids' else f end order by o)
--   from jsonb_array_elements(firmen) with ordinality as t(f, o)), updated_at = now() where id = 1;
