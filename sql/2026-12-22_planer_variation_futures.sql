-- Planer-Variation, Stufe 2: Futures-Challenges (Finn 22.12.2026: „genau so, wie wir gestern alles besprochen haben, bitte auch für Futures“).
--
-- (A) Tagesbild PV1 (app.py pv_tagesbild, neu): je Konto × Tag Tagesziel (Kurve zum Optimum, 85 % der Tage in den oberen 10 %), Stückzahl aus dem
--     Punkte-Abstand (NQ, unter 1 NQ MNQ), Verlust-Seite (70 % wie heute, sonst SL aus der Range), jede Größe mit 15 % freiem Wurf.
--     Nur Stufe „Etappe“, nur HT, nur Orbit ohne Hedge. Nicht: Apex, Topstep (eigene Kette), MyFundedFutures (Orbit Prio 2 = Hedge je Plan).
--     Alle Kurven/Prozente stehen als Standard im Code (PV_STANDARD) und lassen sich hier überschreiben (gewinn, verlust, frei_pct, min_usd, min_pkt).
-- (B) Trades pro Tag (WS2) zusätzlich für Tradeify und Lucid (die beiden Futures-Firmen der Standard-Liste TT_FIRMEN_STANDARD). Läuft auf
--     Orbit-Challenges damit zum ersten Mal live (bisher nur CFD/Echo und der Pump im Funded-Planer).
--
-- Zurück: variation.an = false bzw. tradeify/lucidtrading wieder aus tagesteilung.firmen nehmen.

update auto_plan_regeln
   set regeln = jsonb_set(
                  jsonb_set(regeln, '{variation}',
                            '{"an": true, "firmen": ["tradeify", "lucidtrading", "fundednextfutures", "ftmofutures"], "test_ids": []}'::jsonb),
                  '{tagesteilung,firmen}',
                  '["fundednext", "fundingpips", "the5ers", "ftmo", "blueguardian", "tradeifycfd", "tradeify", "lucidtrading"]'::jsonb),
       updated_at = now()
 where id = 1;
