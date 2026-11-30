-- PF1 Marc (pc-7ftp5l) — 3 Topstep-Pläne nachholen (Master 30.11.2026, Finn: „das soll er automatisch machen wie immer“).
-- Anlass: 9× „TopstepX-Lesen abgebrochen: TimeoutError" (29.11. 23:40 – 30.11. 03:25 UTC), hängender TopstepX-Tab im Puls-Chrome, Neustart
-- jedes Mal „zu wenig Zeit". Seit 43cd7358/029bda9c merkt der Bot den Neustart vor: der erste Lauf scheitert voraussichtlich noch und schreibt
-- den Merker, der automatische Neuversuch desselben Plans (sfTick, ~20 min) startet das Puls-Chrome zuerst neu (bei lebendem Prophos-Tab: PN1,
-- nur die TopstepX-Tabs) und läuft dann normal.
-- Nur ausführen, wenn auf Marcs ID kein tvv2/tsv2-Trade offen ist (sonst „verboten": kein Neustart, kein Merker).
-- Reihenfolge: Long zuerst (Marcs Futures-Buch war zuletzt short), die zwei Shorts ≥ 60 min später (Gegenrichtung gleiche ID × Firma hart,
-- review zählt als laufend), ≥ 5 min auseinander. versuche → 0, sonst wäre der Deckel nach dem erwarteten ersten Fehlversuch voll und der
-- heilende zweite Versuch käme nie. Guard: nur noch geplante, nie gestartete, nie gesendete Pläne.
update public.trade_plans p
set start_um = now() + v.ab,
    start_um_gestartet_at = null,
    mt5_baseline = jsonb_set(jsonb_set(coalesce(p.mt5_baseline, '{}'::jsonb), '{start_fehler,status}', '"neu"'::jsonb, true),
                             '{start_fehler,versuche}', '0'::jsonb, true)
from (values ('b4116dcd', interval '6 minutes' + random() * interval '2 minutes'),
             ('3dcda64c', interval '72 minutes' + random() * interval '3 minutes'),
             ('6cd84164', interval '81 minutes' + random() * interval '3 minutes')) as v(kurz, ab)
where p.id::text like v.kurz || '%'
  and p.user_id::text like '6c206a34%'
  and p.status = 'planned' and p.started_at is null and p.orbit_gesendet_at is null
returning left(p.id::text, 8) as plan, p.richtung, p.start_um;

-- Kontrolle:
-- select left(id::text,8), richtung, status, start_um, mt5_baseline->'start_fehler' from trade_plans where id::text like any (array['b4116dcd%','3dcda64c%','6cd84164%']);
