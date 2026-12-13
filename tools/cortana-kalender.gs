/* Cortana ↔ Google Kalender & Gmail (Google Apps Script, läuft unter deinem Google-Konto).
   Einrichten: script.google.com → Neues Projekt → diesen Code einfügen → Speichern →
   Bereitstellen → Neue Bereitstellung → Typ „Web-App“ → Ausführen als „Ich“, Zugriff „Jeder“ → Bereitstellen →
   Zugriff autorisieren → die Web-App-URL in Cortana eintragen.
   Aktualisieren (z. B. für Gmail): Code ersetzen → Speichern → oben die Funktion „setup“ wählen → Ausführen → Zugriff erlauben →
   Bereitstellen → Bereitstellungen verwalten → Stift → Version „Neue Version“ → Bereitstellen (die URL bleibt gleich).
   Nur Anfragen mit dem richtigen Schlüssel werden ausgeführt. */
const KEY = '%KEY%';

function doPost(e) {
  let r;
  try {
    const q = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (!KEY || KEY.indexOf('%') === 0 || q.key !== KEY) throw new Error('Falscher Schlüssel');
    r = handle_(q);
  } catch (err) { r = { error: String((err && err.message) || err) }; }
  return ContentService.createTextOutput(JSON.stringify(r)).setMimeType(ContentService.MimeType.JSON);
}
function doGet() { return ContentService.createTextOutput('Cortana-Kalender läuft.'); }
function setup() { CalendarApp.getDefaultCalendar(); GmailApp.getInboxUnreadCount(); } // einmal ausführen, um Kalender und Gmail zu erlauben
const VERSION = 2;

function cal_(id) {
  const c = id ? CalendarApp.getCalendarById(id) : CalendarApp.getDefaultCalendar();
  if (!c) throw new Error('Kalender nicht gefunden');
  return c;
}
function when_(s, tz) { // 'YYYY-MM-DD' oder 'YYYY-MM-DDTHH:MM' in der Zeitzone des Nutzers
  return s.length > 10 ? Utilities.parseDate(s.slice(0, 16), tz, "yyyy-MM-dd'T'HH:mm") : Utilities.parseDate(s, tz, 'yyyy-MM-dd');
}
function fmt_(d, tz, allDay) { return Utilities.formatDate(d, tz, allDay ? 'yyyy-MM-dd' : "yyyy-MM-dd'T'HH:mm"); }
function ev_(e, c, tz) {
  const ad = e.isAllDayEvent();
  return { id: e.getId(), cal: c.getId(), calName: c.getName(), title: e.getTitle(), allDay: ad,
    start: fmt_(e.getStartTime(), tz, ad), end: fmt_(e.getEndTime(), tz, ad),
    location: e.getLocation() || undefined, description: (e.getDescription() || '').slice(0, 300) || undefined };
}
function handle_(q) {
  const tz = q.tz || Session.getScriptTimeZone();
  const def = CalendarApp.getDefaultCalendar().getId();
  switch (q.action) {
    case 'ping': {
      let gmail = false; try { GmailApp.getInboxUnreadCount(); gmail = true; } catch (e) {}
      return { ok: true, tz: tz, konto: def, v: VERSION, gmail: gmail };
    }
    case 'calendars':
      return { calendars: CalendarApp.getAllCalendars().map(c => ({ id: c.getId(), name: c.getName(), own: c.isOwnedByMe(), primary: c.getId() === def })) };
    case 'list': {
      const from = when_(q.from, tz), to = when_(q.to, tz);
      const cals = q.cals && q.cals.length ? q.cals.map(cal_) : CalendarApp.getAllCalendars().filter(c => !c.isHidden());
      const out = [];
      cals.forEach(c => c.getEvents(from, to).forEach(e => out.push(ev_(e, c, tz))));
      out.sort((a, b) => a.start < b.start ? -1 : a.start > b.start ? 1 : 0);
      return { events: out.slice(0, 250) };
    }
    case 'create': {
      const c = cal_(q.cal), o = {};
      if (q.location) o.location = q.location;
      if (q.description) o.description = q.description;
      let e;
      if (q.allDay) {
        const s = when_(q.start.slice(0, 10), tz);
        e = q.end && q.end.slice(0, 10) > q.start.slice(0, 10) ? c.createAllDayEvent(q.title, s, when_(q.end.slice(0, 10), tz), o) : c.createAllDayEvent(q.title, s, o);
      } else e = c.createEvent(q.title, when_(q.start, tz), when_(q.end, tz), o);
      return { ok: true, event: ev_(e, c, tz) };
    }
    case 'update': {
      const c = cal_(q.cal), e = c.getEventById(q.id);
      if (!e) throw new Error('Termin nicht gefunden');
      if (q.title) e.setTitle(q.title);
      if (q.location !== undefined) e.setLocation(q.location);
      if (q.description !== undefined) e.setDescription(q.description);
      if (q.start) {
        if (q.allDay) e.setAllDayDates(when_(q.start.slice(0, 10), tz), when_((q.end || q.start).slice(0, 10), tz));
        else e.setTime(when_(q.start, tz), when_(q.end, tz));
      }
      return { ok: true, event: ev_(e, c, tz) };
    }
    case 'delete': {
      const c = cal_(q.cal), e = c.getEventById(q.id);
      if (!e) throw new Error('Termin nicht gefunden');
      const info = ev_(e, c, tz); e.deleteEvent();
      return { ok: true, deleted: info };
    }
    /* ---------- Gmail ---------- */
    case 'mail_count': return { unread: GmailApp.getInboxUnreadCount() };
    case 'mail_list': {
      const th = GmailApp.search(q.query || 'in:inbox', 0, Math.min(+q.max || 10, 25));
      return { mails: th.map(t => {
        const m = t.getMessages(), l = m[m.length - 1];
        return { id: t.getId(), from: l.getFrom(), subject: t.getFirstMessageSubject(), date: fmt_(l.getDate(), tz),
          unread: t.isUnread(), count: m.length, snippet: l.getPlainBody().replace(/\s+/g, ' ').slice(0, 220) };
      }) };
    }
    case 'mail_read': {
      const t = GmailApp.getThreadById(q.id);
      if (!t) throw new Error('E-Mail nicht gefunden');
      const m = t.getMessages();
      return { id: t.getId(), subject: t.getFirstMessageSubject(), messages: m.slice(-4).map(x => ({
        from: x.getFrom(), to: x.getTo(), date: fmt_(x.getDate(), tz),
        body: x.getPlainBody().replace(/\n{3,}/g, '\n\n').slice(0, 5000),
        attachments: x.getAttachments().map(a => a.getName()).slice(0, 10) })) };
    }
    case 'mail_draft': {
      let d;
      if (q.reply_to) { const t = GmailApp.getThreadById(q.reply_to); if (!t) throw new Error('E-Mail nicht gefunden'); d = t.createDraftReply(q.body || ''); }
      else d = GmailApp.createDraft(q.to, q.subject || '', q.body || '');
      const m = d.getMessage();
      return { ok: true, draft: { id: d.getId(), to: m.getTo(), subject: m.getSubject() } };
    }
    case 'mail_send': {
      if (q.draft_id) { const d = GmailApp.getDraft(q.draft_id); if (!d) throw new Error('Entwurf nicht gefunden'); const m = d.send(); return { ok: true, sent: { to: m.getTo(), subject: m.getSubject() } }; }
      if (q.reply_to) { const t = GmailApp.getThreadById(q.reply_to); if (!t) throw new Error('E-Mail nicht gefunden'); t.reply(q.body || ''); return { ok: true, sent: { reply: t.getFirstMessageSubject() } }; }
      if (!q.to) throw new Error('Empfänger fehlt');
      GmailApp.sendEmail(q.to, q.subject || '', q.body || '');
      return { ok: true, sent: { to: q.to, subject: q.subject } };
    }
    case 'mail_mark': {
      const t = GmailApp.getThreadById(q.id);
      if (!t) throw new Error('E-Mail nicht gefunden');
      if (q.read === true) t.markRead(); if (q.read === false) t.markUnread();
      if (q.archive) t.moveToArchive();
      if (q.star === true) t.getMessages().slice(-1)[0].star(); if (q.star === false) t.getMessages().slice(-1)[0].unstar();
      return { ok: true };
    }
  }
  throw new Error('Unbekannte Aktion');
}
