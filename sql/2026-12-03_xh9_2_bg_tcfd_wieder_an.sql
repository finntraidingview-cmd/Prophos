-- XH9 Schritt 2 (03.12.2026, Finn: Blue Guardian + Tradeify CFD heute wieder an — „bei allen Blue Guardian Trades, allen Tradeify CFD Trades“).
-- Erst NACH Schritt 1 (Würfel je Firma 50 %) und mit XH5 live (Verbund-Riegel + Planer-Trigger). Rückweg von XH7 und XH4:
--   XH7: auto_plan_regeln id 1 blueguardian/tradeifycfd planen false → true; funded_cfd_plan_regeln id 1 Blue Guardian/Tradeify CFD an false → true
--   XH4: Emin firmen_modell - 'tradeifycfd' (vorher 'aus'); Emin funded_regeln #- '{cfd,firmen,tradeifycfd,an}' (vorher false)
-- Danach plant der normale Weg neu: Nachplan-Takt (alle 5 min, HT + Gruppen; „keine Regel für diese Firma“ gilt nach der Regel-Änderung
-- (updated_at) nicht mehr) und fcp_tick (Funded CFD). Die gesicherten Pläne (xh7_…, xh4_…) werden NICHT zurückgeholt.
-- Frühester Start = jetzt + 15 min (AP_NACHPLAN_VORLAUF_MIN) → Schritt 3 legt alles auf ≥ 45 min Luft, bevor Puls startet.
-- Idempotent.

begin;
update public.auto_plan_regeln
   set regeln = jsonb_set(regeln, '{firmen}',
         (select jsonb_agg(case when f->'namen' ?| array['blueguardian', 'tradeifycfd'] then f || '{"planen": true}'::jsonb else f end order by i)
            from jsonb_array_elements(regeln->'firmen') with ordinality x(f, i))),
       updated_at = now()
 where id = 1
   and exists (select 1 from jsonb_array_elements(regeln->'firmen') f where f->'namen' ?| array['blueguardian', 'tradeifycfd'] and (f->>'planen') = 'false');

update public.funded_cfd_plan_regeln
   set firmen = (select jsonb_agg(case when f->'namen' ?| array['blueguardian', 'tradeifycfd'] then f || '{"an": true}'::jsonb else f end order by i)
                   from jsonb_array_elements(firmen) with ordinality x(f, i)),
       updated_at = now()
 where id = 1
   and exists (select 1 from jsonb_array_elements(firmen) f where f->'namen' ?| array['blueguardian', 'tradeifycfd'] and (f->>'an') = 'false');

update public.auto_plan_gruppe
   set firmen_modell = firmen_modell - 'tradeifycfd', updated_at = now()
 where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df' and firmen_modell ? 'tradeifycfd';

update public.auto_plan_gruppe
   set funded_regeln = funded_regeln #- '{cfd,firmen,tradeifycfd,an}', updated_at = now()
 where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df' and (funded_regeln #> '{cfd,firmen,tradeifycfd,an}') is not null;
commit;

-- Kontrolle:
-- select f->'namen', f->'planen' from public.auto_plan_regeln r, jsonb_array_elements(r.regeln->'firmen') f where r.id = 1 and f->'namen' ?| array['blueguardian','tradeifycfd'];
-- select f->'name', f->'an' from public.funded_cfd_plan_regeln r, jsonb_array_elements(r.firmen) f where r.id = 1 and f->'namen' ?| array['blueguardian','tradeifycfd'];
-- select firmen_modell, funded_regeln from public.auto_plan_gruppe where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df';
--   erwartet: planen true ×2; an true ×2; firmen_modell ohne tradeifycfd; funded_regeln {"cfd":{"firmen":{"tradeifycfd":{}}}}
-- Pause wieder an = sql/2026-12-03_xh7_bg_tcfd_planer_aus.sql Schritte 1–2 (+ XH4 Schritte 1–2 für Emin/TCFD).
