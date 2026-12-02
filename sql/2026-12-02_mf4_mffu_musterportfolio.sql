-- MF4 · MyFunded Futures ins Musterportfolio (Vorrat/Kaufliste) — nur für Finn, Ziel „1 Account bei Winning Days“ (Finn 02.12.2026, über den Master:
-- „Bitte dann hier als Typ hinzufügen: ein Account mit Winning Day. Wegen einem Musterportfolio, das ich auch hier sehe: nur mal bei mir freischalten,
--  und Ziel: ein Account bei Winning Day, mehr nicht.“)
-- Finns ID: 48f272b4-913e-4598-a06a-1dcc3d5679fb = die aktive Handels-/Master-ID („Finn + Pascal“; 62 Pläne in den letzten 7 Tagen, Master-ID in den
-- Selbsttests). Die alte ID „Finn“ b55d7ab4 (archiviert seit 21.10.2026, 8 MFFU-Altkonten) steht in vorrat_einstellung.ohne_ids und rechnet nie mit.
-- Hinweis: MFFU sperrt VAE-Residenten beim Kauf — Finn schaltet es bewusst nur für sich frei (Finns Entscheidung).
-- Planer (auto_plan_regeln MyFundedFutures) bleibt aus (planen false) — hier nicht angefasst.
-- Idempotent. Rückweg je Schritt in den Kommentaren.

begin;

-- 1) Ziel-Zeile: Art „stueck“ = Stückzahl je Größe, gezählt über die Kontoarten in typen → genau 1 Konto 150k in Winning Days.
--    Kaufzahl: Kette Challenge → Funded → Winning Days aus der MFFU-Planer-Regel (vorrat_stufen_aus_kernwerten), gedeckelt in Schritt 3.
--    Rückweg: delete from public.vorrat_ziele where firma = 'MyFundedFutures';
insert into public.vorrat_ziele (firma, art, typen, von, bis, groessen, kauf_einheit, kauf_groesse, reihe, updated_at)
values ('MyFundedFutures', 'stueck', array['winning_days'], 1, 1, '[{"groesse": 150000, "stueck": 1}]'::jsonb, '150k Pro', 150000, 13, now())
on conflict (firma) do update
   set art = excluded.art, typen = excluded.typen, von = excluded.von, bis = excluded.bis, groessen = excluded.groessen,
       kauf_einheit = excluded.kauf_einheit, kauf_groesse = excluded.kauf_groesse, updated_at = now();

-- 2) Freischalten NUR für Finn (48f272b4), jede andere ID gesperrt — auch IDs ohne Zeile (vorrat_einstellung.standard_status = 'frei' würde sie
--    sonst freigeben) und die Emin-Gruppe. Vorher (MF2): 17 Zeilen, von Lucid kopiert, frei 15 / gesperrt 2; 48f272b4 hatte keine Zeile.
--    Rückweg (Stand nach MF2): update public.vorrat_matrix m set status = l.status, geaendert_at = now() from public.vorrat_matrix l
--             where m.firma = 'MyFundedFutures' and l.firma = 'Lucid Trading' and l.user_id = m.user_id;
--             update public.vorrat_matrix set status = 'gesperrt' where firma = 'MyFundedFutures' and user_id = 'b55d7ab4-5246-4101-abca-f729c71d17ec';
--             delete from public.vorrat_matrix m where m.firma = 'MyFundedFutures'
--               and not exists (select 1 from public.vorrat_matrix l where l.firma = 'Lucid Trading' and l.user_id = m.user_id);
insert into public.vorrat_matrix (user_id, firma, status, geaendert_von, geaendert_at)
select u.id, 'MyFundedFutures',
       case when u.id = '48f272b4-913e-4598-a06a-1dcc3d5679fb' then 'frei' else 'gesperrt' end,
       null, now()
  from auth.users u
on conflict (user_id, firma) do update
   set status = excluded.status, geaendert_at = now()
 where public.vorrat_matrix.status is distinct from excluded.status;

-- 3) Nie mehr als 1 MFFU-Challenge gleichzeitig: vorrat_einstellung.parameter.max_laufend[MyFundedFutures] = 1 (vorrat_kauf_deckel: Kauf =
--    min(Lücke, max_laufend − laufende Challenges/Phasen); Standard 3). Vorher parameter = {}.
--    Rückweg: update public.vorrat_einstellung set parameter = parameter #- '{max_laufend,MyFundedFutures}', updated_at = now() where id = 1;
update public.vorrat_einstellung
   set parameter = jsonb_set(coalesce(parameter, '{}'::jsonb), '{max_laufend}',
                             coalesce(parameter->'max_laufend', '{}'::jsonb) || '{"MyFundedFutures": 1}'::jsonb),
       updated_at = now()
 where id = 1 and (parameter->'max_laufend'->>'MyFundedFutures') is distinct from '1';

commit;

-- Prüfen:
-- select * from public.vorrat_ziele where firma = 'MyFundedFutures';
-- select status, count(*) from public.vorrat_matrix where firma = 'MyFundedFutures' group by 1;            -- frei 1 (48f272b4), Rest gesperrt
-- select parameter from public.vorrat_einstellung where id = 1;
