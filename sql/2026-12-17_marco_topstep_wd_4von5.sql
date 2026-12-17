-- Marco · Topstep 150k EXPRESS-V2-DLL-696284-50634844 (Finn 17.12.2026): Prophos zeigte 5/5 Winning Days, Topstep 4/5.
-- Ursache: Payout-Anfrage am 09.12. 12:18 Dubai setzte goal_wd_seit auf „jetzt“, der WD-Trade 12:22 desselben CME-Handelstags
-- zählte im neuen Zyklus mit (dazu der Haken 09.12. in goal_wd_hand_tage). Regel: der Anfrage-Tag zählt zum alten Zyklus.
-- Neuer Zyklus ab Ende des CME-Handelstags 09.12. (17:00 Chicago = 23:00 UTC), Haken 09.12. raus → 4/5.
-- Live eingespielt am 17.12.2026.
update accounts set goal_wd_seit = '2026-12-09T23:00:00Z',
  goal_wd_hand_tage = coalesce((select jsonb_agg(x) from jsonb_array_elements(goal_wd_hand_tage::jsonb) x where x::text <> '"2026-12-09"'), '[]'::jsonb)
where id = '427e4e80-c9d5-4438-aeb8-f21258f19b28' and goal_wd_seit = '2026-12-09 08:18:20.432935+00';
