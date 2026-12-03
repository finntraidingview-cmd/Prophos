-- Mail-Leser für Atlas (Finn 03.12.2026: „Wir müssen in die E-Mails eine KI einbauen … diese E-Mail ist der Trigger für die nächste Aktion.
-- Es muss eine KI sein, die zuordnen kann: E-Mail rein, zugeordnet, zack, nächster Trigger.")
-- Prophos liest die Postfächer der IDs schon mit (Tabelle mails). Wartet ein Konto nach einer Atlas-Aktion auf eine Mail der Firma (ki_firma_ablauf.freigabe
-- = 'mail' und mail_hinweis gesetzt), liest eine KI (app.py _ki_mail_pruefen, Haiku) jede Mail dieser Firma an die ID seit der Aktion und entscheidet:
-- gehört sie zu DIESEM Konto und ist sie die Freigabe? Je Mail × Konto genau ein Urteil hier — so wird keine Mail doppelt gelesen, und das Urteil ist
-- nachlesbar (Zeitstrahl in der Atlas-Spalte). Ein Ja zählt nur, wenn die KI als Konto genau die erwartete Kontonummer nennt.
create table if not exists public.ki_mail_urteil (
  mail_id       text        not null,
  account_id    uuid        not null,
  user_id       uuid,
  freigabe      boolean     not null default false,
  konto_gelesen text,
  grund         text,
  betreff       text,
  mail_datum    timestamptz,
  modell        text,
  erstellt_at   timestamptz not null default now(),
  primary key (mail_id, account_id)
);
alter table public.ki_mail_urteil enable row level security;   -- nur das Backend (Service-Schlüssel) liest und schreibt

-- mail_hinweis: woran die KI die erwartete Mail erkennt (freier Text, kein Muster). Gesetzt → KI-Zuordnung + danach EIN Auftrag freigabe_aktivieren.
alter table public.ki_firma_ablauf add column if not exists mail_hinweis text;
-- FTMO Futures: Beispiel-Mail 25.11.2026 an Chris für FTMO110764. nummer_muster: FTMO + 6 Ziffern (alle 12 Konten von Chris).
update public.ki_firma_ablauf
   set mail_hinweis = 'FTMO hat das gezeichnete Sim-Funded Agreement geprüft und freigegeben; das Sim-Funded-Konto kann jetzt im Dashboard aktiviert werden (bisher: Betreff „Your Sim-Funded Contract Agreement Has Been Approved", Knopf „Activate my Sim-Funded Account"). Nicht gemeint: „Contract Is Ready" (das ist die Aufforderung zum Zeichnen), Werbung, Bewertungs-Anfragen, Verstoß-Meldungen.',
       nummer_muster = coalesce(nummer_muster, 'FTMO\d{6}')
 where firma = 'FTMO Futures' and ereignis = 'bestanden';
