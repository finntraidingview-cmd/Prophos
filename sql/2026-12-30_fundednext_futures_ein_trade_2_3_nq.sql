-- FundedNext Futures 50k Funded · Pump „Ein Trade“: Kontrakte-Staffel 50 % 2 NQ / 50 % 3 NQ
-- (Finn 30.12.2026 zum Block „Kontrakte · Ein Trade · Anteil“: bisher 50 % 1 NQ / 50 % 2 NQ).
-- Die Karte hat für diese Staffel kein „+ Zeile“/× (nur die Anteile sind tippbar), deshalb per SQL.
-- Der Index der Firma wird über den Namen gesucht, nicht fest verdrahtet; trifft nur, solange der alte Stand noch steht.
update funded_plan_regeln r
set firmen = jsonb_set(r.firmen, array[(x.idx)::text, 'je_groesse', '50000', 'ein_kontrakte'], '{"2": 0.5, "3": 0.5}'::jsonb, false),
    updated_at = now()
from (
  select r2.id, (e.ord - 1) as idx
  from funded_plan_regeln r2, jsonb_array_elements(r2.firmen) with ordinality e(f, ord)
  where e.f->>'name' = 'FundedNext Futures'
    and e.f #> '{je_groesse,50000,ein_kontrakte}' = '{"1": 0.5, "2": 0.5}'::jsonb
) x
where r.id = x.id;
