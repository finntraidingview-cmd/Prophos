-- FP1 (15.12.2026, Finn: „in den Kontonamen immer Standard oder Flex rein und bei den ganzen Accounts zuordnen, ob Standard oder Flex“).
-- 1) Schablonen: Variante im Namen → Bulk-Add hängt „ · Standard“ an den Kontonamen (kontoVorlageZusatz)
update bulk_vorlagen set name = name || ' Standard', updated_at = now()
where firm = 'FundingPips' and name in ('FundingPips 100k Phase 1', 'FundingPips 50k Phase 1');
-- 2) 50k …21418120 ohne Max-DD: gleiche Kauf-Reihe wie …21418122/…21418123 (5.000 $ = Standard)
update accounts set max_drawdown = 5000 where firm = 'FundingPips' and external_id = '21418120' and max_drawdown is null;
-- 3) Aktive FundingPips-Konten: Max-DD / Größe aus dem Namen — 10 % = Standard, 12 % = Flex; Namen mit Variante bleiben
with ar as (select e.key::uuid id from user_settings s, jsonb_each(s.value) e where s.key = 'archive' and (e.value->>'archived')::boolean),
k as (select a.id, a.name, a.max_drawdown / ((substring(a.name from '^(\d+)k')::numeric) * 1000) q
      from accounts a where a.firm ilike 'fundingpips%' and a.id not in (select id from ar)
        and a.name ~ '^\d+k ' and a.name !~* '(standard|flex)' and a.max_drawdown is not null)
update accounts a set name = k.name || case when k.q >= 0.115 then ' · Flex' else ' · Standard' end
from k where a.id = k.id and (k.q between 0.095 and 0.105 or k.q between 0.115 and 0.125);
