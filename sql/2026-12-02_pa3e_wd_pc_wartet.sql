-- PA3e (02.12.2026, Prüfer-Stopp zu PA3d df3af55f): Merker für WD-Konten, die wegen „PC aus“ auf ihren Plan warten.
-- Bis PA3d lag der Merker in user_settings — dort darf jeder Login eigene Zeilen schreiben; eine Mitglieds-ID hätte eine Eingangszeile mit frei gewählten
-- Plan-Feldern (Kontrakte, TP, Symbol, Richtung) anlegen können, die der Railway-Takt wd_pc_wartet_tick dann am Planer-Gate vorbei über den internen POST
-- angelegt hätte. Jetzt eine eigene Tabelle: RLS an, KEINE Policy, alle Rechte für anon/authenticated entzogen — nur der Service-Key (Railway) liest und
-- schreibt. Geschrieben wird nur im POST /admin/wd-plaene NACH dem Planer-Gate (gleiche Vertrauensstufe wie der ursprüngliche POST).
-- Idempotent. Erst einspielen, dann den Code ausliefern (ohne Tabelle: Merken scheitert → Konto bleibt wie vor PA3d heute draußen, nie ein Plan ohne Gate).

create table if not exists public.wd_pc_wartet (
    konto_id    uuid        not null,
    tag         date        not null,
    user_id     uuid        not null,
    zeile       jsonb       not null default '{}'::jsonb,   -- Eingangszeile des Mac-POST (nach dem Gate), nur Railway liest sie
    angelegt_at timestamptz not null default now(),
    primary key (konto_id, tag)
);

alter table public.wd_pc_wartet enable row level security;
revoke all on table public.wd_pc_wartet from anon, authenticated;

comment on table public.wd_pc_wartet is
    'PA3e 02.12.2026: WD-Konten, deren PC beim Tageslauf aus war — wd_pc_wartet_tick legt den Plan nach der Rückkehr über den POST-Weg an. Nur Service-Key.';
