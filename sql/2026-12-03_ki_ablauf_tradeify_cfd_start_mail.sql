-- Atlas: Tradeify CFD Phase 1 → Phase 2, Start per Mail (Finn 03.12.2026).
-- Ablauf bei Tradeify FX (belegt an Chris 02.12., deutsche Zeit): Ziel erreicht 03:51 → Mail „Congratulations: Phase 1 passed" 03:52 → Mail „Phase 2 of your
-- Classic challenge begins now" („Phase 2 Started") 03:54. Tradeify startet Phase 2 selbst — Atlas klickt vorher NICHTS. Die Mail nennt keine Kontonummer.
-- Finn: „Phase Two Started E-Mail ist der Trigger" · „jede E-Mail soll von KI durchgelesen werden, weil sie sich vielleicht mal so ändern" ·
-- „15 Minuten bis 24 Stunden, nachdem die E-Mail kam … in Tradeify FX einloggen, Account anklicken, Login-Daten holen" · mehrere gleichzeitig bestanden:
-- „welcher Nachfolger zu welchem Vorgänger … ist egal … die drei frischen hinzufügen".
-- start = 'mail': die Kette beginnt mit dem Bestehen (kein Atlas-Auftrag vorher), app.py ki_nachlauf_rechnen / _ki_mail_pruefen. Idempotent.

alter table public.ki_firma_ablauf add column if not exists start text not null default 'atlas';
do $$ begin
  alter table public.ki_firma_ablauf add constraint ki_firma_ablauf_start_chk check (start in ('atlas', 'mail'));
exception when duplicate_object then null; end $$;

insert into public.ki_firma_ablauf (firma, ereignis, aktiv, min_minuten, max_minuten, lesezeichen, schritte, notiz, nummer_muster, freigabe, mail_hinweis,
                                    ziel, warte_text, schritte_kurz, start)
values ('Tradeify CFD', 'bestanden', true, 15, 1440, null,
        'Tradeify FX startet Phase 2 selbst. Nach der Mail „Phase 2 Started" (15 min bis 24 h später, gewürfelt): Plus → Lesezeichen Tradeify FX, anmelden, '
        || 'ein frisches Phase-2-Konto anklicken, das noch nicht in Prophos steht, „Account Credentials" öffnen (Passwort über das Augen-Symbol), Foto, '
        || 'Account ID + Passwort + Server ablesen. Prophos legt den Nachfolger mit den Zugangsdaten an.',
        'Finn 03.12.2026: Start per Mail, KI liest jede Mail der Firma; mehrere gleichzeitig bestanden → je Vorgänger ein frisches Konto, Zuordnung egal. '
        || 'Offen: MT5/Echo für das neue Konto (Copy) — noch nicht automatisch.',
        '^\d{6,8}$', 'mail',
        'Tradeify FX (Absender …@tradeifyfx.co) meldet, dass die NÄCHSTE PHASE (Phase 2) der Challenge gestartet ist — bisher Betreff „Phase 2 of your Classic '
        || 'challenge begins now", im Text „Phase 2 Started … has officially begun". Nicht gemeint: „Congratulations: Phase 1 passed" (kommt kurz davor), '
        || 'Funded-Mails, Breach/Verstoß, Reset, Payout, Tradovate-/Tradeify-Futures-Mails, Werbung.',
        'Phase 2 des bestandenen Kontos steht als Nachfolger in Prophos, mit Zugangsdaten (Login, Passwort, Server).',
        '15 min bis 24 h nach der Mail „Phase 2 Started"',
        array['Konto besteht Phase 1', 'KI erkennt Mail „Phase 2 Started"', '15 min–24 h warten', 'Tradeify FX: frisches Phase-2-Konto anklicken',
              'Account Credentials ablesen (Foto)', 'Nachfolger mit Zugang in Prophos'],
        'mail')
on conflict (firma, ereignis) do update set
  aktiv = excluded.aktiv, min_minuten = excluded.min_minuten, max_minuten = excluded.max_minuten, schritte = excluded.schritte, notiz = excluded.notiz,
  nummer_muster = excluded.nummer_muster, freigabe = excluded.freigabe, mail_hinweis = excluded.mail_hinweis, ziel = excluded.ziel,
  warte_text = excluded.warte_text, schritte_kurz = excluded.schritte_kurz, start = excluded.start, updated_at = now();

-- Kontrolle: select firma, start, aktiv, freigabe, nummer_muster from ki_firma_ablauf;   → Tradeify CFD · mail · true · mail · ^\d{6,8}$
