-- 01.01.2027 (Finn): Minuten-Takt für die Bettzeit-Erinnerungen der Spaß-App sleep.html.
-- Ohne Takt kommen „15 minutes until bedtime“ und „Bedtime!“ nur, wenn gerade einer die
-- App offen hat (die App stupst die Edge Function dann selbst an). Damit sie auch bei zwei
-- geschlossenen Apps kommen, ruft die Datenbank die Function „sleep-push“ auf – aber nur
-- in den Minuten rund um die zuletzt gesetzte Bettzeit (15 min davor bis 10 min danach),
-- nicht den ganzen Tag. Die Function selbst sorgt dafür, dass jede Erinnerung je Bettzeit
-- nur einmal rausgeht.
-- Braucht pg_cron (Takt) und pg_net (HTTP-Aufruf) – beide waren bisher nicht installiert.

create extension if not exists pg_net;
create extension if not exists pg_cron;

select cron.unschedule(jobid) from cron.job where jobname = 'sleep-push-takt';

select cron.schedule(
  'sleep-push-takt',
  '* * * * *',
  $job$
  select net.http_post(
    url  := 'https://gxhkannmzpyuepxlepta.supabase.co/functions/v1/sleep-push',
    body := '{}'::jsonb
  )
  where (
    select case when split_part(text, '|', 1) ~ '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$'
                then split_part(text, '|', 1)::timestamptz end
    from public.sleep_chat
    where name = '#bedtime'
    order by id desc
    limit 1
  ) between now() - interval '10 minutes' and now() + interval '15 minutes';
  $job$
);
