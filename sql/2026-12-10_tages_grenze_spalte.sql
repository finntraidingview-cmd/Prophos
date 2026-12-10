-- SPALTE trade_plans.tages_grenze_usd NACHZIEHEN (10.12.2026, Fund „backend-fehler“).
-- Anlass: Die Migration sql/2026-10-26_tagesgrenze.sql wurde nie eingespielt. Der Auto-Planer (app.py ap_planen) sendet das Feld seit dem 26.10. in
-- jedem POST auf trade_plans mit → PostgREST 400, Log „[auto-plan] ⚠️ trade_plans.tages_grenze_usd fehlt — Pläne ohne das Feld angelegt“ (Railway
-- 09./10.12.2026: rund 10× am Tag), danach zweiter POST ohne das Feld. Es geht kein Plan verloren, aber jeder Lauf mit Plänen kostet einen
-- Fehlversuch, und das Feld kommt im Frontend/Echo V2 immer als null an.
--
-- Diese Datei enthält NUR Teil 1 der alten Datei (die Spalte). Die UPDATEs auf auto_plan_regeln aus sql/2026-10-26_tagesgrenze.sql laufen
-- bewusst NICHT mit — die Regeln haben sich seit Oktober geändert und müssten erst neu geprüft werden.
--
-- NICHT eingespielt (10.12.2026). VOR dem Einspielen von Finn freigeben lassen: Mit der Spalte wird das am 26.10. gebaute SL-Nachziehen am Fill
-- (sl_ausloeser „tagesgrenze“) erstmals scharf — für Echo-V2-Pläne OHNE Hedge (Route mt5v2) bei Firmen mit Tagesregel in auto_plan_regeln
-- (Stand 10.12.: FTMO daily_usd 5.000, Tradeify CFD 3.000, Audacity daily_pct 5, Goat 3). Echo mit Hedge verwirft das Feld, Futures bekommen
-- immer null. Ist das Nachziehen nicht mehr gewollt: diese Datei NICHT einspielen, stattdessen in app.py das Feld nicht mehr mitsenden.
--
-- Zeitpunkt: nicht um 21:30Z (Nachtlauf) und nicht während eines Auto-Plan-Laufs. lock_timeout, damit das ALTER abbricht, statt hinter einer
-- langen Transaktion alle Zugriffe auf trade_plans zu stauen (Planer und PC-Tabs schreiben dauernd). Wiederholbar.
--
-- Kontrolle danach: select count(*) from public.trade_plans where tages_grenze_usd is not null;  (nach dem nächsten Lauf)
--                   und die Log-Zeile „tages_grenze_usd fehlt“ darf nicht mehr erscheinen.
-- Rückbau: alter table public.trade_plans drop column if exists tages_grenze_usd;  notify pgrst, 'reload schema';
--          (app.py fällt dann wieder auf den zweiten POST ohne das Feld zurück.)

set lock_timeout = '3s';

alter table public.trade_plans add column if not exists tages_grenze_usd numeric;

comment on column public.trade_plans.tages_grenze_usd is
  'Tagesgrenze-Rest dieses Trades in $ ohne Puffer (Auto-Planer ap_tagesgrenze) — null = keine Prüfung';

-- Ohne neu geladenen Schema-Cache meldet PostgREST weiter 400 (der Rückfall in app.py fängt das ab).
notify pgrst, 'reload schema';
