-- Carsten · FundedNext Futures 50k …7038 · Funded: hängenden Trade beenden + Konto archivieren (Finn 18.12.2026)
-- Finn: „den acc bitte archivieren. den trade beenden“. Plan de68dc75… stand seit 09:41 Dubai auf „open“: Fusion-Hedge 4 s nach dem
-- Öffnen wieder zu (+4,20 €), Endlesung 12:02 Dubai scheiterte — Konto bei Tradovate nicht mehr vorhanden (liquidiert; Liq lag 128 $
-- entfernt). Die Karte rechnete seither ein Schein-Plus aus dem laufenden Kurs und belegte einen Big-Trade-Platz.
-- Plan: completed + geblowt, Master-Ergebnis −128,52 $ = Abstand zur Liquidation (Balance davor 48.628,52 $) — NICHT gelesen, geschätzt.
-- Konto: ins Archiv der ID (user_settings „archive“, Grund blown), wie beim Archivieren in der Oberfläche.
-- Rückbau: Plan status 'open', blown false, ended_at/completed_at/master_pl null; Archiv-Eintrag 8a159213… aus dem Wert entfernen.
update public.trade_plans
   set status = 'completed', blown = true, master_pl = -128.52, ended_at = now(), completed_at = now(),
       result_notes = 'Konto liquidiert (Tradovate: Konto nicht mehr vorhanden); Master-Ergebnis geschätzt = Abstand zur Liq. Von Hand beendet 18.12.2026 (Finn).'
 where id = 'de68dc75-362f-4480-96d8-ffdea38bcee2' and status = 'open';
update public.user_settings
   set value = jsonb_set(coalesce(value, '{}'::jsonb), '{8a159213-cc38-4547-8969-a8878588f9fa}',
                         jsonb_build_object('at', to_char(now() at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'), 'reason', 'blown', 'archived', true))
 where key = 'archive' and user_id = '7fc987c0-b836-4555-ab03-254ceb150d51';
