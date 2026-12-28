-- Add-on „Responsible Trader Programm" (RTP) für Mike × Topstep an (Finn 28.12.2026: „guck, dass Mike eben dieses
-- Responsible Add-on dazu bekommt"). Erste ID mit RTP; globaler Schalter rtp_regeln.aktiv steht schon auf true.
-- Wirkung: Mikes Topstep Funded Futures (Express) plant der Funded-Planer über den RTP-Weg (40 %), der Nachkauf
-- rechnet bei Topstep mit 50k (rtp_regeln.topstep.kauf_groesse). Challenges und Winning Days bleiben unverändert.
-- Rückbau: update public.addon_firma set an = false where user_id = '32b854d1-…' and firma = 'topstep' and addon = 'rtp';
update public.addon_firma
   set an = true, updated_at = now()
 where user_id = '32b854d1-866f-4e7e-ba0b-9bf63df2d993' and firma = 'topstep' and addon = 'rtp';

insert into public.addon_firma (user_id, firma, addon, an)
select '32b854d1-866f-4e7e-ba0b-9bf63df2d993', 'topstep', 'rtp', true
 where not exists (select 1 from public.addon_firma
                    where user_id = '32b854d1-866f-4e7e-ba0b-9bf63df2d993' and firma = 'topstep' and addon = 'rtp');
