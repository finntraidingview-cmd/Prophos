-- XH10b Probe (03.12.2026, Slave 7) — läuft IMMER zurück (raise exception 'PROBE …'). Nicht einspielen, nur prüfen.
-- Aufruf: in EINER Anfrage zuerst den Inhalt von sql/2026-12-03_xh10b_eine_richtung_je_id.sql, dann diesen Block
-- (tools/selftest_xh5_firmen_verbund.py baut die Anfrage: --probe-sql). :uid = eine ID mit Konten bei FTMO, Lucid, FundedNext Futures, Apex,
-- Topstep, Tradeify und Blue Guardian und ohne offene Pläne; Konten werden aus accounts gelesen.
do $probe$
declare
  u uuid := ':uid';
  a_ftmo uuid; a_lucid uuid; a_fnf uuid; a_apex uuid; a_ts uuid; a_tf uuid; a_bg uuid;
  d date := (now() at time zone 'Europe/Berlin')::date + 6;          -- Probetag ohne echte Pläne (unten auf Mo–Fr geschoben, Wochenend-Trigger)
  d2 date;
  morgen date := (now() at time zone 'Europe/Berlin')::date + 1;
  p1 uuid := 'cccccccc-0000-4000-8000-000000000001';   -- FTMO Echo (gehedgt) buy 10:00
  p2 uuid := 'cccccccc-0000-4000-8000-000000000002';   -- Lucid Challenge tvv2 (ungehedgt) sell 12:00 → bleibt sell, FTMO wird sell
  p3 uuid := 'cccccccc-0000-4000-8000-000000000003';   -- FNF Futures WD-Farmer buy 15:00 → sell (MUSS 1: WD folgt)
  p4 uuid := 'cccccccc-0000-4000-8000-000000000004';   -- Apex Hand buy 18:00 → bleibt buy (Hand)
  p5 uuid := 'cccccccc-0000-4000-8000-000000000005';   -- Topstep offen sell (läuft) für Stufe 1 + Riegel
  p6 uuid := 'cccccccc-0000-4000-8000-000000000006';   -- BG Auto buy morgen 20:00 → sell (Stufe 1, Übernacht)
  p7 uuid := 'cccccccc-0000-4000-8000-000000000007';   -- d2: FTMO buy (aus) — bitgleich
  p8 uuid := 'cccccccc-0000-4000-8000-000000000008';   -- d2: Lucid sell (aus) — bitgleich
  p9 uuid := 'cccccccc-0000-4000-8000-000000000009';   -- d2 (an): Tradeify Funded-Planer buy 09:00 (Vorrang, fest)
  p10 uuid := 'cccccccc-0000-4000-8000-000000000010';  -- d2 (an): FTMO Echo sell 11:00 → buy (Stufe 2, Vorrang Tradeify)
  r1e text; r2e text; r3e text; frg timestamptz;
  r1 text; r1d text; r2 text; r3 text; r4 text; r6 text; r7 text; r8 text; r10 text; r1b text; r1c text;
  f_an jsonb; f_aus jsonb; f_ftmo_buy jsonb; n_aus int; n_aus2 int;
  tz text := 'Europe/Berlin';
begin
  set local lock_timeout = '3s';
  while extract(isodow from d) > 5 loop d := d + 1; end loop;
  d2 := d + 1;
  while extract(isodow from d2) > 5 loop d2 := d2 + 1; end loop;
  select id into a_ftmo from accounts where user_id = u and firm = 'FTMO' and deaktiviert_at is null order by created_at desc limit 1;
  select id into a_lucid from accounts where user_id = u and firm = 'Lucid Trading' and deaktiviert_at is null order by created_at desc limit 1;
  select id into a_fnf from accounts where user_id = u and firm = 'FundedNext Futures' and deaktiviert_at is null order by created_at desc limit 1;
  select id into a_apex from accounts where user_id = u and firm = 'Apex Trader' and deaktiviert_at is null order by created_at desc limit 1;
  select id into a_ts from accounts where user_id = u and firm = 'Topstep' and deaktiviert_at is null order by created_at desc limit 1;
  select id into a_tf from accounts where user_id = u and firm = 'Tradeify' and deaktiviert_at is null order by created_at desc limit 1;
  select id into a_bg from accounts where user_id = u and firm = 'Blue Guardian' and deaktiviert_at is null order by created_at desc limit 1;

  -- ── Teil 0: AUS (bitgleich XH11b): FTMO buy + Lucid sell am selben Tag bleiben, wie sie sind ──
  update public.firmen_verbund set an = false where name = 'Alle Firmen je ID';
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
  values (p7, u, a_ftmo, 'FTMO', 'XH10b-Probe FTMO aus', 'buy', 'planned', true, 'mt5', (d2::timestamp + interval '10 hours') at time zone tz, d2, 'Auto-Planer · XH10b-Probe');
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
  values (p8, u, a_lucid, 'Lucid Trading', 'XH10b-Probe Lucid aus', 'sell', 'planned', true, 'tvv2', (d2::timestamp + interval '12 hours') at time zone tz, d2, 'Auto-Planer · XH10b-Probe');
  select richtung into r7 from trade_plans where id = p7;
  select richtung into r8 from trade_plans where id = p8;
  delete from trade_plans where id in (p7, p8);
  -- Riegel AUS: Topstep sell offen sperrt FTMO buy nicht (andere Firma)
  -- started_at = now(): jüngste laufende Position der Probe-ID (echte Claims ≤ 15 min der ID würden sonst Stufe 1 stellen)
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, started_at, planned_for, notes)
  values (p5, u, a_ts, 'Topstep', 'XH10b-Probe Topstep offen', 'sell', 'open', true, 'tsv2', now() - interval '10 min', now(),
          (now() at time zone tz)::date, 'Auto-Planer · XH10b-Probe');
  f_aus := public.prophos_gegenrichtung_frei_konto(u, 'FTMO', 'buy', null, null);
  n_aus := (select count(*) from auto_plan_umplanung where plan_id in (p7, p8));

  -- ── AN ──
  update public.firmen_verbund set an = true where name = 'Alle Firmen je ID';
  f_an := public.prophos_gegenrichtung_frei_konto(u, 'FTMO', 'buy', null, null);   -- Topstep sell läuft → FTMO buy gesperrt
  -- Stufe 1: BG-Auto-Plan morgen 20:00 buy → sell (läuft Topstep sell)
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
  values (p6, u, a_bg, 'Blue Guardian', 'XH10b-Probe BG morgen', 'buy', 'planned', true, 'mt5', (morgen::timestamp + interval '20 hours') at time zone tz, morgen,
          'Auto-Planer · XH10b-Probe');
  select richtung into r6 from trade_plans where id = p6;
  delete from trade_plans where id in (p5, p6);

  -- Probetag d: FTMO gehedgt buy 10:00, dann Lucid ungehedgt sell 12:00 → beide sell; WD-Farmer FNF buy 15:00 → sell; Apex Hand buy bleibt buy
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
  values (p1, u, a_ftmo, 'FTMO', 'XH10b-Probe FTMO', 'buy', 'planned', true, 'mt5', (d::timestamp + interval '10 hours') at time zone tz, d, 'Auto-Planer · XH10b-Probe');
  select richtung into r1b from trade_plans where id = p1;   -- allein: bleibt buy
  update trade_plans set hedge_freigabe_at = now() where id = p1;   -- bestätigt → beim Drehen neu freigeben (Review-Fund 3)
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
  values (p2, u, a_lucid, 'Lucid Trading', 'XH10b-Probe Lucid', 'sell', 'planned', true, 'tvv2', (d::timestamp + interval '12 hours') at time zone tz, d, 'Auto-Planer · XH10b-Probe');
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
  values (p3, u, a_fnf, 'FundedNext Futures', 'XH10b-Probe FNF WD', 'buy', 'planned', false, 'tvv2', (d::timestamp + interval '15 hours') at time zone tz, d,
          'Winning-Day-Farmer · XH10b-Probe');
  select richtung, hedge_freigabe_at into r1, frg from trade_plans where id = p1;
  select richtung into r2 from trade_plans where id = p2;
  select richtung into r3 from trade_plans where id = p3;
  -- Ausgleich will FTMO auf buy drehen → abgelehnt (Tagesrichtung sell, Anker Lucid ungehedgt)
  update trade_plans set richtung = 'buy' where id = p1;
  select richtung into r1c from trade_plans where id = p1;
  -- Hand-Plan Apex buy (hand_werte_at) → bleibt buy (Hand wird nie gedreht)
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes, hand_werte_at)
  values (p4, u, a_apex, 'Apex Trader', 'XH10b-Probe Apex Hand', 'buy', 'planned', false, 'tvv2', (d::timestamp + interval '18 hours') at time zone tz, d,
          'XH10b-Probe Hand', now());
  select richtung into r4 from trade_plans where id = p4;
  select richtung into r1d from trade_plans where id = p1;   -- Hand-Plan zieht den Tag NICHT um
  -- Ausgleich dreht den ungehedgten Anker Lucid auf buy (erlaubt: nur gehedgte Anker) → a02 zieht FTMO + WD-FNF nach, Apex Hand bleibt
  update trade_plans set richtung = 'buy' where id = p2;
  select richtung into r2e from trade_plans where id = p2;
  select richtung into r1e from trade_plans where id = p1;
  select richtung into r3e from trade_plans where id = p3;
  -- Stufe 2 Vorrang: d2 Tradeify Funded-Planer buy 09:00 (fest, Vorrang), FTMO Echo sell 11:00 → buy
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
  values (p9, u, a_tf, 'Tradeify', 'XH10b-Probe Tradeify', 'buy', 'planned', false, 'tvv2', (d2::timestamp + interval '9 hours') at time zone tz, d2, 'Funded-Planer · XH10b-Probe');
  insert into trade_plans (id, user_id, master_account_id, master_firm, master_name, richtung, status, auto_plan, route, start_um, planned_for, notes)
  values (p10, u, a_ftmo, 'FTMO', 'XH10b-Probe FTMO d2', 'sell', 'planned', true, 'mt5', (d2::timestamp + interval '11 hours') at time zone tz, d2, 'Auto-Planer · XH10b-Probe');
  select richtung into r10 from trade_plans where id = p10;
  n_aus2 := (select count(*) from auto_plan_umplanung where plan_id in (p1, p2, p3, p10) and grund like '[Tagesrichtung]%');

  raise exception 'PROBE | AUS: FTMO % (buy) Lucid % (sell) Protokoll % (0) Riegel FTMO buy frei=% (true) | AN: Riegel FTMO buy frei=% (false) grund=% | Stufe1 BG morgen % (sell) | Tag d: FTMO allein % (buy) → nach Lucid % (sell), Lucid % (sell), WD-FNF % (sell), Ausgleich-Drehung FTMO→buy ergibt % (sell), Apex Hand % (buy), FTMO danach % (sell), Freigabe nach Drehung % (null) | Lucid→buy: Lucid % (buy) FTMO % (buy) FNF % (buy) | Vorrang d2: FTMO % (buy) | Tagesrichtung-Protokolle %',
    r7, r8, n_aus, f_aus->>'frei', f_an->>'frei', left(f_an->>'grund', 160), r6, r1b, r1, r2, r3, r1c, r4, r1d, coalesce(frg::text, 'null'), r2e, r1e, r3e, r10, n_aus2;
end $probe$;
