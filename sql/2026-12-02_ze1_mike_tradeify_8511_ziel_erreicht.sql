-- ZE1 (02.12.2026): Mike · Tradeify 150k …8511 · Challenge (accounts 51407f1d-3f0b-4ff1-854e-e6b6822244e0) hat bestanden, stand aber nicht auf
-- „Ziel erreicht". Finn 02.12.2026: „Kannst du mal bitte gucken, dass ich den Nachfolger anlegen kann, weil der gepasst ist?"
-- Beleg: drei Pläne completed, master_pl 3.542,78 + 3.478,52 + 2.019 = 9.040,30 $ ≥ Ziel 9.000 $. Die letzte Lesung 157.021,30 $ stammt vom START des
-- letzten Trades (Plan 3bbf1ae5, 06:11 UTC); nach dem TP (+2.019 $, 07:13 UTC) nahm Tradeify die bestandene Eval sofort aus dem Login → End-Lesung lief
-- ins „Konto weg", kontoWegFolge urteilte „prüfen" (Master-TP per Toast nicht als Ende erkannt) → ziel_erreicht_at blieb leer, kein Nachfolger-Chip.
-- Eine neue Lesung geht nicht mehr (Konto nicht mehr im Login). Deshalb von Hand: ziel_erreicht_at + ziel_erreicht_bal (Lesung + TP des letzten Trades).
-- Guard: nur dieses Konto, nur solange ziel_erreicht_at leer ist (idempotent). Code-Fix dazu: Auftrag KW1.
update public.accounts
set ziel_erreicht_at = now(), ziel_erreicht_bal = 159040.30, updated_at = now()
where id = '51407f1d-3f0b-4ff1-854e-e6b6822244e0' and account_type = 'challenge' and ziel_erreicht_at is null;
-- Kontrolle: select ziel_erreicht_at, ziel_erreicht_bal from accounts where id = '51407f1d-3f0b-4ff1-854e-e6b6822244e0';
