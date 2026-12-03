-- 03.12.2026 (Finn): „ich möchte selber mal Linien zeichnen … und sich dann daraus ein eigenes Muster bildet, wie er die Maussachen fahren soll“.
-- Der Atlas-Helfer nimmt auf Knopfdruck 60 s lang die echte Mausbahn am PC auf (Zeit ms, x, y, linke Taste) und lädt sie hierher hoch;
-- daraus werden die Werte der Mausbahn (Krümmung, Tempo, Nachkorrektur, Haltezeit) abgeleitet. Nur Lesen/Schreiben über das Backend (Service-Key).
create table if not exists public.ki_maus_aufnahmen (
  id uuid primary key default gen_random_uuid(),
  pc_id text not null,
  user_id uuid,
  sekunden numeric,
  bildschirm jsonb,
  punkte jsonb not null,          -- [[t_ms, x, y, taste 0|1], …]
  anzahl integer,
  erstellt_at timestamptz not null default now()
);
alter table public.ki_maus_aufnahmen enable row level security;
