-- Apex Funded Futures: Ziel-Toleranz 1 % (Finn 08.12.2026, Carsten Apex 100k …0001: Ziel 112.000 $, letzter Trade TP 6.000 $
-- = max_trade + Consistency-50-%-Deckel, gebucht +5.998,80 $ → 22 $ unter dem Ziel, kein automatischer Wechsel zu Winning Days).
-- Der letzte Trade kann wegen des Deckels nie mehr als genau den Rest bringen, Gebühren/Slippage fehlen dann immer.
-- 1 % = 100k ab 11.880 $ Gewinn, 150k ab 14.850 $ → gilt als erreicht (fdp_ziel_schwelle / fdp_ziel_tol_erreicht).
update funded_plan_regeln r set firmen = (
  select jsonb_agg(case when f->>'name' = 'Apex Trader' then
           jsonb_set(jsonb_set(f, '{je_groesse,100000,ziel_toleranz_pct}', '1'), '{je_groesse,150000,ziel_toleranz_pct}', '1')
         else f end order by i)
  from jsonb_array_elements(r.firmen) with ordinality as t(f, i))
where r.id = 1;
