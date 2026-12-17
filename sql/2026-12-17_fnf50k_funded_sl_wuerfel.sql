-- FundedNext Futures 50k Funded: SL-Würfel wie Tradeify (Finn 17.12.2026: „Ja, 50/50 umstellen“).
-- Vorher: immer SL 1.300–1.400 $ bei 1.500 $ Max Loss → von 28 ersten Trades seit 16.11. nur 1 liquidiert, übrig blieben Konten mit ~20–200 $ Rest
-- und Resttrades mit 18–174 $ SL. Jetzt: 50 % ohne SL, 50 % SL 1.500–1.600 $ (sl_hinter_liq: die Liquidation schließt zuerst).
-- Hedge, Ziel, Kontrakte unverändert. Gilt für neu geplante Trades (HT + Emin, eine Regelzeile); bestehende Pläne bleiben. Idempotent.
-- Zurück: ein_sl [1300,1400], sl_kein_pct 0, sl_hinter_liq false.
update public.funded_plan_regeln r
set firmen = (
  select jsonb_agg(
    case when f->>'name' = 'FundedNext Futures' then
      jsonb_set(f, '{je_groesse,50000}', (f->'je_groesse'->'50000') || '{"ein_sl": [1500, 1600], "sl_kein_pct": 50, "sl_hinter_liq": true}'::jsonb)
    else f end
    order by ord)
  from jsonb_array_elements(r.firmen) with ordinality as x(f, ord)
),
updated_at = now()
where r.id = 1
  and exists (select 1 from jsonb_array_elements(r.firmen) f where f->>'name' = 'FundedNext Futures' and f->'je_groesse' ? '50000');
