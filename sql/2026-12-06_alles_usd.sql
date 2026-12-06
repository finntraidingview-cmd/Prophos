-- ============================================================================
-- Prophos: ALLES IN USD (06.12.2026)
--
-- Finn 06.12.2026: „Alles ist in Dollar. Jede einzelne Währung ist Dollar, außer der Fusion-Hedge." und „Jede Einzelsache, die aktuell
-- gerade in Euro ist, musst du in Dollar umwandeln … mit dem aktuellen Wechselkurs". Accounts werden in $ gekauft, Payouts kommen in $.
-- Code dazu: Branch usd-umbau (prophos.html Build .2447, app.py, kapital_app.py) — Datei und Deploy GEMEINSAM einspielen: der neue Code
-- liest accounts.purchase_cost als USD (keine Währungsspalte), der alte als EUR.
--
-- BLEIBT EUR (wird hier NICHT angefasst): Fusion-Hedge (trade_plans.hedge_eur, slave_pl/slave_risk, mirror_control.target_risk_eur,
-- transactions kind wd_hedge und live_pnl = Fusion-Hedge-Geld), kapital_fusion (Fusion-Kontostand), kapital_tageswerte (die Kapital-
-- Bilanz rechnet bewusst weiter in €, der Admin-Tab zeigt sie per Kurs in $), echte €-Konten (bank_konten/bank_buchungen/bank_auszuege,
-- zahlungsmittel/zahlungsmittel_stand mit waehrung EUR), Geschäftskonto-Buchungen aus Emins Sheet (kapital_gk_buchungen quelle 'sheet').
--
-- Ablauf je Tabelle: Originalwert in <spalte>_eur_alt + Kurs in eur_usd_kurs sichern, Betrag × Kurs (2 Nachkommastellen), Währungs-
-- spalte auf USD. Idempotent: jede Tabelle wird genau einmal umgerechnet (Marker in usd_umbau_20261206) und jede Zeile nur, solange
-- eur_usd_kurs leer ist — zweites Ausführen rechnet nichts doppelt. Alles in EINER Transaktion.
--
-- KURS: unten in usd_kurs GENAU EINMAL einsetzen — :kurs = USD je 1 EUR (EUR→USD-Faktor, z. B. 1.0852; EZB-Referenzkurs vom Tag).
-- Achtung: Prophos speichert sonst „€ je $" (fx_usd_eur, z. B. 0,9215) — hier ist es der KEHRWERT (1 / fx_usd_eur).
--
-- Vorher ansehen (nur lesen):
--   select currency, kind, count(*), sum(amount) from transactions group by 1, 2 order by 1, 2;
--   select currency, count(*) from pending_payouts group by 1;   select currency, count(*) from wiederkehrende_buchungen group by 1;
--   select waehrung, count(*) from kapital_einlagen group by 1;  select waehrung, quelle, count(*) from kapital_gk_buchungen group by 1, 2;
--   select currency, name, count(*) from firm_specs group by 1, 2 order by 1, 2;
--
-- RÜCKNAHME (je Tabelle, solange _eur_alt steht): update <tabelle> set <spalte> = <spalte>_eur_alt, currency = 'EUR', eur_usd_kurs = null
--   where eur_usd_kurs is not null;  delete from usd_umbau_20261206 where tabelle = '<tabelle>';  Kapital-RPCs: in den vier Funktionen „ * p_fx“ an den
--   Teil-C-Stellen wieder entfernen.
-- ============================================================================

begin;

-- ── EIN Kurs für alles ─────────────────────────────────────────────────────
create temp table usd_kurs on commit drop as
  select 1.0801::numeric as eur_usd;   -- EZB-Referenzkurs 04.12.2026 (frankfurter.dev, letzter Handelstag vor dem 06.12.)

do $$
declare k numeric := (select eur_usd from usd_kurs);
begin
  if k is null or k < 0.9 or k > 1.5 then
    raise exception 'Kurs % unplausibel — erwartet USD je 1 EUR zwischen 0,9 und 1,5 (nicht € je $ einsetzen)', k;
  end if;
end $$;

create table if not exists public.usd_umbau_20261206 (
  tabelle text primary key,
  kurs    numeric not null,
  at      timestamptz not null default now()
);
alter table public.usd_umbau_20261206 enable row level security;   -- nur Service-Key / SQL-Editor

-- ── TEIL A: Kaufpreise (keine Währungsspalte → alle Zeilen sind EUR) ─────────
alter table public.accounts
  add column if not exists purchase_cost_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.accounts x
   set purchase_cost_eur_alt = purchase_cost,
       purchase_cost = round(purchase_cost * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd
  from usd_kurs k
 where x.purchase_cost is not null
   and x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'accounts');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'accounts', eur_usd from usd_kurs on conflict (tabelle) do nothing;

alter table public.account_templates
  add column if not exists purchase_cost_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.account_templates x
   set purchase_cost_eur_alt = purchase_cost,
       purchase_cost = round(purchase_cost * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd
  from usd_kurs k
 where x.purchase_cost is not null
   and x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'account_templates');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'account_templates', eur_usd from usd_kurs on conflict (tabelle) do nothing;

alter table public.bulk_vorlagen
  add column if not exists purchase_cost_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.bulk_vorlagen x
   set purchase_cost_eur_alt = purchase_cost,
       purchase_cost = round(purchase_cost * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd
  from usd_kurs k
 where x.purchase_cost is not null
   and x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'bulk_vorlagen');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'bulk_vorlagen', eur_usd from usd_kurs on conflict (tabelle) do nothing;

-- ── TEIL B: Finanzen ──────────────────────────────────────────────────────
-- transactions: nur EUR-Zeilen, OHNE Fusion-Hedge (wd_hedge = Fusion-Gegenhedge in €, live_pnl = Hedge-Geld auf Live-Konten,
-- Fusion in €). Hinweis aus dem Code (prophos.html currencySign bis 06.12.2026): Altbuchungen mit currency 'USD' enthielten
-- laut Finanzen-Umstellung 01.08.2026 ebenfalls €-Beträge — die werden hier NICHT angefasst (siehe Teil D, bewusst auskommentiert).
alter table public.transactions
  add column if not exists amount_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.transactions x
   set amount_eur_alt = amount,
       amount = round(amount * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd,
       currency = 'USD'
  from usd_kurs k
 where upper(x.currency) = 'EUR'
   and x.kind not in ('wd_hedge', 'live_pnl')
   and x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'transactions');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'transactions', eur_usd from usd_kurs on conflict (tabelle) do nothing;

alter table public.wiederkehrende_buchungen
  add column if not exists amount_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.wiederkehrende_buchungen x
   set amount_eur_alt = amount,
       amount = round(amount * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd,
       currency = 'USD'
  from usd_kurs k
 where upper(x.currency) = 'EUR'
   and x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'wiederkehrende_buchungen');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'wiederkehrende_buchungen', eur_usd from usd_kurs on conflict (tabelle) do nothing;

-- pending_payouts: amount stand in € (das Modal rechnete $ → € um, z. B. „2.500 $ = 2.314,60 € (Kurs 0,92584)"). Der ursprüngliche
-- $-Betrag wurde NIE gespeichert (keine Spalte, notes nur „Aus Admin angefragt · vorher: …"/Freitext) → Rückrechnung über den
-- heutigen Kurs, nicht über den Kurs des Anfragetags; Rundungsabweichung von wenigen $ je Anfrage möglich.
alter table public.pending_payouts
  add column if not exists amount_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.pending_payouts x
   set amount_eur_alt = amount,
       amount = round(amount * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd,
       currency = 'USD'
  from usd_kurs k
 where upper(x.currency) = 'EUR'
   and x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'pending_payouts');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'pending_payouts', eur_usd from usd_kurs on conflict (tabelle) do nothing;

alter table public.pending_payouts alter column currency set default 'USD';
alter table public.transactions alter column currency set default 'USD';
alter table public.wiederkehrende_buchungen alter column currency set default 'USD';

-- Abrechnungen Finanzen (Zyklus-Baseline muss zur $-Summe der Buchungen passen)
alter table public.finanzen_settlements
  add column if not exists cycle_netto_eur_alt numeric,
  add column if not exists cumulative_baseline_eur_alt numeric,
  add column if not exists client_amount_eur_alt numeric,
  add column if not exists house_amount_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.finanzen_settlements x
   set cycle_netto_eur_alt = cycle_netto,
       cumulative_baseline_eur_alt = cumulative_baseline,
       client_amount_eur_alt = client_amount,
       house_amount_eur_alt = house_amount,
       cycle_netto = round(cycle_netto * k.eur_usd, 2),
       cumulative_baseline = round(cumulative_baseline * k.eur_usd, 2),
       client_amount = round(client_amount * k.eur_usd, 2),
       house_amount = round(house_amount * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd
  from usd_kurs k
 where x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'finanzen_settlements');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'finanzen_settlements', eur_usd from usd_kurs on conflict (tabelle) do nothing;

-- Topstep-Manager (managed_*): keine Währungsspalte, bisher mit € beschriftet
alter table public.managed_accounts
  add column if not exists account_cost_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.managed_accounts x
   set account_cost_eur_alt = account_cost,
       account_cost = round(account_cost * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd
  from usd_kurs k
 where x.account_cost is not null
   and x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'managed_accounts');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'managed_accounts', eur_usd from usd_kurs on conflict (tabelle) do nothing;

alter table public.managed_payouts
  add column if not exists amount_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.managed_payouts x
   set amount_eur_alt = amount,
       amount = round(amount * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd
  from usd_kurs k
 where x.amount is not null
   and x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'managed_payouts');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'managed_payouts', eur_usd from usd_kurs on conflict (tabelle) do nothing;

alter table public.managed_settlements
  add column if not exists cycle_netto_eur_alt numeric,
  add column if not exists cumulative_baseline_eur_alt numeric,
  add column if not exists client_amount_eur_alt numeric,
  add column if not exists house_amount_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.managed_settlements x
   set cycle_netto_eur_alt = cycle_netto,
       cumulative_baseline_eur_alt = cumulative_baseline,
       client_amount_eur_alt = client_amount,
       house_amount_eur_alt = house_amount,
       cycle_netto = round(cycle_netto * k.eur_usd, 2),
       cumulative_baseline = round(cumulative_baseline * k.eur_usd, 2),
       client_amount = round(client_amount * k.eur_usd, 2),
       house_amount = round(house_amount * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd
  from usd_kurs k
 where x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'managed_settlements');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'managed_settlements', eur_usd from usd_kurs on conflict (tabelle) do nothing;

-- ── TEIL B2: Kapital-Einlagen (Währung je Zeile; kapital_app rechnet USD-Zeilen selbst zum Kurs nach €) ─
alter table public.kapital_einlagen
  add column if not exists betrag_eur_alt numeric,
  add column if not exists eur_usd_kurs numeric;
update public.kapital_einlagen x
   set betrag_eur_alt = betrag,
       betrag = round(betrag * k.eur_usd, 2),
       eur_usd_kurs = k.eur_usd,
       waehrung = 'USD'
  from usd_kurs k
 where upper(x.waehrung) = 'EUR'
   and x.eur_usd_kurs is null
   and not exists (select 1 from public.usd_umbau_20261206 m where m.tabelle = 'kapital_einlagen');
insert into public.usd_umbau_20261206 (tabelle, kurs) select 'kapital_einlagen', eur_usd from usd_kurs on conflict (tabelle) do nothing;

-- firm_specs: '€' nur noch bei Fusion (Frontend erzwingt € für Fusion ohnehin, mergeCustomFirmsIntoPresets)
update public.firm_specs set currency = '$' where currency = '€' and name not ilike '%fusion%';

-- ── TEIL C: Kapital-RPCs — Kaufpreis/Payouts jetzt USD, die Bilanz bleibt € (× p_fx = € je $) ─
-- 06.12.2026 (Prüfung vor dem Einspielen): die Live-Fassungen der vier Funktionen weichen von den 29.10.-Dateien in sql/ ab
-- (später direkt geändert). Darum KEIN Neuanlegen aus alten Dateien, sondern die Live-Definition lesen und nur die Währungsstellen
-- ersetzen — jede Ersetzung muss genau einmal treffen, sonst bricht die ganze Transaktion ab. Rechte bleiben (CREATE OR REPLACE).
--   alle vier:       coalesce(a.purchase_cost, 0)  →  coalesce(a.purchase_cost, 0) * p_fx      (Kaufpreis USD → €)
--   kapital_ketten:  sum(t.amount) s from transactions t  →  sum(t.amount * p_fx) s …               (Payout-Buchungen USD → €)
--   pending_payouts rechnete USD schon immer × p_fx — unverändert.
do $$
declare
  f record; d text; n int;
  ersetz constant text[][] := array[
    ['kapital_ketten(uuid, numeric)',              'coalesce(a.purchase_cost, 0) kauf', 'coalesce(a.purchase_cost, 0) * p_fx kauf'],
    ['kapital_ketten(uuid, numeric)',              'sum(t.amount) s from transactions t', 'sum(t.amount * p_fx) s from transactions t'],
    ['kapital_rueckblick_tag(uuid, date, numeric)', 'coalesce(a.purchase_cost, 0) kauf', 'coalesce(a.purchase_cost, 0) * p_fx kauf'],
    ['kapital_rueckblick_je_id(uuid, date, numeric)','coalesce(a.purchase_cost, 0) kauf', 'coalesce(a.purchase_cost, 0) * p_fx kauf'],
    ['kapital_ereignisse(uuid, numeric)',          'coalesce(a.purchase_cost, 0) kauf', 'coalesce(a.purchase_cost, 0) * p_fx kauf']];
  i int;
begin
  for i in 1 .. array_length(ersetz, 1) loop
    d := pg_get_functiondef(('public.' || ersetz[i][1])::regprocedure);
    if position(ersetz[i][3] in d) > 0 then
      continue;   -- schon umgestellt (zweiter Lauf)
    end if;
    n := (length(d) - length(replace(d, ersetz[i][2], ''))) / length(ersetz[i][2]);
    if n <> 1 then
      raise exception 'Teil C: % — „%“ trifft %× statt 1× — nichts geändert', ersetz[i][1], ersetz[i][2], n;
    end if;
    execute replace(d, ersetz[i][2], ersetz[i][3]);
  end loop;
end $$;

-- ── TEIL D: OFFEN — bewusst NICHT aktiv (erst nach Prüfung einkommentieren) ──
-- (1) kasse_entries.amount: die Kasse zeigt und erfasst seit jeher in $ (prophos.html Kasse: Intl USD) → vermutlich schon USD, nicht umrechnen.
-- (2) transactions mit currency 'USD', die laut Finanzen-Umstellung 01.08.2026 in Wahrheit €-Beträge enthalten (vor allem ältere
--     account_purchase/payout/manual). Vorher ansehen:
--     select kind, auto_generated, min(occurred_at), max(occurred_at), count(*), sum(amount) from transactions
--      where currency = 'USD' and kind not in ('wd_hedge', 'live_pnl') group by 1, 2;
--     Falls ja: dieselbe Rechnung wie Teil B, nur mit „upper(x.currency) = 'USD' and x.created_at < '2026-12-06'" — eigener Marker nötig.
-- (3) kapital_gk_buchungen: Geschäftskonto ist ein echtes €-Konto (Emins Sheet, quelle 'sheet') → bleibt €. Die eine EUR-Zeile aus
--     „Weitere Posten" (quelle 'hand') ggf. von Hand auf USD setzen, wenn sie kein €-Konto ist.
-- (4) managed_trades.live_pl (Live-Hedge im Topstep-Manager) — Währung unklar (Fusion = €?), nicht angefasst.

commit;
