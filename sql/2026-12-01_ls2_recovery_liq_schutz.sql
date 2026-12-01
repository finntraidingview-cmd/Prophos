-- LS2 Liq-Schutz für Recovery-Trades ALLER Firmen (Finn 01.12.2026, diktiert: „ich würde auch dann hinzufügen, bei Recovery Trades, wo mal ganz gern mehr als
-- zwei, drei MNQs gekauft werden, dass bei denen es auch immer gemacht wird … Einfach bei Recovery Trades allgemein sowieso immer: Sobald ein Account …
-- weniger als 7.500 hat, dann Stop Loss. Bei Recovery Trades, wenn es mehr als 5 MNQ sind, dann immer. Ab 5 MNQ immer alles aufwärts, auch bei einem NQ
-- immer SL dann.“)
--
-- wd_farmer_regeln.sl_wuerfel.liq_schutz_recovery = { vor_liq: [200, 500], ohne_ab_plus: 7500, immer_ab_mnq: 5 }
--   EIN Eintrag für alle Firmen, eigener Schlüssel NEBEN liq_schutz (dessen Schlüssel sind Farmer-Firmen). app.py wd_sl_recovery_fuer_plan.
--   Fehlt der Eintrag → aus, alles wie vor LS2 (Recoverer/Ausgleich „kein Würfel“ = ohne SL).
--
-- SO IST DAS DIKTAT GELESEN — bitte korrigieren, wenn etwas anders gemeint war:
--   R1  Recovery-Trade = Winning-Day-Plan mit Marke wd_recoverer (Apex-Recoverer) oder wd_ausgleich (Tradeify-/Lucid-Ausgleich). Für JEDEN davon, JEDE Firma
--       (auch ohne liq_schutz-Eintrag), gilt der Liq-Schutz: SL = Abstand zur Liquidation − Zufall 200–500 $ (Balance landet im Verlustfall 200–500 $ über
--       dem Level). Wie bei LS1: Daten unklar / Balance älter als das jüngste Payout-Ereignis → kein Plan in diesem Lauf; Abstand zu klein für einen SL
--       ≥ 100 $ → heute kein Trade (Plan verbraucht). Live-Konten (accounts.echtgeld) sind ausgenommen (laufen wie bisher).
--   R2  SL, wenn  Balance ≤ Kontogröße + 7.500 $  („weniger als 7.500“ = wie LS1: erst MEHR als 7.500 $ Plus heißt ohne SL)
--       ODER der Trade 5 oder mehr MNQ hat („mehr als 5 MNQ … Ab 5 MNQ immer alles aufwärts“ = ab 5 einschließlich; 1 NQ = 10 MNQ → jeder NQ-Trade)
--       ODER das Konto schon einen Payout hatte bzw. die Payouts nicht lesbar sind (LS1-Regel bleibt).
--       Ohne SL bleibt nur: kein Payout UND mehr als 7.500 $ Plus UND weniger als 5 MNQ (heißt mit der Staffel RC3: 3 oder 4 MNQ, also TP unter 1.000 $).
--       Menge oder Symbol nicht erkennbar → SL (sichere Seite).
--   R3  Tradeify (hat schon den Eintrag liq_schutz.tradeify, gilt dort auch für Ausgleich-Trades): es ändert sich nur „ab 5 MNQ immer SL“ für Recovery-Trades.
--   R4  Normale Winning Days von Firmen ohne liq_schutz-Eintrag: unverändert (Zufalls-SL / fester SL).
--   Fester SL (sl_wuerfel.firmen, FTMO Futures 750–850 $) hat weiter Vorrang vor allem.
--   Tageslimit (Lucid 2.700 $, Topstep 3.000 $, Apex-Stufen, Konto-Limit dll_usd): der Abstand zählt bis zum NÄHEREN von Liquidation und Tageslimit ab
--       Tagesstart — der SL liegt also 200–500 $ VOR dem näheren Level, nie hinter dem Tageslimit (Lucid 150k: höchstens 2.500 $).
--   Topstep Express (Balance ab 0): eigene Rechnung (Liq = TopstepX-MLL bzw. Tageslimit + 100, Plus = die Balance selbst). Topstep hat heute keinen
--       Recovery-Weg — gebaut für den Tag, an dem ein Topstep-Plan die Marke trägt.
--   Einstellung nicht lesbar (Netz-Aussetzer direkt nach einem Neustart): Recovery-Trades bekommen in dem Lauf keinen Plan, statt still ohne SL zu laufen.
--
-- Beleg (nur gelesen, trade_plans 01.11.–01.12.2026): 19 Recovery-Trades — Apex-Recoverer 5 (2 × 4 MNQ, 3 × 7 MNQ), Lucid-Ausgleich 2 (7 MNQ, 1 NQ),
-- Tradeify-Ausgleich 12 (3/3/4/6/7/7 MNQ, 6 × 1 NQ) — alle 19 liefen OHNE SL; 4 endeten an/unter der Liquidation (Lucid 1 NQ, Tradeify 3 × 1 NQ).
--
-- ERST NACH dem Code einspielen (alter Code kennt den Schlüssel nicht; ein alter Tab schriebe beim Umstellen auf Recovery weiter „kein Würfel“).
-- Idempotent; ein von Hand geänderter Eintrag bleibt. Beide Schritte in EINER Transaktion.
--
-- Rückweg Schritt 1: update public.wd_farmer_regeln set sl_wuerfel = sl_wuerfel #- '{liq_schutz_recovery}' where id = 1;
-- Rückweg Schritt 2: nicht nötig — ohne den Eintrag rechnet der Nachwürfel-Takt die umgestellten Pläne wieder nach der alten Regel („Recoverer/Ausgleich —
--   kein Würfel“, bei Tradeify der Liq-Schutz der Firma); der alte Stand jedes Plans steht bis dahin unter mt5_baseline.wd_sl.vor_ls2.
begin;

-- ── Schritt 1: Regel eintragen ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
-- Nur wenn sl_wuerfel ein Objekt ist und noch kein liq_schutz_recovery-OBJEKT trägt (JSON-null oder etwas anderes als ein Objekt gilt als „fehlt“).
update public.wd_farmer_regeln
   set sl_wuerfel = jsonb_set(sl_wuerfel, '{liq_schutz_recovery}', '{"vor_liq": [200, 500], "ohne_ab_plus": 7500, "immer_ab_mnq": 5}'::jsonb, true),
       updated_at = now()
 where id = 1 and jsonb_typeof(sl_wuerfel) = 'object'
   and coalesce(jsonb_typeof(sl_wuerfel->'liq_schutz_recovery'), 'null') <> 'object';

-- ── Schritt 2: schon geplante Recovery-Trades auf die neue Regel umstellen ───────────────────────────────────────────────────────────────────────────────────
-- Recovery-Pläne, die VOR dem Einspielen angelegt wurden, tragen wd_sl „Recoverer — kein Würfel“ / „Ausgleich — kein Würfel“ (ohne SL) bzw. bei Tradeify den
-- Liq-Schutz-Entscheid ohne die Mengen-Regel. Ohne diesen Schritt starteten sie nach dem Einspielen gar nicht mehr (prophos.html wdSlFestPflicht sperrt einen
-- Recovery-Trade ohne SL, solange Railway ihn nicht als Recovery entschieden hat). Darum wie bei LS1: wd_sl zurück auf die Rückfall-Marke des Tabs (genau die
-- Form von prophos.html wdSlRueckfallMarke, Grund „Rückfall ohne Würfel“), master_sl leer → der Nachwürfel-Takt (app.py wd_sl_nach_tick, alle 45–75 s)
-- rechnet sie mit der neuen Regel (SL / ohne SL / „kein Trade“ = Plan verbraucht).
-- Dieselben Sicherheits-Bedingungen wie sql/2026-12-01_ls1_tradeify_liq_schutz.sql:
--   · status planned, nie geclaimt/gestartet/gesendet (start_um_gestartet_at, started_at, orbit_gesendet_at leer)
--   · Winning Day des Farmers (notes beginnt mit „Winning-Day-Farmer“ — andere fasst der Takt nicht an, sie blieben mit der Marke liegen)
--   · Recovery-Trade: Marke wd_recoverer oder wd_ausgleich (ein Apex-Altplan auf NQ OHNE Marke wird hier nicht umgestellt — den hält der Tab am Start auf)
--   · kein Live-Konto (echtgeld)
--   · Start noch mindestens 5 min entfernt (der Takt verlangt ≥ 120 s). Pläne, die näher dran sind, bleiben, wie sie sind: ohne SL hält sie der Tab am Start
--     auf (wdSlFestPflicht) — die dann von Hand löschen oder neu planen
--   · keine Hand-Werte (hand_werte_at leer), keine Sperr-Marke sl_lauf_at (ein Hand-/Fern-Start läuft womöglich gerade an — nie anfassen)
--   · NICHT umgestellt wird, was unter der neuen Regel schon gilt (wie prophos.html wdRcSlBleibt): die Rückfall-Marke selbst, ein Liq-Schutz-Entscheid FÜR
--     diesen Recovery-Trade (wd_sl.recovery) und ein Liq-Schutz-SL mit Betrag (Tradeify: der $-Abstand zur Liquidation hängt nicht an der Menge)
--     → zweimal einspielen ändert nichts mehr (idempotent), updated_at bleibt dann stehen
--   · nur, wenn der Eintrag aus Schritt 1 wirklich steht (sonst rechnete der Takt nach der alten Regel neu)
-- Der Trigger trade_plans_set_updated_at setzt updated_at; ein Takt-Lauf, der die Zeile vorher gelesen hat, scheitert an seinem updated_at-Guard.
-- Stand 01.12.2026 ~09:30 UTC (nur gelesen): 0 solche Pläne (geplant waren 3 Winning Days, alle normale Tradeify-WDs mit Liq-Schutz-SL).
update public.trade_plans p
   set mt5_baseline = jsonb_set(coalesce(p.mt5_baseline, '{}'::jsonb), '{wd_sl}',
                                jsonb_build_object('ohne', true, 'stufe', null, 'pct', null, 'usd', null, 'puffer', null, 'balance', null, 'liq_balance', null,
                                                   'regel', 'sl_wuerfel', 'grund', 'Rückfall ohne Würfel',
                                                   'quelle', 'ls2_umstellung', 'vor_ls2', coalesce(p.mt5_baseline->'wd_sl', 'null'::jsonb)), true),
       master_sl = null
  from public.accounts a
 where a.id = p.master_account_id
   and p.status = 'planned' and p.winning_day is true
   and p.start_um_gestartet_at is null and p.started_at is null and p.orbit_gesendet_at is null
   and p.hand_werte_at is null
   and (p.mt5_baseline->>'sl_lauf_at') is null
   and p.notes like 'Winning-Day-Farmer%'
   and p.start_um >= now() + interval '5 minutes'
   and a.echtgeld is not true
   and jsonb_typeof(p.mt5_baseline) = 'object'
   and ((p.mt5_baseline->>'wd_recoverer') = 'true' or (p.mt5_baseline->>'wd_ausgleich') = 'true')
   and coalesce(p.mt5_baseline->'wd_sl'->>'grund', '') <> 'Rückfall ohne Würfel'
   and not (coalesce(p.mt5_baseline->'wd_sl'->>'regel', '') = 'liq_schutz'
            and ((p.mt5_baseline->'wd_sl'->>'recovery') = 'true'
                 or ((p.mt5_baseline->'wd_sl'->>'ohne') = 'false' and p.master_sl > 0)))
   and exists (select 1 from public.wd_farmer_regeln r where r.id = 1 and jsonb_typeof(r.sl_wuerfel->'liq_schutz_recovery') = 'object');

commit;

-- Kontrolle:
--   select sl_wuerfel->'liq_schutz_recovery' from public.wd_farmer_regeln where id = 1;
--   select p.id, p.master_name, p.master_symbol, p.master_contracts, p.start_um, p.master_sl, p.mt5_baseline->'wd_sl'->>'regel' regel,
--          p.mt5_baseline->'wd_sl'->>'grund' grund
--     from public.trade_plans p
--    where p.status = 'planned' and p.winning_day is true and p.start_um_gestartet_at is null
--      and ((p.mt5_baseline->>'wd_recoverer') = 'true' or (p.mt5_baseline->>'wd_ausgleich') = 'true')
--    order by p.start_um;
--   → nach ein bis zwei Minuten: regel = liq_schutz, grund nennt „Recovery …“. Bleibt „Rückfall ohne Würfel“ stehen: Railway-Log „[wd-sl-nach]“ bzw.
--     wd_sl_nach_tick → uebersprungen ansehen (z. B. „Balance vor dem letzten Payout gelesen“ — der Balance-Takt liest dann von selbst nach).
