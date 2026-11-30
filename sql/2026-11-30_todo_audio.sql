-- To-do-App: Sprachnachrichten (TA1, Finn 30.11.2026: „kannst du in die To-do-App auch Audios mit einbauen“).
-- NUR ANGELEGT, NICHT EINGESPIELT — der Master spielt sie ein, ERST DANN die Edge Function „todo“ deployen
-- (die Function liest audio_pfad; ohne diese Spalten fällt sie zwar auf die alte Liste zurück, Audio speichern geht aber nicht).
--
-- Wie die Fotos: privater Bucket, nur die Function (Service-Key) lädt hoch und stellt befristete Links aus. Die Raum-Trennung
-- kommt von den Zeilen: ein Audio-Pfad steht nur an einem To-do bzw. einer Nachricht dieses Raums, und die Function liest
-- jede Zeile nur über den Raum des Schlüssels. RLS bleibt an ohne Policy (anon/authenticated kommen an nichts heran).
-- Idempotent.

-- Audio am To-do (beim Anlegen) und an einer Chat-Nachricht; Dauer in Sekunden für den Player
alter table public.todo_eintraege   add column if not exists audio_pfad  text,
                                    add column if not exists audio_dauer int;
alter table public.todo_nachrichten add column if not exists audio_pfad  text,
                                    add column if not exists audio_dauer int;

-- Max. 2 min: webm/opus ~0,5 MB, iPhone mp4/aac ~2 MB → 5 MB Deckel
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('todo-audio', 'todo-audio', false, 5242880,
        array['audio/webm', 'audio/mp4', 'audio/ogg', 'audio/aac', 'audio/mpeg', 'audio/x-m4a'])
on conflict (id) do nothing;

-- Kontrolle:
--   select column_name from information_schema.columns where table_name in ('todo_eintraege','todo_nachrichten') and column_name like 'audio%';
--   select id, public, file_size_limit, allowed_mime_types from storage.buckets where id = 'todo-audio';
-- Rückweg (nur ohne Sprachnachrichten):
--   alter table public.todo_eintraege drop column if exists audio_pfad, drop column if exists audio_dauer;
--   alter table public.todo_nachrichten drop column if exists audio_pfad, drop column if exists audio_dauer;
--   delete from storage.buckets where id = 'todo-audio';   -- nur wenn leer
