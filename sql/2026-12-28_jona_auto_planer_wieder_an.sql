-- Jona: Auto-Planer-Haken wieder an (Finn 28.12.2026: „komisch, dass der Autoplaner aus ist. Kannst du ihn bitte für alle
-- wieder einfach anmachen"). Rückweg der Pause aus sql/2026-12-18_jona_pause_heute.sql (Nachtrag 2: Haken ALLER Konten der
-- ID aus, „für heute") — er wurde am 19.12. nie ausgeführt, und sql/2026-12-27_sperren_aufheben.sql erfasste nur die Pausen
-- vom 23.–25.12. Folge: seit dem 18.12. kein einziger Plan für Jona (fcd47013-9bc8-4278-8768-5f8dec5fafcf).
-- Angestellt werden genau die damals umgestellten Konten (Liste in user_settings 'jona_pause_2026_12_18'), soweit noch aktiv.
-- handeln_ab steht auf 28.12. und sperrt ab heute nicht mehr — unberührt. Deaktivierte Konten bleiben deaktiviert.
update public.accounts a
   set auto_planer = true, updated_at = now()
  from public.user_settings s
 where s.key = 'jona_pause_2026_12_18'
   and a.user_id = 'fcd47013-9bc8-4278-8768-5f8dec5fafcf'
   and a.deaktiviert_at is null
   and a.auto_planer is not true
   and (s.value->'konten_auto_planer') ? a.id::text;
