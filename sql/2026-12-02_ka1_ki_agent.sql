-- KA1 (02.12.2026): PC-Agent Version 0 — Prophos-Teil. Finn: „Ich lasse es gleich bauen … echte Mausklicks und Prophos–Kopf–Helfer … Learning by Doing“.
-- PROPHOS gibt Auftrag + Freigabe · KOPF (ki_kopf.py + Claude-API, Railway) entscheidet jeden Schritt · HELFER (pc-helfer/, je Windows-PC) macht Foto + echte Maus/Tastatur.
-- Tabellen nur für den Service-Key (RLS an, KEINE Policies → anon/authenticated sehen nichts). Fotos im privaten Bucket ki-fotos (nie öffentlich).
-- Schalter ki_einstellung (eine Zeile id 1): Standard AUS, ohne PC in der Liste passiert auf keinem PC etwas. Idempotent. Nicht von Slaves einspielen.

create table if not exists public.ki_auftraege (
  id uuid primary key default gen_random_uuid(),
  art text not null,
  pc_id text not null,
  user_id uuid,
  account_id uuid,
  status text not null default 'offen' check (status in ('offen', 'laeuft', 'wartet', 'braucht_finn', 'fertig', 'fehler', 'abgebrochen')),
  auftrag text not null,
  kontext jsonb not null default '{}'::jsonb,
  merkzettel jsonb not null default '{}'::jsonb,
  wartet_bis timestamptz,
  ergebnis jsonb,
  erstellt_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists ki_auftraege_pc_status on public.ki_auftraege (pc_id, status);
-- KA2-Kopf: höchstens EIN laufender Auftrag je PC (zwei Läufe am selben Bildschirm wären Chaos) — ki_auftrag_naechster fängt den Konflikt ab
create unique index if not exists ki_auftraege_ein_laufender_je_pc on public.ki_auftraege (pc_id) where status = 'laeuft';

create table if not exists public.ki_schritte (
  id uuid primary key default gen_random_uuid(),
  auftrag_id uuid not null references public.ki_auftraege (id) on delete cascade,
  nr int not null,
  status text not null default 'wartet_helfer' check (status in ('wartet_helfer', 'beim_helfer', 'erledigt', 'verworfen')),
  aktion jsonb not null,
  begruendung text,
  foto_pfad text,
  ergebnis jsonb,
  erstellt_at timestamptz not null default now(),
  erledigt_at timestamptz,
  unique (auftrag_id, nr)
);
create index if not exists ki_schritte_auftrag_status on public.ki_schritte (auftrag_id, status);

-- ki_wissen (Prüfung Kopf KA2): der Kopf schreibt gelernte Wege nur als VORSCHLAG; gelesen wird nur FREIGEGEBENES (Freigabe über die Admin-Tür, nur „Finn +
-- Pascal“). Je firma+aufgabe höchstens EIN freigegebener Eintrag (Teil-Unique-Index); Vorschläge und verworfene beliebig viele. Start-Wissen
-- (sql/2026-12-02_ka2_ki_wissen_start.sql: firma, aufgabe, inhalt, version) bekommt den Standard status = 'freigegeben'.
create table if not exists public.ki_wissen (
  id uuid primary key default gen_random_uuid(),
  firma text not null,
  aufgabe text not null,
  inhalt text not null default '',
  version int not null default 1,
  status text not null default 'freigegeben' check (status in ('vorschlag', 'freigegeben', 'verworfen')),
  quelle_auftrag uuid,
  erstellt_at timestamptz not null default now(),
  freigegeben_von text,
  freigegeben_at timestamptz,
  updated_at timestamptz not null default now()
);
create unique index if not exists ki_wissen_ein_freigegebener on public.ki_wissen (firma, aufgabe) where status = 'freigegeben';
create index if not exists ki_wissen_firma_aufgabe on public.ki_wissen (firma, aufgabe, status);

-- Freigeben in EINER Transaktion (Prüfer KA1): Vorschlag sperren, alten freigegebenen verwerfen, Vorschlag freigeben → neue Zeile als jsonb | null
create or replace function public.ki_wissen_freigeben(p_id uuid, p_von text) returns jsonb language plpgsql security invoker as $$
declare z public.ki_wissen;
begin
  select * into z from public.ki_wissen where id = p_id and status = 'vorschlag' for update;
  if not found then return null; end if;
  perform 1 from public.ki_wissen where firma = z.firma and aufgabe = z.aufgabe and status = 'freigegeben' for update;
  update public.ki_wissen set status = 'verworfen' where firma = z.firma and aufgabe = z.aufgabe and status = 'freigegeben';
  update public.ki_wissen set status = 'freigegeben', freigegeben_von = p_von, freigegeben_at = now() where id = p_id returning * into z;
  return to_jsonb(z);
end $$;
revoke all on function public.ki_wissen_freigeben(uuid, text) from public, anon, authenticated;

create table if not exists public.ki_einstellung (
  id int primary key check (id = 1),
  wert jsonb not null default '{"an": false, "pcs": [], "start_vorlauf_min": 45, "tagesdeckel_usd": 10}'::jsonb,
  updated_at timestamptz not null default now()
);
insert into public.ki_einstellung (id) values (1) on conflict (id) do nothing;

-- updated_at von selbst (wie trade_plans) — der Kopf/Helfer-Weg nutzt es nicht als Guard, nur zur Anzeige
create or replace function public.ki_updated_at_setzen() returns trigger language plpgsql as $$
begin new.updated_at := now(); return new; end $$;
drop trigger if exists ki_auftraege_updated_at on public.ki_auftraege;
create trigger ki_auftraege_updated_at before update on public.ki_auftraege for each row execute function public.ki_updated_at_setzen();
drop trigger if exists ki_wissen_updated_at on public.ki_wissen;
create trigger ki_wissen_updated_at before update on public.ki_wissen for each row execute function public.ki_updated_at_setzen();

-- RLS: nur Service-Key (keine Policies)
alter table public.ki_auftraege enable row level security;
alter table public.ki_schritte enable row level security;
alter table public.ki_wissen enable row level security;
alter table public.ki_einstellung enable row level security;
revoke all on public.ki_auftraege, public.ki_schritte, public.ki_wissen, public.ki_einstellung from anon, authenticated;

-- Privater Bucket für die Helfer-Fotos (Pfad pc_id/JJJJ-MM-TT/auftrag/nr.jpg), Abruf nur über befristete Links der Admin-Tür
insert into storage.buckets (id, name, public) values ('ki-fotos', 'ki-fotos', false)
on conflict (id) do update set public = false;

-- Kontrolle:
-- select wert from ki_einstellung where id = 1;   → {"an": false, "pcs": [], "start_vorlauf_min": 45, "tagesdeckel_usd": 10}
-- select relrowsecurity from pg_class where relname in ('ki_auftraege', 'ki_schritte', 'ki_wissen', 'ki_einstellung');   → alle true
-- select id, public from storage.buckets where id = 'ki-fotos';   → public false
-- Einschalten für Finns Test-PC (erst nach Freigabe):
-- update ki_einstellung set wert = jsonb_set(jsonb_set(wert, '{an}', 'true'), '{pcs}', '["pc-xxxxxx"]') where id = 1;
