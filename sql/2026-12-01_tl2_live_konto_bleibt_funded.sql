-- TL2 Tradeify Live bleibt Funded (Finn 01.12.2026, Radar → Abhaken: Jacob · Tradeify 150k …2403 · Elite Live stand mit „💀 geblowt“ da, Balance 3.926,38 $).
-- NICHT EINGESPIELT — Finn entscheidet und spielt ein. Drei getrennte Teile, jeder für sich wiederholbar; Teil 1 ist die eigentliche Korrektur.
--
-- Befund (nur gelesen, 01.12.2026):
--   · Konto 12785746-597a-4cc0-8848-be058990e8bc („150k 2332403 → Funded · Elite Live“, echtgeld = true) steht auf account_type 'winning_days',
--     wd_farm = true, notes „Winning Days seit 01.12.2026“; die beiden Geschwister …2402 und …2404 stehen auf 'funded'.
--   · Umgestellt beim Abhaken des Trades vom 30.11. (Plan 4967ac44, +3.618,52 $, completed 17:52:49 UTC = 01.12. 00:52 Bangkok): Notiz mit Datum, Name NICHT
--     umbenannt = Frontend-Weg accWdUmstellen (Haken „Konto jetzt zu Winning Days verschieben“ im Trades-Dialog bzw. Knopf „→ Winning Days“); im selben
--     Klick der Haken „war ein Winning Day“ (goal_manual_last 2026-11-30, goal_wd_hand_tage ['2026-11-30']).
--   · Folge: der normale WD-Farmer plante das Echtgeld-Konto (Plan c2e01009, 01.12.: 2 MNQ, wd_sl „gewürfelt: ohne SL“, Fusion-Hedge ohne Liq-Level, weil
--     „Kontogröße + 100 = 150.100 $“ gegen die 0-basierte Balance 3.642,14 $ gerechnet wurde) und der Radar zeigte „geblowt“ (3.926 < 150.100).
--   · Das Konto steht schon wieder in der Farmer-Tageszeile für den 02.12. (wd_tagesplan, aktiv, Würfel 3 Kontrakte / TP 298 $).
-- Der Code (TL2) lässt ein Echtgeld-Konto nicht mehr umstellen, plant es im Farmer nicht mehr und rechnet seine Liquidation nur noch nach der Live-Regel.
-- Die Kontoart selbst ändert der Code NICHT zurück — das ist Teil 1.

-- ── Teil 1: Kontoart zurück auf Funded (nur diese eine Zeile, nur solange sie noch winning_days + echtgeld ist) ──────────────────────────────────────────
-- Gleichwertig von Hand: Accounts → beim Konto der Knopf „→ Funded“ (bleibt auch für Live-Konten sichtbar). wd_farm zurück auf false wie die Geschwister;
-- die Notiz-Zeile „Winning Days seit …“ fällt weg. goal_* (Winning-Day-Zähler 30.11.) bleibt stehen — der Funded-Planer liest ihn nicht.
update public.accounts
   set account_type = 'funded',
       wd_farm = false,
       notes = nullif(btrim(regexp_replace(coalesce(notes, ''), 'Winning Days seit [0-9.]+\n?', '', 'g')), '')
 where id = '12785746-597a-4cc0-8848-be058990e8bc'
   and account_type = 'winning_days'
   and echtgeld is true;

-- ── Teil 2: Konto aus den offenen Farmer-Tageszeilen nehmen (nur Zeilen ab 02.12., nur dieses Konto, nur ohne Plan) ───────────────────────────────────────
-- Nötig nur, solange der neue Code (POST /admin/wd-plaene weist Echtgeld-Konten ab) NICHT live ist: der Farmer prüft beim Anlegen die Kontoart nicht, die
-- Tageszeile reicht ihm. Mit dem neuen Code harmlos.
update public.wd_tagesplan t
   set konten = (select jsonb_agg(case when k->>'id' = '12785746-597a-4cc0-8848-be058990e8bc' and coalesce(k->>'plan_id', '') = ''
                                       then k || jsonb_build_object('aktiv', false, 'farm', false, 'hinweis', 'nicht im Farm (Haken aus)')
                                       else k end)
                   from jsonb_array_elements(t.konten) k),
       updated_at = now()
 where t.tag >= date '2026-12-02'
   and t.status = 'geplant'
   and exists (select 1 from jsonb_array_elements(t.konten) k
                where k->>'id' = '12785746-597a-4cc0-8848-be058990e8bc' and coalesce(k->>'plan_id', '') = '' and coalesce((k->>'aktiv')::boolean, true));

-- ── Teil 3 (empfohlen, eigene Entscheidung): Riegel in der Datenbank — ein Echtgeld-Konto wird nie Winning Days ───────────────────────────────────────────
-- accWdUmstellen und das Bearbeiten-Popup schreiben account_type direkt aus dem Browser (RLS: eigene Konten); ein Tab mit altem Stand kennt die neue
-- Prüfung nicht. Der Trigger weist genau den Wechsel AUF 'winning_days' ab (und das Einschalten von echtgeld auf einem Winning-Days-Konto), mit klarem
-- Text — der Tab zeigt ihn als „Nicht umgestellt: …“. Alles andere an der Zeile bleibt speicherbar; ein Konto, das schon winning_days + echtgeld IST,
-- bleibt bearbeitbar (darum Teil 1 zuerst). Gilt für jede Rolle, auch den Service-Key (Railway stellt Live-Konten nie um).
-- Rückweg: drop trigger accounts_live_bleibt_funded on public.accounts; drop function public.accounts_live_bleibt_funded();
create or replace function public.accounts_live_bleibt_funded()
returns trigger
language plpgsql
set search_path to ''
as $$
begin
  if new.echtgeld is true and new.account_type = 'winning_days'
     and (tg_op = 'INSERT' or old.account_type is distinct from 'winning_days' or old.echtgeld is not true) then
    raise exception 'Tradeify Live (Echtgeld) bleibt Funded — der Funded-Planer fährt die Winning-Day-Phase selbst' using errcode = '22023';
  end if;
  return new;
end;
$$;

drop trigger if exists accounts_live_bleibt_funded on public.accounts;
create trigger accounts_live_bleibt_funded
  before insert or update of account_type, echtgeld on public.accounts
  for each row execute function public.accounts_live_bleibt_funded();

-- Kontrolle (nur lesen):
-- select id, name, account_type, echtgeld, wd_farm, auto_planer, notes from public.accounts where echtgeld is true;   -- alle drei 'funded'
-- select t.tag, k->>'aktiv' aktiv, k->>'hinweis' hinweis, k->>'plan_id' plan_id from public.wd_tagesplan t, jsonb_array_elements(t.konten) k
--  where t.tag >= date '2026-12-01' and k->>'id' = '12785746-597a-4cc0-8848-be058990e8bc';
-- Hinweis: alle drei Live-Konten tragen auto_planer = false — der Funded-Planer (TR1) plant sie erst, wenn der Haken „Auto-Planer“ am Konto an ist.
