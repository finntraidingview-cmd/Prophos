-- HG1 (Finn 02.12.2026: „Ich muss aufhören, Aufgaben an [Pascal] abzugeben.“ — Handgriffe aus NL2 selbst erledigen). Deaktivierte HT-Konten,
-- deren Balance am/um den statischen Boden liegt und die seit Wochen nicht handeln, ins Archiv des Besitzers — genau der Eintrag, den der
-- Archiv-Knopf schreibt (prophos.html archiveAccount: user_settings key 'archive' {konto_id: {archived, reason, at}}), Grund 'manual'
-- (= Archiv-Knopf; KEIN Echo-Löschauftrag, kein Duplikum-Löschen — beides nur bei blown/passed; wieder herstellbar über „Wiederherstellen“).
-- Vorab je Konto geprüft (02.12. ~03:50 Dubai): kein Plan planned/open/review, keine offene/unterwegs befindliche Auszahlung, nicht schon archiviert.
--   Mike  · FTMO 100k Phase 1 …4237        (f877dde6) Balance 90.031,44 (18.11.), Boden 90.000, deaktiviert 20.11.
--   Mike  · FundingPips 100k Phase 2 …7584 (b390bec7) Balance 90.163,28 (09.11.), Boden 90.000, deaktiviert 10.11.
--   Chris · FundingPips 100k Phase 1 …2809 (e13c81f1) Balance 90.038,20 (23.11.), Boden 90.000, deaktiviert 24.11.
--   Moritz· The5%ers 100k Funded …2352     (4bf43f54) Balance 90.553,06 (23.11.), Boden 90.000, letzter Trade 09.11., Payout 30.10. erhalten, deaktiviert 16.11.
-- NICHT archiviert (bewusst): Marc · The5%ers …5860 (Payout seit 07.11. „pending“, Balance heute gelesen), Moritz · The5%ers …6641 / …4292
-- (Waiting for Payout, im Plus), Marco · FTMO Futures …7341 (Abo-Firma — als 'blown' archivieren, damit „Zu kündigen“ es zeigt; geblowt erst bestätigen).
--
-- Idempotent: nur, wenn das Konto noch nicht archiviert ist; andere Einträge im Archiv bleiben unberührt (jsonb ||).
-- Rückweg je Konto: update public.user_settings set value = value - '<konto_id>', updated_at = now() where user_id = '<uid>' and key = 'archive';

update public.user_settings s
   set value = s.value || jsonb_build_object(x.kid, jsonb_build_object('archived', true, 'reason', 'manual', 'at', to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"'), 'quelle', 'hg1')),
       updated_at = now()
  from (values ('32b854d1-866f-4e7e-ba0b-9bf63df2d993', 'f877dde6-bf53-4a27-8717-71d025da0b29'),
               ('7b1bc9a3-94d3-4603-a232-c10fc2df3262', 'e13c81f1-246d-4ac7-adf8-e8aed7a222c9'),
               ('aff98e60-e9a0-4821-9d1d-31634571a2f4', '4bf43f54-7f2f-41c0-b810-b2ccf7fb0b34')) x(uid, kid)
 where s.user_id::text = x.uid and s.key = 'archive'
   and coalesce((s.value -> x.kid ->> 'archived')::boolean, false) = false;

-- Mike hat zwei Konten im selben Archiv-Eintrag → zweite Zeile getrennt (ein UPDATE ... FROM trifft je Zielzeile nur einmal)
update public.user_settings s
   set value = s.value || jsonb_build_object('b390bec7-ee47-4708-a314-3342e0f98b39', jsonb_build_object('archived', true, 'reason', 'manual', 'at', to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"'), 'quelle', 'hg1')),
       updated_at = now()
 where s.user_id = '32b854d1-866f-4e7e-ba0b-9bf63df2d993' and s.key = 'archive'
   and coalesce((s.value -> 'b390bec7-ee47-4708-a314-3342e0f98b39' ->> 'archived')::boolean, false) = false;

-- Prüfen:
-- select user_id, k, value->k from public.user_settings, unnest(array['f877dde6-bf53-4a27-8717-71d025da0b29','b390bec7-ee47-4708-a314-3342e0f98b39',
--   'e13c81f1-246d-4ac7-adf8-e8aed7a222c9','4bf43f54-7f2f-41c0-b810-b2ccf7fb0b34']) k where key = 'archive' and value ? k;
