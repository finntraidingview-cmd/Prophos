-- GEGENHEDGE-RIEGEL: LAUFENDEN AUFSCHUB NICHT NEU WÜRFELN (10.12.2026, Prüfung „richtung-drehen“, Fund 2).
--
-- Anlass: Der Claim-Riegel trade_plans_gegenhedge würfelt im Verbund-Zweig (Nicht-CFD, Gegenrichtung einer ANDEREN Firma derselben ID offen) bei
-- JEDEM abgelehnten Claim eine neue Startzeit (now() + 5–60 min), schreibt start_um + start_sperre neu und legt eine Zeile in auto_plan_umplanung an.
-- Winning-Day-Farmer-Pläne ab Kettenposition 2 claimen aber alle 30–60 s erneut (suKetteFrei zählt die eigene Startzeit nicht, Bremse nur
-- _suClaimPause) — der gesetzte Aufschub wurde nie abgewartet:
--   Plan e79cee3a (04.12.): 139 „[Verbund]“-Zeilen in 119 min, Median-Abstand 49 s; f5ec14eb (09.12.): 108 in 92 min; b8bb9f10: 87 in 90 min.
-- Folge: start_um springt, Protokollflut, aufgeblähter versuche-Zähler (108 bzw. 29 an den geprüften Plänen).
--
-- Änderung (nur dieser eine Block, nur im Verbund-Zweig): steht am Plan schon start_sperre {art 'richtung', verbund true, status 'wartet'} mit
-- naechster in der Zukunft, wird der Claim nur abgelehnt (return null) — kein neues Ziel, kein Schreiben, keine Protokollzeile.
--   · Die Stelle liegt im Zweig „prophos_gegenrichtung_frei = nicht frei“: ist die Gegenposition zu, startet der Plan wie bisher beim nächsten Versuch.
--   · Sie liegt NACH der Aufgabe (now() >= ende): die Obergrenze max_roll_min greift weiter pünktlich.
--   · Sie hängt an start_sperre.naechster, nicht an start_um — wirkt also auch, wenn der WD-Abgleich start_um auf die Blockzeit zurückgezogen hat.
--   · „erst“ (Fensterbeginn) bleibt unangetastet: die Bedingung naechster = start_um schützt von Hand neu gesetzte Uhrzeiten.
--   · CFD-Zweig, der allgemeine Zweig „gleiche ID“ und der 90-s-Gegenhedge bleiben unverändert. Es startet dadurch nie etwas, das vorher nicht startete.
--
-- Technik: die Funktion wird NICHT abgetippt, sondern der Live-Stand (pg_get_functiondef) um den Block ergänzt — passt die Ankerstelle nicht genau
-- einmal, bricht die Datei ab und ändert nichts. Wiederholbar (Marke „KEIN NEUWÜRFELN“ schon drin → nichts zu tun).
--
-- Rückbau: den Block zwischen den beiden Marken-Zeilen „KEIN NEUWÜRFELN (10.12.2026)“ … „Ende KEIN NEUWÜRFELN“ aus der Funktion löschen
--          (do-Block am Ende dieser Datei, auskommentiert).

do $patch$
declare
  def   text;
  anker text := E'        if ziel > ende then\n          ziel := ende + make_interval(secs => floor(random() * 60));';
  block text := $neu$        -- KEIN NEUWÜRFELN (10.12.2026): der gesetzte Aufschub läuft noch → Claim nur ablehnen. Farmer-Kettenpläne claimen alle 30–60 s
        -- (e79cee3a: 139 Protokollzeilen in 119 min) — start_um, start_sperre und Protokoll bleiben, wie der erste Versuch sie gesetzt hat.
        if ss->>'art' = 'richtung' and ss->>'verbund' = 'true' and ss->>'status' = 'wartet'
           and (ss->>'naechster') is not null and (ss->>'naechster')::timestamptz > now() then
          return null;
        end if;
        -- Ende KEIN NEUWÜRFELN
$neu$;
  n int;
begin
  select pg_get_functiondef('public.trade_plans_gegenhedge()'::regprocedure) into def;
  if position('KEIN NEUWÜRFELN (10.12.2026)' in def) > 0 then
    raise notice 'trade_plans_gegenhedge: Block schon vorhanden — nichts zu tun';
    return;
  end if;
  n := (length(def) - length(replace(def, anker, ''))) / length(anker);
  if n <> 1 then
    raise exception 'trade_plans_gegenhedge: Ankerstelle % mal gefunden (erwartet 1) — Funktion hat sich geändert, nichts geändert', n;
  end if;
  execute replace(def, anker, block || anker);
end $patch$;

-- Kontrolle (nur lesen): muss 1 liefern
-- select (pg_get_functiondef('public.trade_plans_gegenhedge()'::regprocedure) like '%KEIN NEUWÜRFELN (10.12.2026)%')::int;

-- Rückbau (bei Bedarf einkommentieren):
-- do $rueck$
-- declare def text; a int; b int; ende text := E'        -- Ende KEIN NEUWÜRFELN\n';
-- begin
--   select pg_get_functiondef('public.trade_plans_gegenhedge()'::regprocedure) into def;
--   a := position('        -- KEIN NEUWÜRFELN (10.12.2026)' in def);
--   b := position(ende in def);
--   if a = 0 or b = 0 then raise notice 'Block nicht vorhanden'; return; end if;
--   execute substr(def, 1, a - 1) || substr(def, b + length(ende));
-- end $rueck$;
