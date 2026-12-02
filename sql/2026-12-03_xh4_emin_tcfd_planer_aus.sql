-- XH4 (03.12.2026, Slave 1 im Auftrag Master): Tradeify CFD im Unternehmen Emin PAUSIEREN — Challenge- und Funded-CFD-Planer.
-- Anlass: Julian (Emins Gruppe) — Tradeify CFD …2456 (P1) und das Funded …3018 derselben Person gesperrt wegen Cross-Hedge mit
-- Blue Guardian (XH1/XH3). Finn 03.12.: „bei Emins ID Tradeify CFD Planer beenden … also pausieren“ — Pause, kein Abbau:
-- je ein Schalter im Modell „Standard + Abweichung je Unternehmen“, mit einem Handgriff wieder an (Rückweg unten). HT bleibt unverändert.
-- Konten werden nicht angefasst. Idempotent: mehrfaches Einspielen ändert nichts weiter.
-- Unternehmen Emin = id_gruppen 90c616f3-3ec1-49cb-b3ba-8a267d0a43df (Zeile in auto_plan_gruppe).

-- ═══ 1) Challenge-Planer: firmen_modell['tradeifycfd'] = 'aus' (AP_GRUPPE_AUS → planen=false nur in dieser Gruppe; ap_unt_regeln) ═══
-- Vorher (03.12. 02:40 Dubai): firmen_modell = {"tradeify": "orbit_prio2", "lucidtrading": "orbit_prio2", "fundednextfutures": "orbit_prio2"}
--   (kein Eintrag 'tradeifycfd' → Standard: planen=true).
-- Wirkt für alle Leser der Unternehmens-Regel (Nachtlauf/ap_planen der Gruppe, Nachholen, Nachplanen, Wachen: ap_reg_unternehmen / ap_unt_firmen).
update public.auto_plan_gruppe
   set firmen_modell = coalesce(firmen_modell, '{}'::jsonb) || '{"tradeifycfd": "aus"}'::jsonb, updated_at = now()
 where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df'
   and coalesce(firmen_modell ->> 'tradeifycfd', '') is distinct from 'aus';

-- ═══ 2) Funded-CFD-Planer: Abweichung des Unternehmens funded_regeln.cfd.firmen.tradeifycfd.an = false ═══
-- Die Spalte funded_regeln (UNT4, sql/2026-11-05_funded_regel_unternehmen.sql) war live noch NICHT angelegt → ohne sie gilt für Emin der
-- Standard (funded_cfd_plan_regeln id 1: Tradeify CFD an=true). Anlegen wie in UNT4 (leer = alles Standard, bitgleich für alle anderen),
-- dann nur das eine Feld abweichend. fcp_planen liest je ID fd_unt_reg(reg, "cfd", uid, streng=True) und nimmt nur Firmen mit an=true.
-- Vorher: Spalte fehlt (= Standard, Tradeify CFD an).
alter table public.auto_plan_gruppe add column if not exists funded_regeln jsonb not null default '{}'::jsonb;
update public.auto_plan_gruppe
   set funded_regeln = jsonb_set(
         jsonb_set(jsonb_set(coalesce(funded_regeln, '{}'::jsonb), '{cfd}', coalesce(funded_regeln -> 'cfd', '{}'::jsonb)),
                   '{cfd,firmen}', coalesce(funded_regeln #> '{cfd,firmen}', '{}'::jsonb)),
         '{cfd,firmen,tradeifycfd}', coalesce(funded_regeln #> '{cfd,firmen,tradeifycfd}', '{}'::jsonb) || '{"an": false}'::jsonb),
       updated_at = now()
 where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df'
   and (funded_regeln #>> '{cfd,firmen,tradeifycfd,an}') is distinct from 'false';

-- ═══ 3) Heute noch geplante Tradeify-CFD-Pläne der Gruppe herausnehmen (wie der Planer: sichern, dann löschen mit Guard) ═══
-- Nur status 'planned', nie gestartet, kein Start-Claim, nie an Orbit gesendet. Der Fusion-Hedge steht in derselben Zeile (slave_*),
-- es gibt keine verknüpften Partner-Pläne (geprüft: 0 Verweise). Läuft schon etwas (open/review), bleibt es unberührt
-- (z. B. Ahmad …3443 review vom 30.11.). Sicherung in xh4_emin_tcfd_plaene_20261203 (Rückweg: wieder einfügen).
create table if not exists public.xh4_emin_tcfd_plaene_20261203 as
  select t.* from public.trade_plans t
   where t.master_firm = 'Tradeify CFD' and t.status = 'planned'
     and t.user_id in (select user_id from public.id_gruppe_mitglied where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df')
     and t.started_at is null and t.start_um_gestartet_at is null and t.orbit_gesendet_at is null;
-- Master beim Einspielen ergänzt: Sicherungstabelle liegt in public → RLS an, sonst über die API lesbar.
alter table public.xh4_emin_tcfd_plaene_20261203 enable row level security;
-- Stand beim Schreiben (03.12. 02:40 Dubai), 8 Pläne: Artur …5610 P1 SELL 03:41 (399a0c46) · Jona …1451 P1 BUY 05:06 (35f0594a) ·
-- Hans …9118 P2 BUY 05:41 (7479741c) · Emin …3019 P1 BUY 09:59 (fd625ef1) · Amir …3002 P1 BUY 12:20 (ef89caeb) ·
-- Ahmad …5190 P2 BUY 14:18 (80282ddf) · Jona …7416 P2 SELL 15:52 (68f7fd6d) · Emin …2909 P2 SELL 16:32 (29a87f0c)
with weg as (
  delete from public.trade_plans t
   where t.id in (select id from public.xh4_emin_tcfd_plaene_20261203)
     and t.status = 'planned' and t.started_at is null and t.start_um_gestartet_at is null and t.orbit_gesendet_at is null
  returning t.id, t.user_id, t.master_firm, t.richtung, t.start_um
)
insert into public.auto_plan_umplanung (plan_id, user_id, firma, von_richtung, nach_richtung, von_start, nach_start, grund, quelle)
select id, user_id, master_firm, richtung, null, start_um, null,
       '[XH4] Tradeify CFD bei Emin gestoppt – Cross-Hedge Blue Guardian (Plan herausgenommen, gesichert in xh4_emin_tcfd_plaene_20261203)', 'hand'
  from weg;

-- ═══ RÜCKWEG (Pause beenden) — nur auf Ansage ═══
-- update public.auto_plan_gruppe set firmen_modell = firmen_modell - 'tradeifycfd', updated_at = now()
--  where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df';
-- update public.auto_plan_gruppe set funded_regeln = funded_regeln #- '{cfd,firmen,tradeifycfd,an}', updated_at = now()
--  where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df';
-- (Pläne vom 03.12. nicht zurückholen — der nächste Nachtlauf plant neu.)

-- Kontrolle (nur lesen):
-- select firmen_modell, funded_regeln from public.auto_plan_gruppe where gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df';
-- select count(*) from public.trade_plans t join public.id_gruppe_mitglied m on m.user_id = t.user_id
--  where m.gruppe_id = '90c616f3-3ec1-49cb-b3ba-8a267d0a43df' and t.master_firm = 'Tradeify CFD' and t.status = 'planned';   -- erwartet 0
