-- AH1 (03.12.2026 ~03:10 Dubai, Finn im Radar → „Erledigt“: „bitte mal alle Trades abhaken hier“): drei Zeilen.
-- Dieselben Schreibvorgänge wie der Knopf „Abhaken“ = PATCH /admin/wd-plaene {aktion:'erledigt'} (app.py admin_wd_plaene, Zweig „erledigt“:
-- _wd_erledigt_upd, _buchen, _good_day; Vorbild sql/2026-11-23_ab1_radar_abhaken.sql). konto_status 'none' („Nichts ändern“) bei beiden.
--   1  Carsten · Lucid Trading 150k …0009 · HT (Plan 2786f85f, Orbit tvv2, Challenge): nie gestartet (Tagesreset 02.12., „Start-Fehler unklar“;
--      Puls las um 01:34 Dubai: Konto flach, Today P&L 0, Balance 156.967,50) → master_pl 0, kein Fusion-P&L, pl_quelle 'hand' (ohne Vorbelegung
--      schickt der Knopf 'hand', wie AB1 1–3). Kein Blow (Balance weit über dem Boden), kein Good Day (P&L 0).
--      Bewusst NICHT mitgeschrieben: der Knopf setzt bei tvv2 konto_typ 'winning_days', wenn leer (_konto_typ) — für diesen Challenge-Plan wäre das
--      falsch; konto_typ bleibt leer (Konto ist challenge).
--   2  Carsten · FundedNext 100k …1838 · HT (Plan 2265942f, Echo V2 mt5v2, Tage-Mini 0,01 Lot): P&L wie am Plan −0,13 $; Echo V2 hat keinen Hedge →
--      slave_pl null (der Knopf lehnt slave_pl bei mt5v2 ab); final und ended_at stehen schon (Endlesung 105.039,02). Kein Blow, kein Good Day
--      (keine Futures-WD-Firma). _buchen löscht bei slave_pl null vorhandene wd_hedge-Buchungen zum Plan (keine vorhanden).
--   3  Chris · Tradeify 150k …2310 · HT (Plan b4815346, Winning Day): NICHT abgehakt. „Jetzt abhaken“ steht in „Wartet auf Balance“ und öffnet ohne
--      Lesung das Popup „Ohne Lesung abhaken — P&L von Hand eintragen“ (bzw. merkt nur vor, solange Puls noch liest) — es fehlt die Lesung nach dem
--      Trade (letzte Konto-Lesung 02.12. 11:15 Dubai = vor dem Start, Ende 12:00 Dubai). Am Plan stehen +293,72 $ / Fusion −92,83 € und
--      winning_day = true; Good-Day-Zählung und wd_hedge-Buchung hingen am Abhaken mit bestätigtem P&L.
-- Idempotent: nur aus status 'review'.

begin;

-- 1) Carsten · Lucid Trading 150k …0009 · nie gestartet 02.12.
update public.trade_plans
   set status = 'completed', master_pl = 0, slave_pl = null, pl_quelle = 'hand', completed_at = now()
 where id = '2786f85f-3351-4974-9c9f-052f592fc6c0' and status = 'review' and route = 'tvv2';

-- 2) Carsten · FundedNext 100k …1838 · Tage-Mini −0,13 $
update public.trade_plans
   set status = 'completed', master_pl = -0.13, slave_pl = null, completed_at = now()
 where id = '2265942f-ac70-4bcf-820f-ffbffc5df2d6' and status = 'review' and route = 'mt5v2';

-- (1, 2: _buchen löscht bei slave_pl null vorhandene wd_hedge-Buchungen zum Plan — geprüft 03.12. ~03:15 Dubai: keine)
delete from public.transactions
 where kind = 'wd_hedge' and auto_generated
   and (notes like 'Trade #2786f85f WD-Hedge%' or notes like 'Trade #2265942f WD-Hedge%');

commit;

-- Kontrolle:
-- select id, status, master_pl, slave_pl, pl_quelle, completed_at, konto_typ from public.trade_plans
--  where id in ('2786f85f-3351-4974-9c9f-052f592fc6c0', '2265942f-ac70-4bcf-820f-ffbffc5df2d6', 'b4815346-943f-4948-9253-843bb63b8f0b');
