-- Atlas (KI-Agent) einschalten — nur PC von Finn+Pascal (pc-2zc2we).
-- Finn 03.12.2026: „ja go“ zum Scharfschalten am ersten PC; der Reiter Atlas hat (noch) keinen Schalter
-- („eingeschaltet wird vorerst per SQL“), Finn stand per Parsec am PC und wollte eine Vorführung.
-- Rückbau: an=false, pcs=[].
update public.ki_einstellung
   set wert = wert || jsonb_build_object('an', true, 'pcs', jsonb_build_array('pc-2zc2we')),
       updated_at = now()
 where id = 1;
