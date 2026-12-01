// Daily Routine (Finn + Partnerin) — einzige Tür zu den routine_*-Tabellen (Finn 02.12.2026: „so ein kleines Hosting wie bei
// dem To-do von Finn + Pascal“). Gleiches Muster wie supabase/functions/todo: kein Supabase-Login, jede Person hat ihren
// eigenen Schlüssel im persönlichen Link (#k=…), die App schickt ihn im Header x-routine-key. Stimmt er, arbeitet die Function
// mit dem Service-Key — deshalb verify_jwt = false, die Prüfung passiert hier. Der Schlüssel bestimmt Raum UND Person.
//
// Die App (routine/index.html) kam als Claude-Artifact und spricht mit einer Dokument-Ablage (doc(pfad).set/update/delete,
// collection(pfad).onSnapshot). Genau das bildet diese Function nach: eine Tabelle routine_docs (raum, pfad, daten), die App
// holt mit „sync“ alle Dokumente ihres Raums und schickt ihre Schreibvorgänge mit. Wer was schreiben darf, steht in darf().
// Push läuft HIER (eigenes VAPID-Paar, eigener Service Worker unter /routine/) — unabhängig vom Trading-Backend.
import { createClient } from "npm:@supabase/supabase-js@2";
import webpush from "npm:web-push@3.6.7";

const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
const APP_URL = "https://prophos.pages.dev/routine/";
const BUCKET = "routine-fotos";
const FOTO_MAX = 1_500_000;          // Bytes nach dem Verkleinern im Handy
const DATEN_MAX = 20_000;            // Zeichen je Dokument
const SCHREIBEN_MAX = 40;            // Schreibvorgänge je Aufruf
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "content-type, x-routine-key, authorization, apikey",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const antwort = (d: unknown, status = 200) =>
  new Response(JSON.stringify(d), { status, headers: { ...CORS, "Content-Type": "application/json" } });

type Person = { schluessel: string; raum: string; pid: string; name: string; besitzer: boolean };
type Vapid = { pub: string; priv: string };
let PERSONEN: Person[] = [];
let VAPID: Vapid | null = null;

// Personen + VAPID-Paar laden. Das Paar entsteht beim allerersten Aufruf und bleibt dann dasselbe (ein neues Paar würde
// alle Handy-Abos ungültig machen).
async function configLaden() {
  const [{ data: p }, { data: c }] = await Promise.all([
    sb.from("routine_personen").select("schluessel, raum, pid, name, besitzer"),
    sb.from("routine_config").select("id, vapid_public, vapid_private").eq("id", 1).maybeSingle(),
  ]);
  PERSONEN = (p || []) as Person[];
  let cfg = c;
  if (cfg && !cfg.vapid_public) {
    const k = webpush.generateVAPIDKeys();
    await sb.from("routine_config").update({ vapid_public: k.publicKey, vapid_private: k.privateKey }).eq("id", 1).is("vapid_public", null);
    ({ data: cfg } = await sb.from("routine_config").select("id, vapid_public, vapid_private").eq("id", 1).maybeSingle());
  }
  VAPID = cfg && cfg.vapid_public ? { pub: cfg.vapid_public, priv: cfg.vapid_private } : null;
}
async function personZu(schl: string | null): Promise<Person | null> {
  if (!schl) return null;
  let p = PERSONEN.find((x) => x.schluessel === schl);
  if (!p) { await configLaden(); p = PERSONEN.find((x) => x.schluessel === schl); }   // neue Person ohne Neustart der Function
  return p || null;
}
const imRaum = (P: Person) => PERSONEN.filter((x) => x.raum === P.raum);

async function push(P: Person, titel: string, text: string, tag: string) {
  if (!VAPID) return { gesendet: 0, geraete: 0 };
  const andere = imRaum(P).filter((x) => x.pid !== P.pid);
  let gesendet = 0, geraete = 0;
  for (const an of andere) {
    const { data } = await sb.from("routine_push").select("endpoint, abo").eq("raum", P.raum).eq("pid", an.pid);
    geraete += (data || []).length;
    await Promise.all((data || []).map(async (g) => {
      try {
        // url mit dem Schlüssel des EMPFÄNGERS: ein Tipp auf die Meldung öffnet seine App (Nutzdaten sind Ende-zu-Ende verschlüsselt)
        await webpush.sendNotification(g.abo, JSON.stringify({ titel, text: text.slice(0, 160), tag, url: APP_URL + "#k=" + an.schluessel }), {
          vapidDetails: { subject: APP_URL, publicKey: VAPID!.pub, privateKey: VAPID!.priv }, TTL: 86400, urgency: "high",
        });
        gesendet++;
      } catch (e) {
        // 404/410 = Abo gibt es nicht mehr (App gelöscht, Erlaubnis entzogen) → Gerät austragen
        const code = (e as { statusCode?: number }).statusCode;
        if (code === 404 || code === 410) await sb.from("routine_push").delete().eq("endpoint", g.endpoint);
        else console.error("[routine-push]", code, (e as Error).message);
      }
    }));
  }
  return { gesendet, geraete };
}

// Wer darf welchen Pfad schreiben? Eigene Daten (users/<ich>/…, members/<ich>), eigene Chat-Nachrichten (by = ich, nur anlegen),
// eigene Bewertungen (ratings/<ziel>__<datum>__<ich>). Alles andere: nein.
const PFAD_OK = /^[A-Za-z0-9_\-:.]+(\/[A-Za-z0-9_\-:.]+){1,4}$/;
function darf(P: Person, op: string, pfad: string, daten: Record<string, unknown> | null): boolean {
  if (!PFAD_OK.test(pfad) || pfad.length > 200) return false;
  const t = pfad.split("/");
  if (t[0] === "users") return t[1] === P.pid && t.length >= 4;
  if (t[0] === "members") return t.length === 2 && t[1] === P.pid;
  if (t[0] === "chat") return t.length === 2 && op === "set" && !!daten && daten.by === P.pid;
  if (t[0] === "ratings") return t.length === 2 && t[1].endsWith("__" + P.pid) && op !== "delete";
  return false;
}

type Schreiben = { op: string; pfad: string; daten?: Record<string, unknown> };
async function schreiben(P: Person, w: Schreiben[]) {
  const abgelehnt: string[] = [];
  for (const s of w.slice(0, SCHREIBEN_MAX)) {
    const op = String(s.op || ""), pfad = String(s.pfad || "");
    const daten = s.daten && typeof s.daten === "object" && !Array.isArray(s.daten) ? s.daten : null;
    if (!["set", "update", "delete"].includes(op) || !darf(P, op, pfad, daten) || (op !== "delete" && !daten)
        || (daten && JSON.stringify(daten).length > DATEN_MAX)) { abgelehnt.push(pfad); continue; }
    if (op === "delete") { await sb.from("routine_docs").delete().eq("raum", P.raum).eq("pfad", pfad); continue; }
    let neu = daten!;
    if (op === "update") {
      const { data: alt } = await sb.from("routine_docs").select("daten").eq("raum", P.raum).eq("pfad", pfad).maybeSingle();
      neu = { ...((alt && alt.daten) || {}), ...daten! };
    }
    const { error } = await sb.from("routine_docs").upsert({ raum: P.raum, pfad, daten: neu, geaendert_at: new Date().toISOString() }, { onConflict: "raum,pfad" });
    if (error) { abgelehnt.push(pfad); console.error("[routine]", error.message); continue; }
    // Meldung an die andere Person: neue Chat-Nachricht bzw. neue Sterne
    if (pfad.startsWith("chat/")) await push(P, P.name, String(neu.text || ""), "chat");
    else if (pfad.startsWith("ratings/") && Number(neu.stars) > 0) await push(P, P.name, "gave you " + Number(neu.stars) + " ★ for " + String(neu.date || "today"), "stars");
  }
  return abgelehnt;
}

// Befristete Foto-Links: je Pfad einmal signieren und 12 h merken — sonst bekäme die App alle paar Sekunden neue Links (Flackern)
const LINKS = new Map<string, { url: string; bis: number }>();
async function fotoLinks(P: Person, docs: Record<string, unknown>) {
  const ids = new Set<string>();
  for (const [pfad, d] of Object.entries(docs)) {
    if (!/^users\/[^/]+\/days\//.test(pfad)) continue;
    const proof = (d as { proof?: Record<string, { assetId?: string }> }).proof || {};
    for (const p of Object.values(proof)) if (p && typeof p.assetId === "string" && /^[A-Za-z0-9_\-.]+$/.test(p.assetId)) ids.add(p.assetId);
  }
  const jetzt = Date.now(), fehlt = [...ids].filter((i) => !((LINKS.get(P.raum + "/" + i)?.bis || 0) > jetzt));
  if (fehlt.length) {
    const { data } = await sb.storage.from(BUCKET).createSignedUrls(fehlt.map((i) => P.raum + "/" + i), 86400);
    for (const u of (data || []) as { path: string | null; signedUrl: string }[]) if (u.path && u.signedUrl) LINKS.set(u.path, { url: u.signedUrl, bis: jetzt + 12 * 3600e3 });
  }
  const out: Record<string, string> = {};
  for (const i of ids) { const l = LINKS.get(P.raum + "/" + i); if (l) out[i] = l.url; }
  return out;
}

async function stand(P: Person, abgelehnt: string[] = []) {
  const { data, error } = await sb.from("routine_docs").select("pfad, daten").eq("raum", P.raum).limit(5000);
  if (error) throw new Error(error.message);
  const docs: Record<string, unknown> = {};
  for (const z of data || []) docs[z.pfad] = z.daten;
  return {
    ich: { id: P.pid, name: P.name, owner: P.besitzer },
    leute: Object.fromEntries(imRaum(P).map((x) => [x.pid, { name: x.name, owner: x.besitzer }])),
    docs, blobs: await fotoLinks(P, docs), vapid: VAPID ? VAPID.pub : null, abgelehnt,
  };
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return antwort({ fehler: "nur POST" }, 405);
  try {
    if (!PERSONEN.length || !VAPID) await configLaden();
    const P = await personZu(req.headers.get("x-routine-key"));
    if (!P) return antwort({ fehler: "Schlüssel unbekannt" }, 401);
    const b = await req.json().catch(() => ({}));
    const a = String(b.a || "sync");

    if (a === "sync") {
      const abgelehnt = Array.isArray(b.w) && b.w.length ? await schreiben(P, b.w as Schreiben[]) : [];
      return antwort(await stand(P, abgelehnt));
    }
    if (a === "foto") {
      const daten = String(b.daten || "");
      const m = daten.match(/^data:image\/(jpeg|png|webp);base64,/);
      if (!m) return antwort({ fehler: "kein Bild" }, 400);
      const b64 = daten.slice(m[0].length);
      if (b64.length * 0.75 > FOTO_MAX) return antwort({ fehler: "Bild zu groß" }, 413);
      const bin = atob(b64), roh = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) roh[i] = bin.charCodeAt(i);
      const id = P.pid + "-" + Date.now() + "-" + crypto.randomUUID().slice(0, 8) + "." + (m[1] === "jpeg" ? "jpg" : m[1]);
      const up = await sb.storage.from(BUCKET).upload(P.raum + "/" + id, roh, { contentType: "image/" + m[1] });
      if (up.error) return antwort({ fehler: "Foto: " + up.error.message }, 500);
      const { data: s } = await sb.storage.from(BUCKET).createSignedUrl(P.raum + "/" + id, 86400);
      if (s?.signedUrl) LINKS.set(P.raum + "/" + id, { url: s.signedUrl, bis: Date.now() + 12 * 3600e3 });
      return antwort({ id, url: s?.signedUrl || null });
    }
    if (a === "push_an") {
      const abo = b.abo;
      if (!abo || typeof abo.endpoint !== "string" || !abo.endpoint.startsWith("https://")) return antwort({ fehler: "Abo fehlt" }, 400);
      const { error } = await sb.from("routine_push").upsert({ endpoint: abo.endpoint, raum: P.raum, pid: P.pid, abo }, { onConflict: "endpoint" });
      return error ? antwort({ fehler: error.message }, 500) : antwort({ ok: true });
    }
    if (a === "push_aus") {
      await sb.from("routine_push").delete().eq("endpoint", String(b.endpoint || "")).eq("raum", P.raum).eq("pid", P.pid);
      return antwort({ ok: true });
    }
    return antwort({ fehler: "unbekannte Aktion" }, 400);
  } catch (e) {
    console.error("[routine]", (e as Error).message);
    return antwort({ fehler: "Serverfehler" }, 500);
  }
});
