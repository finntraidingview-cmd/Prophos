-- SJ1 (Master 30.11.2026): FTMO 530380099 gehört Julian. Der MP1-Nachzügler auf Julians PC pc-ks2prh hatte es nach ~8 min nicht eingerichtet →
-- ein mt5_provision-Signal wie bei Marco (MP1, plan_id echo:<konto-id>, user_id der ID, Ziel-PC). Nur Einrichten, keine Order.
-- Guard: kein offenes (nicht fertig/fehler) Signal für dieses Konto, Konto gehört Julian.
insert into public.order_signale (plan_id, user_id, params)
select 'echo:' || a.id::text, a.user_id,
       jsonb_build_object('aktion', 'mt5_provision', 'account_id', a.id::text, 'login', '530380099', 'name', a.name, 'von', 'sj1', 'pc', 'pc-ks2prh')
from public.accounts a
where a.external_id = '530380099' and a.user_id::text like '5e786d7e%'
  and not exists (select 1 from public.order_signale s where s.plan_id = 'echo:' || a.id::text and coalesce(s.status, '') not in ('fertig', 'fehler'))
returning id, plan_id, status;
