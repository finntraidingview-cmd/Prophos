-- SJ1 (Master 30.11.2026, Finn: „sorry meine zu julian“): FTMO 2-Step 530380099 (200k) gehört Julian Tihar. Das Konto selbst hat der Master
-- schon umgezogen (accounts.user_id → Julian, sql/2026-11-30_ftmo_530380099_zu_julian.sql). Die Echo-Verknüpfung mt5_links stand noch auf der
-- ID von Simon Tihar (angelegt 30.11. 00:17 bei der Einrichtung auf Simons PC pc-pmqd8g) → mit umziehen, damit Julians PC (pc-ks2prh) die
-- Verknüpfung bei seiner Einrichtung (MP1-Nachzügler) schreiben/lesen kann und Simons ID das Login nicht mehr führt.
-- Guard: nur diese eine Zeile (Login + Konto), nur wenn das Konto inzwischen Julian gehört.
update public.mt5_links l
set user_id = a.user_id, updated_at = now()
from public.accounts a
where l.mt5_login = '530380099'
  and l.account_id = a.id
  and a.external_id = '530380099'
  and a.user_id::text like '5e786d7e%'
  and l.user_id is distinct from a.user_id
returning l.mt5_login, left(l.user_id::text, 8) as neu_uid;
