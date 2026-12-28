-- Pump-Modell (Big Trade in 1 oder 2 Trades), ALLE Firmen und Größen: Uhrzeiten nach New York (Finn 28.12.2026: „Der erste Trade sollte schon bis 7:00 Uhr
-- New York Zeit gestartet sein … der zweite Trade bis spätestens 10:00 Uhr New York Zeit, also 30 Minuten nach Börsenopening … wenn der erste Trade länger
-- läuft … eine Nachricht ans Handy … für das komplette Modell“).
-- Die Einstellungen stehen in Dubai-Zeit (Winterzeit: New York + 9 h):
--   t1_bis      16:00 Dubai = 07:00 New York   spätester Start von Trade 1 bzw. des Ein-Trade-Wegs
--   t2_bis      19:00 Dubai = 10:00 New York   spätester Start von Trade 2
--   alarm_offen 19:00 Dubai = 10:00 New York   ab dann meldet ein noch offener Trade des Zwei-Trade-Wegs einmal aufs Handy (fdp_pump_offen_tick)
-- ACHTUNG Sommerzeit (ab 14.03.2027 ist New York nur noch + 8 h): dann alle drei Zeiten eine Stunde früher stellen.
-- Vorher: Tradeify und Topstep t1_bis 15:00 / t2_bis 18:20, sonst 16:00 / 18:30 bzw. leer (= 18:30); alarm_offen nirgends gesetzt (= 18:00).
-- Schon geplante Pläne bleiben.

update public.funded_plan_regeln set
  firmen = (
    select jsonb_agg(
      case when f->>'tp_modus' = 'pump2' then
        f || jsonb_build_object('je_groesse', (
          select jsonb_object_agg(k, v || '{"t1_bis": "16:00", "t2_bis": "19:00", "alarm_offen": "19:00"}'::jsonb)
          from jsonb_each(f->'je_groesse') e(k, v)))
      else f end order by o)
    from jsonb_array_elements(firmen) with ordinality t(f, o)),
  updated_at = now();
