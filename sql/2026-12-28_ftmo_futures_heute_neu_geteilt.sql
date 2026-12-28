-- 28.12.2026 (Finn: „kannst du die heutigen Pläne einfach neu planen und dann sehen wir ja, ob's geht“): die heute noch nicht gestarteten
-- FTMO-Futures-Challenges (HT, mit Tagesbild) bekommen die Trades-pro-Tag-Teilung nach dem neuen Stand a023b392 (MNQ-Tage werden geteilt).
-- Gerechnet mit der echten tt_planer_haken (Regel + tagesteilung.je_firma.ftmofutures 15/40/28/17 aus der DB, fester Seed). Tagesbild, Startzeit und
-- Richtung bleiben. …7868 (TP 151 $ unter dem Mindest-TP 200 $) und …1599 (Würfel: ein Trade) bleiben ein Trade und stehen deshalb nicht hier.
-- Jede Zeile greift nur, solange der Plan noch geplant und nicht gestartet ist.

-- …1474: vorher 1 NQH7 · TP 1215 · SL 580 → Tag 1/2 neben
update trade_plans set master_contracts = 2, master_tp = 45.18, master_sl = 40.0, master_risk = 40.0, master_symbol = 'MNQH7', konto_typ = 'challenge',
       notes = 'Auto-Planer · Tag 1/2 · Neben 29 % · 2 Lot · 11.29 Pkt (Tag: 29 % · Haupt 71 %. Ziel +1.215 $) · Etappe · Tagesbild Ziel 82 % · 1 NQ (60,75 Pkt) · SL 580 $ · frei: tp/menge · Rest 2.346 $ bis Ziel · Balance 50.654 (TV)',
       mt5_baseline = (coalesce(mt5_baseline, '{}'::jsonb) - 'zs_wurf') || jsonb_build_object('kette', '{"nr": 1, "von": 2, "rolle": "neben", "plan": {"n": 2, "haupt_an": 2, "anteile": [0.2862, 0.7138]}, "tagesziel": 1215, "haupt_menge": 1, "tp_pkt": 11.29, "sl_pkt": 10.0, "lots_roh": 0.1723, "lots_bezug": "tagesziel", "tp_teiler": 3.839, "lots_streu": 0.602, "lots_gedeckelt": false, "tag": "2026-12-28", "zs_wurf": {"p": 0.0865, "zug": 0.9391, "treffer": false}}'::jsonb), updated_at = now()
 where id = '927f4334-4d27-4c9b-b560-77244473ab12' and status = 'planned' and started_at is null and start_um_gestartet_at is null and orbit_gesendet_at is null
   and hand_werte_at is null and not (coalesce(mt5_baseline, '{}'::jsonb) ? 'kette');

-- …5511: vorher 7 MNQH7 · TP 733 · SL 707 → Tag 1/2 haupt
update trade_plans set master_contracts = 7, master_tp = 417, master_sl = 707, master_risk = 707, master_symbol = 'MNQH7', konto_typ = 'challenge',
       notes = 'Auto-Planer · Tag 1/2 · Haupt 57 % (Tag: Haupt 57 % · 43 %. Ziel +733 $) · Etappe · Tagesbild Ziel 49 % · 7 MNQ (52,36 Pkt) · SL 707 $ · frei: tp · Rest 4.893 $ bis Ziel · Balance 48.107 (TV)',
       mt5_baseline = (coalesce(mt5_baseline, '{}'::jsonb) - 'zs_wurf') || jsonb_build_object('kette', '{"nr": 1, "von": 2, "rolle": "haupt", "plan": {"n": 2, "haupt_an": 1, "anteile": [0.5687, 0.4312]}, "tagesziel": 733, "haupt_menge": 0.7, "tagesbild": {"menge": 7, "symbol": "MNQ", "sl": 707}, "tag": "2026-12-28", "zs_wurf": {"p": 0.0845, "zug": 0.8344, "treffer": false}}'::jsonb), updated_at = now()
 where id = 'a6485a5f-0ecc-43e3-9e4e-e11449d8bfc6' and status = 'planned' and started_at is null and start_um_gestartet_at is null and orbit_gesendet_at is null
   and hand_werte_at is null and not (coalesce(mt5_baseline, '{}'::jsonb) ? 'kette');

-- …0829: vorher 7 MNQH7 · TP 1439 · SL 147 → Tag 1/2 haupt
update trade_plans set master_contracts = 7, master_tp = 1052, master_sl = 147, master_risk = 147, master_symbol = 'MNQH7', konto_typ = 'challenge',
       notes = 'Auto-Planer · Tag 1/2 · Haupt 73 % (Tag: Haupt 73 % · 27 %. Ziel +1.439 $) · Etappe · Tagesbild Ziel 97 % · 7 MNQ (102,79 Pkt) · SL 147 $ · frei: sl · Rest 3.155 $ bis Ziel · Balance 49.845 (TV)',
       mt5_baseline = (coalesce(mt5_baseline, '{}'::jsonb) - 'zs_wurf') || jsonb_build_object('kette', '{"nr": 1, "von": 2, "rolle": "haupt", "plan": {"n": 2, "haupt_an": 1, "anteile": [0.7308, 0.2692]}, "tagesziel": 1439, "haupt_menge": 0.7, "tagesbild": {"menge": 7, "symbol": "MNQ", "sl": 147}, "tag": "2026-12-28", "zs_wurf": {"p": 0.0577, "zug": 0.1596, "treffer": false}}'::jsonb), updated_at = now()
 where id = '56aeb15a-05f1-4298-b463-c06255653578' and status = 'planned' and started_at is null and start_um_gestartet_at is null and orbit_gesendet_at is null
   and hand_werte_at is null and not (coalesce(mt5_baseline, '{}'::jsonb) ? 'kette');
