-- TW4-Ausnahme (Finn 03.12.2026 ~09:20 Dubai: „Ja, heute rein"): Aarons FTMO-Challenges heute ohne Firmen-/Konto-Würfel.
-- Anlass: die drei 200k Phase 1 (…510348429, …510359220, …510359227) wurden noch nie gehandelt — bis 30.11. fehlte das Fusion-Hedge-Konto der ID,
-- danach dreimal in Folge Pause im Firmen-Würfel (90 %): Wurf 97,5 / 90,3 / 98,3 am 01./02./03.12. (kein Fehler, nachgerechnet).
-- Alle anderen Planer-Regeln bleiben (Waage, Tagesdeckel, Grenzen je ID/Firma). Morgen wieder normal gewürfelt.
insert into public.planer_wuerfel_ausnahme (user_id, firma, tag, angelegt_von)
values ('9f5327ca-766d-4ae6-bd6f-222e2a54b64e', 'FTMO', '2026-12-03', 'Master SQL (Finn 03.12.2026)')
on conflict do nothing;
