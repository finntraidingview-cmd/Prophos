-- Marc · 2 Topstep-Käufe vom 14.12. vom Wallet „Marc Fischer“ auf sein Revolut-Konto umhängen (Finn 18.12.2026)
-- Finn: „Wie viel habe ich da schon für Topstep-Accounts gezahlt [Sheet „Marc Topstep FInn“] … Ziehst du diese Werte auch noch von der
-- jeweiligen Revolut-Balance ab?“ Im Sheet stehen 5 Topstep-Käufe (3 × 10.12., 2 × 15.12.). Die 3 vom 10.12. liegen schon auf Revolut
-- (zählen jetzt, weil nach dem Stand angelegt — zahlungsmittel_app.py); die 2 vom 14./15.12. hingen am Wallet (★ Standard) und gingen
-- deshalb nie von Revolut ab. Beträge bleiben, wie Prophos sie hat (220 $ je Konto; das Sheet nennt 199 $).
-- Rückbau: zahlungsmittel_id wieder auf 4867bd9e-48ae-4e3f-b762-ac9cbd149a57.
update public.transactions
   set zahlungsmittel_id = '3156f429-376b-4929-b535-d1f6695a3117'
 where id in ('c1b6bfa0-2047-47b0-b646-72862ced4b99', '9e4efc90-8484-4195-a844-203b101ab53b')
   and kind = 'account_purchase'
   and zahlungsmittel_id = '4867bd9e-48ae-4e3f-b762-ac9cbd149a57';
