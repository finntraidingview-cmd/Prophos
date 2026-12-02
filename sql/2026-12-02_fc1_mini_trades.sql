-- FC1 (Finn 02.12.2026): Funded-Planer CFD — Mini-Trades mit weniger Lots. Einstellung je Firma regel.mini in funded_cfd_plan_regeln.firmen (Code: fcp_mini_lots).
-- Anlass: Simon Tihar · The5%ers 200k …0032 · Echo, Plan d080ad48 (02.12. 03:47 UTC): Consistency-Rest TP 50 $, SELL 19,12 Lot NAS100 (1 $/Pkt je Lot)
-- → TP-Abstand ~2,6 Pkt (im Spread), Ergebnis +6,88 $, Fusion −4,38 €.
-- Regel: liegt der TP-Abstand mit den gewürfelten Lots unter tp_punkte_min[0] Punkten, Lots = TP-$ ÷ ($/Pkt je Lot × gewürfelte Punkte aus tp_punkte_min),
-- abgerundet auf 0,01, mindestens lots_min, höchstens die gewürfelten Lots. Normale Trades (≥ 15 Pkt) bleiben bitgleich.
-- Werte (Vorschlag, Finn entscheidet vor dem Einspielen):
--   tp_punkte_min [15, 25]: normale Trades liegen bei ~30–48 Pkt (The5%ers 200k: Consistency-TP ~713 $ / 15–24 Lot; FTMO 100k ≥ 86 Pkt) → unberührt;
--     NAS100-Spread ~1–2 Pkt → bei 15–25 Pkt TP kostet der Spread ≤ ~10 % des TP statt > 50 %. Simon: 50 $ → 2,00–3,33 Lot statt 19,12
--     (reiner Dreisatz zum Normal-Trade wären 1,19 Lot bei 42 Pkt — Mini behält „im Verhältnis mehr Lots", wie Finn will).
--   lots_min 0,1: nie 0; ein 1-$-Rest wird 0,1 Lot.
-- Gilt in Punkten — damit für jede Firma mit ihrem eigenen Punktwert (firm_specs) gleich. Idempotent: nur Firmen ohne mini. Nicht von Slaves einspielen.
update public.funded_cfd_plan_regeln r
set firmen = (
  select jsonb_agg(case when not (f ? 'mini') then f || jsonb_build_object('mini', '{"tp_punkte_min": [15, 25], "lots_min": 0.1}'::jsonb) else f end order by i)
  from jsonb_array_elements(r.firmen) with ordinality as t(f, i))
where r.id = 1
  and exists (select 1 from jsonb_array_elements(r.firmen) f where not (f ? 'mini'));

-- Kontrolle
select f->'namen'->>0 as firma, f->'mini' as mini from public.funded_cfd_plan_regeln r, jsonb_array_elements(r.firmen) f where r.id = 1;
