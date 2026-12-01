-- AK1 „ZU KÜNDIGEN“ (Finn 01.12.2026: „den Topstep-Accounts, die man kündigen muss, und den FTMO-Accounts, die man kündigen muss … im Radar eine
-- Spalte, in der alle zu kündigenden sind … erst wenn ich auf ‚gekündigt‘ drücke, sind sie endgültig verschwunden. Das Gleiche in der Account
-- Overview … ein Timer, der runterläuft — mach 25 Tage, dann habe ich immer einen Puffer.“ Nachtrag: „Also immer 25 Tage nach dem Accountkauf.“
-- Demo demo/abo-kuendigen.html von Finn am 02.12.2026 freigegeben.)
--
-- Welche Firmen ein laufendes Abo haben, steht als EINSTELLUNG in liq_regeln (Muster konto_weg_geblowt, KW1): abo_kuendigen_tage = Frist in
-- Tagen ab Kauf, bis zu der gekündigt sein soll. Eine Zeile der Firma mit einem Wert genügt (gelesen firmenweit: app.py ak1_firmen).
-- NULL = Firma ohne Abo (alle anderen unverändert). Gilt wie FK1 nur für geblowte CHALLENGES (Archiv reason 'blown') ohne accounts.abo_gekuendigt_at.
-- „FTMO“ meint hier FTMO Futures — FTMO (CFD) ist ein Einmalkauf ohne Verlängerung.
--
-- NICHT eingespielt — der Master spielt ein. Ohne die Spalte läuft alles wie bisher (nur FTMO Futures, Frist 25 Tage, FK1-Hinweis in „Braucht dich“).
-- Beleg 01.12.2026 (nur Hermann Technologies, geblowte Challenges ohne Marke): FTMO Futures 11 (7 älter als 25 Tage), Topstep 39 (33 älter als 25 Tage).
alter table public.liq_regeln add column if not exists abo_kuendigen_tage integer;

comment on column public.liq_regeln.abo_kuendigen_tage is
  'AK1 02.12.2026: Firma mit laufendem Abo — geblowte Challenges bleiben in „Zu kündigen“ (Radar, Accounts), Frist = Kauf + n Tage (eine Zeile je Firma genügt)';

update public.liq_regeln set abo_kuendigen_tage = 25, updated_at = now() where firma in ('Topstep', 'FTMO Futures');

-- Prüfen: select id, firma, kontotyp, groesse, abo_kuendigen_tage from public.liq_regeln where abo_kuendigen_tage is not null;
--   erwartet 4 Zeilen: FTMO Futures winning_days · Topstep challenge / funded / winning_days
-- Zurück: alter table public.liq_regeln drop column abo_kuendigen_tage;
