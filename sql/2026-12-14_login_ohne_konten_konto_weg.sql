-- LOGIN OHNE KONTEN = KONTO WEG, Nachtrag für hängende Pläne (Finn 14.12.2026, Aaron · FundedNext Futures 50k …6376).
-- Code-Fix Build .2505 (prophos.html tvV2LoginOhneKonten): meldet der Tradovate-Login bei der Endlesung „No active accounts found“ / „No trading accounts
-- available“, gilt das wie konto_weg (keine weitere Lesung). Pläne, die schon davor daran hingen, bekommen die Marke hier.
--
-- Betroffen (Stand 14.12.2026 ~19:10 Dubai, status review, keine Balance gelesen, puls_fehler mit dem Text): 10 Pläne
--   18e303fb Aaron · FundedNext Futures 50k FNFTCHAARONLA86376 (finaler Trade, Hedge level_sl/liquidation +177,19 €) → das Auto-Abhaken (KW2, Schalter
--            konto_weg_geblowt bei FundedNext Futures) hakt ihn als geblowt ab und archiviert das Konto.
--   9 Pläne Tradeify Funded FTDFYSLX150347465998 / FTDFYSLX150988990826 (Ende 10.–11.12.) → nur Lesung beendet; Tradeify hat keinen Schalter, die Pläne
--            bleiben unter „Überprüfen“ zum Abhaken von Hand (Tradeify meldet den Text auch beim Wechsel in den Live-Rahmen — kein Blow ohne Finn).

update public.trade_plans
   set mt5_baseline = jsonb_set(mt5_baseline, '{final}', (mt5_baseline->'final') || jsonb_build_object(
         'konto_weg', true, 'konto_weg_at', now(), 'konto_weg_quelle', 'login_ohne_konten', 'puls_aufgegeben', true,
         'puls_fehler', 'konto_weg: Tradovate-Login ohne aktive Konten — ' || left(mt5_baseline->'final'->>'puls_fehler', 240)))
 where status = 'review' and route in ('tvv2', 'tsv2') and master_pl is null
   and jsonb_typeof(mt5_baseline->'final') = 'object'
   and (mt5_baseline->'final'->>'balance_end') is null
   and coalesce((mt5_baseline->'final'->>'konto_weg')::boolean, false) = false
   and (mt5_baseline->'final'->>'puls_fehler') ~* 'No active accounts found|No trading accounts available';

-- ══ ZURÜCK (Build .2506, Finn 14.12.2026: „so fix kannst du es nicht sagen, Login-Fehler sind oft — Radar liquidiert + Lesung 3× nicht = liquidiert weg“) ══
-- Schritt 2 (lief ~19:40 Dubai): die 9 Tradeify-Pläne ohne Liq-Beleg zurück, Lesung läuft weiter wie vorher
update public.trade_plans
   set mt5_baseline = jsonb_set(mt5_baseline, '{final}', ((mt5_baseline->'final') - 'konto_weg' - 'konto_weg_at' - 'konto_weg_quelle')
         || jsonb_build_object('puls_aufgegeben', false,
              'puls_fehler', regexp_replace(mt5_baseline->'final'->>'puls_fehler', '^konto_weg: Tradovate-Login ohne aktive Konten — ', '')))
 where mt5_baseline->'final'->>'konto_weg_quelle' = 'login_ohne_konten'
   and not (coalesce(mt5_baseline->'hedge'->>'sl_art', '') = 'liquidation' and mt5_baseline->'hedge'->>'grund' in ('level_sl', 'sl_feed'))
   and coalesce(mt5_baseline->'final'->>'grund', '') <> 'demo_liq';
-- Schritt 3: Aaron (Liq-Beleg + 7 Fehllesungen) bleibt Konto weg, Quelle wie die neue Regel — war schon vom Auto-Abhaken als geblowt gebucht (−1.643,52 $)
update public.trade_plans
   set mt5_baseline = jsonb_set(mt5_baseline, '{final,konto_weg_quelle}', '"liq_3x_keine_lesung"')
 where mt5_baseline->'final'->>'konto_weg_quelle' = 'login_ohne_konten';
