-- FTMO Futures Funded: Big Trade in EINEM oder ZWEI Trades am selben Tag (Finn 28.12.2026: „Wegen dem End-of-Day-Drawdown müssen wir innerhalb von einem
-- Tag das Ziel erreichen. Das Ziel muss immer die Range bleiben … was sich nur ändern soll, ist die Anzahl der Trades und auch die Kontrakte … ein Trade
-- mit so viel Take Profit muss halt auch eine gewisse Anzahl an Lots haben“).
-- Kein neuer Code: FTMO Futures wechselt vom Modell „rest“ (immer ein Trade) auf das vorhandene Pump-Modell „pump2“ (wie Tradeify/Lucid, app.py FF2):
--   Ziel            bleibt 4.000–4.250 $ über dem Zyklus-Start (fest je Konto × Zyklus), immer am selben Tag
--   Weg             60 % ein Trade bis zum Ziel · 40 % zwei Trades (pump2_pct) — fest je Konto × Tag
--   ein Trade       1 oder 2 NQ (50/50), SL 750–850 $
--   Trade 1 von 2   TP 1.500–2.500 $, 1 oder 2 NQ (60/40), SL 750–850 $ — nie MNQ (2.000 $ mit 1 NQ = 100 Punkte)
--   Trade 2 von 2   Rest bis zum Ziel (+ Puffer), 1 oder 2 NQ (60/40), SL = Gewinn aus Trade 1 (t2_sl_be_pct 100: der Tag endet nie unter dem Tagesstart)
--   Daily Loss      1.000 $ hart: jeder SL höchstens Tageslimit − Puffer, nie „ohne SL“ (sl_kein_pct 0)
--   Hedge           unverändert 450 € auf 3.000 $ Abstand zur Liquidation
-- Die alten Schlüssel (sl, kontrakte) bleiben stehen — ZURÜCK geht mit:
--   update public.funded_plan_regeln set firmen = (select jsonb_agg(case when f->'namen'->>0 = 'ftmofutures' then f || '{"tp_modus":"rest"}'::jsonb else f end order by o)
--     from jsonb_array_elements(firmen) with ordinality t(f, o)), updated_at = now();
-- Schon geplante FTMO-Futures-Funded-Pläne bleiben, wie sie sind.

update public.funded_plan_regeln set
  firmen = (
    select jsonb_agg(
      case when f->'namen'->>0 = 'ftmofutures' then
        f || '{"tp_modus": "pump2"}'::jsonb
          || jsonb_build_object('je_groesse', (f->'je_groesse') || jsonb_build_object('50000', (f->'je_groesse'->'50000') || '{
               "an": true,
               "pump2_pct": 40,
               "ein_kontrakte": {"1": 0.5, "2": 0.5},
               "ein_sl": [750, 850],
               "t1_tp": [1500, 2500],
               "t1_kontrakte": {"1": 0.6, "2": 0.4},
               "t1_sl": [750, 850],
               "t2_kontrakte": {"1": 0.6, "2": 0.4},
               "t2_sl_be_pct": 100,
               "sl_kein_pct": 0,
               "sl_hinter_liq": false,
               "hedge_auf_usd": 3000,
               "t1_von": "03:00",
               "t1_bis": "16:00",
               "t2_bis": "18:30"
             }'::jsonb))
      else f end order by o)
    from jsonb_array_elements(firmen) with ordinality t(f, o)),
  updated_at = now();
