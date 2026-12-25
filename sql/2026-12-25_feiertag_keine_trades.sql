-- Feiertag 25.12.2026: keine Trades (Finn 24.12.2026 ~20:00 Dubai: „morgen ist Feiertag, also keine Trades machen").
-- Die Planer kennen keine Feiertage (mp1_marktpause: nur tägliche Pause + Wochenende). Sperre deshalb über
-- accounts.handeln_ab = 28.12. (Montag) für ALLE aktiven Konten beider Unternehmen: Challenge-, Gruppen-, Funded-,
-- Funded-CFD-Planer und die WD-Plan-Anlage lassen ein Konto aus, solange handeln_ab > Plantag (ap_erst_morgen) —
-- Plantag 25.12. (und das Wochenende) fällt weg, ab Plantag 28.12. läuft alles von selbst wieder. Kein Planer-Schalter
-- angefasst, nichts gelöscht. Für den 25.12. lag beim Einspielen noch kein Plan vor.

-- Vorher-Stand sichern (Funded-Konten stehen seit heute Mittag auf 25.12., s. sql/2026-12-24_funded_planer_heute_aus.sql).
create table if not exists public.feiertag_20261225_handeln_ab as
  select a.id, a.handeln_ab from public.accounts a
   where a.deaktiviert_at is null and (a.handeln_ab is null or a.handeln_ab < date '2026-12-28');
alter table public.feiertag_20261225_handeln_ab enable row level security;

update public.accounts set handeln_ab = date '2026-12-28'
 where id in (select id from public.feiertag_20261225_handeln_ab);

-- RÜCKWEG (nur falls am 25.12. doch gehandelt werden soll — sonst nichts nötig):
-- update public.accounts a set handeln_ab = w.handeln_ab from public.feiertag_20261225_handeln_ab w where a.id = w.id;
-- Aufräumen später: drop table public.feiertag_20261225_handeln_ab; drop table public.funded_heute_aus_20261224;

-- NACHTRAG: ein bestätigter Challenge-Plan stand schon auf dem Feiertag (Tradeify …0295212281, HT, Auto-Planer
-- „letzter Trade", planned_for 23.12., Start 25.12. 15:32 Dubai) — Start um 3 Tage auf Mo 28.12. 15:32 Dubai geschoben.
update public.trade_plans set start_um = start_um + interval '3 days'
 where id = 'f5d3cf84-2218-4ad2-8abb-b3d381710db7' and status = 'planned' and started_at is null;
-- Der WD-Tagesplan für den 25.12. (wd_tagesplan, 6 Zeilen „geplant") bleibt stehen: die Plan-Anlage (POST WD-Pläne) lässt
-- die Konten über handeln_ab aus — nichts daran geändert.

-- NACHTRAG 25.12.2026 ~13:50 Dubai (Finn: „es ist heute bank holiday, es sollen keine pläne gestartet werden etc nix"):
-- Die handeln_ab-Sperre hatte zwei Löcher. (a) Der WD-Farmer hat trotzdem gestartet: 7 WD-Pläne seit 04:40 Dubai auf „open"
-- (Hedge bei Fusion jedes Mal „Market closed" abgelehnt), TopstepX lehnte 9 Orders ab. (b) Ein HEUTE angelegtes Konto
-- (Julian, Lucid Funded 62e58eab, 13:39 Dubai) hatte handeln_ab leer → Funded-Planer plante es um 13:45 für 15:31 Dubai.
-- 1) Die zwei noch geplanten Pläne von Julian (FundedNext Futures WD 5eb821b6, Lucid Funded 2aee1e20): unbestätigt + puls_pause.
update public.trade_plans
   set auto_bestaetigt_at = null,
       mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('puls_pause', jsonb_build_object(
         'at', to_char(now() at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
         'grund', 'Feiertag 25.12.2026 — keine Starts (Finn 25.12.2026)',
         'bestaetigt_war', auto_bestaetigt_at is not null))
 where id in ('5eb821b6-2d5c-484e-8bb4-ef9b3983eaff','2aee1e20-3e03-4e04-a2c8-3fabf7a927cd')
   and status = 'planned' and started_at is null and start_um_gestartet_at is null
   and not (coalesce(mt5_baseline, '{}'::jsonb) ? 'puls_pause');
-- 2) Heute neu angelegte Konten nachziehen (Vorher-Stand in dieselbe Sicherungstabelle) — bei weiteren neuen Konten heute wiederholen.
insert into public.feiertag_20261225_handeln_ab (id, handeln_ab)
  select a.id, a.handeln_ab from public.accounts a
   where a.deaktiviert_at is null and (a.handeln_ab is null or a.handeln_ab < date '2026-12-28')
     and a.id not in (select id from public.feiertag_20261225_handeln_ab);
update public.accounts set handeln_ab = date '2026-12-28'
 where deaktiviert_at is null and (handeln_ab is null or handeln_ab < date '2026-12-28');
-- Die 7 offenen WD-Pläne (a8395198, 7bb66912, fb6ba33a, f7c32e9e, 4f8d61aa, 70f3e781, 2aa84cca) sind NICHT angefasst — erst am Konto prüfen.
