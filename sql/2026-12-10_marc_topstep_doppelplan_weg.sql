-- Marc · Topstep 150k EXPRESS-V2-DLL-697339-66140010 · Funded: doppelter Hand-Plan weg (Finn 10.12.2026, „Ja, beides").
-- Vorfall: Speichern im Plan-Fenster hing im Tab, Finn legte denselben Plan zweimal an (18:07:30 und 18:10:51 Dubai); der Tab zeigte nur
-- einen. Beide standen auf „planned" und wären nacheinander gestartet, sobald das TopstepX-Auge am PC pc-7ftp5l meldet.
-- Gelöscht wird der ÄLTERE (1f0a112f…, 18:07:30, Hedge 3.278,48 €) — der neuere (4c70594c…, 3.445,66 €) ist der, den Finns Tab zeigt.
-- Nur wenn er noch ungestartet ist (kein Start-Stempel, nichts an Nova gesendet).
delete from trade_plans
 where id::text like '1f0a112f%'
   and master_account_id = '71fa1847-2a64-44de-be51-698756eb6820'
   and status = 'planned'
   and start_um_gestartet_at is null
   and orbit_gesendet_at is null;
