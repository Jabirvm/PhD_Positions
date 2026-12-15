/**
 * ASTRO JOBS: Google backend (Sheets + Calendar + email reminders)
 *
 * ONE-TIME SETUP (about 4 minutes). This is a STANDALONE script, so you do
 * NOT need to create or open a Sheet first; the script creates two for you.
 *
 *  1. Go to https://script.google.com > New project. Delete the sample code,
 *     paste this whole file, click Save.
 *  2. In the function dropdown at the top choose  setup  and click Run.
 *     Approve the permission prompts (if Google says "unverified app":
 *     Advanced > Go to project). It only touches your own Sheets, Calendar
 *     and sends email to you. When it finishes, open View > Logs to see the
 *     links of your two new spreadsheets.
 *  3. Deploy > New deployment > gear icon > Web app.
 *       Execute as:      Me
 *       Who has access:  Anyone
 *     Click Deploy and copy the Web app URL (ends in /exec).
 *  4. In the dashboard: Applications (or Professors) tab > Google connection >
 *     paste the URL > Test > Connect.
 *
 * WHAT YOU GET
 *  - Spreadsheet 1 "Astro - Applications": one row per saved position.
 *  - Spreadsheet 2 "Astro - Professors":   one row per professor.
 *  - Calendar events (with email reminders at 9 AM, 3 days and 1 day before)
 *    for each application deadline and each pending LoR deadline. They are
 *    removed automatically when you mark the position Submitted / Skipped or
 *    the LoR Submitted / Not required.
 *  - Your Sites tab (added/removed sites, edited links, "checked today" marks)
 *    is saved here too, so it is the same on every device.
 *  - A morning to-do email at about 5 AM with the day's tasks and yesterday's score.
 *    (Run setup again once to install it; check Project Settings > Time zone.)
 *  - A Monday morning summary email: the next 14 days, applications waiting for
 *    an outcome, offers, and professors who have not replied. (Run setup again
 *    once to install this weekly trigger.)
 *  - A daily email at about 8 AM listing: applications or LoRs due within
 *    3 days, professors marked "Reminder needed", and professors who have not
 *    replied FOLLOW_UP_DAYS days after your last contact.
 *
 * IF YOU CHANGE THIS CODE LATER: Deploy > Manage deployments > pencil icon >
 * Version: New version > Deploy (the URL stays the same). Keep the URL private:
 * anyone who has it can read and change your lists.
 */

const FOLLOW_UP_DAYS = 7;
const DIGEST_HOUR = 8;
const EMAIL_REMINDERS_MIN = [3 * 1440 - 540, 1440 - 540]; // 9 AM, 3 days & 1 day before

// changing any of these on an application re-creates its calendar events
const EVENT_FIELDS = ['title', 'institution', 'topic', 'deadline', 'url', 'otherLink', 'contact', 'email',
                      'notes', 'status', 'lorStatus', 'lorDeadline', 'interview', 'archived'];

// changing any of these on a professor re-creates the follow-up calendar event
const PROF_EVENT_FIELDS = ['name', 'institution', 'status', 'contactDate', 'reminder1', 'reminder2', 'archived'];

// statuses after which an application no longer has deadline pressure
const CLOSED = ['Submitted', 'Interview', 'Offer', 'Waitlisted', 'Rejected', 'Skipped'];

// changing any of these on an event re-creates its calendar events
const CONF_EVENT_FIELDS = ['name', 'city', 'country', 'start', 'end', 'regDeadline', 'abstractDeadline', 'status', 'role', 'archived', 'url', 'topic', 'email'];
const EV_EARLY = ['Interested', 'Planning to attend'];

const TODO_HOUR = 5;   // morning to-do email, about 5 AM (Google runs it sometime in that hour)

const CFG = {
  app: {
    prop: 'APP_SHEET_ID', title: 'Astro - Applications', tab: 'Applications',
    head: ['id', 'title', 'institution', 'topic', 'deadline', 'url', 'contact', 'email',
           'otherLink', 'notes', 'status', 'lorStatus', 'lorDeadline', 'eventId', 'lorEventId',
           'priority', 'funding', 'interview', 'docs', 'interviewEventId', 'archived']
  },
  todo: {
    prop: 'TODO_SHEET_ID', title: 'Astro - To-do', tab: 'To-do',
    head: ['id', 'date', 'text', 'category', 'linkKind', 'linkId', 'priority', 'note', 'done', 'doneAt', 'postponed']
  },
  review: {                       // second tab inside the To-do workbook
    book: 'todo', tab: 'Reviews',
    head: ['id', 'date', 'rating', 'good', 'improve', 'next']
  },
  event: {
    prop: 'EVENT_SHEET_ID', title: 'Astro - Events', tab: 'Events',
    head: ['id', 'name', 'type', 'city', 'country', 'start', 'end', 'regDeadline', 'abstractDeadline', 'fee', 'funding',
           'topic', 'organizer', 'url', 'contact', 'email', 'role', 'status', 'docs', 'notes', 'postNotes', 'profIds',
           'archived', 'startEventId', 'regEventId', 'absEventId']
  },
  prof: {
    prop: 'PROF_SHEET_ID', title: 'Astro - Professors', tab: 'Professors',
    head: ['id', 'name', 'institution', 'email1', 'email2', 'area', 'url',
           'status', 'contactDate', 'reminder1', 'reminder2', 'country', 'appId', 'followEventId', 'log', 'archived']
  }
};

/* ---------- one-time setup ---------- */
function setup() {
  sheet_('app');
  sheet_('prof');
  sheet_('event');
  sheet_('todo');
  sheet_('review');
  ScriptApp.getProjectTriggers()
    .filter(t => ['dailyDigest', 'weeklySummary', 'morningTodo'].includes(t.getHandlerFunction()))
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('dailyDigest').timeBased().everyDays(1).atHour(DIGEST_HOUR).create();
  ScriptApp.newTrigger('morningTodo').timeBased().everyDays(1).atHour(TODO_HOUR).create();
  ScriptApp.newTrigger('weeklySummary').timeBased().onWeekDay(ScriptApp.WeekDay.MONDAY).atHour(DIGEST_HOUR).create();
  Logger.log('Applications sheet: ' + book_('app').getUrl());
  Logger.log('Professors sheet:   ' + book_('prof').getUrl());
  Logger.log('Script time zone: ' + Session.getScriptTimeZone() + ' (change it in Project Settings if it is wrong). Morning to-do email at about ' + TODO_HOUR + ':00.');
  Logger.log('Daily reminder email scheduled for about ' + DIGEST_HOUR + ':00, weekly summary on Mondays.');
}

/* ---------- spreadsheets ---------- */
function book_(kind) {
  const props = PropertiesService.getScriptProperties();
  const id = props.getProperty(CFG[kind].prop);
  if (id) { try { return SpreadsheetApp.openById(id); } catch (e) { /* recreate below */ } }
  const ss = SpreadsheetApp.create(CFG[kind].title);
  props.setProperty(CFG[kind].prop, ss.getId());
  return ss;
}

function sheet_(kind) {
  const cfg = CFG[kind];
  const ss = book_(cfg.book || kind);
  let sh;
  if (cfg.book) sh = ss.getSheetByName(cfg.tab) || ss.insertSheet(cfg.tab);
  else { sh = ss.getSheets()[0]; if (sh.getName() !== cfg.tab) sh.setName(cfg.tab); }
  sh.getRange(1, 1, 1, cfg.head.length).setValues([cfg.head]).setFontWeight('bold');
  sh.setFrozenRows(1);
  sh.getRange(1, 1, sh.getMaxRows(), cfg.head.length).setNumberFormat('@'); // keep dates as text
  return sh;
}

function rows_(kind) {
  const head = CFG[kind].head;
  return sheet_(kind).getDataRange().getValues().slice(1).filter(r => r[0]).map(r =>
    Object.fromEntries(head.map((h, i) => [h, r[i] === undefined ? '' : String(r[i])])));
}

function rowsSince_(kind, days) {
  const cut = Utilities.formatDate(new Date(Date.now() - days * 864e5), Session.getScriptTimeZone(), 'yyyy-MM-dd');
  return rows_(kind).filter(r => r.date >= cut);
}

function obj_(kind, sh, row) {
  const head = CFG[kind].head;
  const v = sh.getRange(row, 1, 1, head.length).getValues()[0];
  return Object.fromEntries(head.map((h, i) => [h, String(v[i])]));
}

function state_() {
  return {
    applications: rows_('app'),
    professors: rows_('prof'),
    events: rows_('event'),
    todos: rowsSince_('todo', 60),         // only the last 60 days travel to the dashboard
    reviews: rowsSince_('review', 90),
    urls: { applications: book_('app').getUrl(), professors: book_('prof').getUrl(), events: book_('event').getUrl(), todo: book_('todo').getUrl() },
    sites: sites_(),
    settings: settings_(),
    schema: { app: CFG.app.head, prof: CFG.prof.head, event: CFG.event.head, todo: CFG.todo.head }   // lets the dashboard detect an outdated script
  };
}

/* ---------- Sites tab data (your site list and "checked today" marks) ---------- */
function sites_() {
  const p = PropertiesService.getScriptProperties();
  const l = p.getProperty('SITES_LIST'), c = p.getProperty('SITES_CHECKED');
  const list = l ? JSON.parse(l) : { custom: [], hidden: [] };
  return { init: l !== null, custom: list.custom || [], hidden: list.hidden || [], checked: c ? JSON.parse(c) : {} };
}

/* ---------- small settings (e.g. your email templates) ---------- */
function settings_() {
  const v = PropertiesService.getScriptProperties().getProperty('SETTINGS');
  return v ? JSON.parse(v) : {};
}
function writeSettings_(d) {
  const s = settings_();
  s[d.key] = d.value;
  PropertiesService.getScriptProperties().setProperty('SETTINGS', JSON.stringify(s));
}

function writeSites_(d) {
  const s = sites_();
  switch (d.action) {
    case 'siteAdd':
      if (!s.custom.some(x => x.url === d.site.url && x.name === d.site.name)) s.custom.push(d.site);
      break;
    case 'siteDrop':
      if (d.custom) s.custom = s.custom.filter(x => !(x.url === d.url && x.name === d.name));
      else if (!s.hidden.includes(d.url)) s.hidden.push(d.url);
      break;
    case 'siteUnhide': s.hidden = s.hidden.filter(u => u !== d.url); break;
    case 'siteCheck':
      if (d.on) s.checked[d.url] = d.date; else delete s.checked[d.url];
      Object.keys(s.checked).forEach(k => { if (s.checked[k] !== d.date) delete s.checked[k]; });
      break;
    case 'siteClearChecks': s.checked = {}; break;
    case 'siteSet': s.custom = d.custom || []; s.hidden = d.hidden || []; s.checked = d.checked || {}; break;
    default: throw new Error('Unknown sites action: ' + d.action);
  }
  const p = PropertiesService.getScriptProperties();
  p.setProperty('SITES_LIST', JSON.stringify({ custom: s.custom, hidden: s.hidden }));
  p.setProperty('SITES_CHECKED', JSON.stringify(s.checked));
}

/* ---------- web app (the dashboard talks to this) ---------- */
function doGet(e) {
  const p = (e && e.parameter) || {};
  let out;
  try {
    if (p.payload) {
      const lock = LockService.getScriptLock();
      lock.waitLock(20000);
      try { write_(JSON.parse(p.payload)); } finally { lock.releaseLock(); }
    }
    out = state_();
  } catch (err) {
    out = { error: String(err) };
  }
  const json = JSON.stringify(out);
  if (p.callback && /^[\w$.]+$/.test(p.callback)) {
    return ContentService.createTextOutput(p.callback + '(' + json + ');')
      .setMimeType(ContentService.MimeType.JAVASCRIPT);
  }
  return ContentService.createTextOutput(json).setMimeType(ContentService.MimeType.JSON);
}

function write_(d) {
  if (d.kind === 'sites') return writeSites_(d);
  if (d.kind === 'settings') return writeSettings_(d);
  const kind = d.kind, cfg = CFG[kind], sh = sheet_(kind);
  if (!cfg) throw new Error('Unknown kind: ' + kind);

  if (kind === 'todo' && d.action === 'todoMove') {              // carry unfinished tasks to another day
    const vals = sh.getDataRange().getValues(), dI = cfg.head.indexOf('date') + 1, pI = cfg.head.indexOf('postponed');
    for (let r = 1; r < vals.length; r++) {
      if (!d.ids.includes(String(vals[r][0]))) continue;
      sh.getRange(r + 1, dI).setValue(d.to);
      sh.getRange(r + 1, pI + 1).setValue(String((parseInt(vals[r][pI], 10) || 0) + 1));
    }
    return;
  }
  if (kind === 'todo' && d.action === 'todoClear') {             // clear ticks / delete unfinished for one day
    const vals = sh.getDataRange().getValues(), dI = cfg.head.indexOf('date'), doneI = cfg.head.indexOf('done'), atI = cfg.head.indexOf('doneAt');
    for (let r = vals.length - 1; r >= 1; r--) {
      if (String(vals[r][dI]) !== d.date) continue;
      const done = String(vals[r][doneI]) === '1';
      if (d.mode === 'ticks' && done) { sh.getRange(r + 1, doneI + 1).setValue(''); sh.getRange(r + 1, atI + 1).setValue(''); }
      if (d.mode === 'unfinished' && !done) sh.deleteRow(r + 1);
    }
    return;
  }
  if (kind === 'review' && d.action === 'reviewSet') {           // one review per day: update or add
    const vals = sh.getDataRange().getValues(), dI = cfg.head.indexOf('date');
    let row = 0;
    for (let r = 1; r < vals.length; r++) if (String(vals[r][dI]) === d.date) { row = r + 1; break; }
    const rec = cfg.head.map(h => h === 'id' ? (row ? String(vals[row - 1][0]) : Utilities.getUuid()) : (d[h] === undefined ? '' : d[h]));
    if (row) sh.getRange(row, 1, 1, cfg.head.length).setValues([rec]); else sh.appendRow(rec);
    return;
  }

  if (d.action === 'add') {
    const rec = Object.assign({}, d, { id: Utilities.getUuid() });
    if (kind === 'app') fixEvents_(rec); else if (kind === 'event') fixConfEvents_(rec); else if (kind === 'prof') fixProfEvent_(rec);
    sh.appendRow(cfg.head.map(h => rec[h] === undefined ? '' : rec[h]));
    return;
  }

  const ids = sh.getRange(2, 1, Math.max(sh.getLastRow() - 1, 1), 1).getValues().map(r => String(r[0]));
  const i = ids.indexOf(d.id);
  if (i < 0) return;
  const row = i + 2;

  if (d.action === 'logAdd' || d.action === 'logDel') {          // professor conversation log
    let log = [];
    try { log = JSON.parse(obj_(kind, sh, row).log || '[]'); } catch (e) { log = []; }
    if (d.action === 'logAdd') log.push({ d: String(d.entry.d), t: String(d.entry.t).slice(0, 300) });
    else log.splice(d.i, 1);
    sh.getRange(row, cfg.head.indexOf('log') + 1).setValue(JSON.stringify(log));
    return;
  }

  if (d.action === 'delete') {
    const r = obj_(kind, sh, row);
    [r.eventId, r.lorEventId, r.interviewEventId, r.followEventId, r.startEventId, r.regEventId, r.absEventId].forEach(id => killEvent_(id));
    sh.deleteRow(row);
  } else if (d.action === 'update') {
    const rec = obj_(kind, sh, row);
    const before = Object.assign({}, rec);
    cfg.head.forEach(h => {
      if (!['id', 'eventId', 'lorEventId', 'interviewEventId', 'followEventId', 'startEventId', 'regEventId', 'absEventId'].includes(h) && d[h] !== undefined) rec[h] = d[h];
    });
    if (kind === 'app' && EVENT_FIELDS.some(k => before[k] !== rec[k])) fixEvents_(rec);
    if (kind === 'prof' && PROF_EVENT_FIELDS.some(k => before[k] !== rec[k])) fixProfEvent_(rec);
    if (kind === 'event' && CONF_EVENT_FIELDS.some(k => before[k] !== rec[k])) fixConfEvents_(rec);
    sh.getRange(row, 1, 1, cfg.head.length)
      .setValues([cfg.head.map(h => rec[h] === undefined ? '' : rec[h])]);
  }
}

/* ---------- calendar ---------- */
function fixEvents_(r) {
  killEvent_(r.eventId); killEvent_(r.lorEventId); killEvent_(r.interviewEventId);
  r.eventId = ''; r.lorEventId = ''; r.interviewEventId = '';
  const open = !CLOSED.includes(r.status) && !r.archived;
  if (open && r.deadline)
    r.eventId = makeEvent_('DEADLINE: ' + r.title + ' (' + r.institution + ')', r.deadline, r);
  if (open && r.lorStatus === 'Pending' && r.lorDeadline)
    r.lorEventId = makeEvent_('LoR DUE: ' + r.title + ' (' + r.institution + ')', r.lorDeadline, r);
  if (!r.archived && r.status !== 'Skipped' && r.status !== 'Rejected' && r.interview)
    r.interviewEventId = makeEvent_('INTERVIEW: ' + r.title + ' (' + r.institution + ')', r.interview, r);
}

// Follow-up reminder: FOLLOW_UP_DAYS after your last contact (only while waiting for a reply).
function fixProfEvent_(r) {
  killEvent_(r.followEventId); r.followEventId = '';
  if (r.archived || (r.status !== 'Contacted' && r.status !== 'Reminded')) return;
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(r.reminder2 || r.reminder1 || r.contactDate || '');
  if (!m) return;
  const due = new Date(+m[1], m[2] - 1, +m[3] + FOLLOW_UP_DAYS);
  const today = new Date(); today.setHours(0, 0, 0, 0);
  if (due < today) return;
  r.followEventId = makeEvent_('FOLLOW UP: ' + r.name + ' (' + r.institution + ')',
    Utilities.formatDate(due, Session.getScriptTimeZone(), 'yyyy-MM-dd'),
    { url: r.url, topic: r.area, email: r.email1 }, [1440 - 540]);   // email 9 AM the day before
}

// Conference / workshop events: the event itself plus registration and abstract deadlines.
function fixConfEvents_(r) {
  [r.startEventId, r.regEventId, r.absEventId].forEach(id => killEvent_(id));
  r.startEventId = ''; r.regEventId = ''; r.absEventId = '';
  if (r.archived || r.status === 'Not going') return;
  const where = [r.city, r.country].filter(Boolean).join(', ');
  const info = { url: r.url, topic: r.topic, contact: r.contact, email: r.email, notes: r.notes };
  const early = EV_EARLY.includes(r.status);
  if (r.status !== 'Attended' && notPast_(r.start))
    r.startEventId = makeEvent_('EVENT: ' + r.name + (where ? ' (' + where + ')' : ''), r.start, info, null, r.end);
  if (early && notPast_(r.regDeadline))
    r.regEventId = makeEvent_('REGISTRATION DEADLINE: ' + r.name, r.regDeadline, info);
  if (early && r.role !== 'Attending' && notPast_(r.abstractDeadline))
    r.absEventId = makeEvent_('ABSTRACT DEADLINE: ' + r.name, r.abstractDeadline, info);
}

function notPast_(s) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || '');
  if (!m) return false;
  const today = new Date(); today.setHours(0, 0, 0, 0);
  return new Date(+m[1], m[2] - 1, +m[3]) >= today;
}

function makeEvent_(title, date, r, mins, endDate) {
  try {
    const [y, m, day] = date.split('-').map(Number);
    const cal = CalendarApp.getDefaultCalendar(), start = new Date(y, m - 1, day);
    let end = null;                               // multi-day events: Calendar wants the day AFTER the last day
    if (endDate && endDate > date) { const [y2, m2, d2] = endDate.split('-').map(Number); end = new Date(y2, m2 - 1, d2 + 1); }
    const opts = {
      description: [r.url, r.otherLink && 'Ad: ' + r.otherLink, r.topic && 'Topic: ' + r.topic,
                    (r.contact || r.email) && 'Contact: ' + [r.contact, r.email].filter(Boolean).join(' '),
                    r.notes].filter(Boolean).join('\n')
    };
    const ev = end ? cal.createAllDayEvent(title, start, end, opts) : cal.createAllDayEvent(title, start, opts);
    ev.removeAllReminders();
    (mins || EMAIL_REMINDERS_MIN).forEach(min => ev.addEmailReminder(min));
    ev.addPopupReminder(1440 - 540);
    return ev.getId();
  } catch (err) { return ''; }
}

function killEvent_(id) {
  try { if (id) CalendarApp.getDefaultCalendar().getEventById(id).deleteEvent(); }
  catch (err) { /* already gone */ }
}

/* ---------- daily reminder email ---------- */
function dailyDigest() {
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const days = s => {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || '');
    return m ? Math.round((new Date(+m[1], m[2] - 1, +m[3]) - today) / 864e5) : null;
  };
  const lines = [];

  rows_('app').forEach(a => {
    if (a.archived) return;
    const iv = !['Skipped', 'Rejected'].includes(a.status) ? days(a.interview) : null;
    if (iv !== null && iv >= 0 && iv <= 3)
      lines.push('INTERVIEW in ' + iv + ' day(s): ' + a.title + ' (' + a.institution + ')');
    if (CLOSED.includes(a.status)) return;
    const d = days(a.deadline);
    if (d !== null && d >= 0 && d <= 3)
      lines.push('APPLICATION due in ' + d + ' day(s): ' + a.title + ' (' + a.institution + ') ' + (a.url || ''));
    const l = a.lorStatus === 'Pending' ? days(a.lorDeadline) : null;
    if (l !== null && l >= 0 && l <= 3)
      lines.push('LoR due in ' + l + ' day(s): ' + a.title + ' (' + a.institution + ')');
  });

  rows_('prof').forEach(p => {
    if (p.archived || p.status === 'Replied' || p.status === 'Not contacted') return;
    const who = p.name + ' (' + p.institution + ') ' + (p.email1 || '');
    if (p.status === 'Reminder needed') { lines.push('SEND A REMINDER to ' + who); return; }
    const last = p.reminder2 || p.reminder1 || p.contactDate;
    const since = last ? -days(last) : null;
    if (since !== null && since >= FOLLOW_UP_DAYS)
      lines.push('NO REPLY for ' + since + ' days from ' + who + '. Consider a follow-up.');
  });

  rows_('event').forEach(e => {
    if (e.archived || e.status === 'Not going' || e.status === 'Attended') return;
    const where = [e.city, e.country].filter(Boolean).join(', ');
    const s = days(e.start), early = EV_EARLY.includes(e.status);
    const rg = early ? days(e.regDeadline) : null, ab = early && e.role !== 'Attending' ? days(e.abstractDeadline) : null;
    if (s !== null && s >= 0 && s <= 3) lines.push('EVENT starts in ' + s + ' day(s): ' + e.name + (where ? ' (' + where + ')' : ''));
    if (rg !== null && rg >= 0 && rg <= 3) lines.push('REGISTRATION closes in ' + rg + ' day(s): ' + e.name);
    if (ab !== null && ab >= 0 && ab <= 3) lines.push('ABSTRACT deadline in ' + ab + ' day(s): ' + e.name);
  });

  if (lines.length) {
    MailApp.sendEmail(Session.getEffectiveUser().getEmail(),
      'Astro jobs: ' + lines.length + ' thing(s) need attention', lines.join('\n'));
  }
}

/* ---------- Monday summary email ---------- */
function weeklySummary() {
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const days = s => {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || '');
    return m ? Math.round((new Date(+m[1], m[2] - 1, +m[3]) - today) / 864e5) : null;
  };
  const apps = rows_('app').filter(a => !a.archived), profs = rows_('prof').filter(p => !p.archived);
  const within = (s, n) => { const d = days(s); return d !== null && d >= 0 && d <= n ? d : null; };
  const out = [];
  const section = (title, rows) => { out.push('', title + ' (' + rows.length + ')'); rows.length ? rows.forEach(r => out.push('  - ' + r)) : out.push('  none'); };

  section('DEADLINES IN THE NEXT 14 DAYS', apps.filter(a => !CLOSED.includes(a.status))
    .map(a => ({ a, d: within(a.deadline, 14) })).filter(x => x.d !== null).sort((x, y) => x.d - y.d)
    .map(x => x.a.title + ' (' + x.a.institution + '): ' + x.a.deadline + ', ' + x.d + ' day(s)' + (x.a.priority === 'High' ? ' [HIGH]' : '')));
  section('LoR DUE IN THE NEXT 14 DAYS', apps.filter(a => !CLOSED.includes(a.status) && a.lorStatus === 'Pending')
    .map(a => ({ a, d: within(a.lorDeadline, 14) })).filter(x => x.d !== null).sort((x, y) => x.d - y.d)
    .map(x => x.a.title + ' (' + x.a.institution + '): ' + x.a.lorDeadline));
  section('INTERVIEWS IN THE NEXT 14 DAYS', apps.filter(a => !['Skipped', 'Rejected'].includes(a.status))
    .map(a => ({ a, d: within(a.interview, 14) })).filter(x => x.d !== null).sort((x, y) => x.d - y.d)
    .map(x => x.a.title + ' (' + x.a.institution + '): ' + x.a.interview));
  section('WAITING FOR AN OUTCOME', apps.filter(a => ['Submitted', 'Interview', 'Waitlisted'].includes(a.status))
    .map(a => a.title + ' (' + a.institution + '): ' + a.status));
  section('OFFERS', apps.filter(a => a.status === 'Offer').map(a => a.title + ' (' + a.institution + ')'));
  section('PROFESSORS TO CHASE', profs.filter(p => {
    if (p.status === 'Reminder needed') return true;
    const last = p.reminder2 || p.reminder1 || p.contactDate, d = days(last);
    return (p.status === 'Contacted' || p.status === 'Reminded') && d !== null && -d >= FOLLOW_UP_DAYS;
  }).map(p => p.name + ' (' + p.institution + '): ' + p.status + ', ' + (p.email1 || 'no email saved')));

  const evs = rows_('event').filter(e => !e.archived && e.status !== 'Not going' && e.status !== 'Attended');
  section('EVENTS IN THE NEXT 30 DAYS', evs.map(e => ({ e, d: within(e.start, 30) })).filter(x => x.d !== null).sort((x, y) => x.d - y.d)
    .map(x => x.e.name + ' (' + [x.e.city, x.e.country].filter(Boolean).join(', ') + '): ' + x.e.start + ', ' + x.e.status));
  section('EVENT DEADLINES IN THE NEXT 14 DAYS', evs.filter(e => EV_EARLY.includes(e.status)).flatMap(e => [
      ['Registration', e.regDeadline], ...(e.role !== 'Attending' ? [['Abstract', e.abstractDeadline]] : [])
    ].filter(x => within(x[1], 14) !== null).map(x => x[0] + ' deadline: ' + e.name + ', ' + x[1])));

  const count = st => apps.filter(a => a.status === st).length;
  out.unshift('Your week ahead',
    'Preparing: ' + count('Preparing') + ' | Submitted: ' + count('Submitted') + ' | Interviews: ' + count('Interview') +
    ' | Offers: ' + count('Offer') + ' | Waitlisted: ' + count('Waitlisted') + ' | Rejected: ' + count('Rejected'));
  MailApp.sendEmail(Session.getEffectiveUser().getEmail(), 'Astro jobs: your week ahead', out.join('\n'));
}

/* ---------- morning to-do email (about 5 AM) ---------- */
function morningTodo() {
  const tz = Session.getScriptTimeZone(), fmt = d => Utilities.formatDate(d, tz, 'yyyy-MM-dd');
  const today = fmt(new Date()), yesterday = fmt(new Date(Date.now() - 864e5));
  const all = rowsSince_('todo', 3), mine = all.filter(t => t.date === today), prev = all.filter(t => t.date === yesterday);
  const lines = ['Good morning! Your plan for ' + Utilities.formatDate(new Date(), tz, 'EEEE d MMMM') + ':', ''];
  if (!mine.length) lines.push("Nothing is planned yet. Open your dashboard, go to To-do, and add today's tasks.");
  mine.forEach(t => lines.push((String(t.done) === '1' ? '[x] ' : '[ ] ') + '(' + t.category + ') ' + t.text +
    (Number(t.postponed) > 0 ? '   [postponed ' + t.postponed + 'x]' : '')));
  if (prev.length) {
    const d = prev.filter(t => String(t.done) === '1').length;
    lines.push('', 'Yesterday: ' + d + ' of ' + prev.length + ' done (' + Math.round(d * 100 / prev.length) + '%).');
  }
  MailApp.sendEmail(Session.getEffectiveUser().getEmail(), 'To-do for today: ' + mine.length + ' task(s)', lines.join('\n'));
}
