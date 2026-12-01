-- AU1 (Finn 02.12.2026: „Ja, leg du selber an, wie du denkst, du hast ja alle Parameter.“) — Challenge-Planer für Audacity Capital einschalten.
-- NICHT selbst eingespielt: erst Prüfer (Werte), dann Master.
--
-- Befund NL2: Finn · Audacity Capital 100k …5489 · HT (accounts 5860f927-4783-4a15-8548-68f2dc180e4d, phase1, Server AudaCityGlobal-Live, MT5)
-- wird mit „keine Regel für diese Firma“ ausgelassen. Ursache: Die Regel steht schon in auto_plan_regeln (id 1, regeln.firmen, namen
-- ["audacitycapital","audacity"]), aber mit "planen": false → app.py 34481/35409 behandeln planen=false als „keine Regel“ (nur Kernwerte für
-- Kontowert/Vorrat, wie früher Topstep/FTMO). Alles andere ist schon da:
--   · Symbol/Punktwert: firm_specs „Audacity Capital“ = TECH100, 10 $ je Punkt und Lot, Einheit Lots (bei Finn + Pascal und allen anderen HT-IDs).
--     Beleg aus dem Probe-Trade 90648b27 (25.11., Hand-Plan): 0,5 Lot, TP 500 $ = 100 Punkte (25.885,1 → 25.985,1) → 10 $/Pkt/Lot.
--   · Weg: route mt5v2 (Echo), in AP_CFD_ROUTEN; Hedge über das Echo-Hedge-Konto der ID (user_settings echo_hedge_account gesetzt) — Gruppe HT:
--     CFD-Challenges über Echo MIT Hedge. Der Probe-Trade lief genau so (Fusion Echo Slave, 200 € auf 15.000 $ DD → Faktor 0,1462).
--   · Keine Sperre: vorrat_matrix hat für Finn + Pascal keine Audacity-Zeile (= aktiv). Firma nicht in AP_STILL_FIRMEN. Konto auto_planer = true.
--
-- Kernwerte (bestehender Eintrag, Herleitung):
--   · Ziel phase1 10 % / phase2 5 % (ziel_pct): Audacity-Standard für 2-Phasen-Challenges, wie FTMO-Eintrag (10/5). ⚠ Eigenangabe der Firma, im Repo
--     keine firm_rules.json-Zeile zu Audacity — Prüfer/Finn bitte bestätigen.
--   · Max DD: Konto trägt max_drawdown 15.000 $ (15 %) und max_daily_drawdown 7.500 $ (7,5 %) — von Finn/Pascal bei der Anlage eingetragen (25.11.).
--     phase1 im Eintrag passt schon dazu (boden_pct 15, daily_pct 7,5). Die Werte OBEN (dd_pct 10, daily_pct 5) waren Platzhalter aus dem FTMO-Muster
--     und widersprechen dem Konto → hier auf 15 / 7,5 (Quelle: das Konto). phase2 (boden_pct 10) bleibt unverändert: ⚠ ob Phase 2 bei Audacity auch
--     15 % hat, ist nicht belegt — erst ändern, wenn Finn es sagt (kein Phase-2-Konto vorhanden).
--   · TP 4.500–7.200 $ (phase1) / 3.150–4.050 $ (phase2): wie FTMO 100k (gleiches Ziel 10.000 $ bzw. 5.000 $ → 45–72 % bzw. 63–81 % des Ziels je Trade).
--   · SL 2.070–2.475 $: wie FTMO 100k (dort 20,7–24,75 % von 10 % DD). Bei 15 % DD (Luft 15.000 $, Tageslimit 7.500 $) ist das die vorsichtige Seite.
--   · Menge 2–3 Lots TECH100 (menge_schritt 0,1): = FTMO 25–35 Lots NAS100 (1 $/Pkt) umgerechnet auf 10 $/Pkt (÷10 → 2,5–3,5, abgerundet 2–3).
--     Abstand in Punkten bei 2–3 Lots: TP 150–360 Pkt, SL 69–124 Pkt — wie FTMO (TP 129–288, SL 59–99 Pkt).
--   · puffer 25–50 $: wie alle CFD-Nachbarn.
-- Trockenrechnung (ohne Einspielen, Stand Balance 100.543,50, Lesung 25.11.): Rest zum Ziel 10.000 − 543,50 = 9.456,50 $ → Plan phase1:
--   TECH100, 2–3 Lots, TP 4.500–7.200 $, SL 2.070–2.475 $, Boden statisch 85.000 $, Tageslimit 7.500 $, Echo mt5v2 mit Fusion-Hedge
--   (Hedge-Satz wie der Probe-Trade über echo_hedge). Danach ein zweiter Trade mit dem Rest, falls TP < Rest.
--
-- Idempotent: setzt nur die drei Felder im Eintrag mit namen @> ["audacitycapital"]; zweimal laufen = gleiches Ergebnis.
-- Rückweg: planen=false, dd_pct=10, daily_pct=5 (alte Werte).

update public.auto_plan_regeln r
   set regeln = jsonb_set(r.regeln, '{firmen}', (
         select jsonb_agg(case when e->'namen' @> '["audacitycapital"]'::jsonb
                               then e || jsonb_build_object('planen', true, 'dd_pct', 15, 'daily_pct', 7.5)
                               else e end order by i)
           from jsonb_array_elements(r.regeln->'firmen') with ordinality x(e, i))),
       updated_at = now()
 where r.id = 1
   and exists (select 1 from jsonb_array_elements(r.regeln->'firmen') e
                where e->'namen' @> '["audacitycapital"]'::jsonb
                  and ((e->>'planen')::boolean is distinct from true or (e->>'dd_pct')::numeric is distinct from 15
                       or (e->>'daily_pct')::numeric is distinct from 7.5));

-- Beleg danach:
-- select e->'planen', e->'dd_pct', e->'daily_pct', e->'phasen'->'phase1' from auto_plan_regeln, jsonb_array_elements(regeln->'firmen') e
--  where id = 1 and e->'namen' @> '["audacitycapital"]';
