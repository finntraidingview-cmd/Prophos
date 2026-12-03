-- Atlas → Reiter „Abläufe" (Finn 03.12.2026: „unter Atlas jede Firma haben, mit richtig schönen Zeitstrahlen: was das Ziel ist, wie der Ablauf ist …
-- wo ich auch sehe, so und so lange warten"). Drei Anzeige-Felder je Firmen-Zeile; der Auftragstext für Atlas bleibt schritte (unverändert).
--   ziel          ein Satz: was am Ende erreicht sein soll
--   warte_text    Wartezeit vor dem ersten Schritt in Worten, wenn min/max_minuten sie nicht treffen (sonst leer → Anzeige aus min/max)
--   schritte_kurz die groben Schritte bei der Firma als kurze Liste (Anzeige; den genauen Weg sucht Atlas selbst)
alter table public.ki_firma_ablauf add column if not exists ziel text;
alter table public.ki_firma_ablauf add column if not exists warte_text text;
alter table public.ki_firma_ablauf add column if not exists schritte_kurz jsonb;
update public.ki_firma_ablauf set
  ziel = 'Das bestandene Konto ist zum Funded-Konto hochgestuft und steht als Nachfolger in Prophos.',
  schritte_kurz = '["Accounts öffnen", "Beim bestandenen Konto „Upgrade to Funded“", "Agreement: Kästchen anhaken, „Submit“ (von Finn dauerhaft freigegeben)", "Meldung „Account upgrade successful“"]'::jsonb
 where firma = 'Lucid Trading' and ereignis = 'bestanden';
update public.ki_firma_ablauf set
  ziel = 'Das Agreement für das bestandene Konto ist gezeichnet, FTMO hat freigegeben, und das Funded-Konto steht als Nachfolger in Prophos.',
  warte_text = 'frühestens am nächsten Tag, 03:00–12:00 Dubai',
  schritte_kurz = '["Account Overview: Konto steht auf „Passed“", "„Sign Agreement“", "„Continue to Agreement“", "Kästchen anhaken", "„Sign Agreement“, dann „Confirm & Sign“", "Status „Under Review“"]'::jsonb
 where firma = 'FTMO Futures' and ereignis = 'bestanden';
