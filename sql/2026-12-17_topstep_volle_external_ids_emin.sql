-- Topstep: volle External IDs für drei Konten der Gruppe Emin (Finn 17.12.2026: „Ja, eintragen“)
-- Vorfall: nur die letzten 8 Ziffern eingetragen → Puls findet das Konto nicht in der TopstepX-Liste
-- („Konto nicht in der Liste (0×)“), weil die Karte NUTZER(6)-KONTO(8) trägt. HT hat überall die volle ID.
-- 781656 stammt aus der TopstepX-Liste (puls_diagnose pc-dw1dko), 777778 vom zweiten Konto derselben ID (…35065878).
-- Rückbau: external_id wieder auf die letzten 8 Ziffern setzen, Name entsprechend.
update accounts a
set external_id = v.neu,
    name = replace(a.name, v.alt, v.neu)
from (values
  ('71038425', '150KTC-SKU-V2-DLL-781656-71038425'),
  ('84375846', '150KTC-SKU-V2-DLL-781656-84375846'),
  ('57262850', '150KTC-SKU-V2-DLL-777778-57262850')
) v(alt, neu)
where a.external_id = v.alt;
