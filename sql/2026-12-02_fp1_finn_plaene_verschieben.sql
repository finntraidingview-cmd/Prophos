-- FP1 · ID „Finn + Pascal“ (48f272b4, PC pc-2zc2we): heutige, noch nicht gestartete Pläne nach hinten — freies Fenster für die Probe des KI-Helfers.
-- Finn 02.12.2026: „Dann pausier Finns Trades, verschiebt sich … das passt.“
-- Stand der Abfrage 13:25 Dubai. Die offenen Trades (Audacity, Tradeify WD, Lucid …0006, Goat …3687, MFFU …4010/…4012) und der Überprüfen-Plan
-- FTMO …3859 werden NICHT angefasst.
--
-- Neue Zeiten (Dubai, UTC + 4):
--   Lucid 150k …0007 Sell   13:37:27 → 17:31:27
--   Goat 100k …3753 Buy     14:57:00 → 17:44:13   (CFD-Fenster bis 18:00; der Fusion-Hedge öffnet ~20 min vorher, also ab ~17:24)
--   Lucid 150k …0003 Sell   15:43:00 → 18:23:08   (52 min nach dem ersten Lucid, gleiche Richtung)
--   MFFU 150k …4011 Buy     16:04:00 → 18:47:41
--   FTMO Fut. 50k …8055 Sell 19:04 bleibt (liegt schon hinter dem Fenster)
-- Abstände zwischen allen Starts ≥ 12 min. Jede Firma hat höchstens einen Plan je Richtung, und die zwei Lucid-Pläne haben dieselbe Richtung.
-- Gegenrichtung zu den offenen Trades (Lucid Buy, Goat Sell, MFFU Sell): die Starts liegen ≥ 4 h später. Ist ein Gegen-Trade dann noch offen,
-- hält der DB-Riegel wie immer.
-- Futures-Fenster bis 20:00 / Auto-Close vor 01:10 Dubai: alle Starts passen, keiner muss abgesagt werden.
-- Nicht absagen, nur verschieben: der Nachplan-Takt (_ap_nachplan_rechnen) plant nur Konten OHNE Plan am Tag (Status planned/open/review/completed
-- zählen). Ein verschobener Plan bleibt „planned“ — der Takt legt also nichts neu an und zieht nichts vor. _ap_nachholen greift nur bei
-- verpassten Starts (Startzeit in der Vergangenheit). Ein Pausen-Schalter ist deshalb nicht nötig.
--
-- Guards: nur status planned, ungeclaimt, nicht gestartet, ohne Orbit-Versand, und nur solange start_um noch die alte Zeit hat
-- → idempotent; ein zweiter Lauf ändert nichts. Ist ein Plan beim Einspielen schon geclaimt (z. B. 13:37), bleibt er unangetastet.
--
-- Rückweg (je Zeile die alte Zeit):
--   update public.trade_plans set start_um = '2026-12-02 09:37:27.6+00' where id = '567a42c8-807c-4ef3-8d58-10e3fdac4187' and status = 'planned' and start_um_gestartet_at is null;
--   update public.trade_plans set start_um = '2026-12-02 10:57:00+00'   where id = 'ae74d452-e789-49a9-bd93-bab60d944f11' and status = 'planned' and start_um_gestartet_at is null;
--   update public.trade_plans set start_um = '2026-12-02 11:43:00+00'   where id = 'cef40f75-5a20-4912-8f88-45acbadadc14' and status = 'planned' and start_um_gestartet_at is null;
--   update public.trade_plans set start_um = '2026-12-02 12:04:00+00'   where id = 'f2e108f4-798a-483f-900e-3549e5de522a' and status = 'planned' and start_um_gestartet_at is null;

update public.trade_plans p
   set start_um = v.neu, updated_at = now()
  from (values
    ('567a42c8-807c-4ef3-8d58-10e3fdac4187'::uuid, '2026-12-02 09:37:27.6+00'::timestamptz, '2026-12-02 13:31:27+00'::timestamptz),
    ('ae74d452-e789-49a9-bd93-bab60d944f11'::uuid, '2026-12-02 10:57:00+00'::timestamptz,   '2026-12-02 13:44:13+00'::timestamptz),
    ('cef40f75-5a20-4912-8f88-45acbadadc14'::uuid, '2026-12-02 11:43:00+00'::timestamptz,   '2026-12-02 14:23:08+00'::timestamptz),
    ('f2e108f4-798a-483f-900e-3549e5de522a'::uuid, '2026-12-02 12:04:00+00'::timestamptz,   '2026-12-02 14:47:41+00'::timestamptz)
  ) as v(id, alt, neu)
 where p.id = v.id
   and p.user_id::text like '48f272b4%'
   and p.status = 'planned'
   and p.start_um = v.alt
   and p.start_um_gestartet_at is null
   and p.started_at is null
   and p.orbit_gesendet_at is null;

-- Kontrolle (erwartet: die 4 Pläne mit den neuen Zeiten, FTMO 19:04 unverändert, kein weiterer planned-Start der ID zwischen jetzt und 17:31 Dubai):
-- select left(id::text,8) id, master_firm, master_name, richtung, status, to_char(start_um at time zone 'Asia/Dubai','HH24:MI:SS') dubai, start_um_gestartet_at
--   from public.trade_plans where user_id::text like '48f272b4%' and status = 'planned' and start_um::date = '2026-12-02' order by start_um;
