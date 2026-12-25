-- CME-FEIERTAG ALS START-RIEGEL (Finn 25.12.2026, Freitag = Weihnachten: „es wurden heute Trades geplant, die die ganze Zeit zu starten
-- versuchen … es sollen heute keine Trades gemacht werden“).
-- Befund: Der Markt ist seit Do 24.12. 12:15 Chicago zu (bis So 27.12. 17:00 Chicago). Die Start-Sperren kennen nur das Wochenende
-- (Frontend cmeWochenende, app.py cme_wochenende) — ein Feiertag unter der Woche gilt als normaler Handelstag. Folge heute Nacht:
-- 18 Puls-Läufe seit 00:40 UTC, TopstepX lehnte 9× ab („Trading is currently unavailable“), 3× Apex „Senden geklickt, Ergebnis unklar“,
-- 4× Tradeify/Lucid als „Order platziert“ gemeldet; die Topstep-Pläne versuchten es alle ~20 min neu.
-- Lösung an der Ursache, wirkt sofort auf allen PCs unabhängig vom Build: Riegel am Start-Claim (wie trade_plans_a00_konto_deaktiviert).
-- Kalender gerechnet statt Jahresliste, gleiche Regel wie prophos.html cmeFeiertagArt/cmeFeiertagZu (.2548):
--   'voll'  = ganzer Tag zu, Öffnung 17:00 (Neujahr, Karfreitag, Weihnachten; Sonntag → Montag, Weihnachten am Samstag → Freitag)
--   'halb'  = 12:00–17:00 zu (MLK, Presidents' Day, Memorial Day, Juneteenth, 4. Juli, Labor Day, Thanksgiving)
--   'frueh' = ab 12:15 zu (Heiligabend Mo–Fr, Freitag nach Thanksgiving)
--   dazu der Abend vor einem vollen Feiertag (Abendsitzung fällt aus).

create or replace function public.prophos_cme_feiertag_art(p_tag date)
returns text language plpgsql immutable set search_path to 'public' as $$
declare
  y int := extract(year from p_tag)::int;
  mo int := extract(month from p_tag)::int;
  d int := extract(day from p_tag)::int;
  w int := extract(dow from p_tag)::int;
  a int; b int; c int; h int; l int; m2 int; ostern date; thanks int;
begin
  -- fester Tag mit Verlegung: Sonntag → Montag; Samstag → Freitag davor nur bei Weihnachten/Juneteenth/4. Juli (Neujahr am Samstag: keine Verlegung)
  if p_tag = (select case extract(dow from t)::int when 0 then t + 1 else t end from (select make_date(y, 1, 1) t) x where extract(dow from t)::int <> 6) then return 'voll'; end if;
  if p_tag = (select case extract(dow from t)::int when 0 then t + 1 when 6 then t - 1 else t end from (select make_date(y, 12, 25) t) x) then return 'voll'; end if;
  a := y % 19; b := y / 100; c := y % 100;
  h := (19 * a + b - b / 4 - (b - (b + 8) / 25 + 1) / 3 + 15) % 30;
  l := (32 + 2 * (b % 4) + 2 * (c / 4) - h - (c % 4)) % 7;
  m2 := (a + 11 * h + 22 * l) / 451;
  ostern := make_date(y, (h + l - 7 * m2 + 114) / 31, ((h + l - 7 * m2 + 114) % 31) + 1);
  if p_tag = ostern - 2 then return 'voll'; end if;
  thanks := 1 + ((4 - extract(dow from make_date(y, 11, 1))::int + 7) % 7) + 21;                                   -- 4. Donnerstag im November
  if (mo = 1 and w = 1 and d between 15 and 21)                                                                  -- MLK: 3. Montag im Januar
     or (mo = 2 and w = 1 and d between 15 and 21)                                                               -- Presidents' Day: 3. Montag im Februar
     or (mo = 5 and w = 1 and d >= 25)                                                                           -- Memorial Day: letzter Montag im Mai
     or p_tag = (select case extract(dow from t)::int when 0 then t + 1 when 6 then t - 1 else t end from (select make_date(y, 6, 19) t) x)
     or p_tag = (select case extract(dow from t)::int when 0 then t + 1 when 6 then t - 1 else t end from (select make_date(y, 7, 4) t) x)
     or (mo = 9 and w = 1 and d <= 7)                                                                            -- Labor Day: 1. Montag im September
     or (mo = 11 and d = thanks) then
    return 'halb';
  end if;
  if (mo = 12 and d = 24 and w between 1 and 5) or (mo = 11 and d = thanks + 1) then return 'frueh'; end if;
  return '';
end $$;

create or replace function public.prophos_cme_feiertag_zu(p_jetzt timestamptz default now())
returns boolean language plpgsql stable set search_path to 'public' as $$
declare
  lt timestamp := p_jetzt at time zone 'America/Chicago';
  m int := extract(hour from lt)::int * 60 + extract(minute from lt)::int;
  art text := public.prophos_cme_feiertag_art(lt::date);
begin
  if art = 'voll' then return m < 17 * 60; end if;
  if art = 'halb' then return m >= 12 * 60 and m < 17 * 60; end if;
  if art = 'frueh' then return m >= 12 * 60 + 15; end if;
  return m >= 17 * 60 and public.prophos_cme_feiertag_art(lt::date + 1) = 'voll';
end $$;

-- Nächste Öffnung nach einer Feiertags-Schließung: 5 min nach dem ersten Zeitpunkt, an dem weder Feiertag noch Wochenende noch Tagespause
-- (15:55–17:00 Chicago, wie WE1/MP1 mit 5 min Puffer) gilt. Höchstens 10 Tage voraus.
create or replace function public.prophos_cme_naechste_oeffnung(p_jetzt timestamptz default now())
returns timestamptz language plpgsql stable set search_path to 'public' as $$
declare
  t timestamptz := date_trunc('minute', p_jetzt);
  lt timestamp; w int; m int;
begin
  for i in 1..2880 loop
    lt := t at time zone 'America/Chicago'; w := extract(dow from lt)::int; m := extract(hour from lt)::int * 60 + extract(minute from lt)::int;
    exit when not (public.prophos_cme_feiertag_zu(t) or w = 6 or (w = 5 and m >= 955) or (w = 0 and m < 1020) or (m >= 955 and m < 1020));
    t := t + interval '5 minutes';
  end loop;
  return t + interval '5 minutes';
end $$;

-- Riegel am Start-Claim: an einem CME-Feiertag startet KEIN Plan (weder zur Startzeit noch von Hand). Der Plan bleibt geplant, sein Start
-- rückt hinter die nächste Öffnung (gestreut 0–15 min, Jitter-Regel) — so wärmt auch kein Tab den ganzen Feiertag über vor.
create or replace function public.trade_plans_feiertag()
returns trigger language plpgsql security definer set search_path to 'public' as $$
declare
  ziel timestamptz;
begin
  if new.status is distinct from 'planned' or not public.prophos_cme_feiertag_zu(now()) then
    return new;
  end if;
  ziel := public.prophos_cme_naechste_oeffnung(now()) + make_interval(secs => floor(random() * 900));
  update public.trade_plans
     set start_um = ziel,
         mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
           'art', 'feiertag', 'text', 'CME-Feiertag (Markt zu) — kein Start, der Plan bleibt geplant', 'at', now(), 'naechster', ziel,
           'start_um_war', coalesce(mt5_baseline->'start_sperre'->'start_um_war', to_jsonb(old.start_um))))
   where id = new.id;
  return null;
end $$;

drop trigger if exists trade_plans_a00_feiertag on public.trade_plans;
create trigger trade_plans_a00_feiertag before update of start_um_gestartet_at on public.trade_plans
  for each row when (old.start_um_gestartet_at is null and new.start_um_gestartet_at is not null)
  execute function public.trade_plans_feiertag();

-- Einmalig heute: alle geplanten, noch nicht gelaufenen Pläne mit Start in der Schließung sofort hinter die Öffnung legen (sonst wärmt jeder
-- noch einmal vor, bevor der Riegel greift). Alten Start-Claim leeren (Falle aus den Puls-Pausen: alter Claim startet später unerwartet);
-- Claims der Art 'verbrauch' bleiben unberührt.
update public.trade_plans
   set start_um = public.prophos_cme_naechste_oeffnung(now()) + make_interval(secs => floor(random() * 900)),
       start_um_gestartet_at = case when start_claim_art = 'verbrauch' then start_um_gestartet_at else null end,
       mt5_baseline = coalesce(mt5_baseline, '{}'::jsonb) || jsonb_build_object('start_sperre', jsonb_build_object(
         'art', 'feiertag', 'text', 'CME-Feiertag (Markt zu) — kein Start, der Plan bleibt geplant', 'at', now(), 'start_um_war', start_um))
 where status = 'planned' and started_at is null and start_um is not null
   and start_um < public.prophos_cme_naechste_oeffnung(now())
   and public.prophos_cme_feiertag_zu(now());
