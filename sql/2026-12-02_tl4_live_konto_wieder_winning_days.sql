-- TL4 Tradeify Live darf Winning Days sein (Finn 02.12.2026: „Der soll weiterhin bei Winning Days bleiben … Du musst nur die Logik ändern,
-- dass er unter Radar nicht als geblowt angezeigt wird … ich kann den nicht zu Winning Days zurückändern … bitte zurückändern, dass er wieder
-- im Planer geplant wird.“). Nimmt Teil 1 + 3 von sql/2026-12-01_tl2_live_konto_bleibt_funded.sql zurück (eingespielt 02.12. auf ein
-- missverstandenes „Ja“ hin). Die Liquidations-Rechnung für Live-Konten (Boden = EOD-Höchststand − 4.500, bei 0 fest) bleibt, wie TL2/TL3 sie
-- gebaut haben; dass der WD-Farmer Echtgeld-Konten wieder plant, kommt mit dem Code-Auftrag TL4 (bis dahin plant er sie noch nicht).
-- Idempotent. Rückweg: sql/2026-12-01_tl2_live_konto_bleibt_funded.sql Teil 1 + 3.

-- Riegel weg: ein Echtgeld-Konto darf wieder auf Winning Days gestellt werden (auch von Hand in Accounts).
drop trigger if exists accounts_live_bleibt_funded on public.accounts;
drop function if exists public.accounts_live_bleibt_funded();

-- Jacob · Tradeify 150k …2403 · Elite Live zurück auf Winning Days (Stand vor dem 02.12.: winning_days, wd_farm true).
update public.accounts
   set account_type = 'winning_days',
       wd_farm = true,
       notes = case when coalesce(notes, '') ~ 'Winning Days seit' then notes
                    else btrim(coalesce(notes, '') || E'\nWinning Days seit 01.12.2026') end
 where id = '12785746-597a-4cc0-8848-be058990e8bc'
   and echtgeld is true
   and account_type = 'funded';
