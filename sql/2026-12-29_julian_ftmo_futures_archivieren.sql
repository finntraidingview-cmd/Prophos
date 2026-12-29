-- 29.12.2026 (Finn, ~08:20 Dubai): FTMO Futures hat auch Julian gesperrt (gleicher Fehler wie bei Chris: Login klappt, TradingView zeigt kein Konto).
-- Finn: „bei Julian das gleiche" — JEDES FTMO-Futures-Konto von Julian ins Archiv (user_settings 'archive',
-- gleiche Form wie archiveAccount()/_konto_archiv_eintragen, reason 'manual'). Schon archivierte Einträge bleiben unverändert.
-- Geplante Trades dieser Konten räumt der Archiv-Sweep (app.py, alle 5 min) ab.
update user_settings s
set value = s.value::jsonb || coalesce((
      select jsonb_object_agg(a.id::text, jsonb_build_object('archived', true, 'reason', 'manual',
                                                             'at', to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')))
      from accounts a
      where a.user_id = s.user_id and a.firm = 'FTMO Futures'
        and coalesce((s.value::jsonb -> a.id::text ->> 'archived')::boolean, false) is not true), '{}'::jsonb),
    updated_at = now()
where s.user_id = 'f6e166c1-d77c-45b0-8d0a-52dd22290112'   -- Julian
  and s.key = 'archive';
