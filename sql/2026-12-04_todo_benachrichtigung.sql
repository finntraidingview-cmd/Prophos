-- To-do-App: Versand-Protokoll für Push-Benachrichtigungen (04.12.2026).
-- Finn: „noch nie eine Benachrichtigung bekommen, weder beim Eintragen noch beim Erledigen“.
-- Befund: Abos lagen vor (Finn 3 Geräte), der Versand selbst klappte (push_test 3/3 gesendet) — aber die Function
-- schickte nur an die JEWEILS ANDERE Person und nur, wenn sie nicht selbst Ersteller war. Eigene To-dos (Finn für Finn)
-- und das Abhaken eigener Aufträge (Finn für Pascal, Finn hakt ab) lösten gar nichts aus. Und weil nirgends
-- protokolliert wurde, war das von außen nicht zu sehen. Ab jetzt: jede Push-Runde eine Zeile hier, mit Status je Gerät.
-- Nur die Function „todo“ (Service-Key) schreibt; RLS an, keine Policy → für anon/authenticated unsichtbar.

create table if not exists public.todo_push_log (
  id         bigint generated always as identity primary key,
  at         timestamptz not null default now(),
  raum       text not null,
  anlass     text not null,            -- neu | erledigt | nachricht | erinnern | flag | test
  von        text,                     -- wer die Aktion ausgelöst hat
  an         text not null,            -- wer benachrichtigt wurde
  todo_id    text,                     -- text statt uuid: auch „test“-Runden ohne To-do passen rein
  titel      text,
  geraete    int  not null default 0,
  gesendet   int  not null default 0,
  fehler     int  not null default 0,
  details    jsonb                     -- je Gerät: Dienst (apple/fcm/…), HTTP-Status, Fehlertext
);
create index if not exists todo_push_log_at on public.todo_push_log (at desc);
alter table public.todo_push_log enable row level security;
