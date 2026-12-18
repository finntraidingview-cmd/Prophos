-- Patrick in den Auto-Planer (Finn 18.12.2026: „okay bitte dann heute dazu / einfügen“).
-- Anlass: Patrick (c019104b…, HT seit 17.12., 5 × Tradeify 150k + 1 × Topstep 150k Challenge) stand nicht in
-- auto_plan_regeln.user_ids — der Planer kannte die ID gar nicht, sie tauchte in keinem Lauf auf, auch nicht unter „ausgelassen“.
-- Rückbau: update auto_plan_regeln set user_ids = array_remove(user_ids, 'c019104b-954f-4133-9fcd-e94513e3c857') where id = 1;

update public.auto_plan_regeln
   set user_ids = array_append(user_ids, 'c019104b-954f-4133-9fcd-e94513e3c857'::uuid)
 where id = 1
   and not ('c019104b-954f-4133-9fcd-e94513e3c857'::uuid = any(user_ids));
