-- TD1 (Finn 02.12.2026, Screenshot „Für Pascal · 9“, alle Einträge gleich: „dass man manche Aufgaben flaggen kann mit hoher Priorität“): EIN Flag je To-do.
-- Standard aus; bestehende To-dos bleiben ohne Flag. Die Tabelle hat RLS an und keine Policy (nur die Edge Function „todo“ mit dem Service-Key liest
-- und schreibt) — die neue Spalte ist damit abgedeckt. Idempotent. Reihenfolge: erst dieses SQL, dann die Function deployen, dann die Seite.
-- (Function und Seite laufen auch ohne die Spalte weiter: ohne Flag-Anzeige, Flaggen meldet „noch nicht verfügbar“.)

alter table public.todo_eintraege add column if not exists hoch boolean not null default false;

comment on column public.todo_eintraege.hoch is 'TD1 02.12.2026: hohe Priorität (Flag) — oben in der Liste, roter Streifen, Push-Titel „Wichtig:“';
