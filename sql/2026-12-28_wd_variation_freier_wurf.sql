-- WD-Variation: freier Wurf (Finn 28.12.2026: „die ganzen Variablen“ auch im Winning-Day-Planer, wie bei den Challenges).
-- Mit frei_pct ignorieren Tagesziel bzw. Stückzahl ihre Stufen und ziehen gleichverteilt über die ganze Range
-- (Tagesziel: Band-Unterkante = WD-Schwelle … Band-Obergrenze × letzte Stufe; Stückzahl: Spanne der Firma samt Versatz, nie unter 1).
-- Gelesen vom PC-Tab (prophos.html wdVariationLesen). Ohne frei_pct würfelt WV1 genau wie seit dem 27.12.
-- Zurück: update public.wd_farmer_regeln set variation = variation - 'frei_pct' where id = 1;

update public.wd_farmer_regeln set variation = variation || '{"frei_pct": 15}'::jsonb where id = 1 and variation is not null;
