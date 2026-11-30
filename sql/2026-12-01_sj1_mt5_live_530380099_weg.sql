-- SJ1 Abschluss (Master 30.11.2026, Finn: „löscht den jetzt sofort … dass da nie wieder was passiert“): FTMO 530380099 gehört Julian.
-- Auf Simons PC pc-pmqd8g sind Instanz-Ordner (C:\MT5-200k530380099Phase1) und Copier-Config (Panel /api/delete, ohne force) weg; die
-- mt5_live-Zeile wird seit dem Copier-Neustart nicht mehr beschrieben → entfernen. Guard: nur diese id, nur wenn ≥ 3 min still.
delete from public.mt5_live
where id = 'pc-pmqd8g:config-200k530380099Phase1.json'
  and updated_at < now() - interval '3 minutes'
returning id, updated_at;
