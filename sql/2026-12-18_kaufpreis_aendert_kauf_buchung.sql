-- Kaufpreis am Konto geändert → die Kauf-Buchung zieht mit (Finn 18.12.2026)
-- Finn: „dass in Zukunft immer … Balance abgezogen wird und auch benutzt werden soll, auch für die Finanzen, für alles, halt einfach, was auch
-- wirklich dort eingetragen wird.“ Anlass: der Import nahm den Schablonenpreis statt des eingetippten (behoben .2531). Zweite Lücke: wer den
-- Kaufpreis NACHTRÄGLICH am Konto ändert („Account bearbeiten“), änderte nur accounts.purchase_cost — die automatische Kauf-Buchung
-- (transactions, „Account-Kauf (auto)“) behielt den alten Betrag, und damit auch Finanzen und die Abbuchung vom Zahlungsmittel.
-- Jetzt: ändert sich accounts.purchase_cost auf einen Wert > 0, bekommt die EINE automatische Kauf-Buchung dieses Kontos denselben Betrag
-- (negativ, Währung bleibt). Von Hand gebuchte Käufe und Konten ohne automatische Buchung bleiben unberührt; Preis auf leer/0 ändert nichts.
-- Stand 18.12.: 2.100 Konten haben genau eine automatische Kauf-Buchung, keines mehrere.
-- Rückbau: drop trigger accounts_kaufpreis_buchung on public.accounts; drop function public.accounts_kaufpreis_buchung();
create or replace function public.accounts_kaufpreis_buchung() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.purchase_cost is not null and new.purchase_cost > 0 then
    update public.transactions t
       set amount = -abs(new.purchase_cost)
     where t.account_id = new.id and t.kind = 'account_purchase' and t.auto_generated is true and t.notes = 'Account-Kauf (auto)'
       and t.amount is distinct from -abs(new.purchase_cost);
  end if;
  return null;
end $$;

drop trigger if exists accounts_kaufpreis_buchung on public.accounts;
create trigger accounts_kaufpreis_buchung after update of purchase_cost on public.accounts
  for each row when (old.purchase_cost is distinct from new.purchase_cost) execute function public.accounts_kaufpreis_buchung();
