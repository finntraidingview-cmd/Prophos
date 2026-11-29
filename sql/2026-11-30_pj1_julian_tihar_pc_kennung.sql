-- PJ1: Puls am neuen PC der ID „Julian Tihar“ (HT) — zweite PC-Kennung pc-ks2prh in beide Puls-Listen + PC-Name
-- (Finn 30.11.2026: „ich habe eigentlich alles installiert für Puls, warum geht's noch nicht“).
--
-- BEFUND (nur gelesen, 29.11.2026 22:55–23:00 UTC):
--   · Der PC führt ZWEI Kennungen. Der Prophos-Tab meldet als pc-g4xjo7 (order_signale.pc, mt5_live.pc_name) — die hat NK1
--     (sql/2026-11-30_nk1_julian_tihar_ht.sql, Block 1) eingetragen. Panel und Order-Bot lesen ihre Kennung aber aus pc_id.json neben dem
--     Bot, und dort steht pc-ks2prh: die Puls-Diagnose des Laufs von 22:56:00 UTC liegt unter pc-ks2prh, das Fehlerfoto ebenso
--     („pc-ks2prh/2026-11-29/…“). Unter pc-g4xjo7 gibt es weiter 0 Zeilen in puls_diagnose / puls_augen / puls_inventar.
--   · Der Bot fragt seine Regel mit SEINER Kennung: GET /puls-regel/pc-ks2prh → augen 'uia', tsx 'uia', topstep_pc false
--     (pc-g4xjo7 → 'cdp' / 'cdp' / true). Er nimmt also den alten Fenster-Weg, und der schließt das Puls-Chrome als „Puls-Chrome (CDP)“
--     und das normale Chrome als „Lage = Feed-Tab des Readers“ aus → „Puls-Fenster unklar: nur ausgeschlossene Chrome-Fenster“.
--     Beide Fehler (FTMO Futures 22:55:43, Topstep 22:55:57 UTC) liegen NACH dem Eintrag von pc-g4xjo7 (22:48:39 UTC) — der half also nicht.
--   · Installiert ist alles: Puls-Chrome läuft mit TradingView, Reader da (Userscript 0.10.9), Bot auf .2364.
--   · Wie es dazu kam: das Panel verwahrt die Kennung des ERSTEN Profils, das sie meldet (panel.py pc_id_setzen); der Tab übernimmt sie
--     nur beim Laden (prophos.html pcIdVomPanel). Dieser Tab lief schon mit seiner eigenen Kennung. Beim nächsten Neuladen (jeder Push)
--     übernimmt er pc-ks2prh — dann meldet auch der Tab unter dieser Kennung. Darum bekommt pc-ks2prh hier alles, was pc-g4xjo7 hat.
--
-- pc-g4xjo7 bleibt eingetragen (bis der Tab umgezogen ist, laufen Signale und mt5_live noch darunter; aufräumen später).
-- Idempotent. Rückweg: array_remove(puls_augen_cdp, 'pc-ks2prh') / array_remove(puls_topstep_pcs, 'pc-ks2prh');
--                      delete from pc_namen where pc_id = 'pc-ks2prh'.

-- 1) Beide Puls-Listen (Kopie von NK1 Block 1 für die Kennung des Bots; puls_topstep_pcs wegen der zwei Topstep-Challenges)
update public.wd_farmer_regeln
   set puls_augen_cdp = coalesce(puls_augen_cdp, '{}') || array(select pc from unnest(array['pc-ks2prh']) pc
                                                              where not (pc = any(coalesce(puls_augen_cdp, '{}')))),
       puls_topstep_pcs = coalesce(puls_topstep_pcs, '{}') || array(select pc from unnest(array['pc-ks2prh']) pc
                                                                  where not (pc = any(coalesce(puls_topstep_pcs, '{}')))),
       updated_at = now()
 where id = 1
   and not ('pc-ks2prh' = any(coalesce(puls_augen_cdp, '{}')) and 'pc-ks2prh' = any(coalesce(puls_topstep_pcs, '{}')));

-- 2) PC-Name: derselbe PC, derselbe Name (sonst steht er nach dem Umzug des Tabs ohne Namen da)
insert into public.pc_namen (pc_id, name, updated_at) values ('pc-ks2prh', 'Julian Tihar', now())
on conflict (pc_id) do update set name = excluded.name, updated_at = now()
 where public.pc_namen.name is distinct from excluded.name;

-- Kontrolle (beides true, Name „Julian Tihar“); danach GET /puls-regel/pc-ks2prh → augen 'cdp', tsx 'cdp', topstep_pc true:
-- select 'pc-ks2prh' = any(puls_augen_cdp) as cdp, 'pc-ks2prh' = any(puls_topstep_pcs) as topstep,
--        (select name from public.pc_namen where pc_id = 'pc-ks2prh') as pc_name
--   from public.wd_farmer_regeln where id = 1;
