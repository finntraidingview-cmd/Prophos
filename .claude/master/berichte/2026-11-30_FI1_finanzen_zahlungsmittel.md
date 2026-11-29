# FI1 — Finanzen: Zahlungsmittel je Kunde, Konto-Kauf bucht von selbst, Payout bis „angekommen“

> **KORREKTUR nach Finns Antworten (30.11.2026, FI2):**
> 1. **Keine Arten, keine Anbieter-Liste.** „Gleicher Aufbau … Ich füge einfach ein Finanzmittel hinzu und benenne es, z. B. ‚Revolut-Account‘.“
>    Ein Zahlungsmittel = Name (frei) · Währung · Kennung/Notiz (optional) · Standard ja/nein; beliebig viele je ID, genau eines Standard.
>    Die Meta Wallet ist ein Zahlungsmittel wie jedes andere. Die Spalte `art` im SQL-Entwurf unten entfällt (gebaut in FI2 ohne `art`).
> 2. **Rise fällt weg.** „Rise kannst du weglassen, die ziehen immer direkt aus der Wallet auf.“ Nur Apex und Topstep bekommen später (Stufe 3)
>    „auf der Bank angekommen“; alle anderen Firmen haben keinen Ankommens-Schritt und keine Buchung dafür. Einstellung je Firma:
>    Auszahlungsweg **Bank / keiner** (nicht Bank / Rise). Die Rise-Teile unten (Wallet-Eingang, „Auf der Wallet ✓“) gelten nicht mehr.
> 3. **Alte Käufe** bleiben ohne Zahlungsmittel, nur neue Käufe werden zugeordnet (Vorschlag gilt, keine Gegenrede).
> Stufe 1 ist mit FI2 gebaut: `sql/2026-11-30_fi2_zahlungsmittel.sql`, `zahlungsmittel_app.py`, Admin → Finanzen → Zahlungsmittel.

Slave 4 · 30.11.2026 · Stand origin/main .2365 · DB nur gelesen (SELECT) · Demo: `demo/finanzen-zahlungsmittel.html`

Finn (Diktat 30.11.): Jeder Kauf in Prophos ist schon die Transaktion. Von Hand nur: Geld an Kunden schicken, Geld abbuchen, Payout-Eingang.
Je Kunde Zahlungsmittel (Meta Wallet, Bankkonto, Revolut, OKX, Krypto-Payment), alle gleich gebaut, eines ist Standard. Ein Kauf zahlt mit
dem Standard, beim Kauf umwählbar. Payout je Konto bis „angekommen“. Nachtrag: Auf die **Bank** kommen nur Apex und Topstep, alle anderen
zahlen über **Rise** aus — als Einstellung je Firma, nicht als feste Namen.

## 1. Ist-Stand (belegt)

| Baustein | Gibt es? | Wo |
|---|---|---|
| Käufe als Transaktion | **ja, von selbst** — `transactions.kind = account_purchase`, −Kaufpreis, immer EUR, ohne Zahlungsmittel | prophos.html 52382 (Anlegen), 54077 (Bulk), 48508 (Nachfolger); app.py 24455 (/admin/konto-anlegen, Kaufliste „Gekauft“), 25102 (Reset), 26765 (PA1-Knopf) |
| Bestand Käufe | 1.724 Zeilen account_purchase (DB), 1.658 von 1.824 Konten mit Kaufpreis haben eine | SELECT 30.11. |
| Payout-Kette | `pending_payouts`: pending → (approved_at) → received; „erhalten“ legt `transactions.kind = payout` an und merkt `received_tx_id` | app.py 20274–20394 (/admin/payout-erhalten), 20411 (approved), 20662 (anfragen); prophos.html 85919 |
| „Auf Bank/Wallet angekommen“ | **nein** — nur Freitext `liegt_bei` (Mail-Matcher: angefragt · geprüft · gesendet) | app.py 23586–23595 |
| Bankkonten je ID | **ja** — `bank_konten` (Zweck Account-Kauf/Vergütung/Sonstiges, EUR/USD), `bank_buchungen` mit 4 Arten (Zahlung von HT +, Zahlung an HT −, Payout +, Account-Kauf −), Auszüge `bank_auszuege` | sql/2026-11-24_bk1, _bk4, _bk6 (alle drei laut DB eingespielt); bank_app.py, bank_auszug.py; Admin → Finanzen → Bankkonto (prophos.html 15272) |
| Bestand Bank | 19 Konten bei 10 IDs; 478 Buchungen, alle `quelle = sheet` (Import), **nie** automatisch aus Prophos: Account-Kauf 379 (−141.327 €), Zahlung von HT 80, Payout 16, Zahlung an HT 3 | SELECT 30.11. |
| Meta Wallets je ID | **ja** — `id_wallets` (Chain + Adresse, 73 Wallets), `wallet_tx` mit Kategorie (u. a. Payout, Account Kauf) | prophos.html 22784 ff., Admin → Finanzen → Meta Wallet (15055) |
| Standard-Zahlungsmittel | **nein** — keine Spalte, keine Auswahl | — |
| Zahlungsmittel am Kauf | **nein** — weder an `transactions` noch an `accounts` | — |
| Revolut / OKX / Krypto-Payment als eigene Art | **nein** — Revolut steckt heute als `bank_konten`-Zeile, OKX nur als Wallet-Label („…_OKX“) | — |

**Wo Payouts heute landen (Nachtrag Rise):** `bank_buchungen` Art Payout = Topstep 10, Apex 3, 3 ohne Firmenname (10.887 €).
`wallet_tx` Kategorie Payout = 50 Eingänge in USDC/USDT auf Meta Wallets (bis 26.11.). Die Rise-Firmen (Tradeify, FundedNext, The5%ers …,
zusammen > 150 erhaltene Payouts in `transactions`) landen also auf den **Meta Wallets** — ohne Verknüpfung zur Payout-Zeile. Das ist mein Schluss
aus den Summen, nicht Zeile für Zeile abgeglichen.

**Doppelt heute:** Ein Kauf steht zweimal — in `transactions` (von selbst, ohne Zahlungsmittel) und in `bank_buchungen` (Import aus dem Sheet).
Der Kern des Umbaus ist, diese beiden zu einer Buchung zu machen.

## 2. Konstrukt

```
                     Kunde (ID)
                         │
            ┌────────────┴─────────────┐
     Zahlungsmittel (n)          Firmen-Einstellung
  Art · Name · Währung ·       Auszahlungsweg: Bank | Rise
  Standard (genau 1)                     │
            │                            │
  ┌─────────┼──────────────┬─────────────┘
  │         │              │
Konto-Kauf  Hand-Buchung   Payout je Konto
(von selbst, (nur Zahlung  angefragt → erhalten → angekommen
 Standard,   von / an HT)  (Bank → Bank-Mittel, Rise → Meta Wallet;
 umwählbar)                 ein Klick legt den Eingang an)
  └─────────┴──────────────┘
            │
   Transaktionen je Kunde  ── Haken „geprüft“ (gegen Auszug / Wallet)
```

1. **Zahlungsmittel** — eine Liste je ID, alle gleich: Art (Meta Wallet · Bankkonto · Revolut · OKX · Krypto-Payment), Name, Währung (EUR/USD/USDT),
   Startsaldo, genau eines `standard`. Saldo = Start + Σ Transaktionen auf diesem Mittel. Bestehende `bank_konten` und `id_wallets` werden
   Zahlungsmittel (Verweis, keine Kopie der IBAN/Adresse).
2. **Konto-Kauf** — die bestehende Kauf-Buchung bekommt `zahlungsmittel_id` = Standard der ID; im Anlegen-Fenster, im Bulk und bei „Gekauft“
   in der Kaufliste ein Auswahlfeld (vorausgewählt Standard). Kein zweiter Eintrag in `bank_buchungen`.
3. **Von Hand** nur noch „Zahlung von HT“ / „Zahlung an HT“ (wie BK4), auf ein Zahlungsmittel.
4. **Payout** — `pending_payouts` bekommt einen dritten Schritt `angekommen_at` + `zahlungsmittel_id`. Der Weg kommt aus einer **Firmen-Einstellung**
   `auszahlungsweg` (bank | rise; Standard rise, Apex + Topstep bank). Bank → vorausgewählt das Bank-/Revolut-Mittel, Rise → die Meta Wallet.
   Der Klick setzt das Zahlungsmittel an der schon vorhandenen Payout-Transaktion (`received_tx_id`) — keine neue Zeile, kein Doppel.
5. **Prüfen** — je Transaktion ein Haken `geprueft_at` (wer, wann). Grundlage bleibt der Monatsauszug (BK6) bzw. `wallet_tx`. Keine automatische
   Bewertung, nur der Haken.

**HT / Emin:** alles hängt an der ID, sichtbar wie heute über `kapital_app._gate` (Finn + Pascal alle HT-IDs, Verwalter nur seine Gruppe).
Emins eigene Finanz-Software wird nicht angefasst; die Firmen-Einstellung `auszahlungsweg` gilt als Standard, eine Gruppe kann abweichen.

### SQL-Entwurf (nicht eingespielt, nicht im Repo als Datei)

```sql
create table public.zahlungsmittel (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  art text not null check (art in ('meta_wallet','bankkonto','revolut','okx','krypto_payment')),
  name text not null,
  waehrung text not null default 'EUR' check (waehrung in ('EUR','USD','USDT','USDC')),
  start_saldo numeric not null default 0, start_am date,
  standard boolean not null default false,
  bank_konto_id uuid references public.bank_konten(id),      -- Verweis statt IBAN-Kopie
  wallet_id uuid references public.id_wallets(id),
  aktiv boolean not null default true, angelegt_von text, created_at timestamptz not null default now());
create unique index zahlungsmittel_ein_standard on public.zahlungsmittel (user_id) where standard and aktiv;
alter table public.zahlungsmittel enable row level security;
revoke all on public.zahlungsmittel from anon, authenticated;          -- nur über app.py, wie bank_*

alter table public.transactions    add column zahlungsmittel_id uuid references public.zahlungsmittel(id),
                                   add column geprueft_at timestamptz, add column geprueft_von text;
alter table public.pending_payouts add column angekommen_at timestamptz,
                                   add column zahlungsmittel_id uuid references public.zahlungsmittel(id);
-- Auszahlungsweg je Firma: als Feld in der bestehenden Firmen-Einstellung (z. B. firm_settings / Firmen-Reiter), Standard 'rise';
-- Startwerte: Apex Trader, Topstep → 'bank'.
-- transactions.kind bekommt 'zahlung_von_ht' / 'zahlung_an_ht' (oder kind 'manual' + art) — Entscheidung beim Bau.
```

Rückfüllen: Käufe ohne Zahlungsmittel bleiben leer (nicht raten); ab Stufe 2 bekommt jeder neue Kauf eines. Die 478 importierten
`bank_buchungen` bleiben als Archiv.

### Stufen

| Stufe | Inhalt | Wo | Schätzung |
|---|---|---|---|
| 1 | Tabelle `zahlungsmittel`, Liste je ID mit „als Standard“, Startbefüllung aus `bank_konten` + `id_wallets` | SQL, bank_app.py (oder eigenes zahlungsmittel_app.py), Admin → Finanzen | 2–3 h |
| 2 | Kauf bucht auf den Standard, Auswahlfeld in Anlegen / Bulk / „Gekauft“ / Nachfolger / Reset | prophos.html ACCOUNTS + BULK ADD, app.py /admin/konto-anlegen, /konto-suche, /konto-reset-bestaetigen | 3–4 h, Prüfer |
| 3 | Payout „angekommen“ mit Firmen-Einstellung Bank/Rise, Haken „geprüft“, Transaktionsliste je Kunde | app.py /admin/payout-*, prophos.html Admin → Payouts + Finanzen | 3–4 h, Prüfer |
| 4 | Hand-Buchungen von `bank_buchungen` auf Zahlungsmittel umstellen, Bank-Ansicht liest künftig `transactions` + Zahlungsmittel | bank_app.py, prophos.html Bankkonto | 2–3 h |

## 3. Demo

`demo/finanzen-zahlungsmittel.html` — Beispieldaten (3 erfundene Kunden, 78 Transaktionen, 12 Payouts; keine echten Namen, IBANs, Adressen).
Zahlungsmittel mit „als Standard“ und „+ Hinzufügen“, Reiter **Transaktionen** (Filter Zahlungsmittel / Art / ungeprüft, Haken, Hand-Eingabe nur
Zahlung von/an HT), **Konto kaufen** (Firma · Größe · Preis · Zahlungsmittel vorausgewählt Standard), **Payouts** (Kette angefragt → erhalten →
angekommen; Bank-Firmen „Auf der Bank ✓“, Rise-Firmen „Auf der Wallet ✓“; Auszahlungsweg je Firma per Klick umschaltbar).
Geprüft im Browser (1320 × 900): keine Konsolen-Fehler; Kauf FTMO 200k auf OKX bucht −900 USDT dort; Rise-Payout landet auf der Meta Wallet,
Bank-Payout auf dem Standard-Bankmittel; Standard wechseln wirkt auf die Vorauswahl.

## 4. Fragen an Finn

1. **Was ist mit Revolut/OKX heute?** Vorschlag: eigene Art je Anbieter (wie im Diktat), technisch alle gleich; Revolut-Konten aus `bank_konten` werden Art „Revolut“.
2. **Rise → Meta Wallet?** Vorschlag: Rise-Payouts standardmäßig auf die Meta Wallet der ID (die 50 „Payout“-Eingänge in `wallet_tx` sprechen dafür); umwählbar je Payout.
3. **Alte Käufe** (1.724 ohne Zahlungsmittel): leer lassen oder alle auf den heutigen Standard setzen? Vorschlag: leer lassen, erst neue Käufe buchen auf ein Zahlungsmittel — sonst stimmen die Salden der Vergangenheit nicht.
