-- 29.12.2026 (Finn, ~07:55 Dubai: „Finn Acc Lucid 004 ist gepasst, bitte zu Review"): Lucid 150k LDE15084019460004 → Challenge (ID Finn)
-- steht nach dem Trade von heute (cf1da251, +196,25 $) bei 159.110,50 $ = über dem Ziel 159.000 $. Die Ziel-Wache markiert erst nach dem
-- Abhaken des Trades; der steht noch in „Überprüfen". Markierung von Hand, wie die Ziel-Wache sie setzt (Korb „Bestanden").
update accounts
set ziel_erreicht_at = now(), ziel_erreicht_bal = tv_balance, ziel_usd = coalesce(ziel_usd, 159000)
where id = '6ad42095-475f-4682-b889-1b923a3e6e36' and ziel_erreicht_at is null;
