-- FundingPips 50k Standard: Kernwerte = halbe 100k-Werte (Finn 01.12.2026: „Das sind ja die Standardpläne. Kannst du davon … die vom 100k einfach
-- die Hälfte nehmen? Über die Hälfte müsste ja dann passen.“). Anlass: Pascal hat 50k-Challenges gekauft (Carsten …8423/…8424/…8425, Chris
-- …5353/…5354/…5355, Mike …5400/…5401/…5402); der Nachtlauf vom 01.12. ließ alle neun aus: „FundingPips 50k Standard: Werte fehlen — 50k ist keine
-- Standard-Größe“ (app.py ap_regel_flex: Phasen-Werte der Firma gelten nur für standard_groessen [100000], andere Größen brauchen je_groesse[g]).
--
-- auto_plan_regeln.regeln.firmen[fundingpips].je_groesse.50000 — Form wie die Flex-Blöcke derselben Firma:
--   Phase 1: SL 900–1.125 $ · TP 2.500–3.500 $ (höchstens 3.500) · 0,5–0,75 Lot · Ziel 8 %      (100k: 1.800–2.250 / 5.000–7.000 / 1–1,5 Lot)
--   Phase 2: SL 900–1.125 $ · TP 1.750–2.000 $ (höchstens 2.000) · 0,5–0,75 Lot · Ziel 5 %      (100k: 1.800–2.250 / 3.500–4.000 / 1–1,5 Lot)
--   Boden 10 % (statisch) und der Ziel-Puffer 25–50 $ bleiben wie bei 100k (Prozent bzw. Schlupf am Fill, nicht größenabhängig);
--   Lot-Schritt 0,05 statt 0,1, damit 0,75 Lot erreichbar ist.
-- Nur die Standard-Regel id 1; ein schon vorhandener 50000-Block (von Hand eingetragen) bleibt. Idempotent.
-- Rückweg: je_groesse - '50000' an der FundingPips-Firma.
update public.auto_plan_regeln r
   set regeln = jsonb_set(r.regeln, '{firmen}', (
         select jsonb_agg(case when f->'namen' ? 'fundingpips' and not (coalesce(f->'je_groesse', '{}'::jsonb) ? '50000')
                               then jsonb_set(f, '{je_groesse}', coalesce(f->'je_groesse', '{}'::jsonb) || jsonb_build_object('50000', '{
                                      "dd_pct": 10,
                                      "phasen": {
                                        "phase1": {"sl": [900, 1125], "tp": [2500, 3500], "menge": [0.5, 0.75], "puffer": [25, 50], "tp_max": 3500, "ziel_pct": 8, "boden_pct": 10, "menge_schritt": 0.05},
                                        "phase2": {"sl": [900, 1125], "tp": [1750, 2000], "menge": [0.5, 0.75], "puffer": [25, 50], "tp_max": 2000, "ziel_pct": 5, "boden_pct": 10, "menge_schritt": 0.05}
                                      },
                                      "ziel_pct": {"phase1": 8, "phase2": 5}
                                    }'::jsonb), true)
                               else f end order by ord)
           from jsonb_array_elements(r.regeln->'firmen') with ordinality x(f, ord))),
       updated_at = now()
 where r.id = 1
   and exists (select 1 from jsonb_array_elements(r.regeln->'firmen') f where f->'namen' ? 'fundingpips' and not (coalesce(f->'je_groesse', '{}'::jsonb) ? '50000'));

-- Kontrolle:
-- select f->'je_groesse'->'50000' from public.auto_plan_regeln r, jsonb_array_elements(r.regeln->'firmen') f where r.id = 1 and f->'namen' ? 'fundingpips';
