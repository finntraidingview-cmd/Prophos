-- FTMO 2-Step 530380099 (200k) gehört bei FTMO zu Julian Tihar, stand in Prophos aber unter Simon Tihar und wurde heute
-- (30.11.2026) von Simons PC (pc-pmqd8g) gehandelt (−1.495,20 $). Finn 30.11.2026: „ja, direkt löschen bei Simon“.
-- Umgesetzt als Umzug statt Löschen (Verlauf, Käufe und Pläne bleiben erhalten; alte Pläne behalten ihre user_id als Historie).
-- Vorher geprüft: kein offener Plan auf dem Konto, keine offene Position in mt5_live.
-- Julians PC-Tab holt das MT5-Konto danach selbst nach (MP1, .2393, höchstens 3 min).
update public.accounts
   set user_id = '5e786d7e-01bc-4576-bd51-9fd6b5d7e5dc'          -- Julian Tihar
 where id = '1a122241-354f-4d11-b07e-9e8e714b5553'               -- FTMO 530380099
   and user_id = '5409e926-09bc-4789-9c99-f8584d87a89a';         -- war Simon Tihar
-- Rückweg: dieselbe Zeile mit vertauschten user_id.
