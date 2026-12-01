-- AU1 / AU1b (Finn 02.12.2026: „Ja, leg du selber an, wie du denkst, du hast ja alle Parameter.“) — Challenge-Planer für Audacity Capital einschalten.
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
-- AU1b (Prüfer-Stopp zu bd59065f): NUR planen → true. dd_pct/daily_pct bleiben 10/5. Grund: _ap_boden (app.py ~29596) nimmt bei Boden „statisch“ das
-- Firmen-dd_pct für JEDE Phase (überschreibt phasen.*.boden_pct), die Tagesgrenze kommt ebenso aus dem Firmen-daily_pct. 15/7,5 hätte auch Phase 2
-- mit Boden 85.000 / Daily 7.500 gerechnet — laut Audacity-Bericht (.claude/master/berichte/2026-11-23_NFA_audacity_regeln.md) gilt in Phase 2 aber
-- 10 % statisch / 5 % Daily → SL hinter der echten Liquidation möglich. Mit 10/5 rechnet Phase 1 nur vorsichtiger (Boden 90.000, Tagesgrenze 5.000
-- statt der echten 85.000 / 7.500 am Konto) — passt zu Balance 100.543,50 und SL max 2.475.
--
-- Kernwerte (bestehender Eintrag, unverändert, Herleitung):
--   · Ziel phase1 10 % / phase2 5 % (ziel_pct): wie FTMO-Eintrag (10/5). ⚠ Eigenangabe der Firma — keine firm_rules.json-Zeile zu Audacity.
--   · TP 4.500–7.200 $ (phase1) / 3.150–4.050 $ (phase2): wie FTMO 100k (gleiches Ziel 10.000 $ bzw. 5.000 $ → 45–72 % bzw. 63–81 % des Ziels je Trade).
--   · SL 2.070–2.475 $: wie FTMO 100k (20,7–24,75 % von 10 % DD) — mit Boden 90.000 / Tagesgrenze 5.000 bleibt der SL weit davor.
--   · Menge 2–3 Lots TECH100 (menge_schritt 0,1): = FTMO 25–35 Lots NAS100 (1 $/Pkt) umgerechnet auf 10 $/Pkt (÷10 → 2,5–3,5, abgerundet 2–3).
--     Abstand in Punkten bei 2–3 Lots: TP 150–360 Pkt, SL 69–124 Pkt — wie FTMO (TP 129–288, SL 59–99 Pkt).
--   · puffer 25–50 $: wie alle CFD-Nachbarn.
-- Trockenrechnung (Balance 100.543,50, Lesung 25.11.; der Planer liest vor dem Plan neu): Rest zum Ziel 10.000 − 543,50 = 9.456,50 $ → Plan phase1:
--   TECH100, 2–3 Lots, TP 4.500–7.200 $, SL 2.070–2.475 $, Boden statisch 90.000 $ (Planer-Rechnung), Tagesgrenze 5.000 $, Echo mt5v2 mit Fusion-Hedge.
--
-- Idempotent: setzt nur planen im Eintrag mit namen @> ["audacitycapital"]; zweimal laufen = gleiches Ergebnis. Rückweg: planen=false.

update public.auto_plan_regeln r
   set regeln = jsonb_set(r.regeln, '{firmen}', (
         select jsonb_agg(case when e->'namen' @> '["audacitycapital"]'::jsonb
                               then e || jsonb_build_object('planen', true)
                               else e end order by i)
           from jsonb_array_elements(r.regeln->'firmen') with ordinality x(e, i))),
       updated_at = now()
 where r.id = 1
   and exists (select 1 from jsonb_array_elements(r.regeln->'firmen') e
                where e->'namen' @> '["audacitycapital"]'::jsonb
                  and (e->>'planen')::boolean is distinct from true);

-- Beleg danach:
-- select e->'planen', e->'dd_pct', e->'daily_pct' from auto_plan_regeln, jsonb_array_elements(regeln->'firmen') e
--  where id = 1 and e->'namen' @> '["audacitycapital"]';
