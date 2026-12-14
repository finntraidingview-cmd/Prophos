-- Topstep-Challenges nachplanen (Finn 14.12.2026: „Ja, nachplanen“). 7 Pläne hingen an „Orbit Prio 2: wartet auf Hedge, weil Balance des Kontos
-- nicht lesbar“ (frische Konten ohne Lesung; Ursache seit .2494 / 11:44 Dubai behoben: der Hedge nimmt den Startwert). Ihre Startzeiten lagen davor
-- (04:47–11:10 Dubai), der Hedge-Takt sieht nur Starts im Fenster → sie wären heute nicht mehr gestartet.
-- Neue Zeiten heute (Dubai), gestreut: ≥ 5 min zu anderen Starts derselben ID, Gegenrichtung je ID × Topstep ≥ 60 min, je ID nacheinander
-- (Nova: höchstens ein Trade je ID gleichzeitig, DB-Riegel). Alte Hedge-Marke „ohne“ + Vorschau-Fehler raus, damit der Takt frisch rechnet.
-- Guard: nur geplant, nie geclaimt. Kein Rückweg nötig (alte Startzeiten waren verstrichen).
update public.trade_plans p
   set start_um = v.neu::timestamptz,
       mt5_baseline = (coalesce(p.mt5_baseline, '{}'::jsonb) - 'apex_hedge' - 'hedge_vorschau' - 'start_fehler'),
       notes = regexp_replace(coalesce(p.notes, ''), E'\\n?Orbit Prio 2: wartet auf Hedge, weil[^\\n]*', '', 'g'),
       updated_at = now()
  from (values
    ('13c6aae7-c740-4cb1-b2dc-927f627e4d89', '2026-12-14 09:41:17+00'),  -- Marc · Topstep …7223 buy   13:41
    ('bbb3db0d-a3ae-4b9d-a59d-e827f9dbf434', '2026-12-14 09:47:42+00'),  -- Julian Tihar · …1094 buy   13:47
    ('ae45ed99-33b2-46fa-b7d5-f6f0f1e328e9', '2026-12-14 10:07:33+00'),  -- Amir · …3780 sell           14:07
    ('7c8ad504-883e-427b-87c4-f76cf679025e', '2026-12-14 10:51:08+00'),  -- Marco · …8926 buy           14:51 (≥ 60 min nach sell …7626 13:33)
    ('c2d56bad-626c-4fc2-84db-b7589da04964', '2026-12-14 11:22:51+00'),  -- Marc · …8544 buy            15:22
    ('c2cfc016-9533-4708-859e-a9733ac74dae', '2026-12-14 11:48:26+00'),  -- Julian Tihar · …7880 buy    15:48
    ('24d4c1d2-f2e6-4a3c-ab8f-30f7441579f1', '2026-12-14 13:31:44+00')   -- Marc · …4650 sell           17:31
  ) as v(id, neu)
 where p.id = v.id::uuid and p.status = 'planned' and p.start_um_gestartet_at is null and p.started_at is null;
