-- TOPSTEP: JE ID NUR EIN TRADE MIT HEDGE GLEICHZEITIG — AUCH WINNING DAYS (Finn 14.12.2026).
-- „Solange es noch sehr unterschiedlich ist, einfach jeden einzelnen Trade über Nova laufen lassen, sodass auch immer nur einer gleichzeitig
-- laufen kann … Radar als Fallback rausmachen, nur bei Topstep … Dann kann halt auch immer nur ein Trade gleichzeitig laufen bei einer ID und
-- einem Topstep.“
--
-- Anlass: Rolltag — TopstepX handelt NQH27, der Kurs-Feed läuft noch auf Dezember (~280 Punkte Abstand). Der Kurs-Wächter (Radar) schloss den
-- Fusion-Hedge bei 16 Challenges + 2 Winning Days nach 24–40 s. Seit Build .2504 schließt bei route tsv2 nur noch das TopstepX-Auge
-- (prophos.html HEDGE_TSX_OHNE_RADAR). Das Auge sieht aber nur das Konto, das im Puls-Chrome gerade offen ist — startet bei derselben ID ein
-- zweiter Topstep-Trade, wechselt Puls das Konto und der erste Hedge hat keinen Schließer mehr.
--
-- Bisher (sql/2026-12-10_nova_topstep_ht_einer.sql): prophos_nova = tsv2 MIT Hedge, OHNE Winning Days → Topstep-Winning-Days liefen neben
-- einem Nova-Trade. Jetzt zählt JEDER tsv2-Plan mit Fusion-Hedge (hedge_eur > 0 oder orbit_v3), auch Winning Days. Riegel, Sperr-Text und
-- Vorab-Frage (trade_plans_big_trade_nova, prophos_big_trade_halten, prophos_nova_laeuft) bleiben unverändert — sie fragen nur prophos_nova.
-- Topstep V2 ohne Hedge (z. B. 50k-Challenges) zählt weiter nicht: dort gibt es keinen Hedge zu schließen.
--
-- Rückbau: die Zeile „and not coalesce(p_winning_day, false)“ wieder einfügen. Wiederholbar.

CREATE OR REPLACE FUNCTION public.prophos_nova(p_route text, p_hedge_eur numeric, p_orbit_v3 boolean, p_winning_day boolean)
 RETURNS boolean
 LANGUAGE sql
 IMMUTABLE
AS $function$
  select coalesce(p_route, '') = 'tsv2'
     and (coalesce(p_hedge_eur, 0) > 0 or coalesce(p_orbit_v3, false))
$function$;
