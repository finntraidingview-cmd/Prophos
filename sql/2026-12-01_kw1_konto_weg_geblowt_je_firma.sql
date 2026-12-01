-- KW1 (01.12.2026, Finn: „ich bekomme grad oft meldung ans handy das ein FNF konto weg ist, aber das is einf dann immer Liquidirt …
-- das konto verschwindet direkt nachdem es liqui wurde bei fnf future“ / „ich muss nicht immer meldung ns handy bekommen“).
-- Beleg alarm_log 22.11.–01.12.2026: 42 Zeilen „🗄 Konto weg“, davon 31 FundedNext Futures = 19 Konten; bei allen 19 schloss der letzte
-- Trade mit −1.500 $ (= Max Drawdown der 50k-Challenge, Ende demo_liq / level_sl / master_ende_reader). 17 hat der PC-Tab schon selbst
-- als geblowt archiviert, 2 (…6828 Julian, …6781 Emin) blieben auf „bitte prüfen“, weil die letzte Lesung vor dem Trade lag.
--
-- Schalter je Firma (Muster dll_schutz): konto_weg_geblowt = true → fehlt ein Konto dieser Firma in der frisch gelesenen Kontoliste
-- (Bot-Code konto_weg: richtiger Login, Seite neu geladen, Liste zweimal gleich gelesen — nie bei Login-Fehler oder leerer Liste), gilt es
-- als geblowt: archivieren ohne Handy-Push, einmal ⚪ im Alarm-Verlauf. Ausnahme bleibt „vermutlich bestanden“ (letzter Trade am TP / Stand
-- am Ziel). Eine Zeile der Firma mit true genügt (gelesen firmenweit: prophos.html kontoWegGeblowtFirma, app.py konto_weg_geblowt_firma).
-- NULL/false = wie bisher (alle anderen Firmen unverändert).
alter table public.liq_regeln add column if not exists konto_weg_geblowt boolean;

comment on column public.liq_regeln.konto_weg_geblowt is
  'KW1 01.12.2026: true = Konto dieser Firma fehlt in der Kontoliste → geblowt, archivieren ohne Handy-Push (eine Zeile je Firma genügt)';

update public.liq_regeln set konto_weg_geblowt = true, updated_at = now() where firma = 'FundedNext Futures';

-- Prüfen: select id, firma, kontotyp, groesse, konto_weg_geblowt from public.liq_regeln where konto_weg_geblowt is true;
