-- Jacob · Apex 100k …0003 (7e3a65a5, HT): Auto-Planer wieder AN (Finn 02.12.2026 auf „Soll das Konto wieder gehandelt werden?“: „ja ja“).
-- Gegenstück zu sql/2026-11-30_jacob_apex_0003_pause.sql. Der Apex-Support hat geantwortet (26.+27.11. = ein Tag), die Zählung in Prophos
-- ist angeglichen (sql/2026-12-02_ja1_jacob_apex_0003_thanksgiving.sql: 4/5, bester Tag 3.786,94, Consistency 76,16 %).
-- Rückweg: auto_planer = false.
update public.accounts
   set auto_planer = true, updated_at = now()
 where id = '7e3a65a5-73e5-4286-9458-c5a4cf12a026'
   and auto_planer is distinct from true;
