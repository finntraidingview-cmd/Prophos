-- MF2 · MyFunded Futures im Challenge-Planer „ready“ (Finn 02.12.2026, über den Master) — NUR VORBEREITET, NICHT EINGESPIELT.
-- Finn: „1 bis 2 NQs mit Gegenhedgen, also alles mit Gegenhedgen, 50 % Consistency, also alles genau wie bei Topstep, nur mit dem Gegenhedgen …
--        nur halt alles in einem Trade, nicht mit 2 Trades. Die Kaufkosten sind 310 €. Im ersten Trade wird so viel gegengehedged, im zweiten Trade
--        wird dann 620 gegengehedged, oder halt Gesamtkosten, plus 4,5k oder blow.“
-- Plan: MFFU Pro 150k (Ziel 9.000 = 6 %, Max Loss 4.500 EOD-trailing, Eval-Consistency 50 %, kein Daily Loss; help.myfundedfutures.com 17573707 /
--       plans/pro, abgerufen 02.12.2026). Lock bei Start + 100 (help 8348565 „locks in at $100 plus the initial starting balance“).
-- Weg: tvv2 + Modell „Orbit Prio 2“ (Fusion-Gegenhedge wie Apex/Lucid, ah_tick): Hedge-€ = Kontowert (ap_kontowert, nachziehend) = 310 € frisch,
--      nach +4.400 $ → 310 × (1 + 4.400/4.500) ≈ 613 € (bei +4.500 genau 620 €); Hedge schließt am Boden (EOD-Hoch − 4.500, Lock Start + 100).
-- planen = false: eingeschaltet wird erst nach Finns OK (Admin → Challenge-Planer → MyFundedFutures → planen, oder unten Schritt 6).
-- Idempotent: jeder Schritt kann mehrfach laufen. Rückweg je Schritt in den Kommentaren.

begin;

-- 1) auto_plan_regeln (HT, id 1): MFFU-Eintrag ersetzen bzw. anhängen (Schlüssel namen[0] = 'myfundedfutures').
--    Übernommen von Topstep (firmen[5]): symbol NQ, boden nachziehend, dd_usd 4.500, tp_max 4.500, Ziel 6 % (9.000), Phase challenge
--    tp 4.350–4.450, sl null (= bis zum Boden, „+4,5k oder blow“), puffer_je_menge 1/2 NQ, menge_schritt 1.
--    Abweichend: route tvv2 statt tsv2 (MFFU = Tradovate/TradingView), modell orbit_prio2 (Gegenhedge), KEINE kette (ein Trade je Tag statt
--    Trade 1 + Trade 2 / Daily Loss 3.000), menge 1–2 NQ (Topstep 1–3, Gewichte 20/70/10 → 1–2 mit 20/80), consistency_pct 50 (Ziel-Wache),
--    lock_bei_start + lock_plus_usd 100, kauf_eur 310.
--    Rückweg: update public.auto_plan_regeln set regeln = jsonb_set(regeln, '{firmen}', coalesce((select jsonb_agg(f order by i)
--             from jsonb_array_elements(regeln->'firmen') with ordinality x(f, i) where f->'namen'->>0 is distinct from 'myfundedfutures'), '[]'::jsonb)),
--             updated_at = now() where id = 1;
update public.auto_plan_regeln
   set regeln = jsonb_set(regeln, '{firmen}',
         coalesce((select jsonb_agg(f order by i) from jsonb_array_elements(regeln->'firmen') with ordinality x(f, i)
                   where f->'namen'->>0 is distinct from 'myfundedfutures'), '[]'::jsonb)
         || jsonb_build_array(jsonb_build_object(
              'namen', jsonb_build_array('myfundedfutures'),
              'route', 'tvv2',
              'modell', 'orbit_prio2',
              'planen', false,
              'symbol', 'NQ',
              'boden', 'nachziehend',
              'lock_bei_start', true,
              'lock_plus_usd', 100,
              'dd_usd', 4500,
              'tp_max', 4500,
              'groessen', jsonb_build_array(150000),
              'kauf_eur', 310,
              'consistency_pct', 50,
              'ziel_pct', jsonb_build_object('challenge', 6),
              'phasen', jsonb_build_object('challenge', jsonb_build_object(
                  'sl', null,
                  'tp', jsonb_build_array(4350, 4450),
                  'menge', jsonb_build_array(1, 2),
                  'menge_schritt', 1,
                  'menge_gewichte', jsonb_build_object('1', 20, '2', 80),
                  'dd_usd', 4500,
                  'tp_max', 4500,
                  'ziel_pct', 6,
                  'puffer_je_menge', jsonb_build_object('1', jsonb_build_array(10, 15), '2', jsonb_build_array(15, 25))))))),
       updated_at = now()
 where id = 1;

-- 2) liq_regeln id 10 (MyFundedFutures, alle Kontotypen): EOD-trailing statt „statisch angenommen“, Lock bei Größe + 100.
--    Dazu abo_kuendigen_tage = 25 (Finn 02.12.2026: „Bei denen bitte auch das Gleiche machen, dass man die kündigen muss.“) → MFFU erscheint in
--    „Zu kündigen“ (Radar + Accounts, GET /konto/abo-kuendigen, AK1/AK3) wie Topstep/FTMO Futures, Frist = Kaufdatum + 25 Tage. ak1_firmen_laden
--    vergleicht accounts.firm EXAKT mit liq_regeln.firma — alle MFFU-Konten heißen „MyFundedFutures“ (8 von 8, geprüft 02.12.2026).
--    Rückweg: update public.liq_regeln set maxdd_art = 'statisch', maxdd_lock_ueber_groesse_usd = null, abo_kuendigen_tage = null,
--             notiz = 'Offen: Drawdown-Art nicht in firm_rules.json — statisch angenommen (Größe − Max DD). Keine eigene Liq-Regel — nur Konto-Boden.',
--             quelle = 'Annahme 30.09.2026 (Master-Auftrag LIQ-KONTOBODEN)', updated_at = '2026-09-30 03:37:27.18647+00' where id = 10;
update public.liq_regeln
   set maxdd_art = 'eod_trailing',
       maxdd_lock_ueber_groesse_usd = 100,
       abo_kuendigen_tage = 25,
       notiz = 'MF2 02.12.2026: MFFU Pro — Max Loss EOD-trailing hinter der höchsten Tages-End-Balance (150k 4.500), lockt bei Größe + 100 $ (150.100), '
            || 'im Funded spätestens ab der 1. genehmigten Auszahlung fest. Kein Daily Loss. Abo kündigen: 25 Tage nach Kauf (Finn 02.12.2026).',
       quelle = 'help.myfundedfutures.com 8348565 + 17573707 (abgerufen 02.12.2026), Finn 02.12.2026 (MF2 über den Master)',
       updated_at = now()
 where id = 10 and firma = 'MyFundedFutures';

-- 3) bulk_vorlagen = SCHABLONE (Finn: „Mach die Schablone auch noch gleich ready“): MyFundedFutures Pro 150k, challenge, 310 €, Consistency 50 %,
--    Max Loss 4.500 (EOD-trailing steht in liq_regeln), kein Daily Loss (Feld = DD wie bei Topstep), Tageshöchstgewinn 4.500 (= 50 % von 9.000),
--    Tradovate, Kontonummern-Muster MFFUEV… Der Kontoname kommt im Bulk-Fenster aus kontoNameRegel („150k <External ID> → Challenge“), die
--    Namensvorlage wirkt dort nicht (.1472) und steht nur der Ordnung halber da. Das Ziel 9.000 kommt aus der Planer-Regel (ziel_pct 6).
--    Rückweg: update public.bulk_vorlagen set name = 'MyFundedFutures 150k Eval Pro', purchase_cost = 300, consistency_pct = null,
--             name_template = '150k MFF {ex}', updated_at = '2026-10-25 15:26:23.372157+00' where id = 'c12b963d-57af-4f55-9038-0f4af070b16b';
update public.bulk_vorlagen
   set name = 'MyFundedFutures 150k Pro',
       purchase_cost = 310,
       purchase_ccy = 'EUR',
       account_size = 150000,
       starting_balance = 150000,
       max_drawdown = 4500,
       max_daily_drawdown = 4500,
       max_loss_per_trade = 4500,
       max_profit_per_trade = 4500,
       account_type = 'challenge',
       plattform = 'Tradovate',
       muster_praefix = 'MFFUEV',
       name_template = '150k {ex} → Challenge',
       consistency_pct = 50,
       aktiv = true,
       updated_at = now()
 where id = 'c12b963d-57af-4f55-9038-0f4af070b16b';

-- 4) account_templates (MyFundedFutures): 310 €, 150k.
--    Rückweg: update public.account_templates set purchase_cost = 290, account_size = null, initial_balance = null
--             where id = '818880ee-4129-412a-9b9b-f9d3b62f3361';
update public.account_templates
   set purchase_cost = 310,
       purchase_ccy = 'EUR',
       account_size = 150000,
       initial_balance = 150000,
       max_drawdown = 4500
 where id = '818880ee-4129-412a-9b9b-f9d3b62f3361';

-- 5) vorrat_matrix: MyFundedFutures wie Lucid Trading (nächste Firma: Futures, EOD-trailing, Lock + 100), Finn gesperrt (VAE-Resident seit
--    21.10.2026, MFFU sperrt die VAE — help 8229993). Vorhandene MFFU-Zeilen bleiben unangetastet (on conflict do nothing).
--    Vor MF2 gab es KEINE MyFundedFutures-Zeile (Stand 02.12.2026, geprüft) — geaendert_von ist eine uuid und bleibt leer.
--    Rückweg: delete from public.vorrat_matrix where firma = 'MyFundedFutures';
insert into public.vorrat_matrix (user_id, firma, status, geaendert_von, geaendert_at)
select v.user_id, 'MyFundedFutures',
       case when v.user_id = 'b55d7ab4-5246-4101-abca-f729c71d17ec' then 'gesperrt' else v.status end,
       null, now()
  from public.vorrat_matrix v
 where v.firma = 'Lucid Trading'
on conflict (user_id, firma) do nothing;
update public.vorrat_matrix set status = 'gesperrt', geaendert_at = now()
 where firma = 'MyFundedFutures' and user_id = 'b55d7ab4-5246-4101-abca-f729c71d17ec' and status <> 'gesperrt';

-- 6) EINSCHALTEN — erst nach Finns OK, bewusst auskommentiert:
-- update public.auto_plan_regeln set regeln = jsonb_set(regeln, '{firmen}', (select jsonb_agg(case when f->'namen'->>0 = 'myfundedfutures'
--        then f || '{"planen": true}'::jsonb else f end order by i) from jsonb_array_elements(regeln->'firmen') with ordinality x(f, i))),
--        updated_at = now() where id = 1;

-- firm_specs: keine Änderung nötig — der Punktwert kommt aus dem Plan-Symbol (ap_punktwert: NQ 20 $, MNQ 2 $); die 24 MFFU-Zeilen (MNQ 2 $)
-- stehen wie bei FundedNext Futures / Lucid / Tradeify.

commit;

-- Prüfen nach dem Einspielen:
-- select f from public.auto_plan_regeln, jsonb_array_elements(regeln->'firmen') f where f->'namen'->>0 = 'myfundedfutures';
-- select id, maxdd_art, maxdd_lock_ueber_groesse_usd from public.liq_regeln where id = 10;
-- select status, count(*) from public.vorrat_matrix where firma = 'MyFundedFutures' group by 1;
