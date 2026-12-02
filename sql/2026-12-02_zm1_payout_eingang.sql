-- ZM1 (Finn 02.12.2026: je Kunde einmal Zahlungsmittel + Anfangsstand, beim Payout „wo kam das Geld hin“): je ID EIN Zahlungsmittel als Payout-Eingang
-- markiert (Vorbelegung beim „erhalten“). Muster wie standard: Spalte boolean not null default false + eindeutiger Teil-Index je user_id.
-- Bestand geprüft (02.12.2026): zahlungsmittel hat RLS an, keine Policy für anon/authenticated (nur service_role/postgres schreiben, backup_reader liest) —
-- die neue Spalte ist damit ohne eigene Policy abgedeckt. standard ist „boolean not null default false“, Index zahlungsmittel_ein_standard „where standard“
-- (ohne aktiv: Archivieren setzt standard false). payout_eingang genauso: Archivieren setzt payout_eingang false (zahlungsmittel_app.py), darum der Index
-- ohne „and aktiv“ — strenger und gleich gebaut wie standard. Keine Identity/Defaults außer false.
-- Idempotent.

alter table public.zahlungsmittel add column if not exists payout_eingang boolean not null default false;

create unique index if not exists zahlungsmittel_ein_payout_eingang on public.zahlungsmittel (user_id) where payout_eingang;

comment on column public.zahlungsmittel.payout_eingang is
    'ZM1 02.12.2026: Payout-Eingang dieser ID (höchstens einer je ID, Index zahlungsmittel_ein_payout_eingang) — Vorbelegung beim „Payout erhalten“';
