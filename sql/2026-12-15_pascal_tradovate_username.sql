-- 15.12.2026 (Finn): Bei Pascal standen die Tradovate-Logins für FTMO Futures und FundedNext Futures im Feld „MT5-Server“ statt in
-- „Tradovate-Username für TradingView“ → Puls konnte sich nicht ab- und neu anmelden („kein Tradovate-Username hinterlegt“). Umziehen.
update firm_specs set tv_username = server, server = null
where id in ('20e554c7-09e0-49da-bdf1-807c7a002e7a', '9f62e2c6-d6e9-47cb-b114-35d62ee33686') and tv_username is null;
