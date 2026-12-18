-- Notizzettel: Dateien von PC zu PC (18.12.2026, Finn: „muss immer E-Mail nutzen … Zack, neue Datei, am anderen PC auf Download").
-- Eine Datei ist ein normaler Zettel mit Anhang: die Zeile in notes trägt Pfad, Name und Größe, die Datei selbst liegt im
-- privaten Bucket notiz-dateien unter <user_id>/<zufall>.<endung>. Damit gelten Teilen („für alle IDs") und Löschen wie beim Zettel.

alter table public.notes add column if not exists datei_pfad text;
alter table public.notes add column if not exists datei_name text;
alter table public.notes add column if not exists datei_groesse bigint;

insert into storage.buckets (id, name, public, file_size_limit)
values ('notiz-dateien', 'notiz-dateien', false, 52428800)   -- 50 MB je Datei
on conflict (id) do update set public = false, file_size_limit = 52428800;

-- Hochladen nur in den eigenen Ordner.
drop policy if exists "notiz-dateien hochladen" on storage.objects;
create policy "notiz-dateien hochladen" on storage.objects for insert to authenticated
with check (bucket_id = 'notiz-dateien' and (storage.foldername(name))[1] = (select auth.uid())::text);

-- Lesen/Löschen: eigener Ordner ODER es gibt einen Zettel mit diesem Pfad, den man sehen darf (die RLS von notes greift in der
-- Unterabfrage — so laden auch die anderen IDs der Gruppe eine „für alle IDs" geteilte Datei, und nur die).
drop policy if exists "notiz-dateien lesen" on storage.objects;
create policy "notiz-dateien lesen" on storage.objects for select to authenticated
using (bucket_id = 'notiz-dateien' and (
  (storage.foldername(name))[1] = (select auth.uid())::text
  or exists (select 1 from public.notes n where n.datei_pfad = storage.objects.name)));

drop policy if exists "notiz-dateien loeschen" on storage.objects;
create policy "notiz-dateien loeschen" on storage.objects for delete to authenticated
using (bucket_id = 'notiz-dateien' and (
  (storage.foldername(name))[1] = (select auth.uid())::text
  or exists (select 1 from public.notes n where n.datei_pfad = storage.objects.name)));
