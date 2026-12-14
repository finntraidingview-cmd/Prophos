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
