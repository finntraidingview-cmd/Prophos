-- WÜRFEL-AUSNAHME MyFundedFutures, ID 48f272b4, 10.12.2026 (Finn 10.12.2026: „plan mal bitte Trades für die, die werden nie gemacht“)
-- Die vier Challenges …4013, …4015, …4017, …4018 standen heute auf „Pause-Tag Firma (Firmen-Würfel 90 %)“; letzter echter Trade 04.12.
-- TW4: Zeile user_id × firma × tag → an dem Tag greifen für diese ID × Firma weder Firmen- noch Konto-Würfel. Der Nachplan-Takt (5 min)
-- rechnet die Konten dann neu. Alle anderen Regeln (Fenster, Abstände, Waage, Sperren) bleiben.
-- Rückbau: delete from planer_wuerfel_ausnahme where user_id = '48f272b4-913e-4598-a06a-1dcc3d5679fb' and firma = 'MyFundedFutures' and tag = '2026-12-10';

insert into planer_wuerfel_ausnahme (user_id, firma, tag, angelegt_von)
select '48f272b4-913e-4598-a06a-1dcc3d5679fb', 'MyFundedFutures', '2026-12-10', 'SQL (Finn 10.12.2026: MFFU-Challenges heute planen)'
 where not exists (select 1 from planer_wuerfel_ausnahme
                    where user_id = '48f272b4-913e-4598-a06a-1dcc3d5679fb' and firma = 'MyFundedFutures' and tag = '2026-12-10');
