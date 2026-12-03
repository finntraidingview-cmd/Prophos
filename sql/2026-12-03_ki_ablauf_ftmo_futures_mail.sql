-- FTMO Futures „bestanden": Freigabe kommt per E-Mail (Finn 03.12.2026, Beispiel-Mail vom 25.11. an Chris für FTMO110764).
-- Nach dem Zeichnen des Agreements prüft FTMO etwa einen Tag; die Mail ist der Auslöser für den zweiten Schritt (Konto aktivieren, in Prophos anlegen).
-- Erkennungsmerkmale der Mail (für den geplanten Mail-Leser): Absender support@ftmo.com, Betreff „Your Sim-Funded Contract Agreement Has Been Approved",
-- im Text die Kontonummer („… Agreement for account FTMO110764 …") und der Knopf „Activate my Sim-Funded Account".
-- freigabe = 'mail' stand schon in der DB (03.12. von Hand gesetzt), hier nachgezogen, damit die Datei den Stand trägt. Zeile bleibt aktiv = false.
update public.ki_firma_ablauf
   set freigabe = 'mail',
       notiz = coalesce(notiz, '') || E'\nFreigabe-Mail: Absender support@ftmo.com, Betreff „Your Sim-Funded Contract Agreement Has Been Approved", Kontonummer im Text („for account FTMO…"), Knopf „Activate my Sim-Funded Account" — danach im Dashboard aktivieren.'
 where firma = 'FTMO Futures' and ereignis = 'bestanden' and coalesce(notiz, '') not like '%Has Been Approved%';
