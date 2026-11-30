-- TR1 Tradeify Live (Elite Live / „Special Program“) — Einstellung für den eigenen Planer-Weg im Funded-Planer (Finn 30.11.2026).
-- Gilt nur für Konten mit accounts.echtgeld = true + Tradeify Futures + account_type funded (app.py tl_ist_konto, Modul tradeify_live.py).
-- Ohne diese Tabelle plant KEIN Live-Konto (fail-closed: Grund „Tradeify Live aus“); alle anderen Planer sind davon unberührt.
-- aktiv = Not-Aus für alle Live-Konten. Startwert true: geplant wird trotzdem erst, wenn das Konto auto_planer an hat (wie jedes Funded-Konto).
-- tradeify = Regel; fehlende Schlüssel nimmt der Code aus TL_STANDARD (tradeify_live.py). Werte (Finn):
--   ziel 4.000–6.000 $ je Konto × Monat (fest gewürfelt), TP = Rest + Puffer 25–40, SL 2.000–2.500 (nie näher als 50 $ an den Trailing-Boden),
--   1–2 NQ, Trailing-DD 4.500 (EOD), Lock ab EOD-Hoch 4.600 bei +100, Hedge 1.500 € auf 4.500 $ Abstand zum Boden.
-- Stufe (b) WD-Phase (Block "wd"), sobald das Monatsziel einmal erreicht ist (nie zurück zum Pump im selben Monat): Tage ≥ 250 $ zählen, bis 5 Tage
--   UND Profit ≥ soll = max(Monatsziel, 4.600); TP 260–320, SL 700–900, 1 NQ, Hedge 200 € je 250 $ SL; ab Profit 4.620 drückt der SL den Profit nie
--   unter 4.500 (+20). Danach halten bis zum Monatswechsel (neues Ziel, Zähler zurück, wieder Pump).
-- Reihenfolge: erst den TR1-Code ausliefern, dann einspielen. Idempotent.
create table if not exists public.tl_regeln (
  id         smallint primary key default 1 check (id = 1),
  aktiv      boolean not null default true,
  tradeify   jsonb   not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);
alter table public.tl_regeln enable row level security;
revoke all on public.tl_regeln from anon, authenticated;

insert into public.tl_regeln (id, aktiv, tradeify) values (1, true, '{
  "ziel": [4000, 6000], "puffer": [25, 40], "sl": [2000, 2500], "kontrakte": [1, 2], "symbol": "NQ",
  "dd": 4500, "lock_eod": 4600, "lock_boden": 100, "liq_puffer": 50, "sl_min": 100, "tp_min": 100,
  "hedge": [1500, 4500],
  "wd": {"tage": 5, "min_tag": 250, "tp": [260, 320], "sl": [700, 900], "kontrakte": [1, 1], "schutz": 4500, "schutz_puffer": 20,
         "schutz_ab": 4620, "sicher": 4600, "hedge": [200, 250]}
}'::jsonb)
on conflict (id) do nothing;

-- Prüfen: select aktiv, tradeify from public.tl_regeln where id = 1;
-- Not-Aus:  update public.tl_regeln set aktiv = false, updated_at = now() where id = 1;
-- Rückweg (Live-Konten planen danach nicht mehr): drop table if exists public.tl_regeln;
