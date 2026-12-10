-- FLOTTE OHNE RING (10.12.2026, Lade-Prüfung). Anlass: pg_stat_statements seit 16.11. — `SELECT mt5_live_flotte.* WHERE updated_at >= $1`
-- = 2,45 Mio. Aufrufe, 152.947 s, 27 % der gesamten DB-Zeit (Platz 1). Je Antwort 281 Zeilen / 1,85 MB JSON, davon 1,33 MB der Ring
-- status.hedge_solo_zu (letzte 20 Hedge-Abschlüsse): gefüllt in jeder Zeile, aber nur ein Ring je PC (19 PCs, 14 verschiedene Ringe).
-- Gelesen wird der Ring aus diesen Zeilen nur am Mac/Handy bei einem eigenen offenen Fusion-Hedge (hedgeSoloZuFinden).
--
-- Zwei NEUE Sichten, die alte mt5_live_flotte bleibt unverändert (Tabs mit altem Build und der Rückfall im neuen Build lesen sie weiter):
--   mt5_live_flotte2 = mt5_live_flotte ohne status.hedge_solo_zu (Flotten-Abruf alle 5 s, mt5FlotteZeilen)
--   mt5_live_ring    = je PC × Hedge-Konto die frischeste Zeile, nur der Ring (hedgeRingNachladen, nur bei offenem Hedge, alle 5–8 s)
-- security_invoker: die RLS „mt5_live read“ gilt unverändert für den Aufrufer. Schreiber bleiben auf mt5_live. Idempotent.
--
-- Reihenfolge: SQL darf vor oder nach dem Push kommen — fehlt eine der Sichten, liest das Frontend 10 min die alte Sicht mit Ring.
-- Rückbau: drop view if exists public.mt5_live_ring; drop view if exists public.mt5_live_flotte2; notify pgrst, 'reload schema';
--          (das Frontend fällt dann von selbst auf mt5_live_flotte zurück)

create or replace view public.mt5_live_flotte2
with (security_invoker = true)
as
select id, pc_name, config_file, instance, master_login, hedge_login, alive,
       status - array['panel_lauf', 'mt5_update', 'kurs_bruecke', 'hedge_solo_zu'] as status,
       updated_at
from public.mt5_live;

comment on view public.mt5_live_flotte2 is
  'Schlanke Lese-Sicht für die Flotten-Abfragen (10.12.2026): mt5_live ohne status.panel_lauf/mt5_update/kurs_bruecke/hedge_solo_zu. Ring getrennt in mt5_live_ring. RLS von mt5_live gilt (security_invoker).';

create or replace view public.mt5_live_ring
with (security_invoker = true)
as
select distinct on (pc_name, hedge_login)
       pc_name, hedge_login, alive, updated_at,
       status -> 'hedge_solo_zu' as hedge_solo_zu
from public.mt5_live
order by pc_name, hedge_login, updated_at desc;

comment on view public.mt5_live_ring is
  'Ring der letzten Hedge-Abschlüsse (status.hedge_solo_zu), eine Zeile je PC × Hedge-Konto (10.12.2026). Leser: hedgeRingNachladen in prophos.html. RLS von mt5_live gilt (security_invoker).';

revoke all on public.mt5_live_flotte2 from public, anon;
revoke all on public.mt5_live_ring from public, anon;
grant select on public.mt5_live_flotte2 to authenticated;
grant select on public.mt5_live_ring to authenticated;

notify pgrst, 'reload schema';
