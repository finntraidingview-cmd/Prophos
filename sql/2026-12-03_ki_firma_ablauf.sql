-- Atlas: Ablauf je Prop-Firma nach einem Ereignis (Finn 03.12.2026: „für jede Propfirma ihre eigene Tabelle … Zeitspanne, ab wann unter Review
-- abgehakt wird. Bei Lucid: 15 Minuten bis 4 Stunden, dann loggt sich Atlas ein, Accounts → Upgrade zu Funded → Bedingungen anhaken → Submit“).
-- Eine Zeile je Firma × Ereignis. Der Impuls-Takt (app.py ki_impulse_rechnen, Quelle „aktivieren“) würfelt je bestandenem Konto EINMAL eine
-- Wartezeit zwischen min_minuten und max_minuten (fest je Konto, aus Konto-ID + Zeitpunkt) und legt danach EINEN Atlas-Auftrag am PC der ID an.
-- Nur Zeilen mit aktiv = true zählen; die Quelle bleibt aus, bis ki_einstellung.wert.quellen „aktivieren“ nennt. Idempotent.
create table if not exists public.ki_firma_ablauf (
  firma        text        not null,                       -- wie accounts.firm, z. B. „Lucid Trading“
  ereignis     text        not null default 'bestanden',   -- bestanden = Challenge gepasst, Konto steht unter Review (accounts.ziel_erreicht_at)
  aktiv        boolean     not null default false,
  min_minuten  integer     not null check (min_minuten >= 0),
  max_minuten  integer     not null check (max_minuten >= min_minuten),
  lesezeichen  text,                                       -- Name des Lesezeichens im Atlas-Chrome (Plus → Lesezeichen)
  schritte     text        not null default '',            -- Finns grober Weg in Worten; den genauen Weg lernt Atlas beim ersten Lauf (ki_wissen)
  notiz        text,
  updated_at   timestamptz not null default now(),
  primary key (firma, ereignis)
);
alter table public.ki_firma_ablauf enable row level security;   -- nur das Backend (service role) liest/schreibt

insert into public.ki_firma_ablauf (firma, ereignis, aktiv, min_minuten, max_minuten, lesezeichen, schritte, notiz) values
  ('Lucid Trading', 'bestanden', true, 15, 240, 'Lucid Trading Dash…',
   'Im Dashboard auf „Accounts“ gehen, beim bestandenen Konto „Upgrade to Funded“ drücken. Es öffnet sich der Dialog „Lucid Trading Agreement“: das Kästchen „I have read and agree to the terms“ anhaken und auf „Submit“ drücken — FINN HAT DAS ZUSTIMMEN HIER AUSDRÜCKLICH UND DAUERHAFT FREIGEGEBEN (03.12.2026: „Er darf da zustimmen. Ich bestätige es. Immer hier darf er draufdrücken“). Danach zeigt Lucid „Account upgrade successful“; das neue Konto steht unter Accounts → LucidFunded (erst Pending, nach ca. 5 Minuten aktiv).',
   'Finn 03.12.2026: Lucid unter Review → 15 min bis 4 h warten, dann aktivieren')
on conflict (firma, ereignis) do nothing;

-- Kontrolle:
-- select firma, ereignis, aktiv, min_minuten, max_minuten from ki_firma_ablauf;   → 1 Zeile Lucid Trading · bestanden · true · 15 · 240
-- Einschalten der Quelle (erst nach Finns OK):
-- update ki_einstellung set wert = jsonb_set(wert, '{quellen}', (coalesce(wert->'quellen','[]'::jsonb) || '["aktivieren"]'::jsonb)) where id = 1;

-- Nachlauf (Finn 03.12.2026: „die Aktion ist erst beendet, wenn der Account in Prophos steht“ / „Aufgabe pausiert und wartet auf E-Mail“):
--   nummer_muster  wie die neue Kontonummer der Firma aussieht (Regex, ganze Nummer) — eine falsch gelesene Nummer wird so nie angelegt
--   freigabe       'sofort' = neues Konto steht gleich nach dem Aktivieren da · 'mail' = die Firma gibt erst per E-Mail frei (Kette wartet, kein Fehler)
alter table public.ki_firma_ablauf add column if not exists nummer_muster text;
alter table public.ki_firma_ablauf add column if not exists freigabe text not null default 'sofort' check (freigabe in ('sofort', 'mail'));
update public.ki_firma_ablauf set nummer_muster = '^LFF\d{14}$' where firma = 'Lucid Trading' and ereignis = 'bestanden' and nummer_muster is null;
