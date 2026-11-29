// To-do-App Finn + Pascal — einzige Tür zu den todo_*-Tabellen (Finn 29.11.2026: „kein Login").
// Die App schickt den Geräte-Schlüssel aus ihrem persönlichen Link im Header x-todo-key mit; stimmt er, arbeitet
// die Function mit dem Service-Key. Deshalb verify_jwt = false — die Prüfung passiert hier.
// Push läuft bewusst HIER und nicht in app.py (Railway): die To-do-App soll auch gehen, wenn das Trading-Backend
// neu startet oder hängt, und sie hat ein eigenes VAPID-Schlüsselpaar (eigener Service Worker unter /todo/).
import { createClient } from "npm:@supabase/supabase-js@2";
import webpush from "npm:web-push@3.6.7";

const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
const LEUTE = ["Finn", "Pascal"];
const APP_URL = "https://prophos.pages.dev/todo/";
const BUCKET = "todo-fotos";
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "content-type, x-todo-key, authorization, apikey",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const antwort = (d: unknown, status = 200) =>
  new Response(JSON.stringify(d), { status, headers: { ...CORS, "Content-Type": "application/json" } });
const anderer = (w: string) => (w === "Finn" ? "Pascal" : "Finn");
const ms = (t: string | null) => (t ? new Date(t).getTime() : undefined);

// Schlüssel + VAPID-Paar; das Paar entsteht beim allerersten Aufruf und bleibt dann für immer dasselbe
// (ein neues Paar würde alle Handy-Abos ungültig machen).
let CFG: { schluessel: string; vapid_public: string; vapid_private: string } | null = null;
async function config() {
  if (CFG) return CFG;
  let { data } = await sb.from("todo_config").select("*").eq("id", 1).single();
  if (data && !data.vapid_public) {
    const k = webpush.generateVAPIDKeys();
    await sb.from("todo_config").update({ vapid_public: k.publicKey, vapid_private: k.privateKey }).eq("id", 1).is("vapid_public", null);
    ({ data } = await sb.from("todo_config").select("*").eq("id", 1).single());
  }
  CFG = data;
  return CFG!;
}

async function push(an: string, titel: string, text: string, tag: string) {
  const c = await config();
  const { data } = await sb.from("todo_push_geraete").select("endpoint, abo").eq("wer", an);
  let gesendet = 0, fehler = 0;
  await Promise.all((data || []).map(async (g) => {
    try {
      await webpush.sendNotification(g.abo, JSON.stringify({ titel, text: text.slice(0, 160), tag, url: APP_URL }), {
        vapidDetails: { subject: APP_URL, publicKey: c.vapid_public, privateKey: c.vapid_private },
        TTL: 86400, urgency: "high",
      });
      gesendet++;
    } catch (e) {
      fehler++;
      // 404/410 = Abo gibt es nicht mehr (App gelöscht, Erlaubnis entzogen) → Gerät austragen
      const code = (e as { statusCode?: number }).statusCode;
      if (code === 404 || code === 410) await sb.from("todo_push_geraete").delete().eq("endpoint", g.endpoint);
      else console.error("[todo-push]", code, (e as Error).message);
    }
  }));
  return { an, geraete: (data || []).length, gesendet, fehler };
}

async function liste() {
  const feld = "id, fuer, von, text, bild_pfad, erstellt_at, erledigt_at, erledigt_von, erinnert_at";
  const [offen, zu] = await Promise.all([
    sb.from("todo_eintraege").select(feld).is("erledigt_at", null).order("erstellt_at", { ascending: false }),
    sb.from("todo_eintraege").select(feld).not("erledigt_at", "is", null).order("erledigt_at", { ascending: false }).limit(30),
  ]);
  const zeilen = [...(offen.data || []), ...(zu.data || [])];
  const ids = zeilen.map((z) => z.id);
  const pfade = zeilen.map((z) => z.bild_pfad).filter(Boolean) as string[];
  const [nachr, gel, urls] = await Promise.all([
    ids.length ? sb.from("todo_nachrichten").select("todo_id, von, text, frage, system, erstellt_at").in("todo_id", ids).order("id") : { data: [] },
    ids.length ? sb.from("todo_gelesen").select("todo_id, wer, gelesen_at").in("todo_id", ids) : { data: [] },
    pfade.length ? sb.storage.from(BUCKET).createSignedUrls(pfade, 86400) : { data: [] },
  ]);
  const url: Record<string, string> = {};
  for (const u of (urls.data || []) as { path: string; signedUrl: string }[]) if (u.signedUrl) url[u.path] = u.signedUrl;
  return zeilen.map((z) => ({
    id: z.id, fuer: z.fuer, von: z.von, text: z.text, bild: z.bild_pfad ? url[z.bild_pfad] : undefined,
    erstellt: ms(z.erstellt_at), erledigt_am: ms(z.erledigt_at), erledigt_von: z.erledigt_von || undefined, erinnert_am: ms(z.erinnert_at),
    chat: (nachr.data || []).filter((n) => n.todo_id === z.id).map((n) => ({ von: n.von, text: n.text, ts: ms(n.erstellt_at), frage: n.frage || undefined, system: n.system || undefined })),
    seen: Object.fromEntries((gel.data || []).filter((g) => g.todo_id === z.id).map((g) => [g.wer, ms(g.gelesen_at)])),
  }));
}
const gelesen = (id: string, wer: string) =>
  sb.from("todo_gelesen").upsert({ todo_id: id, wer, gelesen_at: new Date().toISOString() });

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return antwort({ fehler: "nur POST" }, 405);
  try {
    const c = await config();
    if (!c || req.headers.get("x-todo-key") !== c.schluessel) return antwort({ fehler: "schluessel" }, 401);
    const b = await req.json();
    const wer: string = b.wer;
    if (!LEUTE.includes(wer)) return antwort({ fehler: "wer fehlt" }, 400);
    let p: unknown;

    const todo = async () => {
      const { data } = await sb.from("todo_eintraege").select("*").eq("id", b.id).maybeSingle();
      return data;
    };
    const system = (text: string) => sb.from("todo_nachrichten").insert({ todo_id: b.id, von: wer, text, system: true });

    if (b.a === "neu") {
      const text = String(b.text || "").trim().slice(0, 500) || "Siehe Bild";
      if (!LEUTE.includes(b.fuer)) return antwort({ fehler: "fuer fehlt" }, 400);
      const id = crypto.randomUUID();
      let bild_pfad: string | null = null;
      if (typeof b.bild === "string" && b.bild.startsWith("data:image/")) {
        const roh = Uint8Array.from(atob(b.bild.slice(b.bild.indexOf(",") + 1)), (ch) => ch.charCodeAt(0));
        bild_pfad = id + ".jpg";
        const up = await sb.storage.from(BUCKET).upload(bild_pfad, roh, { contentType: "image/jpeg" });
        if (up.error) return antwort({ fehler: "Bild: " + up.error.message }, 500);
      }
      const ins = await sb.from("todo_eintraege").insert({ id, fuer: b.fuer, von: wer, text, bild_pfad });
      if (ins.error) return antwort({ fehler: ins.error.message }, 500);
      await gelesen(id, wer);
      if (b.fuer !== wer) p = await push(b.fuer, `Neues To-do von ${wer}`, text, id);
    } else if (b.a === "haken") {
      const t = await todo(); if (!t) return antwort({ fehler: "weg" }, 404);
      if (b.zu) {
        await sb.from("todo_eintraege").update({ erledigt_at: new Date().toISOString(), erledigt_von: wer }).eq("id", b.id);
        await system("hat abgehakt");
        if (t.von !== wer) p = await push(t.von, `${wer} hat erledigt`, t.text, b.id);
      } else {
        await sb.from("todo_eintraege").update({ erledigt_at: null, erledigt_von: null }).eq("id", b.id);
        await system("hat wieder geöffnet");
      }
    } else if (b.a === "nachricht") {
      const t = await todo(); if (!t) return antwort({ fehler: "weg" }, 404);
      const text = String(b.text || "").trim().slice(0, 2000); if (!text) return antwort({ fehler: "leer" }, 400);
      await sb.from("todo_nachrichten").insert({ todo_id: b.id, von: wer, text, frage: !!b.frage });
      await gelesen(b.id, wer);
      p = await push(anderer(wer), b.frage ? `Rückfrage von ${wer}` : `${wer} schreibt`, text, b.id);
    } else if (b.a === "erinnern") {
      const t = await todo(); if (!t) return antwort({ fehler: "weg" }, 404);
      await sb.from("todo_eintraege").update({ erinnert_at: new Date().toISOString() }).eq("id", b.id);
      await system("hat erinnert");
      p = await push(t.fuer, `Erinnerung von ${wer}`, t.text, b.id);
    } else if (b.a === "gelesen") {
      await gelesen(b.id, wer);
    } else if (b.a === "loeschen") {
      const t = await todo();
      if (t?.bild_pfad) await sb.storage.from(BUCKET).remove([t.bild_pfad]);
      await sb.from("todo_eintraege").delete().eq("id", b.id);
    } else if (b.a === "abo") {
      if (!b.abo?.endpoint) return antwort({ fehler: "abo fehlt" }, 400);
      await sb.from("todo_push_geraete").upsert({ endpoint: b.abo.endpoint, wer, abo: b.abo });
    } else if (b.a === "abo_weg") {
      await sb.from("todo_push_geraete").delete().eq("endpoint", b.endpoint);
    } else if (b.a === "push_test") {
      p = await push(wer, "To-dos", "Benachrichtigungen funktionieren ✓", "test");
    } else if (b.a !== "liste") {
      return antwort({ fehler: "unbekannt" }, 400);
    }
    // Jede Antwort bringt den frischen Stand mit — die App muss nach einer Aktion nicht extra nachladen
    return antwort({ todos: await liste(), vapid: c.vapid_public, push: p });
  } catch (e) {
    console.error("[todo]", e);
    return antwort({ fehler: String((e as Error).message || e) }, 500);
  }
});
