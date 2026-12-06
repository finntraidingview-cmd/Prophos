-- FIRMA ALS EIGENER EINTRAG IN „KUNDEN“ (06.12.2026, Finn: „füge noch einmal ganz kurz unser Geschäftskonto hinzu … unser Binance-Konto … so quasi als
-- ID noch allgemein die Firma und dann damit auch das Binance-Konto“; Wio-Bankkonto: „den lassen wir weg“ → NICHT angelegt).
-- Das Firmen-Binance gibt es schon als Zahlungsmittel „Binance“ (Wallet, Einzahlungsadresse) unter Finns ID, mit Käufen daran. Nicht doppelt anlegen
-- und nicht umhängen (Käufe hängen über user_id, Trigger prüfen Besitz) — nur als Firmen-Konto markieren. Die Oberfläche (Admin → Finanzen → Kunden)
-- zeigt markierte Zahlungsmittel in der eigenen Zeile „Hermann Technologies“ (zählt nicht als Kunde) und nimmt ihren Stand aus dem Stichtag-Stand
-- statt live von der Chain (Börsenkonto: die Einzahlungsadresse hält selbst kein Guthaben).
-- Der Stand vom 06.12.2026 (Finns Screenshot) wurde einmalig direkt in zahlungsmittel_stand eingetragen — Beträge und IDs stehen bewusst nicht im Repo.
-- Markiert wurde per ID in der SQL-Konsole; hier nur die Spalte.

alter table public.zahlungsmittel add column if not exists firma_konto boolean not null default false;
comment on column public.zahlungsmittel.firma_konto is 'Geschäftskonto der Firma (nicht des Kunden) — eigene Zeile „Hermann Technologies“ in Finanzen → Kunden (06.12.2026)';
