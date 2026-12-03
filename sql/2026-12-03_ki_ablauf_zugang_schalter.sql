-- Atlas: Zugangsdaten + Echo als Schalter je Firma (Finn 03.12.2026: „sobald wir die Kontodaten haben, können wir immer den Account noch anlegen, weil es
-- ja viele, viele, viele Propfirms geben wird, wo wir so arbeiten müssen“). zugang = true → Atlas holt beim neuen Konto Login/Passwort/Server per Kopieren
-- (Helfer 0.9.38+), Prophos trägt sie beim Nachfolger ein und richtet Echo ein (mt5_provision an den PC der ID). Für jede neue CFD-Firma nur die
-- ki_firma_ablauf-Zeile mit zugang = true anlegen — kein Code. Start per Mail (start = 'mail') holt die Zugangsdaten immer. Idempotent.

alter table public.ki_firma_ablauf add column if not exists zugang boolean not null default false;
update public.ki_firma_ablauf set zugang = true where firma = 'Tradeify CFD';

-- Kontrolle: select firma, ereignis, start, zugang, aktiv from ki_firma_ablauf order by firma;
