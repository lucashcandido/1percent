// Variables used by Scriptable.
// These must be at the very top of the file. Do not edit.
// icon-color: deep-gray; icon-glyph: microphone;

/* 1P Sprache – ToDos und Termine per Sprache anlegen.
 *
 * Start per Siri-Kurzbefehl (Text diktieren → Skript ausführen) oder direkt in Scriptable.
 * Claude liest den diktierten Satz und macht daraus:
 *   – ToDos  → data/todos.json in deinem Daten-Repo (erscheinen in 1P unter ToDos)
 *   – Termine → dein iPhone-Kalender (synchronisiert zu Google, von dort auch in 1P)
 * Beispiele: „Morgen Milch kaufen und Oma anrufen“
 *            „Freitag 15 Uhr Zahnarzt“
 *            „Nächsten Montag 9 bis 11 Lerngruppe im Arbeit-Kalender und vorher Folien drucken“
 */

// ===== Einstellungen =====
const REPO = "lucashcandido/1percent-data";   // privates Daten-Repo
const DEFAULT_CAL = "lucashcandido23@gmail.com"; // Standard-Kalender (Name wie in der iPhone-Kalender-App)
const MODEL = "claude-haiku-5-5";              // günstig und schnell
const TZ = "Europe/Berlin";
// ==========================

const K_GH = "1p-github-token", K_AI = "1p-anthropic-key";

async function secret(key, title, hint) {
  if (Keychain.contains(key) && Keychain.get(key)) return Keychain.get(key);
  if (config.runsWithSiri) throw new Error(`Bitte das Skript einmal in Scriptable öffnen und ${title} eintragen.`);
  const a = new Alert();
  a.title = title; a.message = hint;
  a.addSecureTextField("", "");
  a.addAction("Speichern"); a.addCancelAction("Abbrechen");
  if ((await a.present()) === -1) throw new Error("Abgebrochen.");
  const v = a.textFieldValue(0).trim();
  if (!v) throw new Error(`${title} fehlt.`);
  Keychain.set(key, v);
  return v;
}

// ---------- Eingabe ----------
async function getText() {
  const p = args.shortcutParameter || (args.plainTexts && args.plainTexts[0]);
  if (p && String(p).trim()) return String(p).trim();
  if (config.runsInApp) {
    const t = await Dictation.start("de-DE");
    if (t && t.trim()) return t.trim();
  }
  throw new Error("Ich habe nichts verstanden.");
}

// ---------- Datum ----------
const pad = n => String(n).padStart(2, "0");
const iso = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
function parseLocal(s) { // "YYYY-MM-DD" oder "YYYY-MM-DDTHH:MM"
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/.exec(s || "");
  if (!m) return null;
  return new Date(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0));
}
function nice(d, withTime) {
  const t = new Date(); t.setHours(0, 0, 0, 0);
  const x = new Date(d); x.setHours(0, 0, 0, 0);
  const diff = Math.round((x - t) / 864e5);
  const day = diff === 0 ? "heute" : diff === 1 ? "morgen" : diff === 2 ? "übermorgen"
    : d.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "numeric" });
  return withTime ? `${day} um ${pad(d.getHours())}:${pad(d.getMinutes())}` : day;
}

// ---------- Claude ----------
async function understand(text, calNames) {
  const key = await secret(K_AI, "Anthropic API-Key", "Derselbe Schlüssel wie in 1P (Einstellungen → Claude). Er bleibt nur in der Schlüsselbund-Ablage dieses iPhones.");
  const now = new Date();
  const today = now.toLocaleDateString("de-DE", { weekday: "long", year: "numeric", month: "long", day: "numeric" });
  const tool = {
    name: "eintragen",
    description: "Gibt die erkannten ToDos und Kalendertermine zurück.",
    input_schema: {
      type: "object", required: ["todos", "events"],
      properties: {
        todos: { type: "array", items: { type: "object", required: ["text", "date"], properties: {
          text: { type: "string", description: "kurz, mit Großbuchstaben am Anfang, ohne Datumsangabe" },
          date: { type: "string", description: "YYYY-MM-DD; ohne Angabe heute" } } } },
        events: { type: "array", items: { type: "object", required: ["title", "start"], properties: {
          title: { type: "string" },
          start: { type: "string", description: "YYYY-MM-DDTHH:MM (Ortszeit) oder YYYY-MM-DD für ganztägig" },
          end: { type: "string", description: "wie start; ohne Angabe leer lassen" },
          allDay: { type: "boolean" },
          location: { type: "string" },
          calendar: { type: "string", description: "nur wenn ausdrücklich genannt: exakt einer der Kalendernamen" } } } }
      }
    }
  };
  const system = `Du trägst diktierte Sätze in ToDo-Liste und Kalender ein. Heute ist ${today}, ${pad(now.getHours())}:${pad(now.getMinutes())} Uhr (${TZ}).
Regeln:
- Etwas mit Uhrzeit oder fester Zeitspanne (Termin, Treffen, Arzt, Vorlesung …) ist ein Termin (events).
- Aufgaben ohne Uhrzeit sind ToDos; ein genannter Tag wird ihr Datum, sonst heute.
- „Erinnere mich …“ ohne Uhrzeit ist ein ToDo.
- Ein Satz kann mehrere ToDos und Termine enthalten – trenne sie.
- Relative Angaben („morgen“, „Freitag“, „nächste Woche Dienstag“) in echte Daten umrechnen; Wochentage meinen den nächsten kommenden.
- Kalender nur setzen, wenn der Nutzer ihn nennt. Verfügbare Kalender: ${calNames.join(", ")}.
- Korrigiere offensichtliche Diktierfehler, erfinde nichts dazu.`;
  const req = new Request("https://api.anthropic.com/v1/messages");
  req.method = "POST";
  req.headers = { "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json" };
  req.body = JSON.stringify({
    model: MODEL, max_tokens: 800, system,
    tools: [tool], tool_choice: { type: "tool", name: "eintragen" },
    messages: [{ role: "user", content: text }]
  });
  const res = await req.loadJSON();
  if (req.response.statusCode === 401) { Keychain.remove(K_AI); throw new Error("Der Anthropic-Schlüssel stimmt nicht. Beim nächsten Start neu eingeben."); }
  if (req.response.statusCode !== 200) throw new Error("Claude-Fehler: " + ((res.error && res.error.message) || req.response.statusCode));
  const use = (res.content || []).find(c => c.type === "tool_use");
  if (!use) throw new Error("Claude hat nichts erkannt.");
  return use.input;
}

// ---------- ToDos ins Daten-Repo ----------
const jl = a => a.length ? "\n" + a.map(x => "  " + JSON.stringify(x)).join(",\n") + "\n " : "";
const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);

async function addTodos(todos) {
  if (!todos.length) return;
  const token = await secret(K_GH, "GitHub-Token", "Fine-grained Token nur für 1percent-data mit „Contents: Read and write“.");
  const url = `https://api.github.com/repos/${REPO}/contents/data/todos.json`;
  const head = { Authorization: "Bearer " + token, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" };
  for (let attempt = 0; attempt < 3; attempt++) {
    const g = new Request(url); g.headers = head;
    const cur = await g.loadJSON();
    let data = { todo: [], tomb: [] }, sha;
    if (g.response.statusCode === 200) {
      sha = cur.sha;
      data = JSON.parse(Data.fromBase64String(cur.content.replace(/\n/g, "")).toRawString());
    } else if (g.response.statusCode === 401) { Keychain.remove(K_GH); throw new Error("Der GitHub-Token stimmt nicht. Beim nächsten Start neu eingeben."); }
    else if (g.response.statusCode !== 404) throw new Error("GitHub-Fehler " + g.response.statusCode);
    const now = Date.now();
    const list = data.todo || [], tomb = data.tomb || [];
    todos.forEach((t, i) => list.push({ id: uid(), date: t.date, text: t.text, done: 0, c: now + i, u: now + i }));
    list.sort((x, y) => x.date.localeCompare(y.date) || (x.c || 0) - (y.c || 0) || x.id.localeCompare(y.id));
    tomb.sort((x, y) => x.id.localeCompare(y.id));
    const body = `{\n "todo": [${jl(list)}],\n "tomb": [${jl(tomb)}]\n}\n`;
    const p = new Request(url); p.method = "PUT"; p.headers = { ...head, "Content-Type": "application/json" };
    p.body = JSON.stringify({ message: "1Percent: ToDo per Sprache", content: Data.fromString(body).toBase64String(), ...(sha ? { sha } : {}) });
    await p.loadJSON();
    if (p.response.statusCode === 200 || p.response.statusCode === 201) return;
    if (p.response.statusCode !== 409 && p.response.statusCode !== 422) throw new Error("GitHub-Fehler beim Speichern " + p.response.statusCode);
    // jemand anders hat gleichzeitig gespeichert → neu laden und nochmal
  }
  throw new Error("ToDos konnten nicht gespeichert werden, bitte nochmal versuchen.");
}

// ---------- Termine in den Kalender ----------
async function addEvents(events, cals) {
  const byName = n => n && cals.find(c => c.title.toLowerCase() === String(n).toLowerCase());
  const fallback = byName(DEFAULT_CAL) || await Calendar.defaultForEvents();
  const out = [];
  for (const e of events) {
    const start = parseLocal(e.start);
    if (!start) continue;
    const allDay = !!e.allDay || !/T\d/.test(e.start);
    let end = parseLocal(e.end);
    if (!end || end <= start) end = new Date(start.getTime() + (allDay ? 864e5 : 3600e3));
    const ev = new CalendarEvent();
    ev.title = e.title; ev.startDate = start; ev.endDate = end; ev.isAllDay = allDay;
    if (e.location) ev.location = e.location;
    ev.calendar = byName(e.calendar) || fallback;
    await ev.save();
    out.push({ ...e, startDate: start, allDay, cal: ev.calendar.title });
  }
  return out;
}

// ---------- Ablauf ----------
async function main() {
  const text = await getText();
  const cals = (await Calendar.forEvents()).filter(c => c.allowsContentModifications);
  const r = await understand(text, cals.map(c => c.title));
  const todos = (r.todos || []).filter(t => t.text)
    .map(t => ({ text: t.text, date: /^\d{4}-\d{2}-\d{2}$/.test(t.date || "") ? t.date : iso(new Date()) }));
  const events = r.events || [];
  if (!todos.length && !events.length) return "Ich habe darin weder ein ToDo noch einen Termin gefunden.";
  await addTodos(todos);
  const done = await addEvents(events, cals);
  const parts = [];
  if (todos.length) parts.push((todos.length === 1 ? "ToDo" : `${todos.length} ToDos`) + ": " +
    todos.map(t => `${t.text} (${nice(parseLocal(t.date))})`).join(", "));
  if (done.length) parts.push((done.length === 1 ? "Termin" : `${done.length} Termine`) + ": " +
    done.map(e => `${e.title} ${nice(e.startDate, !e.allDay)}`).join(", "));
  return "Eingetragen. " + parts.join(". ") + ".";
}

let msg;
try { msg = await main(); } catch (e) { msg = e.message || String(e); }
if (config.runsInApp && !config.runsWithSiri) { const a = new Alert(); a.title = "1P"; a.message = msg; a.addAction("OK"); await a.present(); }
Script.setShortcutOutput(msg);
Script.complete();
