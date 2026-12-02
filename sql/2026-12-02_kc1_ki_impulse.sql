-- KC1 (02.12.2026): „Prophos gibt den Impuls“ — je Anlass höchstens EIN KI-Auftrag (kontext.anlass, z. B. review:<konto>:<ziel_erreicht_at>,
-- fehlstart:<id>, payout:<konto>:<seit>). Der Takt ki_impulse_tick prüft vorher selbst; dieser Riegel hält auch bei zwei Railway-Prozessen.
-- Idempotent. Nicht von Slaves einspielen. Die Quellen bleiben aus, bis ki_einstellung.wert.quellen sie nennt.
create unique index if not exists ki_auftraege_ein_anlass on public.ki_auftraege ((kontext->>'anlass')) where kontext ? 'anlass';

-- Kontrolle:
-- select indexname from pg_indexes where tablename = 'ki_auftraege' and indexname = 'ki_auftraege_ein_anlass';   → 1 Zeile
-- Einschalten (erst nach Trockenlauf GET /admin/ki/impulse und Freigabe):
-- update ki_einstellung set wert = jsonb_set(wert, '{quellen}', '["review","mail","fehlstart","payout"]') where id = 1;
