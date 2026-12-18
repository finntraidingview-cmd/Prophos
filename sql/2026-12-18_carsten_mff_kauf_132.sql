-- Carsten · MyFundedFutures 50k …6001: Kaufpreis 132 $ statt 159 $ (Finn 18.12.2026, über Pascal)
-- Pascal: „bei Carsten ich vor paar min 132 dollar hingeschrieben habe, nicht 159, das war die Vorlage“. Ursache war der Import: der Preis der
-- Block-Schablone gewann über das von Hand geänderte Feld (behoben in prophos.html .2531, BU-PREIS). Hier nur dieser eine Kauf: Kauf-Buchung
-- und Kaufpreis am Konto auf 132 $. Rückbau: beide wieder 159.
update public.transactions set amount = -132
 where id = 'bc419bdf-fc7f-4078-b3ca-b8fb8d7c3547' and kind = 'account_purchase' and amount = -159;
update public.accounts set purchase_cost = 132
 where id = (select account_id from public.transactions where id = 'bc419bdf-fc7f-4078-b3ca-b8fb8d7c3547') and purchase_cost = 159;
