-- Marc + Marco · Topstep-Käufe vom Dezember auf 199 $ (Finn 18.12.2026)
-- Finn: „Die machst du bei den zwei Jungs auf 199, weil die in Dubai sind und man deswegen keine Mehrwertsteuer zahlt. Deswegen kostet bei
-- denen 199, aber sonst einfach immer so lassen.“ Beleg: Sheets „Marc Topstep FInn“ (5 × 199) und „Marco Topstep FInn“ (2 × 199).
-- Betrifft 7 Käufe (Marc 3 × 10.12. + 2 × 14.12., Marco 2 × 10.12.), vorher 255,98 $ bzw. 220 $. Kauf-Buchung und Kaufpreis am Konto
-- bleiben gleich (beide 199). Alle anderen IDs und Firmen unverändert.
-- Rückbau: Beträge wieder auf 255,98 (10.12.) bzw. 220 (14.12.).
update public.transactions set amount = -199
 where kind = 'account_purchase' and account_firm = 'Topstep'
   and id in ('1bdda35f-39be-491c-a38a-a2bc0a1612b3','28c5de0c-6d5c-46cb-b41c-c779030d348f','ba838b93-f83b-4949-9365-798dcbf79d1e',
              'c1b6bfa0-2047-47b0-b646-72862ced4b99','9e4efc90-8484-4195-a844-203b101ab53b',
              'c74ada87-b55a-4f8c-9df4-e14a68fcfcbe','1177f945-64d5-4812-a48c-da02a55f8064');
update public.accounts set purchase_cost = 199
 where id in ('3c9a0b93-3b6b-42fb-b6f4-4054826bbf0c','7b8028f3-cf76-4be3-8c3a-cfcdc913ac6c','aac03dcb-d26e-4e7d-a173-6a729abb8454',
              'a4b629b0-d872-48d0-a5c0-e75744184d9c','78f15f9a-c1f1-40c3-b11d-f159ec57bc7f',
              '11ca6ed6-7e8d-4e97-b846-bcad8dddf607','7ae30ed2-451c-479f-9bc6-e1664fd86fb0');
