-- Feiertag: Puls liest auch nichts (Finn 25.12.2026, Weihnachten: „der puls bot soll nix machen", „so wie am wochenende er soll nicht
-- arbeiten", „in zukunft, wenn ich sage heute feiertag einfach keine balance lesungen oder ähnliches machen").
-- Starts sperrt schon trade_plans_a00_feiertag. Offen waren die LESE-Aufträge (heute noch 3× konto_balance, 1× mt5_balance, 1× endlesung
-- auf den PCs). Alle laufen über order_signale → ein Riegel dort: an einem VOLLEN CME-Feiertag (prophos_cme_feiertag_art = 'voll', inkl.
-- ausgefallener Abendsitzung davor) wird ein neuer Lese-Auftrag sofort 'verfallen' angelegt — kein PC-Tab claimt ihn, Puls bleibt still.
-- Nur Lese-Aktionen (Liste wie OS_LESEND im PC-Tab, ohne mt5_terminal = „Ansehen" von Hand). Orders/Close/SL-TP sind NICHT betroffen —
-- ein offener Trade bleibt bedienbar. Halbe Feiertage (MLK, Thanksgiving …) bleiben unberührt: dort wird vormittags gehandelt.
create or replace function public.order_signale_feiertag_lesen()
 returns trigger language plpgsql set search_path to 'public' as $$
declare
  ct date := (now() at time zone 'America/Chicago')::date;
begin
  if coalesce(new.params->>'aktion', '') in ('konto_balance', 'balance_lesen', 'endlesung', 'rundgang', 'tsx_inventar', 'mt5_balance', 'mt5_provision')
     and coalesce(new.status, 'neu') not in ('fertig', 'fehler', 'verfallen')
     and public.prophos_cme_feiertag_zu(now())
     and (public.prophos_cme_feiertag_art(ct) = 'voll' or public.prophos_cme_feiertag_art(ct + 1) = 'voll') then
    new.status := 'verfallen';
    new.ergebnis := jsonb_build_object('ok', false, 'code', 'feiertag',
                                       'msg', 'CME-Feiertag (Markt zu) — Puls liest heute nichts, Auftrag nicht ausgeführt');
  end if;
  return new;
end $$;
drop trigger if exists order_signale_a00_feiertag_lesen on public.order_signale;
create trigger order_signale_a00_feiertag_lesen before insert on public.order_signale
  for each row execute function public.order_signale_feiertag_lesen();

-- RÜCKWEG: drop trigger order_signale_a00_feiertag_lesen on public.order_signale; drop function public.order_signale_feiertag_lesen();

-- Eingespielt 25.12.2026 ~14:02 Dubai; Probe-Auftrag (konto_balance) kam als 'verfallen' zurück und ist wieder gelöscht.
-- Start-Riegel am selben Tag mitbewiesen: Emin legte 13:59 Dubai zwei neue Lucid-Challenges an, der Auto-Planer plante sie für
-- 16:18/18:32 Dubai (cff52f4d, 7c821531). Claim von Hand gesetzt → trade_plans_a00_feiertag schob beide auf Mo 28.12. 03:10/03:15 Dubai
-- (start_sperre 'feiertag'), Claim blieb leer. Nicht pausiert, nichts gelöscht.
