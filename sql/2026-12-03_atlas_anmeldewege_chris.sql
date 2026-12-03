-- Atlas: Anmeldewege je Prop-Firma für die ID Chris (PC von Chris pc-c19p2l, Chrome-Profil „Atlas V1“) — Finn 03.12.2026 ~10:50 Dubai, selbst am PC
-- durchgegangen: „Ich gehe mal ganz kurz bei Chris jede einzelne Propfirma durch und sag dir, wo man sich mit was anmelden muss … Du kannst gleich
-- diese Anmelde Daten schon mal speichern, und dann machen wir es für die anderen ID später."
-- Nur der WEG (Google-Knopf / Autofill / offen wegen 2FA), keine Zugangsdaten. Als ki_wissen, Aufgabe „anmelden · Chris" (je ID eigene Aufgabe, die
-- anderen IDs folgen). Der Kopf liest diese Aufgabe noch nicht von selbst — bis dahin steht der Weg im Auftragstext.
insert into public.ki_wissen (firma, aufgabe, inhalt, version, status, freigegeben_von, freigegeben_at)
select f, 'anmelden · Chris', i, 1, 'freigegeben', 'Finn (Master SQL 03.12.2026)', now()
from (values
  ('Topstep',       'Google: Lesezeichen öffnen, auf „Continue with Google" klicken, Google-Konto wählen — danach angemeldet.'),
  ('Tradeify',      'Google: auf den Google-Knopf klicken, Google-Konto wählen (Finn: „relativ sicher").'),
  ('FundedNext',    'Google: auf „Continue with Google" klicken, Google-Konto wählen.'),
  ('FTMO',          'Google: auf den Google-Knopf klicken, Google-Konto wählen — immer so, nie E-Mail/Passwort.'),
  ('FTMO Futures',  'Google: auf den Google-Knopf klicken, Google-Konto wählen — immer so, nie E-Mail/Passwort.'),
  ('The5ers',       'Google: auf den Google-Knopf klicken, Google-Konto wählen (Finn: „müsste auch Google sein").'),
  ('Tradeify FX',   'Autofill: gespeicherte Zugangsdaten stehen schon im Formular bzw. als Vorschlag — nur auf Anmelden klicken, nichts tippen.'),
  ('Lucid Trading', 'Autofill: nach unten scrollen, auf „Launch Dashboard" klicken; die gespeicherten Zugangsdaten stehen im Formular — nur anmelden klicken.'),
  ('Blue Guardian', 'Autofill: gespeicherte Zugangsdaten stehen im Formular — nur auf Anmelden klicken, nichts tippen.'),
  ('FundingPips',   'OFFEN: Autofill ist da, aber es kommt eine 2FA-Abfrage — vorerst auslassen (Finn: „mal noch offen lassen").'),
  ('Apex',          'OFFEN: Daten sind vorausgefüllt, aber es kommt eine 2FA-Abfrage — vorerst auslassen (Finn: „mal noch offen lassen").')
) as v(f, i)
where not exists (select 1 from public.ki_wissen w where w.firma = v.f and w.aufgabe = 'anmelden · Chris');
