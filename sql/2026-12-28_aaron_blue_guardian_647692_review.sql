-- Aaron · Blue Guardian 100k …647692 (Phase 2, id f8fa8cfa-0e1b-4b34-9f0f-5359c0700029) nach „Bestanden → Review"
-- (Finn 28.12.2026: „der ist schon gepasst … mach den zu Review, dass ich da den Nachfolger anlegen kann").
-- Befund: Ziel 105.000 $ seit 15.12. erreicht (105.070,72 $, ziel_erreicht_at gesetzt), Konto seit 18.12. deaktiviert.
-- Es hing aber in „Tage sammeln": Blue Guardian zählt 3 Gewinntage mit je ≥ 500 $, bei uns standen 2 von 3
-- (11.12. +3.056,60 · 15.12. +1.647,80; der 14.12. mit +366,32 zählt nicht). Deaktiviert plant niemand mehr einen Mini-Trade.
-- Blue Guardian hat die Phase laut Finn bestanden → ein Tag von Hand gutgeschrieben (goal_done_offset, zählt in ap_tage_ist und
-- zielFortschritt mit) → 3/3 → Status „Review" mit Nachfolger-Knopf. Ziel-Regel des Kontos sonst unverändert, nichts archiviert.
-- Rückbau: update public.accounts set goal_done_offset = 0 where id = 'f8fa8cfa-0e1b-4b34-9f0f-5359c0700029';
update public.accounts
   set goal_done_offset = 1, updated_at = now()
 where id = 'f8fa8cfa-0e1b-4b34-9f0f-5359c0700029'
   and coalesce(goal_done_offset, 0) = 0;
