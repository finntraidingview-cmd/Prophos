-- FT2 — FTMO 200k (CFD, MT5) IM CHALLENGE-PLANER (Finn 30.11.2026: „ich brauch eine Vorlage für 200k FTMO, nimm alle Werte von 100k
-- FTMO und verdoppel sie einfach“ und danach „ja für Trade-Planer auch mal alles rdy machen“).
--
-- BEFUND (Bericht .claude/master/berichte/2026-11-30_FT2_ftmo_200k_planer.md): Die FTMO-Regel in auto_plan_regeln.regeln.firmen[]
-- trägt groessen [100000, 200000], aber weder „skaliert“ noch einen Block je_groesse["200000"] (sql/2026-10-08_ftmo_kernwerte.sql,
-- Zeile 9: „Finn fragen, bevor 200k kommt“). ap_konto_rechnen (app.py) erkennt ein 200k-Konto deshalb richtig (Ziel 220.000, Boden
-- 180.000 aus ziel_pct/dd_pct), plant es aber mit den 100k-Werten: SL 2.070–2.475 $, TP 4.500–7.200 $, 25–35 Lot, Tagesgrenze 5.000 $.
-- Beleg: die FTMO-200k-Konten seit 23.11.2026 haben Auto-Pläne mit SL ≈ 2.100–2.440 $ und TP ≈ 4.600–7.200 $.
--
-- WAS DIESE DATEI TUT: genau EIN Block je_groesse["200000"] an der FTMO-Regel (Standard-Regel id = 1 = HT-Einstellungen):
--   • phasen.phase1 / phasen.phase2 = Kopie der 100k-Phasen der Firma (regeln.firmen[ftmo].phasen), Geld- und Lot-Spannen × 2:
--       sl, tp, menge, puffer.  Unverändert: ziel_pct, boden_pct (Prozente), menge_schritt (Lot-Schritt).
--       Stand 30.11.2026:  phase1  sl [2070, 2475] → [4140, 4950] · tp [4500, 7200] → [9000, 14400] · menge [25, 35] → [50, 70] · puffer [25, 50] → [50, 100]
--                          phase2  sl [2070, 2475] → [4140, 4950] · tp [3150, 4050] → [6300, 8100]  · menge [20, 30] → [40, 60] · puffer [25, 50] → [50, 100]
--   • daily_usd = Kopie von regeln.firmen[ftmo].daily_usd × 2 (5000 → 10000; FTMO max. Tagesverlust 5 %). Der Block geht der Firma vor
--       (ap_konto_rechnen mischt je_groesse[g] ohne phasen in die Regel; liq_kw_daily liest je_groesse[g].daily_usd zuerst).
-- Die Werte werden beim Einspielen aus der dann gültigen 100k-Zeile gerechnet (nicht fest eingetippt) — hat Finn die 100k-Werte bis
-- dahin geändert, ist der 200k-Block trotzdem genau das Doppelte.
--
-- BEWUSST NICHT ANGEFASST (skaliert schon von selbst oder ist schon da — Einzelheiten im Bericht):
--   • Ziel und Boden (ziel_pct 10/5 %, dd_pct 10 % × Kontogröße), Kaufpreis (kauf_eur 446 € gilt für die kleinste Größe und rechnet
--     linear hoch → 892 €), Echo-Hedge (Satz = Kontowert ÷ Polster, beides wächst mit), Größen-Erkennung (ap_groesse, Balance ±15 %).
--   • funded_cfd_plan_regeln: FTMO je_groesse["200000"] steht seit 03.11.2026 (sql/2026-11-03_funded_cfd_ftmo.sql, von Finn so abgenommen).
--   • „skaliert“: true an der Firma wäre der zweite Weg — nicht genommen, weil die Einstellungen (ap_einst_block_anlegen) bei
--     skalierten Firmen keine Werte je Größe anlegen lassen und Finn 200k dann nicht mehr einzeln ändern könnte.
--
-- IDEMPOTENT: schreibt nur, solange an der FTMO-Regel noch kein je_groesse["200000"] steht; „FTMO Futures“ (namen ['ftmofutures'])
-- wird nie getroffen. RÜCKBAU: regeln.firmen[ftmo].je_groesse → Schlüssel "200000" entfernen (dann plant 200k wieder mit den 100k-Werten).
-- Schon angelegte, noch nicht gestartete Pläne behalten ihre alten Werte, bis sie neu geplant werden (Nachplanen).

update public.auto_plan_regeln r
   set regeln = jsonb_set(r.regeln, '{firmen}', (
         select jsonb_agg(
                  case when f.elem->'namen' ? 'ftmo'
                            and jsonb_typeof(f.elem->'phasen') = 'object'
                            and not (coalesce(f.elem->'je_groesse', '{}'::jsonb) ? '200000')
                       then jsonb_set(f.elem, '{je_groesse}',
                              coalesce(f.elem->'je_groesse', '{}'::jsonb) || jsonb_build_object('200000',
                                -- Kopie von regeln.firmen[ftmo].phasen (100k): sl / tp / menge / puffer × 2, alles andere 1:1
                                jsonb_build_object('phasen', (
                                  select jsonb_object_agg(p.key, (
                                           select jsonb_object_agg(k.key,
                                                    case when k.key in ('sl', 'tp', 'menge', 'puffer') and jsonb_typeof(k.value) = 'array'
                                                         then (select jsonb_agg(to_jsonb(x.v::numeric * 2) order by x.o)
                                                                 from jsonb_array_elements_text(k.value) with ordinality x(v, o))
                                                         else k.value end)
                                             from jsonb_each(p.value) k))
                                    from jsonb_each(f.elem->'phasen') p))
                                -- Kopie von regeln.firmen[ftmo].daily_usd (100k: 5000) × 2
                                || case when jsonb_typeof(f.elem->'daily_usd') = 'number'
                                        then jsonb_build_object('daily_usd', (f.elem->>'daily_usd')::numeric * 2)
                                        else '{}'::jsonb end))
                       else f.elem end
                  order by f.ord)
           from jsonb_array_elements(r.regeln->'firmen') with ordinality as f(elem, ord))),
       updated_at = now()
 where r.id = 1
   and exists (select 1
                 from jsonb_array_elements(r.regeln->'firmen') e
                where e->'namen' ? 'ftmo'
                  and jsonb_typeof(e->'phasen') = 'object'
                  and not (coalesce(e->'je_groesse', '{}'::jsonb) ? '200000'));
