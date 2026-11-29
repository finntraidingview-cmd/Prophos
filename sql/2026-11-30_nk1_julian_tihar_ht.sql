-- NK1: Neue ID „Julian Tihar“ (5e786d7e, Gruppe Hermann Technologies) + neuer PC pc-g4xjo7 startklar machen
-- (Finn 30.11.2026: „neuer pc neue Kunde Julian Tihar gehört zu ht“). Muster: sql/2026-11-20_andre_neuer_pc.sql.
-- NICHT zu verwechseln mit der ID „Julian“ (f6e166c1, Gruppe Emin, PC pc-6qnjpu) — die wird hier nirgends angefasst.
--
-- Befund (nur gelesen, 30.11.2026 ~02:35 Dubai):
--   · Login seit 30.11. 02:13 Dubai, der Trigger id_gruppe_neu_ht hat ihn schon in „Hermann Technologies“ gelegt → kein Gruppen-SQL nötig.
--   · 7 Konten angelegt (4 × FundedNext 100k Phase 1, 2 × Topstep 150k Challenge, 1 × Fusion-Hedge → Live), 14 Firmen-Schablonen.
--   · PC pc-g4xjo7: einziger PC ohne pc_namen-Eintrag, der in den letzten 2 Tagen in mt5_live meldet; alle 4 Echo-Instanzen dort tragen
--     seine user_id und seine 4 FundedNext-Logins (Magic 754001–754004, Tab-Build .2364). Kein Eintrag in puls_augen / puls_diagnose /
--     puls_inventar / echoplus_live → Puls-Chrome und Reader/Userscript haben dort noch nie gemeldet.
--   · Fehlt: beide Puls-Listen + PC-Name, alle drei Planer-Listen, 2 Firmen-Schablonen, FundingPips-Kaufsperre.
-- Idempotent. Rückwege stehen je Block.

-- 1) PC: Puls im Puls-Chrome (CDP) + TopstepX-Auge erlaubt + PC-Name.
--    Beide Listen nötig (Lehre Marco 20.10. / Artur 17.11. / Aaron 26.11.: ohne Eintrag geht Puls ins normale Chrome bzw. fällt auf UIA zurück);
--    puls_topstep_pcs, weil er zwei Topstep-Challenges hat. Name „Julian Tihar“ ausgeschrieben, weil „Julian“ schon der PC der Emin-ID ist.
--    Rückweg: array_remove(puls_augen_cdp, 'pc-g4xjo7') / array_remove(puls_topstep_pcs, 'pc-g4xjo7'); delete from pc_namen where pc_id = 'pc-g4xjo7'.
update public.wd_farmer_regeln
   set puls_augen_cdp = coalesce(puls_augen_cdp, '{}') || array(select pc from unnest(array['pc-g4xjo7']) pc
                                                              where not (pc = any(coalesce(puls_augen_cdp, '{}')))),
       puls_topstep_pcs = coalesce(puls_topstep_pcs, '{}') || array(select pc from unnest(array['pc-g4xjo7']) pc
                                                                  where not (pc = any(coalesce(puls_topstep_pcs, '{}')))),
       updated_at = now()
 where id = 1
   and not ('pc-g4xjo7' = any(coalesce(puls_augen_cdp, '{}')) and 'pc-g4xjo7' = any(coalesce(puls_topstep_pcs, '{}')));

insert into public.pc_namen (pc_id, name, updated_at) values ('pc-g4xjo7', 'Julian Tihar', now())
on conflict (pc_id) do update set name = excluded.name, updated_at = now()
 where public.pc_namen.name is distinct from excluded.name;

-- 2) ID in die drei Planer-Listen („IDs verwalten“). Ohne auto_plan_regeln.user_ids sieht der Challenge-Planer die ID nie an
--    (Fall Aaron 27.11.2026: 10 Konten, zwei Tage kein einziger Plan). Die Funded-Listen wirken erst, wenn ein Konto Funded wird —
--    gleich mit eintragen, damit es dann nicht wieder fehlt (wie Andre 20.11.).
--    Rückweg: user_ids = array_remove(user_ids, '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid) je Tabelle.
update public.auto_plan_regeln       set user_ids = coalesce(user_ids, '{}') || '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid, updated_at = now()
 where id = 1 and not ('5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid = any(coalesce(user_ids, '{}')));
update public.funded_plan_regeln     set user_ids = coalesce(user_ids, '{}') || '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid, updated_at = now()
 where id = 1 and not ('5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid = any(coalesce(user_ids, '{}')));
update public.funded_cfd_plan_regeln set user_ids = coalesce(user_ids, '{}') || '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid, updated_at = now()
 where id = 1 and not ('5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid = any(coalesce(user_ids, '{}')));

-- 3) Firmen-Schablonen „Audacity Capital“ + „Goat Funded Trader“. Der erste Login legt nur 14 Schablonen an, alle anderen HT-IDs haben 16
--    (beide Firmen kamen am 25.11.2026 per SQL für die damaligen IDs dazu). Werte von der ID Aaron kopiert statt hier fest hingeschrieben,
--    damit sie gleich bleiben. Rückweg: delete from firm_specs where user_id = '5e786d7e-…' and name in (…).
insert into public.firm_specs (user_id, name, symbol, unit, ppl, currency, dup_symbol, server)
select '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid, f.name, f.symbol, f.unit, f.ppl, f.currency, f.dup_symbol, f.server
  from public.firm_specs f
 where f.user_id = '9f5327ca-766d-4ae6-bd6f-222e2a54b64e'::uuid
   and f.name in ('Audacity Capital', 'Goat Funded Trader')
on conflict (user_id, name) do nothing;

-- 4) Kaufliste: FundingPips gesperrt wie bei allen HT-IDs (Finn 28.11.2026: „funding pips aus der Kaufliste entfernen“,
--    sql/2026-11-28_kaufliste_fundingpips_gesperrt.sql). Die ID kam einen Tag später dazu und steht ohne Zeile auf dem Standard „frei“ →
--    die Kaufliste würde ihr FundingPips vorschlagen. Eine von Hand gesetzte Zeile wird nicht überschrieben.
--    Rückweg: delete from vorrat_matrix where user_id = '5e786d7e-…' and firma = 'FundingPips'.
insert into public.vorrat_matrix (user_id, firma, status, geaendert_at)
values ('5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid, 'FundingPips', 'gesperrt', now())
on conflict (user_id, firma) do nothing;

-- 5) Echo-Hedge-Konto der ID (user_settings.echo_hedge_account = sein eigenes Fusion-Konto „… → Live“). Ohne den Eintrag lässt der
--    Auto-Planer ALLE CFD-Challenges der ID aus („kein Echo-Hedge stellbar — kein Echo-Hedge-Konto (Fusion) bei dieser ID“, Fall Carsten,
--    sql/2026-11-23_carsten_echo_hedge.sql) — hier wären das seine 4 FundedNext Phase 1. Gleiches Format und gleiche Schutz-Bedingungen
--    wie dort; accountId muss ein EIGENES Konto sein (Riegel gp_hedge_settings_eigen), der Login kommt aus accounts.external_id.
--    Wirkt nur auf die Planer; die 4 Copier-Instanzen am PC laufen schon mit diesem Hedge-Login. Ein vorhandener Eintrag bleibt.
--    Rückweg: delete from user_settings where user_id = '5e786d7e-…' and key = 'echo_hedge_account'.
insert into public.user_settings (user_id, key, value)
select a.user_id, 'echo_hedge_account', jsonb_build_object('accountId', a.id::text, 'hedgeLogin', a.external_id)
  from public.accounts a
 where a.id = 'cd3b2615-b394-4f88-92e1-b5b816e39261'             -- Fusion Markets „… → Live“ der ID Julian Tihar
   and a.user_id = '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'        -- ID Julian Tihar
   and a.firm ilike 'Fusion%'
   and a.deaktiviert_at is null
   and coalesce(a.external_id, '') <> ''
on conflict (user_id, key) do nothing;

-- ───────── Bewusst NICHT aktiv (erst auf Finns/Pascals Wort, dann die Kommentarzeichen entfernen) ─────────
--
-- B) Monatszahlung Kunde (500 €/Monat am 1., Finn 19.11.2026) als Dauerbuchung wie bei Simon/Chris/Mike. Stand 19.11.: erst NACH der
--    Unterschrift des Kunden unter den Vertrag, und der erste Zahltag ist nicht festgelegt → Pascal/Finn nennen das Datum.
--    ACHTUNG: date '2027-01-01' unten ist nur ein Platzhalter, vor dem Einspielen das echte Datum einsetzen.
-- insert into public.wiederkehrende_buchungen (user_id, kind, amount, currency, notes, tag_im_monat, naechste_am, aktiv)
-- select '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid, 'manual', -500.00, 'EUR', 'Monatszahlung Kunde', 1, date '2027-01-01', true
--  where not exists (select 1 from public.wiederkehrende_buchungen
--                     where user_id = '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid and notes = 'Monatszahlung Kunde');
--
-- Nicht nötig: id_gruppe_mitglied (steht schon in HT), wd_farmer_regeln.ids_aus (nur die archivierte ID „Finn“),
-- alarm_empfaenger (nur die Master-IDs „Finn + Pascal“ und „Pascal“; die bekommen die Alarme aller HT-IDs von selbst).

-- Kontrolle (alles muss true bzw. 16 / gesperrt sein):
-- select 'pc-g4xjo7' = any(puls_augen_cdp) as cdp, 'pc-g4xjo7' = any(puls_topstep_pcs) as topstep from public.wd_farmer_regeln where id = 1;
-- select (select name from public.pc_namen where pc_id = 'pc-g4xjo7') as pc_name,
--        (select '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid = any(user_ids) from public.auto_plan_regeln where id = 1) as challenge_planer,
--        (select '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid = any(user_ids) from public.funded_plan_regeln where id = 1) as funded_planer,
--        (select '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'::uuid = any(user_ids) from public.funded_cfd_plan_regeln where id = 1) as funded_cfd_planer,
--        (select count(*) from public.firm_specs where user_id = '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc') as schablonen,
--        (select status from public.vorrat_matrix where user_id = '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc' and firma = 'FundingPips') as fundingpips,
--        (select value from public.user_settings where user_id = '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc' and key = 'echo_hedge_account') as echo_hedge;
