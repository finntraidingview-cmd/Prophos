-- 09.12.2026 (Finn): Amirs PC (pc-i8vyq8) auch für TopstepX auf den Puls-Chrome-Weg (CDP) — Puls (puls_augen_cdp) lief dort schon,
-- der eigene TopstepX-Schalter je PC (wd_farmer_regeln.puls_topstep_pcs) fehlte.
update wd_farmer_regeln
   set puls_topstep_pcs = array_append(puls_topstep_pcs, 'pc-i8vyq8')
 where not ('pc-i8vyq8' = any(coalesce(puls_topstep_pcs, '{}')));
