-- AB3 (Finn 30.11.2026: „bitte in Zukunft ALLES automatisch bestätigen“) — nur HT, Emins Gruppe bleibt wie sie ist; Abhaken unverändert.
-- Befund (Slave 3, Stand origin/main .2384, DB 30.11.2026):
--   Challenge/Phase/Ausgleich (Auto-Planer):  auto_plan_regeln.zeiten.auto_bestaetigen = true  → schon automatisch (Bot alle 2 min, Hedge-Freigabe mit)
--   Funded CFD:                                funded_cfd_plan_regeln.auto_bestaetigen = true   → schon automatisch
--   Winning Days (alle Firmen), Recoverer,
--   Hand-/Big-Trade-Pläne:                     auto_plan = false, kein Funded-Planer-Kennzeichen → brauchen KEINE Bestätigung (starten von selbst);
--                                              Apex-WD-Freigabe nur für Firmen in wd_farmer_regeln.bestaetigen_firmen — die Liste ist leer, nichts wartet
--   Funded Futures (Pump, Final, Striking, RTP/Topstep-Kette, Tradeify Live, normal):
--                                              funded_plan_regeln.auto_bestaetigen = false → JEDER Plan kommt als „Vorschlag“ ohne Startzeit.
--                                              app.py fdp_planen: auto_k = auto_bestaetigen AND user_id in funded_plan_regeln.user_ids (HT-Liste);
--                                              Gruppen-IDs (Emin) bestätigen immer selbst (S4) — das bleibt so.
-- Einzige Änderung: Funded-Futures-Schalter an. Wirkt ab dem nächsten Planer-Lauf für neue Pläne.
-- Schon angelegte offene Vorschläge (30.11.: 2 × Apex, 1 × Lucid) bleiben Vorschläge — einmal „Bestätigen“ im Admin (setzt Startzeit über
-- fdp_start_verteilen); per SQL nicht, weil die Startzeit-Verteilung (Firmen-/ID-Abstand) im Code liegt.
update public.funded_plan_regeln set auto_bestaetigen = true, updated_at = now() where id = 1;

-- Prüfen:  select auto_bestaetigen from public.funded_plan_regeln where id = 1;
-- Rückweg: update public.funded_plan_regeln set auto_bestaetigen = false, updated_at = now() where id = 1;
