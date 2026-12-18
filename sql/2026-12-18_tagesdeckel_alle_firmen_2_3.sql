-- Tagesdeckel für ALLE Firmen: je ID × Firma höchstens 2–3 Konten am Tag (Finn 18.12.2026, „allgemeine Regel“: „maximal drei Accounts
-- bei einer Prop-Firm … nicht auf einmal fünf alle an einem Tag … wenn es mehr als drei gibt, Zufallsprinzip zwischen zwei bis drei, 50/50“).
-- Anlass: Patrick bekam am ersten Tag 5 × Tradeify auf einmal geplant.
-- Weg: regel.max_konten_tag = [2, 3] (ap_tagesdeckel, bisher nur Apex) — Zahl und Konto-Auswahl fest je ID × Firma × Tag, Rest steht sichtbar
-- unter „ausgelassen“ (Tagesdeckel) und kommt an einem anderen Tag dran. Kein Code geändert.
-- Bekannte Abweichung von Finns Satz: auch bei GENAU drei Konten zieht der Deckel 2 oder 3 (nicht immer 3) — so rechnet ap_tagesdeckel.
-- Gilt für den Challenge-Planer (challenge/phase1/phase2). Emins Gruppe plant mit „Standard + Abweichungen“ und erbt den Deckel.
-- Funded-Planer und Winning-Day-Farmer kennen max_konten_tag nicht — dort unverändert.
-- Rückbau: denselben Befehl mit  f - 'max_konten_tag'  für alle Firmen außer Apex.

update public.auto_plan_regeln
   set regeln = jsonb_set(regeln, '{firmen}', (
         select jsonb_agg(case when f ? 'max_konten_tag' then f else f || jsonb_build_object('max_konten_tag', jsonb_build_array(2, 3)) end order by ord)
           from jsonb_array_elements(regeln->'firmen') with ordinality as t(f, ord))),
       updated_at = now()
 where id = 1;
