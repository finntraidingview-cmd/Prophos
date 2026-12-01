-- ID1 Topstep im Funded-Planer Futures: nur noch EIN Big Trade + Deckel je ID (Finn 01.12.2026: „erst mal immer nur noch in einem Trade hochpumpen, nicht mehr
-- auf zwei aufteilen“; „das Ziel soll immer so 13.000 bis 18.000 sein. Aber der nächste Big Trade darf nur geplant werden, wenn es die ID nicht über [den Deckel]
-- katapultiert“; „ein Big Trade wird im Minimum +13.000 gemacht. Wenn eine ID 20.000 hat, wird kein Big Trade gemacht … mach Deckel bei 29.000“;
-- „und Hedge ist 900 EUR auf 4.5k“).
--
-- Topstep 150k (funded_plan_regeln.firmen, Pump-Modell pump2):
--   pump2_pct      30 → 0             kein Zwei-Trade-Weg mehr, jeder Pump-Tag ist ein Trade bis zum ganzen Ziel
--   ziel_gewinn    13–19k → 13–18k    Würfel je Konto × Zyklus
--   id_deckel_usd  neu: 29000         Summe Plus aller Topstep-Konten der ID (Funded + Winning Days) höchstens 29.000 $ (app.py fdp_id_deckel_stand):
--                                     Ziel = min(Würfel, frei); frei < 13.000 → kein Big Trade
--   hedge_eur      850 → 900          auf hedge_auf_usd 4.500 $ Master-Risiko
-- „an“ der Firma bleibt, wie es ist (heute false — einschalten nur Finn in Funded-Planer → Futures → Einstellungen).
-- Reihenfolge: id_deckel_usd wirkt erst mit dem Code (app.py ID1); die übrigen drei Werte liest schon der alte Code. Idempotent.
-- Rückweg: pump2_pct 30, ziel_gewinn [13000, 19000], hedge_eur 850, id_deckel_usd entfernen (je_groesse.150000 - 'id_deckel_usd').
update public.funded_plan_regeln r
   set firmen = (
         select jsonb_agg(case when f->'namen' ? 'topstep' and f->>'tp_modus' = 'pump2' and f->'je_groesse' ? '150000'
                               then jsonb_set(f, '{je_groesse,150000}', (f->'je_groesse'->'150000')
                                      || '{"pump2_pct": 0, "ziel_gewinn": [13000, 18000], "id_deckel_usd": 29000, "hedge_eur": 900, "hedge_auf_usd": 4500}'::jsonb)
                               else f end order by ord)
           from jsonb_array_elements(r.firmen) with ordinality x(f, ord)),
       updated_at = now()
 where r.id = 1
   and exists (select 1 from jsonb_array_elements(r.firmen) f
                where f->'namen' ? 'topstep' and f->>'tp_modus' = 'pump2' and f->'je_groesse' ? '150000'
                  and not (f->'je_groesse'->'150000' @> '{"pump2_pct": 0, "ziel_gewinn": [13000, 18000], "id_deckel_usd": 29000, "hedge_eur": 900, "hedge_auf_usd": 4500}'::jsonb));

-- Kontrolle:
-- select f->>'an' an, f->'je_groesse'->'150000'->'pump2_pct' zwei, f->'je_groesse'->'150000'->'ziel_gewinn' ziel, f->'je_groesse'->'150000'->'id_deckel_usd' deckel,
--        f->'je_groesse'->'150000'->'hedge_eur' hedge from public.funded_plan_regeln r, jsonb_array_elements(r.firmen) f where r.id = 1 and f->'namen' ? 'topstep';
