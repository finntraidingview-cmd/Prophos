-- Topstep-Pläne (tsv2) folgen der Tagesrichtung der ID (Finn 14.12.2026: „such bitte den Fehler, warum die nicht gestartet sind, und fix es in
-- Zukunft, dass die auch clean starten“).
-- Befund 14.12.: Julian Tihar · Topstep …0209 und …1053 (SHORT) und Carsten · Topstep …1984 (LONG) starteten nie — Riegel „[Verbund] Gegenrichtung
-- noch offen … eine Richtung je ID: Alle Firmen je ID“, nach 90 min aufgegeben. Ursache: XH10b (03.12.2026) richtet alle Pläne einer ID auf EINE
-- Tagesrichtung aus, nahm aber Topstep (route tsv2) aus („Topstep (tsv2: Polar/Kette) bleiben fest“). Die Topstep-Kette würfelt ihre Richtung je
-- Plan frei (app.py ap_kette: richtungen shuffle, Trade 2 nicht an Trade 1 gebunden), Polar hat längst die eigene Route 'polar' — die Ausnahme
-- schützt nichts mehr, erzeugt aber feste Gegen-Anker: an Julians Tag waren 27 Pläne LONG ausgerichtet und zwei Topstep-Shorts standen dagegen.
-- Jetzt: tsv2 ist drehbar wie jede andere Futures-Challenge (Insert-Trigger, Gruppen-Trigger und Ausrichten benutzen diese eine Funktion).
-- Unverändert fest: Vorrang-Firma (Tradeify), Recoverer, Hand-Richtung, geschützte Funded-Richtung, alles Geclaimte/Gestartete.
-- Gedrehte Pläne verlieren wie bisher hedge_freigabe_at (neu freigeben; HT/Emin: Auto-Bestätigen).
-- Rückweg: Zeile „and coalesce(p.route, '') <> 'tsv2'“ wieder einfügen (sql/2026-12-03_xh10b_eine_richtung_je_id.sql).
create or replace function public.prophos_plan_drehbar(p public.trade_plans, p_vorrang text[] default '{}'::text[])
returns boolean language sql stable set search_path to 'public' as $$
  select p.status = 'planned' and p.richtung in ('buy', 'sell')
     and p.start_um_gestartet_at is null and p.orbit_gesendet_at is null and p.started_at is null
     and coalesce(p.start_claim_art, '') <> 'verbrauch'
     and p.hand_werte_at is null
     and coalesce(p.mt5_baseline->'richtung_hand'->>'nach', '') is distinct from p.richtung
     and coalesce(p.mt5_baseline->'funded_plan'->>'richtung_geschuetzt', 'false') <> 'true'
     and coalesce(p.mt5_baseline->>'wd_recoverer', '') in ('', 'false', 'null')
     and not (public.prophos_firma_key(p.master_firm) = any (coalesce(p_vorrang, '{}'::text[])))
     and (coalesce(p.auto_plan, false)
          or coalesce(p.mt5_baseline->'funded_plan'->>'art', '') = 'cfd'
          or coalesce(p.notes, '') ~ '^(Winning-Day-Farmer|Funded-Planer|Striking Apex)')
$$;

-- Heute + morgen einmal ausrichten (dreht nur drehbare, geplante Pläne; nahe Starts nur, wenn die Zielrichtung nicht gerade gesperrt ist).
select public.prophos_tagesrichtung_ausrichten(null, null, 'Topstep drehbar 14.12.');
