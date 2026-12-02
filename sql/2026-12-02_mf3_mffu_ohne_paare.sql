-- MF3 (Master 02.12.2026): MyFunded Futures aus den Futures-Gegenpaaren und der Waage nehmen.
-- Anlass: MFFU verbietet gegenläufige Trades über mehrere Konten (Fair Play §2). Die MFFU-Trades sichert der Fusion-Hedge einzeln ab (Modell orbit_prio2).
-- Code (app.py): ap_paare_aus_schluessel liest am Firmen-Eintrag das Feld „paare“: false. Standard ist true, also wie bisher.
-- Mit false steht die Firma in waage_ohne:
--   · ap_paare_legen paart sie weder als neuen Trade noch nimmt sie sie als Partner (extern wie intern).
--   · Keine Waage zieht für sie Gegen-Trades vor.
--   · Das gilt unabhängig vom Modell und auch in Verwalter-Gruppen.
-- Teil 2 ist für den DB-Claim-Riegel prophos_waage_deckel_param. Er liest das GESPEICHERTE regeln.ausgleich.waage_ohne;
-- heute ist das null, der Riegel nimmt dann nur ['apex']. Der Schlüssel kommt dazu, genau wie ap_waage_ohne_modell ihn ableitet
-- (in waage_ohne und waage_ohne_modell).
-- Idempotent. Nicht von Slaves einspielen.

-- 1) Feld paare = false am MFFU-Eintrag. Reihenfolge der Firmen bleibt; die anderen Einträge bleiben unberührt.
update public.auto_plan_regeln r
set regeln = jsonb_set(r.regeln, '{firmen}', (
      select jsonb_agg(case when f->'namen' ? 'myfundedfutures' then f || '{"paare": false}'::jsonb else f end order by i)
      from jsonb_array_elements(r.regeln->'firmen') with ordinality as t(f, i)))
where r.id = 1
  and exists (select 1 from jsonb_array_elements(r.regeln->'firmen') f
              where f->'namen' ? 'myfundedfutures' and coalesce(f->'paare', 'true'::jsonb) <> 'false'::jsonb);

-- 2) 'myfundedfutures' in regeln.ausgleich.waage_ohne (fehlt die Liste: ['apex'] wie der Code-Standard) und in waage_ohne_modell
update public.auto_plan_regeln r
set regeln = jsonb_set(r.regeln, '{ausgleich}',
      coalesce(r.regeln->'ausgleich', '{}'::jsonb)
        || jsonb_build_object(
             'waage_ohne', (case when jsonb_typeof(r.regeln->'ausgleich'->'waage_ohne') = 'array' then r.regeln->'ausgleich'->'waage_ohne' else '["apex"]'::jsonb end)
                           || '["myfundedfutures"]'::jsonb,
             'waage_ohne_modell', case when r.regeln->'ausgleich'->'waage_ohne_modell' ? 'myfundedfutures' then r.regeln->'ausgleich'->'waage_ohne_modell'
                           else (case when jsonb_typeof(r.regeln->'ausgleich'->'waage_ohne_modell') = 'array' then r.regeln->'ausgleich'->'waage_ohne_modell' else '[]'::jsonb end)
                                || '["myfundedfutures"]'::jsonb end),
      true)
where r.id = 1
  and not coalesce(r.regeln->'ausgleich'->'waage_ohne' ? 'myfundedfutures', false);

-- Kontrolle
select (select f->'paare' from jsonb_array_elements(regeln->'firmen') f where f->'namen' ? 'myfundedfutures') as mffu_paare,
       regeln->'ausgleich'->'waage_ohne' as waage_ohne, regeln->'ausgleich'->'waage_ohne_modell' as waage_ohne_modell,
       public.prophos_waage_deckel_param() as riegel
from public.auto_plan_regeln where id = 1;
