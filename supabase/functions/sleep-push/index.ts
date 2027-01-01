// sleep-push – Push-Absender für die Spaß-App sleep.html („Ready for Sleep“), Finn 01.01.2027.
// Die App stupst diese Function nach jeder Aktion nur an (POST ohne Inhalt). Die Function
// nimmt bewusst KEINE Inhalte von außen an: sie liest selbst aus public.sleep_chat, was seit
// der zuletzt gemeldeten Zeile neu ist, und schickt dafür Web-Push an den jeweils anderen.
// Ein Aufruf ohne neue Zeile bewirkt nichts. Außerdem prüft sie bei jedem Aufruf, ob die
// Erinnerung 15 min vor bzw. zur Bettzeit fällig ist (je Bettzeit genau einmal).
// Ausgerollt mit verify_jwt=false (öffentlich anstupsbar, siehe oben). Die VAPID-Schlüssel
// liegen in public.sleep_push_config, nicht im Repo.
import webpush from "npm:web-push@3.6.7";
import { createClient } from "npm:@supabase/supabase-js@2";

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "content-type, apikey, authorization",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const json = (o: unknown, status = 200) =>
  new Response(JSON.stringify(o), { status, headers: { ...cors, "Content-Type": "application/json" } });
const NAMES = ["Boboo", "Bobii"];

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  try {
    const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
    const { data: cfgRows, error: ce } = await sb.from("sleep_push_config").select("key,value");
    if (ce) throw ce;
    const cfg: Record<string, string> = Object.fromEntries((cfgRows ?? []).map((r) => [r.key, r.value]));
    if (!cfg.vapid_public || !cfg.vapid_private) return json({ ok: false, why: "no keys" }, 500);
    webpush.setVapidDetails("https://prophos.pages.dev/sleep", cfg.vapid_public, cfg.vapid_private);

    const { data: subs } = await sb.from("sleep_push").select("endpoint,name,tz,sub");

    // Merker nur weiterschieben, wenn er noch den gelesenen Wert hat – so meldet bei zwei
    // gleichzeitigen Aufrufen nur einer.
    const claim = async (key: string, old: string, neu: string) => {
      const { data } = await sb.from("sleep_push_config").update({ value: neu }).eq("key", key).eq("value", old).select("key");
      return (data ?? []).length > 0;
    };
    const errors: string[] = [];
    const send = async (notFor: string | null, make: (s: { tz: string | null }) => Record<string, string>) => {
      let n = 0;
      for (const s of subs ?? []) {
        if (s.name === notFor) continue;
        try {
          await webpush.sendNotification(s.sub, JSON.stringify(make(s)), { TTL: 3600, urgency: "high" });
          n++;
        } catch (e) {
          const code = (e as { statusCode?: number })?.statusCode;
          errors.push(String(code ?? (e as Error)?.message ?? e));
          // Abo gibt es nicht mehr (App gelöscht, Erlaubnis entzogen) → austragen
          if (code === 404 || code === 410) await sb.from("sleep_push").delete().eq("endpoint", s.endpoint);
        }
      }
      return n;
    };
    const hhmm = (iso: string, tz: string | null) => {
      try {
        return new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz || "UTC" });
      } catch {
        return "";
      }
    };

    let sent = 0;

    // 1) Neue Zeilen seit der zuletzt gemeldeten
    const last = Number(cfg.last_id ?? "0");
    const { data: rows } = await sb.from("sleep_chat").select("id,name,text").gt("id", last).order("id").limit(20);
    if (rows?.length) {
      const max = rows[rows.length - 1].id;
      if (await claim("last_id", String(cfg.last_id), String(max))) {
        for (const r of rows) {
          const p = String(r.text).split("|");
          if (r.name === "#status" && NAMES.includes(p[0])) {
            sent += await send(p[0], () =>
              p[1] === "asleep"
                ? { title: `${p[0]} fell asleep 💤`, body: "Sweet dreams. Tiptoe now.", tag: "status" }
                : { title: `${p[0]} is awake ☀️`, body: "Go say hi!", tag: "status" });
          } else if (r.name === "#bedtime" && NAMES.includes(p[2])) {
            sent += await send(p[2], (s) => ({ title: `Bedtime is ${hhmm(p[0], s.tz)} 🌙`, body: `${p[2]} set it for both of you.`, tag: "bedtime" }));
          } else if (r.name === "#kiss" && NAMES.includes(p[0])) {
            sent += await send(p[0], () => ({ title: `${p[0]} sent you a kiss 💋`, body: "Send one back?", tag: "kiss" }));
          } else if (!String(r.name).startsWith("#")) {
            sent += await send(r.name, () => ({ title: `${String(r.name).slice(0, 20)} wrote 💬`, body: String(r.text).slice(0, 120), tag: "chat" }));
          }
        }
      }
    }

    // 2) Erinnerungen zur Bettzeit (je Bettzeit einmal)
    const { data: bt } = await sb.from("sleep_chat").select("text").eq("name", "#bedtime").order("id", { ascending: false }).limit(1);
    if (bt?.length) {
      const iso = String(bt[0].text).split("|")[0];
      const e = Date.parse(iso), now = Date.now();
      if (!isNaN(e)) {
        if (now >= e - 15 * 60000 && now < e - 10 * 60000 && cfg.sent_15 !== iso && await claim("sent_15", cfg.sent_15, iso)) {
          sent += await send(null, () => ({ title: "15 minutes until bedtime 🌙", body: "Start getting cozy, you two.", tag: "reminder" }));
        }
        if (now >= e && now < e + 10 * 60000 && cfg.sent_0 !== iso && await claim("sent_0", cfg.sent_0, iso)) {
          sent += await send(null, () => ({ title: "Bedtime! 🌙", body: "Ready for Sleep. Off to bed, you two.", tag: "reminder" }));
        }
      }
    }
    return json({ ok: true, sent, subs: (subs ?? []).length, errors });
  } catch (e) {
    return json({ ok: false, error: String((e as Error)?.message ?? e) }, 500);
  }
});
