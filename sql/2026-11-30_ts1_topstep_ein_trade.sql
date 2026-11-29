-- TS1 Topstep-Planer: Ein-Trade-Tag (Finn 30.11.2026: „beim Topstep-Planer bitte ändern: Aktuell werden immer zwei Trades gemacht, bitte ändere das zu
-- 75 %: immer nur ein Trade wird gemacht, also +4.500 oder halt − dieses Daily Loss. Zu 25 % wird das Ganze in zwei Trades gemacht, wie es gerade ist.“)
--
-- Der Anteil steht als Einstellung in planer_handel_wuerfel (wie der Handels-Würfel: ein Prozentwert je Planer × Unternehmen), neue Zeile
-- planer = 'topstep_ein_trade'. pct = so viele Topstep-Challenge-Konten bekommen je Tag EINEN Trade (TP = Tagesziel, SL = Verlustgrenze des Tages),
-- der Rest läuft in zwei Trades wie bisher. Gewürfelt wird fest je Konto × Tag (app.py ts1_wurf, Schlüssel „ts1|konto|tag“).
-- Keine Zeile = 0 % = alles wie bisher. Nur Hermann Technologies (gruppe '') bekommt 75 — das Unternehmen Emin hat keine Zeile und bleibt bei zwei Trades.
-- Reihenfolge: erst diese Datei, dann der Code (ohne Zeile ändert der Code nichts; ohne Code ist die Zeile wirkungslos).
-- Idempotent. Rückweg: delete from public.planer_handel_wuerfel where planer = 'topstep_ein_trade';   (der erweiterte Check kann bleiben)

-- 1) Der Check auf der Spalte planer kennt die neue Art noch nicht → erweitern (alte Werte bleiben alle erlaubt).
alter table public.planer_handel_wuerfel drop constraint if exists planer_handel_wuerfel_planer_check;
alter table public.planer_handel_wuerfel add constraint planer_handel_wuerfel_planer_check
  check (planer = any (array['challenge_cfd'::text, 'challenge_futures'::text, 'funded_cfd'::text, 'funded_futures'::text, 'winning_days'::text,
                             'firma_je_id'::text, 'topstep_ein_trade'::text]));

-- 2) Hermann Technologies: 75 % Ein-Trade-Tage. Ein von Hand geänderter Wert wird nicht überschrieben.
insert into public.planer_handel_wuerfel (planer, gruppe, pct)
values ('topstep_ein_trade', '', 75)
on conflict (planer, gruppe) do nothing;

-- 3) TS1b (Finn 30.11.2026 „4450–4550“): TP am Ein-Trade-Tag gestreut — Spanne an der Topstep-Kette (kette.ein_trade_tp), fest je Konto × Tag gewürfelt.
--    Der Code hat dieselbe Spanne als Standard; die Zeile macht sie in der Regel sichtbar und änderbar. Ein schon gesetzter Wert bleibt.
--    Rückweg: jsonb_set(…, '{kette}', kette - 'ein_trade_tp') — dann gilt der Code-Standard 4.450–4.550.
update public.auto_plan_regeln r
   set regeln = jsonb_set(r.regeln, '{firmen}', (
         select jsonb_agg(case when f.elem->'namen' ? 'topstep' and f.elem ? 'kette' and not (f.elem->'kette' ? 'ein_trade_tp')
                               then jsonb_set(f.elem, '{kette,ein_trade_tp}', '[4450, 4550]'::jsonb)
                               else f.elem end
                          order by f.ord)
           from jsonb_array_elements(r.regeln->'firmen') with ordinality f(elem, ord))),
       updated_at = now()
 where r.id = 1
   and exists (select 1 from jsonb_array_elements(r.regeln->'firmen') e
                where e->'namen' ? 'topstep' and e ? 'kette' and not (e->'kette' ? 'ein_trade_tp'));

-- Kontrolle:
-- select f->'kette'->'ein_trade_tp' from public.auto_plan_regeln r, jsonb_array_elements(r.regeln->'firmen') f where r.id = 1 and f->'namen' ? 'topstep';
-- select planer, gruppe, pct, updated_at from public.planer_handel_wuerfel where planer = 'topstep_ein_trade';
-- Anteil später ändern (z. B. 60 %):  update public.planer_handel_wuerfel set pct = 60, updated_at = now() where planer = 'topstep_ein_trade' and gruppe = '';
-- Für ein Unternehmen (gruppe = dessen gruppe_id als Text) eine eigene Zeile anlegen, sonst gilt dort 0 %.
