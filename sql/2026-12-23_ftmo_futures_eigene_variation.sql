-- FTMO Futures: eigene, breitere Würfel (Finn 23.12.2026: „nur bei FTMO Futures noch viel, viel mehr Variabilität … für die anderen passt es“).
-- Braucht den Code „Werte je Firma“ (app.py: tt_param_firma / pv_param_firma, je_firma-Block) — ohne ihn wird der Block einfach ignoriert.
-- Alle anderen Firmen lesen weiter die allgemeinen Werte (Kurve 80/10/5/3/2, freier Wurf 15 %, Trades pro Tag 80/10/6/4).
--
-- Tagesbild FTMO Futures:  Tagesziel-Kurve 50/20/15/10/5 %, Verlust-Kurve 45/25/15/10/5 %, freier Wurf 25 %,
--                          Punkte-Abstand bis zum 1,6-fachen (mnq_weit) = mehr MNQ-Tage (gemessen 58 % statt 23 %).
-- Trades pro Tag:          Würfel 15/40/28/17, Haupt-Trade 50–90 %, Mindest-TP je Teil 200 $ (= 10 Punkte bei 1 NQ, darunter wäre der TP zu eng).
--                          MNQ-Tage bleiben ein Trade → gemessen über 30.000 Tage: 1 Trade 74 %, 2 Trades 24 %, 3 Trades 2 %.
-- Unverändert: höchstens 1 NQ, TP nie über dem Planer-TP, SL nie über dem Planer-SL, alle SLs eines Tages unter 900 $ (Daily Loss 1.000 $).
--
-- Rückweg:  update auto_plan_regeln set regeln = (regeln #- '{variation,je_firma}') #- '{tagesteilung,je_firma}', updated_at = now() where id = 1;

update auto_plan_regeln
   set regeln = jsonb_set(jsonb_set(regeln,
         '{variation,je_firma}', '{"ftmofutures": {"frei_pct": 25, "abstand_faktor": [0.5, 1.6], "mnq_weit": true,
            "gewinn":  [[85,100,50],[65,85,20],[40,65,15],[20,40,10],[0,20,5]],
            "verlust": [[90,100,45],[65,90,25],[40,65,15],[20,40,10],[0,20,5]]}}'::jsonb),
         '{tagesteilung,je_firma}', '{"ftmofutures": {"anteile": [15,40,28,17], "haupt_pct": [50,90], "min_tp_usd": 200}}'::jsonb),
       updated_at = now()
 where id = 1;
