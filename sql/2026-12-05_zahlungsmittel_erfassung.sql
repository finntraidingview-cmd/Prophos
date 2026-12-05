-- ZM-Erfassung live (Finn 05.12.2026: „bei jedem Kunden jede einzelne Zahlungsmethode angegeben und immer der Live-Kontostand aktuell“ —
-- Pascal trägt bis Sonntag alle Zahlungsmittel aller Kunden selbst ein). Nur additiv, nichts Bestehendes ändert seine Bedeutung.
--   • anbieter: welche Art von Zahlungsmittel (Revolut, Karte, MetaMask …) — für die Übersicht „welche Arten hat der Kunde, welche fehlen“.
--     Frei lassen (null) bleibt erlaubt: die 28 vorhandenen Zeilen haben noch keinen Anbieter, die Oberfläche rät ihn aus dem Namen.
--   • Basiswährung ist Dollar (Finn 04.12.2026: „Wir machen nur Dollar … standardmäßig Dollar“) → neue Zeilen ohne Angabe = USD.
-- „aktualisiert am“ braucht keine Spalte: jede Stand-Änderung ist eine neue Zeile in zahlungsmittel_stand mit created_at.

alter table public.zahlungsmittel add column if not exists anbieter text;

alter table public.zahlungsmittel drop constraint if exists zahlungsmittel_anbieter_check;
alter table public.zahlungsmittel add constraint zahlungsmittel_anbieter_check
  check (anbieter is null or anbieter in ('revolut','karte','metamask','etherfi','rise','binance','payoneer','bank','sonstiges'));

alter table public.zahlungsmittel alter column waehrung set default 'USD';
alter table public.zahlungsmittel_stand alter column waehrung set default 'USD';

comment on column public.zahlungsmittel.anbieter is
  'Art des Zahlungsmittels (revolut|karte|metamask|etherfi|rise|binance|payoneer|bank|sonstiges) — ZM-Erfassung 05.12.2026';
