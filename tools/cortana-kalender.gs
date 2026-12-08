/* Cortana ↔ Google Kalender (Google Apps Script, läuft unter deinem Google-Konto).
   Einrichten: script.google.com → Neues Projekt → diesen Code einfügen → Speichern →
   Bereitstellen → Neue Bereitstellung → Typ „Web-App“ → Ausführen als „Ich“, Zugriff „Jeder“ → Bereitstellen →
   Zugriff autorisieren → die Web-App-URL in Cortana eintragen.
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
    case 'ping': return { ok: true, tz: tz, konto: def };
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
  }
  throw new Error('Unbekannte Aktion');
}
