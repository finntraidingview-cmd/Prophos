-- XH9 Schritt 4 (03.12.2026): Kontrolle nach dem Neu-Planen — NUR LESEN. Nach Schritt 2 (sobald Pläne da sind) und nochmals nach Schritt 3.

-- A) Verbund: je ID gegenläufige BG↔TCFD-Paare (geplant/laufend, heute) mit Startabstand < 180 min — erwartet 0 Zeilen
select u.raw_user_meta_data->>'name' id_name, right(aa.external_id, 4) bg4, a.richtung bg_r, to_char(a.start_um at time zone 'Asia/Dubai', 'HH24:MI') bg_start,
       right(bb.external_id, 4) tc4, b.richtung tc_r, to_char(b.start_um at time zone 'Asia/Dubai', 'HH24:MI') tc_start,
       round(abs(extract(epoch from a.start_um - b.start_um)) / 60) abstand_min
  from public.trade_plans a join public.trade_plans b on a.user_id = b.user_id
  join auth.users u on u.id = a.user_id
  left join public.accounts aa on aa.id = a.master_account_id left join public.accounts bb on bb.id = b.master_account_id
 where a.master_firm = 'Blue Guardian' and b.master_firm = 'Tradeify CFD' and a.richtung <> b.richtung
   and a.status in ('planned', 'open') and b.status in ('planned', 'open')
   and a.start_um::date >= date '2026-12-03' - 1 and b.start_um::date >= date '2026-12-03' - 1
   and abs(extract(epoch from a.start_um - b.start_um)) < 180 * 60
 order by 1, 4;

-- B) Anteil: Kandidaten-Konten (aktiv, nicht archiviert, Phase 1/2 bzw. Funded CFD) vs. Konten mit neuem Plan heute — erwartet ~45–55 % ohne Plan
with arch as (select distinct k from public.user_settings s, jsonb_each(case when jsonb_typeof(s.value::jsonb) = 'object' then s.value::jsonb else '{}'::jsonb end) e(k, v)
               where s.key = 'archive' and v is not null and v <> 'null'::jsonb and v <> 'false'::jsonb),
k as (select a.id, a.firm, coalesce(g.name, 'HT') grp, a.account_type from public.accounts a
        left join public.id_gruppe_mitglied m on m.user_id = a.user_id left join public.id_gruppen g on g.id = m.gruppe_id
       where a.firm in ('Blue Guardian', 'Tradeify CFD') and a.deaktiviert_at is null and a.id::text not in (select k from arch)
         and a.ziel_erreicht_at is null and a.account_type in ('phase1', 'phase2', 'funded_cfd'))
select grp, firm, count(*) konten,
       count(*) filter (where exists (select 1 from public.trade_plans t where t.master_account_id = k.id and t.created_at > timestamptz '2026-12-03 00:00+04'
                                        and t.status in ('planned', 'open', 'review', 'completed') and coalesce(t.notes, '') <> 'XH5-Trockenprobe')) mit_plan,
       round(100.0 * count(*) filter (where not exists (select 1 from public.trade_plans t where t.master_account_id = k.id and t.created_at > timestamptz '2026-12-03 00:00+04'
                                        and t.status in ('planned', 'open', 'review', 'completed') and coalesce(t.notes, '') <> 'XH5-Trockenprobe')) / count(*)) pct_ohne
  from k group by 1, 2 order by 1, 2;
-- Simulation vor dem Einschalten: siehe Meldung XH9 (feste Würfe je Konto × Tag). Weniger Pläne als handelnde Konten = andere Planer-Gründe (Ziel, Rest, Fenster).

-- C) Liste der neuen Pläne je ID (für den Prüfer) — Firma …4, Richtung, Start Dubai, Verbund-Drehung, Luft-Verschiebung
select coalesce(g.name, 'HT') grp, u.raw_user_meta_data->>'name' id_name, t.master_firm, right(a.external_id, 4) e4, a.account_type, t.richtung,
       to_char(t.start_um at time zone 'Asia/Dubai', 'DD.MM HH24:MI') start_dubai, t.status, t.auto_bestaetigt_at is not null bestaetigt,
       t.mt5_baseline->'verbund_richtung' verbund_drehung,
       exists (select 1 from public.auto_plan_umplanung x where x.plan_id = t.id and x.grund like '[XH9 Luft]%') luft, left(t.id::text, 8) plan8
  from public.trade_plans t join auth.users u on u.id = t.user_id left join public.accounts a on a.id = t.master_account_id
  left join public.id_gruppe_mitglied m on m.user_id = t.user_id left join public.id_gruppen g on g.id = m.gruppe_id
 where t.master_firm in ('Blue Guardian', 'Tradeify CFD') and t.created_at > timestamptz '2026-12-03 00:00+04'
   and t.status in ('planned', 'open') and coalesce(t.notes, '') <> 'XH5-Trockenprobe'
 order by 1, 2, t.start_um;

-- D) Erster Start und Luft — erwartet min_luft_min ≥ 45 (nach Schritt 3)
select to_char(min(start_um) at time zone 'Asia/Dubai', 'HH24:MI') erster_start_dubai, round(extract(epoch from min(start_um) - now()) / 60) min_luft_min
  from public.trade_plans where master_firm in ('Blue Guardian', 'Tradeify CFD') and status = 'planned' and created_at > timestamptz '2026-12-03 00:00+04'
   and coalesce(notes, '') <> 'XH5-Trockenprobe';

-- E) PC-Regel: kein anderer Start derselben ID in ± 3 min um einen neuen BG/TCFD-Plan — erwartet 0 Zeilen
select u.raw_user_meta_data->>'name' id_name, left(a.id::text, 8) neu, to_char(a.start_um at time zone 'Asia/Dubai', 'HH24:MI') s1, b.master_firm, to_char(b.start_um at time zone 'Asia/Dubai', 'HH24:MI') s2
  from public.trade_plans a join public.trade_plans b on a.user_id = b.user_id and a.id <> b.id join auth.users u on u.id = a.user_id
 where a.master_firm in ('Blue Guardian', 'Tradeify CFD') and a.created_at > timestamptz '2026-12-03 00:00+04' and a.status = 'planned' and b.status = 'planned'
   and abs(extract(epoch from a.start_um - b.start_um)) <= 180;
