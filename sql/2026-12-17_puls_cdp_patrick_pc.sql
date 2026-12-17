-- 17.12.2026: Patricks neuer PC (pc-3vf51s) auf den Puls-Chrome-Weg (CDP), auch für TopstepX.
-- Vorfall: Konten zeigten „Puls-Fenster unklar: nur ausgeschlossene Chrome-Fenster (Reader/Popups)“ — der PC fehlte in
-- puls_augen_cdp, also suchte Puls ein normales Handels-Chrome und schloss den Puls-Chrome als Fremdprofil aus.
update wd_farmer_regeln
   set puls_augen_cdp = array_append(puls_augen_cdp, 'pc-3vf51s')
 where not ('pc-3vf51s' = any(coalesce(puls_augen_cdp, '{}')));
update wd_farmer_regeln
   set puls_topstep_pcs = array_append(puls_topstep_pcs, 'pc-3vf51s')
 where not ('pc-3vf51s' = any(coalesce(puls_topstep_pcs, '{}')));
insert into pc_namen (pc_id, name, updated_at) values ('pc-3vf51s', 'Patrick', now())
  on conflict (pc_id) do update set name = excluded.name, updated_at = now();
