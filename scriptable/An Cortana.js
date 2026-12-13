// Variables used by Scriptable.
// These must be at the very top of the file. Do not edit.
// icon-color: blue; icon-glyph: inbox;

/* An Cortana – alles aus dem Teilen-Menü in Cortanas Inbox schicken.
 *
 * Einrichten (einmalig): In Scriptable dieses Skript öffnen → unten „i“ (Skript-Einstellungen) →
 * „Share Sheet Inputs“: Text, URLs, Bilder und Dateien aktivieren.
 * Danach erscheint „An Cortana“ im Teilen-Menü (über „Scriptable“ bzw. „Run Script“).
 *
 * Was passiert: Text, Links, Fotos/Screenshots und Dateien (z. B. PDFs) landen in deinem privaten
 * Daten-Repo (data/todos.json als Inbox-Eintrag, Bilder/Dateien unter inbox/). Cortana sortiert sie
 * beim nächsten Öffnen mit Claude ein – als ToDo, Termin, Uni-Karte, Projektkarte, Buchung oder Notiz.
 */

const REPO = "lucashcandido/1percent-data";
const K_GH = "1p-github-token";
const MAX_SIDE = 1600, MAX_FILE = 8 * 1024 * 1024;

async function secret(key, title, hint) {
  if (Keychain.contains(key) && Keychain.get(key)) return Keychain.get(key);
  const a = new Alert(); a.title = title; a.message = hint; a.addSecureTextField("", "");
  a.addAction("Speichern"); a.addCancelAction("Abbrechen");
  if ((await a.present()) === -1) throw new Error("Abgebrochen.");
  const v = a.textFieldValue(0).trim(); if (!v) throw new Error(`${title} fehlt.`);
  Keychain.set(key, v); return v;
}
const pad = n => String(n).padStart(2, "0");
const iso = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
const jl = a => a.length ? "\n" + a.map(x => "  " + JSON.stringify(x)).join(",\n") + "\n " : "";

function shrink(img) {
  const s = img.size, k = Math.min(1, MAX_SIDE / Math.max(s.width, s.height));
  if (k >= 1) return img;
  const dc = new DrawContext(); dc.size = new Size(Math.round(s.width * k), Math.round(s.height * k)); dc.opaque = true; dc.respectScreenScale = false;
  dc.drawImageInRect(img, new Rect(0, 0, dc.size.width, dc.size.height)); return dc.getImage();
}

async function api(token, method, path, body) {
  const r = new Request(`https://api.github.com/repos/${REPO}${path}`); r.method = method;
  r.headers = { Authorization: "Bearer " + token, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", ...(body ? { "Content-Type": "application/json" } : {}) };
  if (body) r.body = JSON.stringify(body);
  const j = await r.loadJSON().catch(() => ({}));
  if (r.response.statusCode === 401) { Keychain.remove(K_GH); throw new Error("Der GitHub-Token stimmt nicht – beim nächsten Mal neu eingeben."); }
  return { status: r.response.statusCode, json: j };
}

async function upload(token, path, data, msg) {
  const r = await api(token, "PUT", "/contents/" + path, { message: msg, content: data.toBase64String() });
  if (r.status !== 201 && r.status !== 200) throw new Error("Upload fehlgeschlagen (" + r.status + ")");
}

async function addInbox(token, item) {
  for (let i = 0; i < 3; i++) {
    const g = await api(token, "GET", "/contents/data/todos.json");
    let data = { todo: [], tomb: [] }, sha;
    if (g.status === 200) { sha = g.json.sha; data = JSON.parse(Data.fromBase64String(g.json.content.replace(/\n/g, "")).toRawString()); }
    const list = data.todo || [], tomb = data.tomb || [];
    list.push(item);
    list.sort((x, y) => x.date.localeCompare(y.date) || (x.c || 0) - (y.c || 0) || x.id.localeCompare(y.id));
    tomb.sort((x, y) => x.id.localeCompare(y.id));
    const body = `{\n "todo": [${jl(list)}],\n "tomb": [${jl(tomb)}]\n}\n`;
    const p = await api(token, "PUT", "/contents/data/todos.json", { message: "Cortana: Inbox", content: Data.fromString(body).toBase64String(), ...(sha ? { sha } : {}) });
    if (p.status === 200 || p.status === 201) return;
    if (p.status !== 409 && p.status !== 422) throw new Error("GitHub-Fehler " + p.status);
  }
  throw new Error("Konnte nicht speichern, bitte nochmal versuchen.");
}

async function main() {
  const texts = [...(args.plainTexts || [])], urls = [...(args.urls || [])], imgs = [...(args.images || [])], files = [...(args.fileURLs || [])];
  if (args.shortcutParameter) texts.push(String(args.shortcutParameter));
  if (!texts.length && !urls.length && !imgs.length && !files.length) {
    const t = await Dictation.start("de-DE").catch(() => ""); if (t) texts.push(t);
  }
  if (!texts.length && !urls.length && !imgs.length && !files.length) throw new Error("Nichts zum Senden.");
  // optionale Notiz (z. B. „Abgabe bis Freitag“)
  let note = "";
  if (!config.runsWithSiri) {
    const a = new Alert(); a.title = "An Cortana"; a.message = "Optional: kurzer Hinweis, was Cortana damit machen soll.";
    a.addTextField("z. B. „Abgabe bis Freitag“ oder „Rechnung“", ""); a.addAction("Senden"); a.addCancelAction("Abbrechen");
    if ((await a.present()) === -1) throw new Error("Abgebrochen.");
    note = a.textFieldValue(0).trim();
  }
  const token = await secret(K_GH, "GitHub-Token", "Derselbe Token wie für „1P Sprache“: nur für 1percent-data mit „Contents: Read and write“.");
  const id = uid(), now = new Date(), att = [];
  for (let i = 0; i < imgs.length && i < 6; i++) {
    const path = `inbox/${id}-${i}.jpg`; await upload(token, path, Data.fromJPEG(shrink(imgs[i]), 0.7), "Cortana: Inbox-Bild"); att.push({ path, type: "image/jpeg" });
  }
  const fm = FileManager.local();
  for (let i = 0; i < files.length && i < 4; i++) {
    const f = String(files[i]).replace(/^file:\/\//, ""), name = decodeURIComponent(f.split("/").pop() || "datei"), ext = (name.split(".").pop() || "").toLowerCase();
    let d; try { d = fm.read(decodeURIComponent(f)) } catch (e) { d = null }
    if (!d || d.getBytes().length > MAX_FILE) continue;
    const type = ext === "pdf" ? "application/pdf" : /^(jpe?g|png|heic|gif|webp)$/.test(ext) ? "image/" + (ext === "jpg" ? "jpeg" : ext) : "text/plain";
    if (type.startsWith("image/") && type !== "image/jpeg") { const im = Image.fromData(d); if (im) { const path = `inbox/${id}-f${i}.jpg`; await upload(token, path, Data.fromJPEG(shrink(im), 0.7), "Cortana: Inbox-Bild"); att.push({ path, type: "image/jpeg", name }); continue } }
    const path = `inbox/${id}-f${i}.${ext || "txt"}`; await upload(token, path, d, "Cortana: Inbox-Datei"); att.push({ path, type, name });
  }
  const text = [note, ...texts].filter(Boolean).join("\n\n").slice(0, 8000);
  await addInbox(token, { id, kind: "inbox", date: iso(now), text: text || (att.length ? "(Anhang)" : ""), urls: urls.map(String).slice(0, 10), files: att, done: 0, c: now.getTime(), u: now.getTime() });
  const n = att.length ? ` mit ${att.length} Anhang${att.length === 1 ? "" : "en"}` : "";
  return `In Cortanas Inbox${n}. Sie sortiert es beim nächsten Öffnen ein.`;
}

let msg; try { msg = await main(); } catch (e) { msg = e.message || String(e); }
if (!config.runsWithSiri) { const a = new Alert(); a.title = "Cortana"; a.message = msg; a.addAction("OK"); await a.present(); }
Script.setShortcutOutput(msg);
Script.complete();
