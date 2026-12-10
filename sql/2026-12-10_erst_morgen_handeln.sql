-- Haken „erst morgen handeln“ in den Konto-Schablonen (Finn 10.12.2026): Firmen (z. B. Topstep „Back to Funded“) aktivieren
-- heute über eine Schablone angelegte Konten oft erst am nächsten Tag. Mit Haken bekommt das neue Konto handeln_ab = nächster
-- deutscher Handelstag; Challenge-, Gruppen-, Funded-(WD-Farmer) und Funded-CFD-Planer lassen es bis dahin mit Grund „erst morgen“ aus.

alter table public.bulk_vorlagen add column if not exists erst_morgen boolean not null default false;
alter table public.accounts      add column if not exists handeln_ab date;

comment on column public.bulk_vorlagen.erst_morgen is 'Haken „erst morgen handeln“: neue Konten aus dieser Schablone bekommen accounts.handeln_ab = nächster Handelstag';
comment on column public.accounts.handeln_ab is 'Erster Handelstag (deutsche Zeit). Planer überspringen das Konto, solange handeln_ab > Plantag (Grund „erst morgen“). null = sofort';

-- Finns Anlass: Topstep „Back to Funded“ wird erst am nächsten Tag aktiv → Haken dort standardmäßig an
update public.bulk_vorlagen set erst_morgen = true where id = 'f6d65013-3cf0-4b91-ba8e-26a482f3ed8e';   -- Topstep 150k B2F (Funded)
