-- Abläufe als ZIEL + HINWEISE statt Skript (Finn 03.12.2026: „Ich möchte, dass du dich von diesen sechs Schritten und von diesen genauen Skripten
-- entfernst … Da muss nicht stehen, wie genau die Schritte sind, einfach nur, dass das Agreement gesigned wird. Man kann schreiben, wie das grob ist:
-- Hinweis, Hinweis, Hinweis — aber die KI muss es, falls sich das ändert, selber entschlüsseln können.")
-- schritte (Auftragstext für Atlas) bei FTMO Futures: Ziel + Hinweise, keine nummerierten Klicks, keine festen Knopf-Folgen.
-- schritte_kurz (Anzeige im Reiter „Abläufe") bei beiden Firmen: Hinweise statt Schritt-Liste. Lucids Auftragstext bleibt (läuft, enthält Finns Freigabe).
update public.ki_firma_ablauf set
  schritte = 'Ziel: Das Agreement für das bestandene Konto ist gezeichnet. Zeitfenster: am Tag NACH dem Bestehen, zwischen 03:00 und 12:00 Uhr Dubai. Hinweise, kein Skript — die Seite kann sich ändern, finde den Weg selbst: Das Lesezeichen heißt „FTMO Futures“ (nicht „FTMO“). Das bestandene Konto steht in der Kontoübersicht auf „Passed“ und bietet dort das Zeichnen des Agreements an. Zum Zeichnen gehört, das Agreement zu bestätigen und die Signatur am Ende noch einmal zu bestätigen — erst dann ist es gezeichnet. Fertig bist du, wenn FTMO das Agreement als eingereicht zeigt (zuletzt: „Under Review“ / „Signature Submitted“). Die neue Kontonummer kommt erst nach der Prüfung durch FTMO.',
  schritte_kurz = '["Lesezeichen „FTMO Futures“, nicht „FTMO“", "Das Konto steht in der Übersicht auf „Passed“", "Zeichnen heißt: Agreement bestätigen und die Signatur am Ende noch einmal bestätigen", "Fertig, wenn FTMO „Under Review“ zeigt"]'::jsonb
 where firma = 'FTMO Futures' and ereignis = 'bestanden';
update public.ki_firma_ablauf set
  schritte_kurz = '["Das bestandene Konto steht unter Accounts", "Hochstufen heißt bei Lucid „Upgrade to Funded“", "Dem Agreement darf Atlas hier zustimmen (von Finn dauerhaft freigegeben)", "Fertig, wenn Lucid den Erfolg meldet"]'::jsonb
 where firma = 'Lucid Trading' and ereignis = 'bestanden';
