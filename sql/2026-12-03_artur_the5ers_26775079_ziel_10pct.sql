-- Artur The5%ers 100k …26775079 (24533885), Phase 1: ist ein „Classic" (Phase 1 10 % = 110.000, Phase 2 5 %), wurde als „New" (8 % = 108.000)
-- angelegt (Emin im To-do an Finn, 03.12.2026 06:06: „Könntest du den Account bitte umstellen auf 10 % Profit Target, hab das ursprünglich falsch
-- eingerichtet mit 8 %"; Finn dazu: auch für Phase 2 gleich so führen, wie ein 10-%-Konto behandelt wird — „dieses Standard- und New-Ding").
-- Weg wie T5C (sql/2026-11-25_t5c_the5ers_classic.sql, app.py ap_konto_variante): das Add-on „ · Classic" im Kontonamen schaltet die Variante
-- (Ziel-% je Phase, Kontowert); der Nachfolger-Assistent trägt das Add-on in Phase 2 und Funded weiter. Deshalb KEIN ziel_pct_konto — eine Quelle.
-- Stand vorher: Name „100k 26775079 → Phase 1", ziel_usd 108000, ziel_erreicht_at 02.12. 16:21 Dubai (→ Review „Phase 1 → Phase 2"),
-- Balance 108.055,61 → Rest 1.944,39 $. ziel_erreicht_at = null holt das Konto aus „Ziel erreicht/Review" zurück, der Auto-Planer plant den Rest.
-- Kaufpreis bleibt 142 € (der 100k-Classic-Preis ist in T5C noch offen).
update public.accounts
   set name = '100k 26775079 → Phase 1 · Classic',
       ziel_pct_konto = null,
       ziel_usd = 110000,
       ziel_erreicht_at = null, ziel_erreicht_bal = null
 where id = '24533885-3961-4360-ae8a-0dfa0c791f4d';
