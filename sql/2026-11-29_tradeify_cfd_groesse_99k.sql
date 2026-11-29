-- GR1 (Finn 29.11.2026): Zwei Tradeify-CFD-Konten wurden am 29.11. beim Bulk-Anlegen mit Größe 99.000 statt 100.000 gespeichert.
-- Ursache: der Einfüge-Parser las aus dem Text der Vorgänger-Karte eine „Größe" (99k), verwarf damit die Schablone
-- „Tradeify CFD 100k Phase 1" und nahm die Formularwerte (Fix im selben Commit, prophos.html bulkDashboardParsen).
-- Die Namen hat schon jemand von Hand auf „100k …" gestellt; hier nur Größe + Start-Balance.
-- Kaufpreis (426,00 statt 340,00 der Schablone) und die Kauf-Buchungen bleiben bewusst unverändert — welcher Preis echt war, weiß nur Finn.
update accounts
   set account_size = 100000, starting_balance = 100000, updated_at = now()
 where id in ('88ce92fe-ab0a-4943-87d8-fa8f74755b85',   -- 100k 1227795 → Phase 1
              '0883da7c-a909-4832-b6b1-65ea392432a9')   -- 100k 1227796 → Phase 1
   and firm = 'Tradeify CFD'
   and account_size = 99000 and starting_balance = 99000;
