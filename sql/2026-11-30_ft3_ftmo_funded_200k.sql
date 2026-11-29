-- FT3 — FTMO FUNDED 200k IM FUNDED-CFD-PLANER VERDOPPELN (Finn 30.11.2026 auf die Frage aus FT2 „Lots 10–17,5 und Ziel 1.500–2.500 $
-- wie 100k lassen oder verdoppeln?“: „ja verdoppeln“).
--
-- STAND VORHER (funded_cfd_plan_regeln id 1 → firmen[namen ∋ 'ftmo'].je_groesse, eingespielt 03.11.2026 mit sql/2026-11-03_funded_cfd_ftmo.sql):
--   100000: dd 10000 · sl [1750, 2450] · lots [10, 17.5] · ziel [1500, 2500] · sl_1pct [670, 780]   · hedge_eur 1500
--   200000: dd 20000 · sl [3500, 4900] · lots [10, 17.5] · ziel [1500, 2500] · sl_1pct [1500, 1700] · hedge_eur 3000
-- Lots und Ziel standen bei 200k also auf den 100k-Werten; dd, sl und hedge_eur waren schon das Doppelte.
--
-- NACHHER (als SELECT gegen die Live-DB probegerechnet, 30.11.2026):
--   200000: dd 20000 · sl [3500, 4900] · lots [20, 35]   · ziel [3000, 5000] · sl_1pct [1500, 1700] · hedge_eur 3000
--   100000 und alle anderen Firmen unverändert (Probe: 7 Firmen vorher/nachher, genau 1 geändert).
--
-- REGEL: Jeder Geld-/Lot-Wert des 100k-Blocks (Zahl oder reine Zahlen-Spanne), den der 200k-Block HEUTE GLEICH wie 100k trägt oder gar
-- nicht hat, wird 100k × 2 — gerechnet aus der beim Einspielen gültigen 100k-Zeile, nichts fest eingetippt. Werte, die bei 200k schon
-- eigene Zahlen haben, bleiben: dd / sl / hedge_eur sind bereits genau das Doppelte; sl_1pct [1500, 1700] ist seit 03.11. bewusst kein
-- glattes × 2 und wird bei FTMO ohnehin nie gelesen (app.py FCP_SL_1PCT_FIRMEN = nur fundednext).
-- Der FTMO-Block trägt keine Prozente, Tage, Zeiten oder Lot-Schritte — es gibt hier nichts, was nicht verdoppelt werden dürfte.
--
-- IDEMPOTENT durch genau diese Bedingung („200k-Wert = 100k-Wert“): nach dem ersten Lauf ist kein 200k-Wert mehr gleich dem 100k-Wert,
-- ein zweiter Lauf findet nichts und schreibt nicht (auch updated_at nicht). Bewusst NICHT „200k ≠ 2 × 100k → setzen“: das würde spätere
-- eigene 200k-Werte von Finn bei jedem Lauf wieder überschreiben.
-- Nur namen ∋ 'ftmo' (exakt) — „FTMO Futures“ steht in funded_plan_regeln (Schlüssel ftmofutures) und wird nie getroffen.
--
-- WIRKUNG (app.py fcp_konto_rechnen): lots sind absolute Master-Lots, ziel ist $ über dem Start. Mit doppelten Lots UND doppeltem Ziel
-- bleiben TP- und SL-Abstand in Punkten wie bei 100k (vorher: TP-Punkte wie 100k, SL-Punkte doppelt). Folgen von selbst:
--   • TP-Deckel = Ziel-Obergrenze + tp_deckel_plus (Firma, fest 1000) → 200k: 3.500 $ → 6.000 $. tp_deckel_plus selbst bleibt 1000 für
--     beide Größen (Firmen-Feld, nicht je Größe) — nicht angefasst.
--   • Hedge: hedge_eur 3000 bleibt (war schon × 2). Erster Payout (Refund): ziel [50, 100] fest, Hedge 0,5 × dd = 10.000 € — unverändert;
--     die Refund-Lots rechnet fcp_lots_verhaeltnis aus den jetzt doppelten Normal-Lots.
--   • Striking- und Gewinntag-Spannen gibt es bei FTMO nicht (Striking nur FundingPips, On Demand nur FundedNext) — nichts mitzuziehen.
--
-- WEN ES TRIFFT (gelesen 30.11.2026): KEIN Konto. FTMO Funded CFD gibt es 4 (HT 2, Emin 2), alle 100k bzw. kleiner; kein 200k-Konto,
-- kein Plan auf einem 200k-Funded. id 1 ist der Standard für alle Unternehmen — auch dort heute ohne Wirkung. Schon bestätigte Pläne
-- würden ohnehin bleiben, wie sie sind (der Planer rechnet nur neue Vorschläge).
-- RÜCKBAU: je_groesse."200000".lots → [10, 17.5] und .ziel → [1500, 2500].

with neu as (
  select f.ord,
         -- Kopie aus je_groesse."100000" × 2, nur für Schlüssel, die 200k gleich wie 100k trägt oder nicht hat
         (select jsonb_object_agg(k.key,
                   case jsonb_typeof(k.value)
                        when 'array' then (select jsonb_agg(to_jsonb(v.w::numeric * 2) order by v.o)
                                             from jsonb_array_elements_text(k.value) with ordinality v(w, o))
                        else to_jsonb((k.value #>> '{}')::numeric * 2) end)
            from jsonb_each(f.elem->'je_groesse'->'100000') k
           where (jsonb_typeof(k.value) = 'number'
                  or (jsonb_typeof(k.value) = 'array' and jsonb_array_length(k.value) > 0
                      and not exists (select 1 from jsonb_array_elements(k.value) e where jsonb_typeof(e) <> 'number')))
             and (not (f.elem->'je_groesse'->'200000' ? k.key) or f.elem->'je_groesse'->'200000'->k.key = k.value)) as patch
    from public.funded_cfd_plan_regeln r, jsonb_array_elements(r.firmen) with ordinality f(elem, ord)
   where r.id = 1
     and f.elem->'namen' ? 'ftmo'
     and jsonb_typeof(f.elem->'je_groesse'->'100000') = 'object'
     and jsonb_typeof(f.elem->'je_groesse'->'200000') = 'object')
update public.funded_cfd_plan_regeln r
   set firmen = (select jsonb_agg(case when n.patch is not null
                                       then jsonb_set(f.elem, '{je_groesse,200000}', (f.elem->'je_groesse'->'200000') || n.patch)
                                       else f.elem end
                                  order by f.ord)
                   from jsonb_array_elements(r.firmen) with ordinality f(elem, ord)
                   left join neu n on n.ord = f.ord),
       updated_at = now()
 where r.id = 1
   and exists (select 1 from neu where patch is not null);

-- Kontrolle: lots [20, 35], ziel [3000, 5000]
-- select f->'je_groesse'->'200000' from public.funded_cfd_plan_regeln r, jsonb_array_elements(r.firmen) f where r.id = 1 and f->'namen' ? 'ftmo';
