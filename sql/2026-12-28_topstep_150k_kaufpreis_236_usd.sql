-- Bulk-Schablone „Topstep 150k Challenge": Kaufpreis 220 € → 236 $ (Finn 28.12.2026: „Topstep Schablone
-- Kaufpreis bitte 236 USD anpassen, 150k"). Nur die Challenge-Schablone; „Topstep 150k B2F (Funded)"
-- (929,97 €) bleibt unberührt. Wirkt nur auf künftig angelegte Konten, bestehende Konten behalten ihren Preis.
update public.bulk_vorlagen
   set purchase_cost = 236,
       purchase_ccy  = 'USD'
 where name = 'Topstep 150k Challenge';
