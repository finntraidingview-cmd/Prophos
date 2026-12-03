-- XH9 Schritt 1 (03.12.2026, Finn): Handels-Würfel je FIRMA — Blue Guardian + Tradeify CFD „Pausentag 50 %“ (50 % der Konto-Tage ohne Trade).
-- Braucht den Code aus XH9 (app.py tw_firma_pct / tw_pause_grund liest Zeilen planer 'firma:<Schlüssel>'). Ohne den Code sind die Zeilen wirkungslos
-- (tw_werte las bisher nur die bekannten Planer) — die Reihenfolge ist trotzdem: Code live → diese Datei → Schritt 2.
-- Gilt für alle Planer (Challenge CFD, Funded CFD, Nachplanen). Der Firmen-Wurf TW3 (firma_je_id 90 %, nur HT) bleibt davor: HT handelt so bei BG/TCFD
-- ≈ 0,9 × 55 % ≈ 50 % (Wert 55), Emin (ohne firma_je_id-Zeile) mit Wert 50 → 50 %.
-- Vorher: keine Zeile je Firma (= Planer-Wert challenge_cfd 85 / funded_cfd 85 für HT; Emin ohne Zeilen = 100).
-- Idempotent.

-- Check-Constraint um die Firmen-Zeilen erweitern (die bekannten Planer-Namen bleiben erlaubt)
alter table public.planer_handel_wuerfel drop constraint if exists planer_handel_wuerfel_planer_check;
alter table public.planer_handel_wuerfel add constraint planer_handel_wuerfel_planer_check
  check (planer = any (array['challenge_cfd', 'challenge_futures', 'funded_cfd', 'funded_futures', 'winning_days', 'firma_je_id', 'topstep_ein_trade'])
         or planer ~ '^firma:[a-z0-9]+$');

insert into public.planer_handel_wuerfel (planer, gruppe, pct, updated_at)
values ('firma:blueguardian', '', 55, now()),   -- HT: Firmen-Wurf TW3 90 % davor → wirksam 0,9 × 55 % ≈ 50 % (Master 03.12.)
       ('firma:tradeifycfd', '', 55, now()),
       ('firma:blueguardian', '90c616f3-3ec1-49cb-b3ba-8a267d0a43df', 50, now()),   -- Unternehmen Emin (erbt nicht vom Standard)
       ('firma:tradeifycfd', '90c616f3-3ec1-49cb-b3ba-8a267d0a43df', 50, now())
on conflict (planer, gruppe) do update set pct = excluded.pct, updated_at = now();

-- Kontrolle: select * from public.planer_handel_wuerfel order by planer, gruppe;
-- Rückweg (Firmen-Wert weg = wieder der Planer-Wert):
-- delete from public.planer_handel_wuerfel where planer in ('firma:blueguardian', 'firma:tradeifycfd');
