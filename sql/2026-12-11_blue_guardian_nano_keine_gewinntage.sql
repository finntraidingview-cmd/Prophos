-- 2026-12-11 — Blue Guardian Nano: keine Gewinntage in Phase 1 und Phase 2 (Finn 11.12.2026: „Die Regel gibt es nicht … zurücknehmen“)
-- Die Konten trugen seit dem Anlegen winning_days 3 × ≥ 500 $ (Frontend kontoMindesttage → GEWINNTAGE_JE_FIRMA kannte nur die Firma, nicht
-- die Variante). Die Regel stammt vom 2-Step STANDARD (25.10.2026); Nano hat laut sql/2026-11-19_bg1_blue_guardian_nano.sql „keine Mindesttage“.
-- Alle aktiven Blue-Guardian-Challenges sind Nano (Max DD 10.000) — 41 Konten. Archivierte bleiben, wie sie waren.
-- Rückbau: update accounts set goal_kind='winning_days', goal_target=3, goal_min_profit=500 where id in (… Liste aus dem Lauf).

update public.accounts a
   set goal_kind = null, goal_target = null, goal_min_profit = null, goal_done_offset = null, goal_since = null
 where a.firm ilike 'blue%guardian%' and a.account_type in ('phase1', 'phase2') and a.goal_kind = 'winning_days' and coalesce(a.goal_manual, false) = false
   and a.max_drawdown = 10000
   and not exists (select 1 from public.user_settings s where s.key = 'archive' and s.user_id = a.user_id
                     and jsonb_typeof(s.value) = 'object' and s.value ? a.id::text);
