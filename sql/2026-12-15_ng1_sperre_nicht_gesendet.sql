-- NG1 (15.12.2026, Finn: „Wenn der Trade durch irgendeine Sicherheitssperre aufgehalten wird und nicht gestartet wird, dann soll er … nicht unter
-- Trades angezeigt werden … einfach neu geplant werden“). Alt-Pläne: Start von einer Sperre VOR dem Klick aufgehalten („⛔ … nichts gesendet“), nie
-- gestartet, steht in review. Marke nicht_gesendet (+ unklar false) setzen — das Radar erledigt sie dann selbst (wdlNieGestartetTick, P&L 0), das Konto
-- wird wieder frei für den nächsten Plan. Neue Sperren setzen die Marke selbst (sfMelden).
update trade_plans
set mt5_baseline = jsonb_set(mt5_baseline, '{start_fehler}', (mt5_baseline->'start_fehler') || '{"nicht_gesendet": true, "unklar": false}'::jsonb)
where status = 'review' and started_at is null
  and mt5_baseline->'start_fehler'->>'msg' like '⛔%nichts gesendet%'
  and coalesce(mt5_baseline->'hedge'->>'status','uebersprungen') = 'uebersprungen'
  and created_at > now() - interval '30 days';
