-- XH2 (03.12.2026, Slave 1 im Auftrag Master): heutige Blue-Guardian ↔ Tradeify-CFD-Kollisionen derselben ID entzerren.
-- Anlass: Julian (Emins Gruppe) — Tradeify-CFD-Konto …2456 gesperrt/aberkannt wegen Cross-Hedge mit Blue Guardian
-- (BG …4068 long, TCFD …2456 gleichzeitig short; Auswertung XH1). Finn 03.12.: Blue Guardian und Tradeify CFD gehören zusammen.
-- Der Gegenrichtungs-Riegel prüft nur dieselbe Firma (prophos_firma_key) — BG und TCFD sind getrennte Schlüssel, deshalb von Hand.
-- Regel: je ID den SPÄTEREN der gegenläufigen Pläne so verschieben, dass er frühestens 150 min nach dem Start des früheren
-- beginnt (+0–20 min Jitter, fest eingetragen). Nur Status 'planned', nur Startzeit — keine Richtung, nichts gelöscht.
-- Gehalten: PC-Regel (kein anderer Start derselben ID ± 3 min), Gegenrichtung derselben ID × Firma ± 30 min, Firmen-Abstand
-- 1 min zu anderen IDs der Gruppe (hält zusätzlich der DB-Trigger am Start), Planer-Fenster des Tages (≤ 18:00 Dubai).
-- Idempotent: jedes UPDATE greift nur, solange der Plan noch 'planned' ist UND noch die alte Startzeit hat.
-- Jede Verschiebung wird in auto_plan_umplanung protokolliert (quelle 'start', Grund „[XH2 BG↔TCFD] …“).

-- ═══ Block 1: Chris (HT) — sofort einspielbar ═══
-- Partner: Tradeify CFD 100k …7707 SELL 03:12 Dubai (c2c331cc) bleibt.
-- Verschoben: Blue Guardian 100k …2314 BUY (59b90725) 03:38 → 06:17 Dubai (= 03:12 + 150 min + 15 min Jitter).
-- Geprüft: Chris-Starts 05:05 BG …3902 SELL (72 min davor, Gegenrichtung gleiche Firma > 30 min; läuft er noch, hält der
-- Gegenrichtungs-Riegel den Start), 06:44 Lucid, 07:19 FTMO Futures, 07:35 BG …2316 SELL (78 min danach); keine HT-BG-Starts 06:16–06:18.
with u as (
  update public.trade_plans set start_um = timestamptz '2026-12-03 06:17:00+04', updated_at = now()
   where id = '59b90725-6fa1-41c8-8da9-6b8a2851d526' and status = 'planned' and start_um = timestamptz '2026-12-03 03:38:00+04'
  returning id, user_id, master_firm, richtung
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, richtung, timestamptz '2026-12-03 03:38:00+04', timestamptz '2026-12-03 06:17:00+04',
       '[XH2 BG↔TCFD] Gegenläufig zu Tradeify CFD …7707 SELL 03:12 Dubai derselben ID — Start ≥ 150 min danach (06:17 Dubai)', 'start'
  from u;

-- ═══ Block 2: Simon Tihar (HT) ═══
-- Partner: BG 100k …7365 SELL 07:34 (81d14ce2) und BG 100k …7368 SELL 08:58 (f2108530) bleiben.
-- Verschoben: Tradeify CFD …8562 BUY (4fbfd273) 08:22 → 11:28 Dubai (= 08:58 + 150 min; Jitter 0, weil BG …7369 SELL 14:09 ≥ 150 min
-- danach bleiben muss und die PC-Regel 11:29–11:40 sperrt: BG …7366 11:32, Lucid 11:37). Andere Simon-Starts: Topstep 11:11.
with u as (
  update public.trade_plans set start_um = timestamptz '2026-12-03 11:28:00+04', updated_at = now()
   where id = '4fbfd273-2435-4817-a0a3-f34bc06f2522' and status = 'planned' and start_um = timestamptz '2026-12-03 08:22:00+04'
  returning id, user_id, master_firm, richtung
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, richtung, timestamptz '2026-12-03 08:22:00+04', timestamptz '2026-12-03 11:28:00+04',
       '[XH2 BG↔TCFD] Gegenläufig zu Blue Guardian …7365 SELL 07:34 und …7368 SELL 08:58 Dubai derselben ID — Start ≥ 150 min nach 08:58 (11:28 Dubai)', 'start'
  from u;

-- ═══ Block 3: Ina (HT) ═══
-- Partner: Tradeify CFD …2680 SELL 06:52 (78a5b63d) bleibt.
-- Verschoben: Blue Guardian 100k …0737 BUY (4dca59a6) 08:05 → 09:31 Dubai (= 06:52 + 150 min + 9 min Jitter).
-- Geprüft: BG …0741 SELL 11:56 (145 min danach), Ina-Starts 08:53 / 10:14 nicht in ± 3 min, HT-BG Carsten 09:37 wird in Block 5 verlegt.
with u as (
  update public.trade_plans set start_um = timestamptz '2026-12-03 09:31:00+04', updated_at = now()
   where id = '4dca59a6-2916-4aad-8bf9-ecfd0bb01b26' and status = 'planned' and start_um = timestamptz '2026-12-03 08:05:00+04'
  returning id, user_id, master_firm, richtung
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, richtung, timestamptz '2026-12-03 08:05:00+04', timestamptz '2026-12-03 09:31:00+04',
       '[XH2 BG↔TCFD] Gegenläufig zu Tradeify CFD …2680 SELL 06:52 Dubai derselben ID — Start ≥ 150 min danach (09:31 Dubai)', 'start'
  from u;

-- ═══ Block 4: Amir (Emin) ═══
-- Partner: Tradeify CFD 100k …3002 BUY 12:20 (ef89caeb) bleibt.
-- Verschoben: Blue Guardian 100k …1977 SELL (34c52879) 13:33 → 15:01 Dubai (= 12:20 + 150 min + 11 min Jitter).
-- Geprüft: BG …7237 BUY 17:25 (144 min danach), Amir-Starts 14:06 / 16:55 nicht in ± 3 min, keine Emin-BG-Starts 15:00–15:02.
with u as (
  update public.trade_plans set start_um = timestamptz '2026-12-03 15:01:00+04', updated_at = now()
   where id = '34c52879-1118-4136-a9a2-32968e1bb5e1' and status = 'planned' and start_um = timestamptz '2026-12-03 13:33:00+04'
  returning id, user_id, master_firm, richtung
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, richtung, timestamptz '2026-12-03 13:33:00+04', timestamptz '2026-12-03 15:01:00+04',
       '[XH2 BG↔TCFD] Gegenläufig zu Tradeify CFD …3002 BUY 12:20 Dubai derselben ID — Start ≥ 150 min danach (15:01 Dubai)', 'start'
  from u;

-- ═══ Block 5a: Carsten (HT) ═══
-- Partner: Tradeify CFD 100k …7795 BUY 07:51 (dec7f059) bleibt.
-- Verschoben: Blue Guardian 100k …3163 SELL (a725ba57) 09:37 → 10:26 Dubai (= 07:51 + 150 min + 5 min Jitter).
-- Geprüft: BG …3161 BUY 09:49 (37 min davor), Carsten-Starts 10:18 / 10:36 nicht in ± 3 min, keine HT-BG-Starts 10:25–10:27.
with u as (
  update public.trade_plans set start_um = timestamptz '2026-12-03 10:26:00+04', updated_at = now()
   where id = 'a725ba57-7d86-4f79-87dc-5ba484b30542' and status = 'planned' and start_um = timestamptz '2026-12-03 09:37:00+04'
  returning id, user_id, master_firm, richtung
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, richtung, timestamptz '2026-12-03 09:37:00+04', timestamptz '2026-12-03 10:26:00+04',
       '[XH2 BG↔TCFD] Gegenläufig zu Tradeify CFD …7795 BUY 07:51 Dubai derselben ID — Start ≥ 150 min danach (10:26 Dubai)', 'start'
  from u;

-- ═══ Block 5b: Carsten (HT) ═══
-- Partner: Blue Guardian 100k …3161 BUY 09:49 (8b28a37c) bleibt.
-- Verschoben: Tradeify CFD …8509 SELL (bddc0c09) 11:21 → 12:27 Dubai (= 09:49 + 150 min + 8 min Jitter).
-- Geprüft: TCFD …5424 BUY 17:50 weit weg, Carsten-Start 12:17 nicht in ± 3 min, keine HT-TCFD-Starts 12:26–12:28.
with u as (
  update public.trade_plans set start_um = timestamptz '2026-12-03 12:27:00+04', updated_at = now()
   where id = 'bddc0c09-1e58-42bb-8137-05adb6702607' and status = 'planned' and start_um = timestamptz '2026-12-03 11:21:00+04'
  returning id, user_id, master_firm, richtung
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, richtung, timestamptz '2026-12-03 11:21:00+04', timestamptz '2026-12-03 12:27:00+04',
       '[XH2 BG↔TCFD] Gegenläufig zu Blue Guardian …3161 BUY 09:49 Dubai derselben ID — Start ≥ 150 min danach (12:27 Dubai)', 'start'
  from u;

-- ═══ Block 6: Ahmad (Emin) ═══
-- Partner: Tradeify CFD …5190 BUY 14:18 (80282ddf) bleibt.
-- Verschoben: Blue Guardian 100k …4035 SELL (b04210d1) 16:23 → 16:55 Dubai (= 14:18 + 150 min + 7 min Jitter).
-- Geprüft: Ahmad-Starts 16:40 / 17:08 nicht in ± 3 min, keine Emin-BG-Starts 16:54–16:56.
with u as (
  update public.trade_plans set start_um = timestamptz '2026-12-03 16:55:00+04', updated_at = now()
   where id = 'b04210d1-6977-481f-b479-5bfe82b2ba35' and status = 'planned' and start_um = timestamptz '2026-12-03 16:23:00+04'
  returning id, user_id, master_firm, richtung
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, richtung, timestamptz '2026-12-03 16:23:00+04', timestamptz '2026-12-03 16:55:00+04',
       '[XH2 BG↔TCFD] Gegenläufig zu Tradeify CFD …5190 BUY 14:18 Dubai derselben ID — Start ≥ 150 min danach (16:55 Dubai)', 'start'
  from u;

-- Kontrolle (nur lesen): heutige gegenläufige BG↔TCFD-Paare derselben ID mit Startabstand < 150 min — erwartet 0 Zeilen.
-- select a.user_id, a.id, a.start_um at time zone 'Asia/Dubai', b.id, b.start_um at time zone 'Asia/Dubai'
--   from public.trade_plans a join public.trade_plans b on a.user_id = b.user_id
--  where a.master_firm = 'Blue Guardian' and b.master_firm = 'Tradeify CFD' and a.richtung <> b.richtung
--    and a.status = 'planned' and b.status = 'planned' and a.start_um::date = b.start_um::date
--    and abs(extract(epoch from a.start_um - b.start_um)) < 150 * 60;
