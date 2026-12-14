-- TOPSTEP 50K + RESPONSIBLE TRADER PROGRAMM AUF 50K (Finn 14.12.2026, Screenshot Topstep „$50K Buying Power“:
-- 85 $/Monat, Profit Target 3.000 $, Max Loss Limit 2.000 $, Max Contract Limit 5 Minis / 50 Micros, RTP-Vorteil: Daily Loss Limit 1.000 $).
-- „wir machen es mit den 50k-Accounts … sobald dann das Responsible Programm reinkommt, holen wir nur noch die 50k-Accounts. Erstelle dafür
--  mal noch eine Schablone … Challenge nicht gegengehedged und Kaufkosten von 85 $ … Max Loss von 2.000 … 50 % Consistency Rule, Profit von
--  3.000. Das Ganze wird immer in 2 Tagen gemacht. Die Trades mit MNQ … Sobald der Account dann funded ist, Overall-Ziel zwischen 14.000 und
--  16.000 … vom Ziel am ersten Tag 40 % … gleiche Logik wie beim 150k-Account.“
-- Nachtrag gleicher Tag: Funded-Hedge = Gesamtkosten auf den Abstand zum Max Drawdown (wie bisher im RTP), und nach einem Verlust erst zurück
-- auf Break-Even, dann der 40-%-Tag (rtp_topstep.py, break_even_zuerst).
-- 150k-Konten und alle anderen Firmen bleiben unverändert. Mehrfach ausführbar.

-- 1) Schablone „Topstep 50k Challenge“ — Kopie der 150k-Schablone mit den 50k-Werten (Plattform, Kurs usw. wie dort)
insert into public.bulk_vorlagen
select (jsonb_populate_record(null::public.bulk_vorlagen,
          to_jsonb(b) || jsonb_build_object(
            'id', gen_random_uuid(), 'updated_at', now(), 'updated_by', null,
            'name', 'Topstep 50k Challenge', 'account_size', 50000, 'starting_balance', 50000,
            'max_drawdown', 2000, 'max_daily_drawdown', 2000, 'max_loss_per_trade', 2000, 'max_profit_per_trade', 1500,
            'consistency_pct', 50, 'purchase_cost', 85, 'purchase_cost_eur_alt', null,
            'name_template', '50k Topstep {ex}', 'muster_praefix', '50KTC', 'sortierung', 21))).*
from public.bulk_vorlagen b
where b.name = 'Topstep 150k Challenge'
  and not exists (select 1 from public.bulk_vorlagen x where x.name = 'Topstep 50k Challenge');

-- 2) Challenge-Planer: Topstep-Regel um die Größe 50k erweitern. Eigene Werte je Größe (je_groesse, ohne Skalierung):
--    Max Loss 2.000, Ziel 6 % = 3.000 $ in zwei Tagen (TP 1.450–1.480, Tagesdeckel 1.500 → Tag 2 holt den Rest), MNQ 10–20 Kontrakte
--    (Limit 50 Micros), kein SL (TP oder Max Loss), KEINE Kette (die 4.500er-Kette gilt nur für 150k) und Modell Orbit ohne Gegenhedge.
--    kauf_eur je Größe: 85 $ ≈ 79 € (Kurs 1,08 wie die Schablonen), 150k bleibt 237 €.
update public.auto_plan_regeln r
set regeln = jsonb_set(r.regeln, '{firmen}', (
      select jsonb_agg(
               case when f->'namen' ? 'topstep' then
                 f || jsonb_build_object(
                   'groessen', '[50000, 150000]'::jsonb,
                   'kauf_eur', jsonb_build_object('50000', 79, '150000',
                                 case when jsonb_typeof(f->'kauf_eur') = 'object' then f->'kauf_eur'->'150000' else f->'kauf_eur' end),
                   'je_groesse', coalesce(f->'je_groesse', '{}'::jsonb) || '{"50000": {
                       "dd_usd": 2000, "modell": "orbit_v2", "kette": null, "symbol": "MNQ", "tp_max": 1500,
                       "phasen": {"challenge": {"sl": null, "tp": [1450, 1480], "menge": [10, 20], "menge_schritt": 1,
                                                "dd_usd": 2000, "tp_max": 1500, "ziel_pct": 6}}}}'::jsonb)
               else f end
               order by ord)
      from jsonb_array_elements(r.regeln->'firmen') with ordinality as t(f, ord)))
where r.id = 1;

-- 3) RTP: Werte je Kontogröße — 50k: Ziel 14–16k $, 1 NQ; im Minus erst Break-Even; RTP-IDs kaufen bei Topstep nur noch 50k
update public.rtp_regeln
set topstep = coalesce(topstep, '{}'::jsonb)
              || '{"je_groesse": {"50000": {"ziel": [14000, 16000], "kontrakte": [1, 1]}}, "break_even_zuerst": true, "kauf_groesse": 50000}'::jsonb
where id = 1;

-- 4) Daily Loss Limit Topstep 50k = 1.000 $ (statt 3.000 $ der 150k-Zeilen) für Challenge, Funded und Winning Days — Kopie der Zeilen ohne Größe
insert into public.liq_regeln (art, firma, notiz, quelle, stufen, groesse, kontotyp, maxdd_art, maxdd_usd, betrag_usd, dll_schutz, wie_kontotyp,
                               konto_weg_geblowt, abo_kuendigen_tage, lock_ueber_start_usd, maxdd_lock_ueber_groesse_usd)
select l.art, l.firma, 'Topstep 50k (Finn 14.12.2026): Daily Loss Limit 1.000 $, Max Loss Limit 2.000 $ — sonst wie die Zeile ohne Größe: ' || coalesce(l.notiz, ''),
       'Finn 14.12.2026 (Topstep 50k, RTP)', l.stufen, 50000, l.kontotyp, l.maxdd_art, l.maxdd_usd, 1000, l.dll_schutz, l.wie_kontotyp,
       l.konto_weg_geblowt, l.abo_kuendigen_tage, l.lock_ueber_start_usd, l.maxdd_lock_ueber_groesse_usd
from public.liq_regeln l
where l.firma = 'Topstep' and l.groesse is null and l.kontotyp in ('challenge', 'funded', 'winning_days')
  and not exists (select 1 from public.liq_regeln x where x.firma = 'Topstep' and x.groesse = 50000 and x.kontotyp = l.kontotyp);
