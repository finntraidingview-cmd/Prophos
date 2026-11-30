-- ============================================================================
-- Prophos: FUNDEDNEXT-SERVER-SCHREIBWEISE ANGLEICHEN (SV1, 30.11.2026) — NUR VORSCHLAG, NICHT EINGESPIELT
--
-- Finn 30.11.2026: „Bei FundedNext ist es immer FundedNext-Server 2 … da muss ein Leerzeichen zwischen Server und 2“.
-- Befund (Master, aktive Konten): „FundedNext-Server 2“ 166×, „FundedNext-Server2“ 3× (alt, 09/2026).
-- Seit SV1 schreibt Prophos neue/geänderte Konten in der häufigsten Schreibweise der Firma. Diese Datei gleicht die 3 alten Zeilen an.
--
-- VOR DEM EINSPIELEN PRÜFEN (Schritt 1): handeln die Konten noch, greift Echo (MT5-Copier) mit diesem Server darauf zu?
-- Ein laufendes MT5-Terminal, das mit „FundedNext-Server2“ eingeloggt ist, ist davon nicht betroffen (der Name gilt erst beim nächsten
-- Login über prophos-login.ini). Ist der Lese-EA-Snapshot dieser Konten auf „FundedNext-Server2“ bewiesen, heilt mt5ServerHeilen die
-- Zeile sonst wieder zurück — dann NICHT einspielen und Finn fragen.
-- Idempotent.
-- ============================================================================

-- Schritt 1 (nur lesen): welche Zeilen, letzte Änderung (Archiv steht nicht in accounts)
select id, name, firm, cred_server, updated_at
from public.accounts
where cred_server = 'FundedNext-Server2'
order by updated_at desc;

-- Schritt 2 (erst nach Prüfung): angleichen
begin;
update public.accounts
   set cred_server = 'FundedNext-Server 2'
 where cred_server = 'FundedNext-Server2'
   and lower(replace(firm, ' ', '')) like 'fundednext%';
commit;

-- Kontrolle: select cred_server, count(*) from public.accounts where lower(firm) like 'fundednext%' group by 1 order by 2 desc;
-- Rückweg: die IDs aus Schritt 1 merken und für genau diese wieder 'FundedNext-Server2' setzen.
