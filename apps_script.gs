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
                      'notes', 'status', 'lorStatus', 'lorDeadline', 'interview'];

// changing any of these on a professor re-creates the follow-up calendar event
const PROF_EVENT_FIELDS = ['name', 'institution', 'status', 'contactDate', 'reminder1', 'reminder2'];

const CFG = {
  app: {
    prop: 'APP_SHEET_ID', title: 'Astro - Applications', tab: 'Applications',
    head: ['id', 'title', 'institution', 'topic', 'deadline', 'url', 'contact', 'email',
           'otherLink', 'notes', 'status', 'lorStatus', 'lorDeadline', 'eventId', 'lorEventId',
           'priority', 'funding', 'interview', 'docs', 'interviewEventId']
  },
  prof: {
    prop: 'PROF_SHEET_ID', title: 'Astro - Professors', tab: 'Professors',
    head: ['id', 'name', 'institution', 'email1', 'email2', 'area', 'url',
           'status', 'contactDate', 'reminder1', 'reminder2', 'country', 'appId', 'followEventId']
  }
};

/* ---------- one-time setup ---------- */
function setup() {
  sheet_('app');
  sheet_('prof');
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'dailyDigest')
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('dailyDigest').timeBased().everyDays(1).atHour(DIGEST_HOUR).create();
  Logger.log('Applications sheet: ' + book_('app').getUrl());
  Logger.log('Professors sheet:   ' + book_('prof').getUrl());
  Logger.log('Daily reminder email scheduled for about ' + DIGEST_HOUR + ':00.');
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
  const sh = book_(kind).getSheets()[0];
  if (sh.getName() !== cfg.tab) sh.setName(cfg.tab);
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

function obj_(kind, sh, row) {
  const head = CFG[kind].head;
  const v = sh.getRange(row, 1, 1, head.length).getValues()[0];
  return Object.fromEntries(head.map((h, i) => [h, String(v[i])]));
}

function state_() {
  return {
    applications: rows_('app'),
    professors: rows_('prof'),
    urls: { applications: book_('app').getUrl(), professors: book_('prof').getUrl() },
    sites: sites_(),
    settings: settings_(),
    schema: { app: CFG.app.head, prof: CFG.prof.head }   // lets the dashboard detect an outdated script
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

  if (d.action === 'add') {
    const rec = Object.assign({}, d, { id: Utilities.getUuid() });
    if (kind === 'app') fixEvents_(rec); else fixProfEvent_(rec);
    sh.appendRow(cfg.head.map(h => rec[h] === undefined ? '' : rec[h]));
    return;
  }

  const ids = sh.getRange(2, 1, Math.max(sh.getLastRow() - 1, 1), 1).getValues().map(r => String(r[0]));
  const i = ids.indexOf(d.id);
  if (i < 0) return;
  const row = i + 2;

  if (d.action === 'delete') {
    const r = obj_(kind, sh, row);
    [r.eventId, r.lorEventId, r.interviewEventId, r.followEventId].forEach(id => killEvent_(id));
    sh.deleteRow(row);
  } else if (d.action === 'update') {
    const rec = obj_(kind, sh, row);
    const before = Object.assign({}, rec);
    cfg.head.forEach(h => {
      if (!['id', 'eventId', 'lorEventId', 'interviewEventId', 'followEventId'].includes(h) && d[h] !== undefined) rec[h] = d[h];
    });
    if (kind === 'app' && EVENT_FIELDS.some(k => before[k] !== rec[k])) fixEvents_(rec);
    if (kind === 'prof' && PROF_EVENT_FIELDS.some(k => before[k] !== rec[k])) fixProfEvent_(rec);
    sh.getRange(row, 1, 1, cfg.head.length)
      .setValues([cfg.head.map(h => rec[h] === undefined ? '' : rec[h])]);
  }
}

/* ---------- calendar ---------- */
function fixEvents_(r) {
  killEvent_(r.eventId); killEvent_(r.lorEventId); killEvent_(r.interviewEventId);
  r.eventId = ''; r.lorEventId = ''; r.interviewEventId = '';
  const open = r.status !== 'Submitted' && r.status !== 'Skipped';
  if (open && r.deadline)
    r.eventId = makeEvent_('DEADLINE: ' + r.title + ' (' + r.institution + ')', r.deadline, r);
  if (open && r.lorStatus === 'Pending' && r.lorDeadline)
    r.lorEventId = makeEvent_('LoR DUE: ' + r.title + ' (' + r.institution + ')', r.lorDeadline, r);
  if (r.status !== 'Skipped' && r.interview)
    r.interviewEventId = makeEvent_('INTERVIEW: ' + r.title + ' (' + r.institution + ')', r.interview, r);
}

// Follow-up reminder: FOLLOW_UP_DAYS after your last contact (only while waiting for a reply).
function fixProfEvent_(r) {
  killEvent_(r.followEventId); r.followEventId = '';
  if (r.status !== 'Contacted' && r.status !== 'Reminded') return;
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(r.reminder2 || r.reminder1 || r.contactDate || '');
  if (!m) return;
  const due = new Date(+m[1], m[2] - 1, +m[3] + FOLLOW_UP_DAYS);
  const today = new Date(); today.setHours(0, 0, 0, 0);
  if (due < today) return;
  r.followEventId = makeEvent_('FOLLOW UP: ' + r.name + ' (' + r.institution + ')',
    Utilities.formatDate(due, Session.getScriptTimeZone(), 'yyyy-MM-dd'),
    { url: r.url, topic: r.area, email: r.email1 }, [1440 - 540]);   // email 9 AM the day before
}

function makeEvent_(title, date, r, mins) {
  try {
    const [y, m, day] = date.split('-').map(Number);
    const ev = CalendarApp.getDefaultCalendar().createAllDayEvent(title, new Date(y, m - 1, day), {
      description: [r.url, r.otherLink && 'Ad: ' + r.otherLink, r.topic && 'Topic: ' + r.topic,
                    (r.contact || r.email) && 'Contact: ' + [r.contact, r.email].filter(Boolean).join(' '),
                    r.notes].filter(Boolean).join('\n')
    });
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
    const iv = a.status !== 'Skipped' ? days(a.interview) : null;
    if (iv !== null && iv >= 0 && iv <= 3)
      lines.push('INTERVIEW in ' + iv + ' day(s): ' + a.title + ' (' + a.institution + ')');
    if (a.status === 'Submitted' || a.status === 'Skipped') return;
    const d = days(a.deadline);
    if (d !== null && d >= 0 && d <= 3)
      lines.push('APPLICATION due in ' + d + ' day(s): ' + a.title + ' (' + a.institution + ') ' + (a.url || ''));
    const l = a.lorStatus === 'Pending' ? days(a.lorDeadline) : null;
    if (l !== null && l >= 0 && l <= 3)
      lines.push('LoR due in ' + l + ' day(s): ' + a.title + ' (' + a.institution + ')');
  });

  rows_('prof').forEach(p => {
    if (p.status === 'Replied' || p.status === 'Not contacted') return;
    const who = p.name + ' (' + p.institution + ') ' + (p.email1 || '');
    if (p.status === 'Reminder needed') { lines.push('SEND A REMINDER to ' + who); return; }
    const last = p.reminder2 || p.reminder1 || p.contactDate;
    const since = last ? -days(last) : null;
    if (since !== null && since >= FOLLOW_UP_DAYS)
      lines.push('NO REPLY for ' + since + ' days from ' + who + '. Consider a follow-up.');
  });

  if (lines.length) {
    MailApp.sendEmail(Session.getEffectiveUser().getEmail(),
      'Astro jobs: ' + lines.length + ' thing(s) need attention', lines.join('\n'));
  }
}
