-- INA · FundedNext Futures 50k FNFTCHINAZEEB57721 · Challenge — HÄNGENDER TRADE ALS GEBLOWT ABSCHLIESSEN (Finn 10.12.2026: „Ja, als geblowt").
--
-- Anlass: Plan 03f2460e (Short 1 NQ, Start 09.12. 18:34 Dubai) stand seit über 27 h auf „open". Sieben Minuten nach dem Start erkannte der
-- PC-Tab eine Liquidation (demo_liq 26.839, Lesung 50.451,39 $ statt 50.909,26 $), verwarf sie aber wieder (final_verworfen → wieder_offen).
-- Seit 10.12. 19:12 Dubai meldet Puls bei jeder Endlesung „konto_weg: Konto …7721 bei Tradovate nicht mehr vorhanden". Der offene Short
-- sperrte über den Richtungsschutz [eine Richtung je ID] jeden Long auf Inas ID — u. a. Tradeify 150k …2600695 (10.12., nach 10 Versuchen aufgegeben).
--
-- Was die Datei tut (wie der normale Weg kontoWegFolge → 'blown' + Abhaken, Vorbild Plan 9ab4858f vom 10.12., Julian Tihar …38646):
--   1. Plan → completed, blown, master_pl = −Risiko (1.500 $), Ende = Zeit der verworfenen Liquidation; final = die verworfene Lesung + konto_weg.
--   2. Konto ins Archiv (user_settings 'archive', Grund blown) — nur wenn dort noch kein Eintrag steht.
--   3. Geplante, nie gestartete Pläne dieses Kontos weg (wie archivPlaeneEntfernen); Spur in trade_plans_geloescht.
-- Keine Finanz-Buchung: Challenge ohne Hedge, es gibt nichts zu buchen.
--
-- Rückbau: Plan wieder status 'open', blown false, master_pl/ended_at/completed_at null, mt5_baseline #- '{final}';
--          im Archiv den Schlüssel 123abb99-67d1-4910-9a0b-6b4a83294b66 entfernen.

update public.trade_plans p
   set status = 'completed', blown = true, master_pl = -1500,
       ended_at = '2026-12-09T14:37:00+00:00', completed_at = now(),
       mt5_baseline = jsonb_set(p.mt5_baseline, '{final}',
           coalesce(p.mt5_baseline->'final_verworfen', '{}'::jsonb)
           || jsonb_build_object('konto_weg', true, 'konto_weg_at', '2026-12-10T15:12:00+00:00', 'konto_weg_urteil', 'blown',
                                 'von_hand', 'Finn 10.12.2026 — hängender Plan, per SQL als geblowt abgeschlossen'))
 where p.id = '03f2460e-ee79-43a0-af83-2b6a01ef5a78' and p.status = 'open';

update public.user_settings s
   set value = jsonb_set(s.value, '{123abb99-67d1-4910-9a0b-6b4a83294b66}',
                         jsonb_build_object('archived', true, 'reason', 'blown', 'at', to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"'))),
       updated_at = now()
 where s.key = 'archive' and s.user_id = 'd1f5bcae-2129-49a4-8415-915ab6474a64'
   and jsonb_typeof(s.value) = 'object' and not (s.value ? '123abb99-67d1-4910-9a0b-6b4a83294b66');

delete from public.trade_plans
 where master_account_id = '123abb99-67d1-4910-9a0b-6b4a83294b66' and status = 'planned'
   and started_at is null and start_um_gestartet_at is null and orbit_gesendet_at is null;
