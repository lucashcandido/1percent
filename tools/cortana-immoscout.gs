/* Cortana · Wohnungssuche ↔ ImmoScout-Suchauftragsmails (Google Apps Script, läuft unter dem Konto, das die ImmoScout-Mails bekommt).
   Dieses Skript kann NUR lesen (Berechtigung „gmail.readonly“) und gibt NUR Mails von immobilienscout24.de heraus –
   keine anderen Mails, kein Senden, kein Löschen. Nur Anfragen mit dem richtigen Schlüssel werden beantwortet.
   Einrichten: siehe Cortana → Random → Wohnungssuche → ⚙ → „ImmoScout-Mails“. */
const KEY = '%KEY%';
const QUERY = 'from:immobilienscout24.de';

function doPost(e) {
  let r;
  try {
    const q = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (!KEY || KEY.indexOf('%') === 0 || q.key !== KEY) throw new Error('Falscher Schlüssel');
    if (q.action === 'ping') r = { ok: true, v: 2, konto: Gmail.Users.getProfile('me').emailAddress };
    else if (q.action === 'immoscout') r = mails_(Math.min(Math.max(+q.days || 2, 1), 14), Math.min(+q.max || 40, 60));
    else throw new Error('Unbekannte Aktion');
  } catch (err) { r = { error: String((err && err.message) || err) }; }
  return ContentService.createTextOutput(JSON.stringify(r)).setMimeType(ContentService.MimeType.JSON);
}
function doGet() { return ContentService.createTextOutput('Cortana-ImmoScout läuft.'); }

function mails_(days, max) {
  const list = Gmail.Users.Messages.list('me', { q: QUERY + ' newer_than:' + days + 'd', maxResults: max });
  return { ok: true, mails: (list.messages || []).map(function (m) {
    const g = Gmail.Users.Messages.get('me', m.id, { format: 'full' });
    const h = (g.payload.headers || []).reduce(function (o, x) { o[x.name.toLowerCase()] = x.value; return o; }, {});
    if (!/immobilienscout24\.de/i.test(h.from || '')) return null;   // doppelt abgesichert
    let html = '';
    try { html = part_(g.payload, 'text/html') || part_(g.payload, 'text/plain') || ''; } catch (err) { html = ''; }
    return { id: m.id, date: +g.internalDate, subject: h.subject || '', html: html.slice(0, 300000) };
  }).filter(Boolean) };
}
function dec_(d) { // Der Gmail-Dienst liefert den Inhalt je nach Version als Byte-Liste oder als Base64-Text
  if (typeof d !== 'string') return Utilities.newBlob(d).getDataAsString('UTF-8');
  const s = d.replace(/-/g, '+').replace(/_/g, '/'); const pad = s + '===='.slice((s.length % 4) || 4);
  return Utilities.newBlob(Utilities.base64Decode(pad)).getDataAsString('UTF-8');
}
function part_(p, type) {
  if (p.mimeType === type && p.body && p.body.data) return dec_(p.body.data);
  for (const c of (p.parts || [])) { const r = part_(c, type); if (r) return r; }
  return '';
}
