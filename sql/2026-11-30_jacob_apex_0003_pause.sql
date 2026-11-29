-- Jacob · Apex 100k …0003 (7e3a65a5, HT): Auto-Planer AUS, solange der Apex-Support zur Thanksgiving-Zählung antwortet
-- (Finn 30.11.2026: „deaktivier ihn mal, solange wir auf die Antwort vom Support warten“). Apex zählt 26.11. + 27.11. als einen Tag
-- (4/5, Consistency 76 %), Mail-Entwurf an den Support liegt bei Finn. Nur der Planer wird angehalten — Konto bleibt aktiv
-- (kein deaktiviert_at, nicht archiviert), keine offenen Pläne (alle completed). Rückweg: auto_planer = true.
update public.accounts
   set auto_planer = false, updated_at = now()
 where id = '7e3a65a5-73e5-4286-9458-c5a4cf12a026'
   and auto_planer is distinct from false;
