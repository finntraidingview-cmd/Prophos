-- Marc · The5%ers 200k …8290 (26808290, Phase 2) archivieren — Finn 21.12.2026: „lösch den acc mal von hier“ (Bestanden-Liste), auf
-- Rückfrage „Ja, archivieren“. Das Konto stand seit 09.11. als bestanden in der Liste (Balance 210.100,92 bei Ziel 210.000), Notiz „Siff“,
-- seit 16.12. deaktiviert. Nur ziel_erreicht_at zu leeren hält nicht: die Ziel-Wache setzt die Markierung alle 5 min wieder.
-- Gleicher Eintrag wie archiveAccount() im Frontend (reason 'manual'), im Archiv des Besitzers; nur wenn noch keiner da ist.
-- Keine geplanten Trades am Konto (4 Pläne, alle completed). Rückweg: in der App entarchivieren (POST /account/entarchivieren).
update public.user_settings
   set value = jsonb_set(value, '{c5ea0ace-147c-4114-a7c0-fced3c6fe7a2}',
                         jsonb_build_object('archived', true, 'reason', 'manual', 'at', to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"'))),
       updated_at = now()
 where user_id = '6c206a34-c4a7-4352-8097-bb17366bcea1' and key = 'archive'
   and jsonb_typeof(value) = 'object' and not (value ? 'c5ea0ace-147c-4114-a7c0-fced3c6fe7a2');
