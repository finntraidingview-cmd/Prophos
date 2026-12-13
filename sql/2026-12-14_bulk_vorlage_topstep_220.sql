-- Topstep 150k Challenge: Kaufpreis der Schablone auf 220 $ (Finn 14.12.2026: „Topstep-Schablone bitte auf 220 $ updaten“).
-- Vorher 255,98 (= 237 € × 1,0801 aus der Dollar-Umstellung). purchase_cost zählt seit 06.12.2026 in $, die Spalte purchase_ccy
-- trägt bei allen Schablonen noch das alte Etikett. Gilt für neu angelegte Konten; bestehende Konten bleiben unverändert.
-- Rückweg: purchase_cost = 255.98.
update public.bulk_vorlagen
   set purchase_cost = 220, updated_at = now()
 where id = '7aa79842-5586-48bd-b388-2b237285de5d' and firm = 'Topstep' and account_type = 'challenge';
