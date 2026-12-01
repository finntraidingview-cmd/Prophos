-- LS1 Liq-Schutz für Tradeify-Winning-Days (Finn 01.12.2026: „bei Tradeify einbauen, dass Funded Accounts nicht mehr geblowt werden können“ — im Live-Programm
-- wird jedes Konto, das schon einen Payout hatte, zu einem eigenen Live-Konto; „ein Account, der mehr als 7,5k hat, nimmt keinen Stop Loss … aber wenn ein Account
-- schon einen Payout hatte, dann immer ein Stop Loss … 7,5k oder weniger: Stop Loss so, dass er sich [200 bis 500 $ vor Blow] einpendelt … auf allen
-- Winning-Day-Konten“).
--
-- wd_farmer_regeln.sl_wuerfel.liq_schutz.tradeify = { vor_liq: [200, 500], ohne_ab_plus: 7500 }   (app.py wd_sl_schutz, Schlüssel wie fdp_wd_schluessel)
--   · Konto mit ≥ 1 Payout                      → immer SL
--   · ohne Payout und Plus über Kontogröße > 7.500 $ → ohne SL
--   · sonst                                      → SL
--   SL = Abstand zur Liquidation (Tradeify WD: Kontogröße + 100 $, liq_regeln id 7) − Zufall 200–500 $ → Balance landet im Verlustfall 200–500 $ über der Liq.
-- Ersetzt für Tradeify den Zufalls-SL (50 % ohne SL) und gilt auch für Tradeify-Ausgleich-WDs. Tradeify CFD ist nicht betroffen (Schlüssel „sonst“),
-- Tradeify Live (accounts.echtgeld, Elite Live) auch nicht (app.py wd_sl_schutz_konto).
-- ERST NACH dem Code einspielen (alter Code kennt den Schlüssel nicht und würfelt weiter). Idempotent; ein von Hand geänderter Eintrag bleibt.
-- Beide Schritte in EINER Transaktion: entweder Regel + Umstellung der schon geplanten Pläne oder nichts.
--
-- Rückweg Schritt 1: update public.wd_farmer_regeln set sl_wuerfel = sl_wuerfel #- '{liq_schutz,tradeify}' where id = 1;
-- Rückweg Schritt 2: nicht nötig — ohne den Eintrag würfelt der Nachwürfel-Takt die umgestellten Pläne wieder nach der alten Regel (Zufalls-SL); der alte
--   Stand jedes Plans steht bis dahin unter mt5_baseline.wd_sl.vor_ls1.
begin;

-- ── Schritt 1: Regel eintragen ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
-- LS1b (Prüfer, 01.12.2026): auch robust, wenn sl_wuerfel.liq_schutz JSON-null (oder sonst kein Objekt) ist — coalesce fängt nur SQL-NULL, und
-- 'null'::jsonb || '{…}' ergäbe ein Array. Kein Objekt → wie leer. Ein vorhandener tradeify-Eintrag (auch von Hand geändert) bleibt.
update public.wd_farmer_regeln
   set sl_wuerfel = jsonb_set(sl_wuerfel, '{liq_schutz}',
                              (case when jsonb_typeof(sl_wuerfel->'liq_schutz') = 'object' then sl_wuerfel->'liq_schutz' else '{}'::jsonb end)
                              || '{"tradeify": {"vor_liq": [200, 500], "ohne_ab_plus": 7500}}'::jsonb, true),
       updated_at = now()
 where id = 1 and jsonb_typeof(sl_wuerfel) = 'object'
   and not ((case when jsonb_typeof(sl_wuerfel->'liq_schutz') = 'object' then sl_wuerfel->'liq_schutz' else '{}'::jsonb end) ? 'tradeify');

-- ── Schritt 2: schon geplante Tradeify-Winning-Days auf die neue Regel umstellen (LS1b, Prüfer 01.12.2026) ───────────────────────────────────────────────────
-- Pläne, die VOR dem Einspielen angelegt wurden, tragen noch den Zufalls-SL der alten Regel (gewürfelter SL oder „gewürfelt: ohne SL“). Ohne diesen Schritt
-- starteten die mit SL nach der alten Regel und die ohne SL gar nicht mehr (prophos.html wdSlFestPflicht sperrt bei Liq-Schutz-Firmen jeden WD ohne
-- Railway-Entscheid). Darum: wd_sl zurück auf die Rückfall-Marke des Tabs (genau die Form von prophos.html wdSlwRueckfall, Grund „Rückfall ohne Würfel“) und
-- master_sl leer → der Nachwürfel-Takt (app.py wd_sl_nach_tick, alle 45–75 s) rechnet sie mit der neuen Regel neu (SL / ohne SL / „kein Trade“ = Plan verbraucht).
-- Getroffen wird nur, was der Takt danach auch findet (wd_sl_nach_kandidat) und was sicher nicht gerade startet:
--   · status planned, nie geclaimt/gestartet/gesendet (start_um_gestartet_at, started_at, orbit_gesendet_at leer)
--   · Winning Day des Farmers (notes beginnt mit „Winning-Day-Farmer“ — andere fasst der Takt nicht an, sie blieben mit der Marke liegen)
--   · Konto: Firma Tradeify (nicht Tradeify CFD), kein Tradeify Live (echtgeld)
--   · Start noch mindestens 5 min entfernt (der Takt verlangt ≥ 120 s; 5 min Polster gegen einen Start, der gerade anläuft). Pläne, die näher dran sind,
--     bleiben, wie sie sind: mit gewürfeltem SL starten sie mit diesem (der liegt bei höchstens 40 % des Puffers, also vor der Liquidation), ohne SL hält sie
--     der Tab am Start auf (wdSlFestPflicht) — die dann von Hand löschen oder neu planen
--   · keine Hand-Werte (hand_werte_at leer) — von Hand gesetzte Pläne bleiben; ohne SL hält auch sie der Tab am Start auf
--   · wd_sl ist noch nicht Liq-Schutz und noch nicht die Marke → zweimal einspielen ändert nichts mehr (idempotent), updated_at bleibt dann stehen
--   · nur, wenn der Eintrag aus Schritt 1 wirklich steht (sonst würfelte der Takt nach der alten Regel neu)
-- Der Trigger trade_plans_set_updated_at setzt updated_at; ein Takt-Lauf, der die Zeile vorher gelesen hat, scheitert an seinem updated_at-Guard.
-- Stand 01.12.2026 (nur gelesen): 7 solche Pläne, alle Winning-Day-Farmer, 3 mit gewürfeltem SL, 4 „gewürfelt: ohne SL“, keiner mit Hand-Werten.
update public.trade_plans p
   set mt5_baseline = jsonb_set(coalesce(p.mt5_baseline, '{}'::jsonb), '{wd_sl}',
                                jsonb_build_object('ohne', true, 'stufe', null, 'pct', null, 'usd', null, 'puffer', null, 'balance', null, 'liq_balance', null,
                                                   'regel', 'sl_wuerfel', 'grund', 'Rückfall ohne Würfel',
                                                   'quelle', 'ls1_umstellung', 'vor_ls1', coalesce(p.mt5_baseline->'wd_sl', 'null'::jsonb)), true),
       master_sl = null
  from public.accounts a
 where a.id = p.master_account_id
   and p.status = 'planned' and p.winning_day is true
   and p.start_um_gestartet_at is null and p.started_at is null and p.orbit_gesendet_at is null
   and p.hand_werte_at is null
   -- LS1c (2. Prüfer, 01.12.2026): ein Hand-/Fern-Start ohne Claim schreibt vor dem Senden die Sperr-Marke sl_lauf_at (wdSlStartSperre) — so ein Plan läuft
   -- womöglich gerade an (Order mit dem alten SL unterwegs), nie anfassen. Eine ältere Marke (abgebrochener Start) bleibt ebenfalls stehen: von Hand klären.
   and (p.mt5_baseline->>'sl_lauf_at') is null
   and p.notes like 'Winning-Day-Farmer%'
   and p.start_um >= now() + interval '5 minutes'
   and a.firm ilike '%tradeify%' and a.firm not ilike '%cfd%' and a.echtgeld is not true
   and (p.mt5_baseline is null or jsonb_typeof(p.mt5_baseline) = 'object')
   and coalesce(p.mt5_baseline->'wd_sl'->>'regel', '') <> 'liq_schutz'
   and coalesce(p.mt5_baseline->'wd_sl'->>'grund', '') <> 'Rückfall ohne Würfel'
   and exists (select 1 from public.wd_farmer_regeln r where r.id = 1 and jsonb_typeof(r.sl_wuerfel->'liq_schutz'->'tradeify') = 'object');

commit;

-- Kontrolle:
--   select sl_wuerfel->'liq_schutz' from public.wd_farmer_regeln where id = 1;
--   select p.id, p.master_name, p.start_um, p.master_sl, p.mt5_baseline->'wd_sl'->>'regel' regel, p.mt5_baseline->'wd_sl'->>'grund' grund
--     from public.trade_plans p join public.accounts a on a.id = p.master_account_id
--    where p.status = 'planned' and p.winning_day is true and p.start_um_gestartet_at is null and a.firm ilike '%tradeify%' and a.firm not ilike '%cfd%'
--    order by p.start_um;
--   → nach ein bis zwei Minuten: regel = liq_schutz (Takt hat gerechnet). Bleibt „Rückfall ohne Würfel“ stehen: Railway-Log „[wd-sl-nach]“ bzw.
--     wd_sl_nach_tick → uebersprungen ansehen (z. B. „Balance vor dem letzten Payout gelesen“ — der Balance-Takt liest dann von selbst nach).
