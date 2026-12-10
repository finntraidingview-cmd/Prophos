-- TRADE_PLANS: ZWEI FEHLENDE INDIZES (10.12.2026, Lade-Prüfung „laden-langsam", Messung über pg_stat_statements seit 16.11.2026).
-- Anlass:
--   1) master_account_id hatte keinen Index. app.py fragt Pläne ständig je Konto ab (master_account_id=in.(…), über 40 Stellen,
--      z. B. die 80er-Blöcke im Konto-Abruf) — 1,74 Mio. Seq Scans, je Scan ~9.090 Zeilen gelesen, vier Abfragen zusammen
--      ~26.300 s (4,7 % der DB-Zeit). EXPLAIN mit 4 Konto-ids: Seq Scan, 11.070 Zeilen verworfen, 1 Treffer.
--   2) Die Fusion-Blindgänger-Wache (_fb_plaene in app.py, Takt 10 s auf Railway) sucht Hedge-Tickets über
--      mt5_baseline->hedge->>ticket=in.(…) — ohne Index wird das mt5_baseline ALLER Pläne entpackt: 107.762 Aufrufe,
--      im Mittel 106,9 ms, 31.197 Puffer-Seiten je Abruf. Nur 1.879 von 11.071 Plänen haben überhaupt ein Hedge-Ticket,
--      deshalb Teil-Index nach dem Muster von trade_plans_kette_vor_uniq (sql/2026-10-08_topstep_kette.sql) — dort belegt,
--      dass der Planer die Teil-Bedingung bei = ANY(…) in der PostgREST-Form erkennt. Nicht unique, also kein neuer 409.
-- app.py bleibt dafür unverändert; beide Indizes ändern nur den Lesepfad, kein Ergebnis.
--
-- AUSFÜHREN — WICHTIG: „create index concurrently" läuft NICHT in einer Transaktion. Jede Anweisung EINZELN abschicken
-- (nicht über apply_migration, nicht beide zusammen im SQL-Editor — beides kapselt in eine Transaktion und bricht ab).
-- Am besten außerhalb eines Start-Fensters. Nur auf Finns Go einspielen.
-- Bricht ein Lauf ab, bleibt ein UNGÜLTIGER Index stehen, und „if not exists" überspringt ihn danach stillschweigend —
-- deshalb nach jeder Anweisung die Prüfung darunter; bei indisvalid = false erst
--   drop index concurrently if exists public.<name>;
-- und die Anweisung wiederholen.
--
-- Rückbau (ebenfalls einzeln):
--   drop index concurrently if exists public.trade_plans_master_account_id_idx;
--   drop index concurrently if exists public.trade_plans_hedge_ticket_idx;

-- Anweisung 1 (einzeln ausführen)
create index concurrently if not exists trade_plans_master_account_id_idx
  on public.trade_plans (master_account_id);

-- Anweisung 2 (einzeln ausführen)
create index concurrently if not exists trade_plans_hedge_ticket_idx
  on public.trade_plans ((mt5_baseline -> 'hedge' ->> 'ticket'))
  where mt5_baseline -> 'hedge' ->> 'ticket' is not null;

-- Prüfen (nur lesen):
--   select c.relname, i.indisvalid from pg_index i join pg_class c on c.oid = i.indexrelid
--    where c.relname in ('trade_plans_master_account_id_idx', 'trade_plans_hedge_ticket_idx');   -- beide true
--   explain (analyze, buffers) select id from public.trade_plans
--    where mt5_baseline->'hedge'->>'ticket' = any('{123456789}') limit 200;
--     -- muss „Index Scan using trade_plans_hedge_ticket_idx" zeigen, wenige Puffer-Seiten statt ~31.000
--   explain select id from public.trade_plans where master_account_id = any('{<4 Konto-ids>}');
--     -- Index- oder Bitmap-Scan auf trade_plans_master_account_id_idx; bei Blöcken mit sehr vielen ids darf der Planer
--     -- weiter den Seq Scan wählen
