// To-do-App — einzige Tür zu den todo_*-Tabellen (Finn 29.11.2026: „kein Login").
// Die App schickt den Geräte-Schlüssel aus ihrem persönlichen Link im Header x-todo-key mit; stimmt er, arbeitet
// die Function mit dem Service-Key. Deshalb verify_jwt = false — die Prüfung passiert hier.
// Räume (30.11.2026, Finn: „bau das gleich für mich und Emin"): jede Zeile in todo_config ist ein Raum mit eigenem
// Schlüssel und eigenen zwei Personen. Der Schlüssel bestimmt den Raum; JEDE Abfrage unten ist auf ihn eingeschränkt.
// Push läuft bewusst HIER und nicht in app.py (Railway): die To-do-App soll auch gehen, wenn das Trading-Backend
// neu startet oder hängt, und sie hat ein eigenes VAPID-Schlüsselpaar (eigener Service Worker unter /todo/).
import { createClient } from "npm:@supabase/supabase-js@2";
import webpush from "npm:web-push@3.6.7";

const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
const APP_URL = "https://prophos.pages.dev/todo/";
const BUCKET = "todo-fotos";
// Sprachnachrichten (TA1, 30.11.2026, Finn: „auch Audios mit einbauen"): eigener privater Bucket, sonst genau wie die Fotos —
// nur diese Function lädt hoch, die App bekommt befristete Links. SQL: sql/2026-11-30_todo_audio.sql (vor dem Deploy einspielen).
const AUDIO = "todo-audio";
const AUDIO_MAX = 4_500_000;                     // Bytes — 2 min iPhone-aac ≈ 2 MB, Puffer bis zum Bucket-Deckel (5 MB)
const AUDIO_ARTEN: Record<string, string> = { "audio/webm": "webm", "audio/mp4": "m4a", "audio/x-m4a": "m4a", "audio/aac": "aac", "audio/ogg": "ogg", "audio/mpeg": "mp3" };
// data:audio/…;base64 → im Bucket ablegen. -> Pfad | Fehlertext (string mit „!" vorn) | null (kein Audio mitgeschickt)
async function audioAblegen(daten: unknown, basis: string): Promise<string | null> {
  if (typeof daten !== "string" || !daten.startsWith("data:audio/")) return null;
  const art = daten.slice(5, daten.indexOf(",")).split(";")[0].toLowerCase();   // „data:audio/webm;codecs=opus;base64,…" → audio/webm
  const endung = AUDIO_ARTEN[art];
  if (!endung) return "!Audio-Format " + art + " geht nicht";
  const b64 = daten.slice(daten.indexOf(",") + 1);
  if (b64.length * 0.75 > AUDIO_MAX) return "!Sprachnachricht zu groß (max. 2 Minuten)";   // vor dem Dekodieren — spart CPU
  const bin = atob(b64), roh = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) roh[i] = bin.charCodeAt(i);
  const pfad = basis + "-" + crypto.randomUUID().slice(0, 8) + "." + endung;
  const up = await sb.storage.from(AUDIO).upload(pfad, roh, { contentType: art });
  return up.error ? "!Audio: " + up.error.message : pfad;
}
const dauerZahl = (d: unknown) => Math.max(0, Math.min(600, Math.round(Number(d) || 0))) || null;
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "content-type, x-todo-key, authorization, apikey",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const antwort = (d: unknown, status = 200) =>
  new Response(JSON.stringify(d), { status, headers: { ...CORS, "Content-Type": "application/json" } });
const ms = (t: string | null) => (t ? new Date(t).getTime() : undefined);

type Raum = { id: number; schluessel: string; raum: string; leute: string[]; kurz: string | null };
type Vapid = { pub: string; priv: string };
let RAEUME: Raum[] = [];
let VAPID: Vapid | null = null;
// Räume + VAPID-Paar laden. Das Paar steht in Zeile 1, entsteht beim allerersten Aufruf und bleibt dann für immer
// dasselbe (ein neues Paar würde alle Handy-Abos ungültig machen).
async function configLaden() {
  let { data } = await sb.from("todo_config").select("*").order("id");
  const eins = (data || []).find((r) => r.id === 1);
  if (eins && !eins.vapid_public) {
    const k = webpush.generateVAPIDKeys();
    await sb.from("todo_config").update({ vapid_public: k.publicKey, vapid_private: k.privateKey }).eq("id", 1).is("vapid_public", null);
    ({ data } = await sb.from("todo_config").select("*").order("id"));
  }
  RAEUME = (data || []) as Raum[];
  const e = (data || []).find((r) => r.id === 1);
  VAPID = e ? { pub: e.vapid_public, priv: e.vapid_private } : null;
}
async function raumZu(schl: string | null): Promise<Raum | null> {
  if (!schl) return null;
  let r = RAEUME.find((x) => x.schluessel === schl);
  // Unbekannt? Einmal frisch laden — ein neu angelegter Raum soll ohne Neustart der Function gehen
  if (!r) { await configLaden(); r = RAEUME.find((x) => x.schluessel === schl); }
  return r || null;
}

// Versand-Protokoll (04.12.2026, Finn: „noch nie eine Benachrichtigung bekommen"): bis dahin war nirgends zu sehen, OB und
// WOHIN gesendet wurde — jede Runde landet jetzt in todo_push_log (sql/2026-12-04_todo_benachrichtigung.sql), mit Status je Gerät.
// anlass/von stehen im Aufruf; das Protokoll darf den Versand nie kippen (Tabelle fehlt → nur Konsole).
async function push(R: Raum, an: string, titel: string, text: string, tag: string, anlass = "", von = "") {
  const { data } = await sb.from("todo_push_geraete").select("endpoint, abo").eq("raum", R.raum).eq("wer", an);
  let gesendet = 0, fehler = 0;
  const details: { dienst: string; status: number | null; fehler?: string }[] = [];
  await Promise.all((data || []).map(async (g) => {
    const dienst = (() => { try { return new URL(g.endpoint).hostname; } catch { return "?"; } })();
    try {
      // url mit Schlüssel: ein Tipp auf die Meldung öffnet den richtigen Raum (die Nutzdaten sind Ende-zu-Ende verschlüsselt)
      await webpush.sendNotification(g.abo, JSON.stringify({ titel, text: text.slice(0, 160), tag, url: APP_URL + "#k=" + R.schluessel }), {
        vapidDetails: { subject: APP_URL, publicKey: VAPID!.pub, privateKey: VAPID!.priv },
        TTL: 86400, urgency: "high",
      }).then((r: { statusCode?: number }) => details.push({ dienst, status: r?.statusCode ?? null }));
      gesendet++;
    } catch (e) {
      fehler++;
      // 404/410 = Abo gibt es nicht mehr (App gelöscht, Erlaubnis entzogen) → Gerät austragen
      const code = (e as { statusCode?: number }).statusCode;
      details.push({ dienst, status: code ?? null, fehler: String((e as Error).message || e).slice(0, 200) });
      if (code === 404 || code === 410) await sb.from("todo_push_geraete").delete().eq("endpoint", g.endpoint).eq("raum", R.raum);
      else console.error("[todo-push]", code, (e as Error).message);
    }
  }));
  const geraete = (data || []).length;
  const log = await sb.from("todo_push_log").insert({ raum: R.raum, anlass: anlass || tag, von: von || null, an,
    todo_id: tag === "test" ? null : tag, titel, geraete, gesendet, fehler, details });
  if (log.error) console.error("[todo-push-log]", log.error.message);
  if (!geraete) console.warn("[todo-push] kein Gerät für", an, "in", R.raum);
  return { an, geraete, gesendet, fehler };
}

// Spalten audio_pfad/audio_dauer gibt es erst mit sql/2026-11-30_todo_audio.sql — fehlen sie (Function vor dem SQL deployt),
// läuft die Liste ohne Audio weiter statt ganz auszufallen
let OHNE_AUDIO = false, OHNE_AUDIO_SEIT = 0;
// TD1 (Finn 02.12.2026: „dass man manche Aufgaben flaggen kann mit hoher Priorität“): Spalte hoch gibt es erst mit sql/2026-12-02_td1_todo_prioritaet.sql —
// fehlt sie, läuft die Liste ohne Flag weiter (gleiches Muster wie Audio, nach 5 min neu versuchen)
let OHNE_HOCH = false, OHNE_HOCH_SEIT = 0;
async function liste(R: Raum) {
  // KYC + Raum-Chat (21.12.2026, sql/2026-12-21_todo_kyc_chat.sql — vor dem Deploy eingespielt): art = todo | kyc | chat, kunde nur bei kyc.
  // Erledigte KYCs haben ihre eigene Abfrage: sie sind die Rückmeldung „wann wurde welches KYC gemacht“ und sollen nicht mit den
  // letzten 30 erledigten To-dos um den Platz streiten.
  const basis = "id, fuer, von, text, bild_pfad, erstellt_at, erledigt_at, erledigt_von, erinnert_at, art, kunde";
  const lesen = (feld: string) => Promise.all([
    sb.from("todo_eintraege").select(feld).eq("raum", R.raum).is("erledigt_at", null).order("erstellt_at", { ascending: false }),
    sb.from("todo_eintraege").select(feld).eq("raum", R.raum).not("art", "in", "(kyc,kauf)").not("erledigt_at", "is", null).order("erledigt_at", { ascending: false }).limit(30),
    sb.from("todo_eintraege").select(feld).eq("raum", R.raum).in("art", ["kyc", "kauf"]).not("erledigt_at", "is", null).order("erledigt_at", { ascending: false }).limit(300),
  ]);
  // nach 5 min neu versuchen — wird das SQL nach dem Deploy eingespielt, zeigt eine warme Instanz Audio sonst nie (Gegenblick TA1)
  if (OHNE_AUDIO && Date.now() - OHNE_AUDIO_SEIT > 300_000) OHNE_AUDIO = false;
  if (OHNE_HOCH && Date.now() - OHNE_HOCH_SEIT > 300_000) OHNE_HOCH = false;
  const felder = () => basis + (OHNE_HOCH ? "" : ", hoch") + (OHNE_AUDIO ? "" : ", audio_pfad, audio_dauer");
  let [offen, zu, kycZu] = await lesen(felder());
  for (let i = 0; i < 2 && (offen.error || zu.error || kycZu.error); i++) {
    const m = String((offen.error || zu.error || kycZu.error)!.message);
    if (!OHNE_HOCH && /hoch/.test(m)) { OHNE_HOCH = true; OHNE_HOCH_SEIT = Date.now(); }
    else if (!OHNE_AUDIO && /audio_/.test(m)) { OHNE_AUDIO = true; OHNE_AUDIO_SEIT = Date.now(); }
    else break;
    [offen, zu, kycZu] = await lesen(felder());
  }
  // deno-lint-ignore no-explicit-any
  const zeilen = [...(offen.data || []), ...(zu.data || []), ...(kycZu.data || [])] as any[];
  // Der Raum-Chat wächst ohne Ende → seine Nachrichten einzeln holen (die letzten 200), sonst schnitte die Zeilen-Obergrenze
  // der Sammel-Abfrage irgendwann die NEUESTEN Nachrichten ab
  const chatId: string | undefined = zeilen.find((z) => z.art === "chat")?.id;
  const ids = zeilen.map((z) => z.id).filter((id) => id !== chatId);
  const pfade = zeilen.map((z) => z.bild_pfad).filter(Boolean) as string[];
  const nFeld = "todo_id, von, text, frage, system, erstellt_at" + (OHNE_AUDIO ? "" : ", audio_pfad, audio_dauer");
  const [nachr, gel, urls, chatN] = await Promise.all([
    ids.length ? sb.from("todo_nachrichten").select(nFeld).in("todo_id", ids).order("id") : { data: [] },
    zeilen.length ? sb.from("todo_gelesen").select("todo_id, wer, gelesen_at").in("todo_id", zeilen.map((z) => z.id)) : { data: [] },
    pfade.length ? sb.storage.from(BUCKET).createSignedUrls(pfade, 86400) : { data: [] },
    chatId ? sb.from("todo_nachrichten").select(nFeld).eq("todo_id", chatId).order("id", { ascending: false }).limit(200) : { data: [] },
  ]);
  // deno-lint-ignore no-explicit-any
  const nz = [...((nachr.data || []) as any[]), ...((chatN.data || []) as any[]).reverse()];
  const tonPfade = [...zeilen.map((z) => z.audio_pfad), ...nz.map((n) => n.audio_pfad)].filter(Boolean) as string[];
  const tonUrls = tonPfade.length ? await sb.storage.from(AUDIO).createSignedUrls(tonPfade, 86400) : { data: [] };
  const url: Record<string, string> = {}, ton: Record<string, string> = {};
  for (const u of (urls.data || []) as { path: string; signedUrl: string }[]) if (u.signedUrl) url[u.path] = u.signedUrl;
  for (const u of (tonUrls.data || []) as { path: string; signedUrl: string }[]) if (u.signedUrl) ton[u.path] = u.signedUrl;
  // audio = befristeter Link, ak = fester Schlüssel (Pfad) — die App merkt sich den Link je ak, sonst zeichnet sie alle 15 s neu
  const tonFeld = (pfad: string | null, dauer: number | null) => pfad && ton[pfad] ? { audio: ton[pfad], ak: pfad, dauer: dauer || undefined } : {};
  return zeilen.map((z) => ({
    id: z.id, fuer: z.fuer, von: z.von, text: z.text, hoch: z.hoch === true || undefined,
    art: z.art && z.art !== "todo" ? z.art : undefined, kunde: z.kunde || undefined,
    bild: z.bild_pfad ? url[z.bild_pfad] : undefined, ...tonFeld(z.audio_pfad, z.audio_dauer),
    erstellt: ms(z.erstellt_at), erledigt_am: ms(z.erledigt_at), erledigt_von: z.erledigt_von || undefined, erinnert_am: ms(z.erinnert_at),
    chat: nz.filter((n) => n.todo_id === z.id).map((n) => ({ von: n.von, text: n.text, ts: ms(n.erstellt_at), frage: n.frage || undefined, system: n.system || undefined, ...tonFeld(n.audio_pfad, n.audio_dauer) })),
    seen: Object.fromEntries((gel.data || []).filter((g) => g.todo_id === z.id).map((g) => [g.wer, ms(g.gelesen_at)])),
  }));
}
const gelesen = (id: string, wer: string) =>
  sb.from("todo_gelesen").upsert({ todo_id: id, wer, gelesen_at: new Date().toISOString() });

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return antwort({ fehler: "nur POST" }, 405);
  try {
    if (!RAEUME.length || !VAPID) await configLaden();
    const R = await raumZu(req.headers.get("x-todo-key"));
    if (!R) return antwort({ fehler: "schluessel" }, 401);
    const b = await req.json();
    const kopf = { leute: R.leute, kurz: R.kurz || "To-dos", vapid: VAPID!.pub };
    // „raum": erste Frage eines neuen Handys — wer gehört hierher? Noch ohne „wer", noch ohne To-dos.
    if (b.a === "raum") return antwort({ ...kopf, todos: [] });
    const wer: string = b.wer;
    if (!R.leute.includes(wer)) return antwort({ fehler: "wer fehlt" }, 400);
    const anderer = R.leute.find((x) => x !== wer)!;
    // Schneller speichern (Finn 21.12.2026: „das dauert mies ewig, bis es gespeichert wird“ — gemessen 3–3,8 s je Speichern):
    // der Versand der Benachrichtigung wird nur noch GESTARTET und läuft neben dem Lesen der Liste her, statt davor fertig zu werden.
    // Gewartet wird am Ende auf beides zusammen — die Antwort sagt weiter, ob die Benachrichtigung rausging.
    let p: unknown;

    // To-do nur aus DIESEM Raum — eine fremde id aus dem anderen Raum gibt es hier schlicht nicht
    // Raum-Chat (Finn 21.12.2026: „Mache in die To-do-App auch noch so einen Chat rein“): genau ein Eintrag je Raum mit art = chat,
    // angelegt bei der ersten Nachricht. Schicken zwei Handys gleichzeitig die erste, scheitert ein Einfügen am Index
    // todo_eintraege_ein_chat — danach noch einmal lesen, dann haben beide denselben.
    const chatEintrag = async () => {
      const lesen = () => sb.from("todo_eintraege").select("*").eq("raum", R.raum).eq("art", "chat").maybeSingle();
      let { data } = await lesen();
      if (!data) {
        await sb.from("todo_eintraege").insert({ raum: R.raum, fuer: R.leute[0], von: wer, text: "Chat", art: "chat" });
        ({ data } = await lesen());
      }
      return data;
    };
    const todo = async () => {
      if (b.id === "chat") return ["nachricht", "gelesen"].includes(b.a) ? await chatEintrag() : null;
      const { data } = await sb.from("todo_eintraege").select("*").eq("id", b.id).eq("raum", R.raum).maybeSingle();
      return data;
    };
    const system = (text: string) => sb.from("todo_nachrichten").insert({ todo_id: b.id, von: wer, text, system: true });

    if (b.a === "neu" && (b.art === "kyc" || b.art === "kauf")) {
      // KAUFLISTE (Finn 28.12.2026: „eine Kaufliste für Pascal … immer eine ID anklicken und kurz schreiben, was die ID an Accounts kriegen
      // soll“, sql/2026-12-28_todo_kaufliste.sql): art = kauf läuft genau wie ein KYC — kunde = die ID, je Zeile ein Kauf zum Abhaken,
      // EINE Benachrichtigung für alle zusammen. Nur die Wörter in den Meldungen sind andere.
      const kauf = b.art === "kauf";
      // KYC-Liste (Finn 21.12.2026: „Bei Chris steht das und das und das KYC an“): ein Kunde, mehrere KYCs in einem Rutsch —
      // je KYC ein Eintrag (einzeln abhakbar), aber EINE Benachrichtigung für alle zusammen.
      const kunde = String(b.kunde || "").trim().slice(0, 60);
      const texte = [...new Set((Array.isArray(b.texte) ? b.texte : [b.text]).map((x: unknown) => String(x || "").trim().slice(0, 200)).filter(Boolean))].slice(0, 20) as string[];
      if (!kunde) return antwort({ fehler: kauf ? "ID fehlt" : "Kunde fehlt" }, 400);
      if (!texte.length) return antwort({ fehler: kauf ? "Kauf fehlt" : "KYC fehlt" }, 400);
      if (!R.leute.includes(b.fuer)) return antwort({ fehler: "fuer fehlt" }, 400);
      const zeilen = texte.map((text) => ({ id: crypto.randomUUID(), raum: R.raum, fuer: b.fuer, von: wer, text, art: kauf ? "kauf" : "kyc", kunde }));
      const ins = await sb.from("todo_eintraege").insert(zeilen);
      if (ins.error) return antwort({ fehler: ins.error.message }, 500);
      await sb.from("todo_gelesen").upsert(zeilen.map((z) => ({ todo_id: z.id, wer, gelesen_at: new Date().toISOString() })));
      const mehr = texte.length > 1;
      p = push(R, b.fuer !== wer ? b.fuer : anderer,
        kauf ? (b.fuer !== wer ? `Kaufliste von ${wer} · ${kunde}` : `${wer} hat Käufe eingetragen · ${kunde}`)
          : b.fuer !== wer ? `${mehr ? "Neue KYCs" : "Neues KYC"} von ${wer} · ${kunde}` : `${wer} hat ${mehr ? "KYCs" : "ein KYC"} eingetragen · ${kunde}`,
        texte.join(", "), zeilen[0].id, "neu", wer);
    } else if (b.a === "neu") {
      const getippt = String(b.text || "").trim().slice(0, 500);
      if (!R.leute.includes(b.fuer)) return antwort({ fehler: "fuer fehlt" }, 400);
      const id = crypto.randomUUID();
      const audio_pfad = await audioAblegen(b.audio, id);
      if (audio_pfad?.startsWith("!")) return antwort({ fehler: audio_pfad.slice(1) }, 400);
      const text = getippt || (audio_pfad ? "🎤 Sprachnachricht" : "Siehe Bild");
      let bild_pfad: string | null = null;
      if (typeof b.bild === "string" && b.bild.startsWith("data:image/")) {
        const roh = Uint8Array.from(atob(b.bild.slice(b.bild.indexOf(",") + 1)), (ch) => ch.charCodeAt(0));
        bild_pfad = id + ".jpg";
        const up = await sb.storage.from(BUCKET).upload(bild_pfad, roh, { contentType: "image/jpeg" });
        if (up.error) {
          if (audio_pfad) await sb.storage.from(AUDIO).remove([audio_pfad]);   // keine verwaiste Sprachnachricht
          return antwort({ fehler: "Bild: " + up.error.message }, 500);
        }
      }
      const hoch = b.hoch === true;   // TD1: Flag „Hohe Priorität“ — nur mitschicken, wenn an (ohne Spalte geht ein normales To-do weiter)
      const ins = await sb.from("todo_eintraege").insert({ id, raum: R.raum, fuer: b.fuer, von: wer, text, bild_pfad,
        ...(hoch ? { hoch: true } : {}), ...(audio_pfad ? { audio_pfad, audio_dauer: dauerZahl(b.dauer) } : {}) });
      if (ins.error) {
        if (audio_pfad) await sb.storage.from(AUDIO).remove([audio_pfad]);
        return antwort({ fehler: ins.error.message }, 500);
      }
      await gelesen(id, wer);
      // 04.12.2026 (Finn: „noch nie eine Benachrichtigung … beim Eintragen"): vorher NUR bei fuer ≠ wer — ein To-do für sich selbst
      // löste gar nichts aus. Jetzt erfährt die andere Person jedes neue To-do im Raum; für sie selbst wie bisher „Neues To-do von …“.
      if (b.fuer !== wer) p = push(R, b.fuer, `${hoch ? "Wichtig: " : ""}Neues To-do von ${wer}`, text, id, "neu", wer);   // ohne Text: „🎤 Sprachnachricht"
      else p = push(R, anderer, `${hoch ? "Wichtig: " : ""}${wer} hat sich ein To-do eingetragen`, text, id, "neu", wer);
    } else if (b.a === "haken") {
      const t = await todo(); if (!t) return antwort({ fehler: "weg" }, 404);
      if (t.art === "chat") return antwort({ fehler: "Der Chat lässt sich nicht abhaken" }, 400);
      if (b.zu) {
        await sb.from("todo_eintraege").update({ erledigt_at: new Date().toISOString(), erledigt_von: wer }).eq("id", t.id);
        await system("hat abgehakt");
        // 04.12.2026: vorher nur an den Ersteller und nur, wenn der nicht selbst abhakt — Finn hakt seine Aufträge an Pascal
        // selbst ab (13× bis heute) bzw. eigene To-dos, beides blieb stumm. Jetzt geht „erledigt" immer an die andere Person.
        // KYC: die Rückmeldung nennt den Kunden („Pascal hat KYC erledigt · Chris“ / „Rise“) — Zeitpunkt = erledigt_at, steht in der App
        p = push(R, anderer, t.art === "kyc" ? `${wer} hat KYC erledigt · ${t.kunde || ""}` : t.art === "kauf" ? `${wer} hat gekauft · ${t.kunde || ""}` : `${wer} hat erledigt`, t.text, t.id, "erledigt", wer);
      } else {
        await sb.from("todo_eintraege").update({ erledigt_at: null, erledigt_von: null }).eq("id", t.id);
        await system("hat wieder geöffnet");
      }
    } else if (b.a === "nachricht") {
      const t = await todo(); if (!t) return antwort({ fehler: "weg" }, 404);
      const text = String(b.text || "").trim().slice(0, 2000);
      const audio_pfad = await audioAblegen(b.audio, t.id);
      if (audio_pfad?.startsWith("!")) return antwort({ fehler: audio_pfad.slice(1) }, 400);
      if (!text && !audio_pfad) return antwort({ fehler: "leer" }, 400);
      const ins = await sb.from("todo_nachrichten").insert({ todo_id: t.id, von: wer, text, frage: !!b.frage,
        ...(audio_pfad ? { audio_pfad, audio_dauer: dauerZahl(b.dauer) } : {}) });
      if (ins.error) {
        if (audio_pfad) await sb.storage.from(AUDIO).remove([audio_pfad]);
        return antwort({ fehler: ins.error.message }, 500);
      }
      await gelesen(t.id, wer);
      // 06.12.2026 (Finn: „dass man auch Benachrichtigungen bekommt, wenn man Chats schreibt“): Titel nennt jetzt das To-do (gekürzt),
      // damit man ohne Öffnen sieht, worum es geht; Text = die Nachricht. Geht an die andere Person des Raums, nie an sich selbst.
      const bezug = t.art === "kyc" ? `KYC ${t.kunde || ""}: ${t.text}` : t.art === "kauf" ? `Kauf ${t.kunde || ""}: ${t.text}` : t.text;
      const zuTodo = bezug.length > 40 ? bezug.slice(0, 39) + "…" : bezug;
      // Raum-Chat: kein To-do dahinter → nur „Chat von Finn“
      p = push(R, anderer, t.art === "chat" ? `Chat von ${wer}` : `${b.frage ? "Rückfrage" : "Chat"} von ${wer} · ${zuTodo}`, text || "🎤 Sprachnachricht", t.id, "nachricht", wer);
    } else if (b.a === "erinnern") {
      const t = await todo(); if (!t) return antwort({ fehler: "weg" }, 404);
      await sb.from("todo_eintraege").update({ erinnert_at: new Date().toISOString() }).eq("id", t.id);
      await system("hat erinnert");
      p = push(R, t.fuer, `${t.hoch === true ? "Wichtig: " : ""}Erinnerung von ${wer}${t.art === "kyc" ? " · KYC " + (t.kunde || "") : t.art === "kauf" ? " · Kauf " + (t.kunde || "") : ""}`, t.text, t.id, "erinnern", wer);   // TD1: geflaggt → „Wichtig:“
    } else if (b.a === "flag") {
      // TD1: Hohe Priorität an/aus — wie Abhaken/Erinnern darf das jede Person des Raums (Ersteller und Empfänger)
      const t = await todo(); if (!t) return antwort({ fehler: "weg" }, 404);
      const an = b.an === true;
      if ((t.hoch === true) !== an) {
        const up = await sb.from("todo_eintraege").update({ hoch: an }).eq("id", t.id);
        if (up.error) return antwort({ fehler: /hoch/.test(up.error.message) ? "Priorität noch nicht verfügbar" : up.error.message }, 500);
        await system(an ? "hat als hohe Priorität markiert" : "hat die hohe Priorität entfernt");
        // Finn 03.12.2026: „wenn ich als hohe Priorität flagge, dass er das dann auch direkt sieht" — nur beim Anschalten, nur bei
        // offenen To-dos, an die jeweils andere Person. Nachfassen danach über „🔔 Erinnern" (a = erinnern, meldet „Wichtig: Erinnerung …").
        if (an && !t.erledigt_at) p = push(R, anderer, `Wichtig: ${wer} hat als hohe Priorität markiert`, t.text, t.id, "flag", wer);
      }
    } else if (b.a === "bearbeiten") {
      // Finn 06.12.2026: „mach das ich todoos auch bearbeiten kann“ — Text und Empfänger nachträglich ändern (Priorität hat ihre
      // eigene Aktion „flag“). Darf jede Person des Raums, wie Abhaken/Flaggen. Push an die andere Person, nur bei offenen To-dos.
      const t = await todo(); if (!t) return antwort({ fehler: "weg" }, 404);
      const text = String(b.text ?? t.text).trim().slice(0, 500);
      const fuer = b.fuer ?? t.fuer;
      if (!text) return antwort({ fehler: "Text fehlt" }, 400);
      if (!R.leute.includes(fuer)) return antwort({ fehler: "fuer fehlt" }, 400);
      if (text !== t.text || fuer !== t.fuer) {
        const up = await sb.from("todo_eintraege").update({ text, fuer }).eq("id", t.id);
        if (up.error) return antwort({ fehler: up.error.message }, 500);
        const was = [text !== t.text ? "Text" : "", fuer !== t.fuer ? `Empfänger (jetzt für ${fuer})` : ""].filter(Boolean).join(" und ");
        await system(`hat ${was} geändert`);
        if (!t.erledigt_at) p = push(R, anderer, fuer !== t.fuer && fuer === anderer ? `Neues To-do von ${wer}` : `${wer} hat ein To-do geändert`, text, t.id, "bearbeiten", wer);
      }
    } else if (b.a === "gelesen") {
      const t = await todo(); if (t) await gelesen(t.id, wer);
    } else if (b.a === "loeschen") {
      const t = await todo();
      if (t && t.art !== "chat") {
        if (t.bild_pfad) await sb.storage.from(BUCKET).remove([t.bild_pfad]);
        // Sprachnachrichten des To-dos und seines Chats mit weg (die Zeilen gehen per cascade, die Dateien nicht)
        const { data: tn } = OHNE_AUDIO ? { data: [] } : await sb.from("todo_nachrichten").select("audio_pfad").eq("todo_id", t.id).not("audio_pfad", "is", null);
        const toene = [t.audio_pfad, ...((tn || []) as { audio_pfad: string }[]).map((n) => n.audio_pfad)].filter(Boolean);
        if (toene.length) await sb.storage.from(AUDIO).remove(toene);
        await sb.from("todo_eintraege").delete().eq("id", t.id);
      }
    } else if (b.a === "abo") {
      if (!b.abo?.endpoint) return antwort({ fehler: "abo fehlt" }, 400);
      await sb.from("todo_push_geraete").upsert({ endpoint: b.abo.endpoint, raum: R.raum, wer, abo: b.abo }, { onConflict: "endpoint,raum" });
    } else if (b.a === "abo_weg") {
      await sb.from("todo_push_geraete").delete().eq("endpoint", b.endpoint).eq("raum", R.raum);
    } else if (b.a === "push_test") {
      p = push(R, wer, R.kurz || "To-dos", "Benachrichtigungen funktionieren ✓", "test", "test", wer);
    } else if (b.a !== "liste") {
      return antwort({ fehler: "unbekannt" }, 400);
    }
    // Jede Antwort bringt den frischen Stand mit — die App muss nach einer Aktion nicht extra nachladen
    const [todos, pu] = await Promise.all([liste(R), Promise.resolve(p).catch((e) => { console.error("[todo-push]", (e as Error).message); return null; })]);
    return antwort({ ...kopf, todos, push: pu });
  } catch (e) {
    console.error("[todo]", e);
    return antwort({ fehler: String((e as Error).message || e) }, 500);
  }
});
