"""
Astro Jobs Launcher
-------------------
Builds a tile dashboard of all your job-hunting sites.

Terminal :  python astro_jobs.py        (starts a small local server; Ctrl+C stops it)
            python astro_jobs.py --static  (only writes astro_jobs.html, e.g. for GitHub)
Jupyter  :  %run astro_jobs.py      (or paste into a cell and run)

Click a tile -> opens that site in a new tab.
Use "+ Add site" on the page to add a site (pick a group, or choose
"Other" to create a new one). Hover a tile and click x to remove it.
The pencil icon on a tile edits it: paste your filtered URL there so filters
are never lost.
The "Applications" tab tracks positions and syncs to Google Sheets + Calendar
(see apps_script.gs). The "Professors" tab tracks who you have contacted.
The ✓ on a tile marks it checked today.
The SITES list below is just the starting list.
"""

import base64
import json
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

# ----------------------------------------------------------------------------
# 1. YOUR SITES  (category, name, url)
# ----------------------------------------------------------------------------
SITES = [
    # --- Astronomy job boards ---
    ("Astronomy boards", "AAS Job Register", "https://jobregister.aas.org/"),
    ("Astronomy boards", "AAS: PhD / graduate only", "https://aas.org/jobregister?f%5B0%5D=category%3A512"),
    ("Astronomy boards", "INSPIRE-HEP Jobs", "https://inspirehep.net/jobs?sort=mostrecent&size=25&page=1&status=open&q="),
    ("Astronomy boards", "European Astronomical Society", "https://eas.unige.ch/jobs.jsp"),
    ("Astronomy boards", "CosmoCoffee Jobs", "https://cosmocoffee.info/viewforum.php?f=8"),
    ("Astronomy boards", "Royal Astronomical Society", "https://ras.ac.uk/membership/RAS-job-list"),
    ("Astronomy boards", "Astronomische Gesellschaft", "https://www.astronomische-gesellschaft.de/en/activities/jobregister"),
    ("Astronomy boards", "Astronomical Society of India", "https://www.astron-soc.in/list-of-jobs"),

    # --- General academic boards ---
    ("General academic", "AcademicJobsOnline", "https://academicjobsonline.org/"),
    ("General academic", "MyScience Jobs", "https://www.myscience.org/jobs?ctrl=1&d%5B%5D=Astronomy-Space%2BScience&r=&t=Junior+Researcher&p=&q="),
    ("General academic", "EURAXESS", "https://euraxess.ec.europa.eu/jobs/search"),
    ("General academic", "jobs.ac.uk", "https://www.jobs.ac.uk/"),
    ("General academic", "Nature Careers", "https://www.nature.com/naturecareers"),
    ("General academic", "Science Careers", "https://jobs.sciencecareers.org/"),
    ("General academic", "Times Higher Education", "https://www.timeshighereducation.com/unijobs/"),
    ("General academic", "Academic Positions", "https://academicpositions.com/"),
    ("General academic", "Academics", "https://www.academics.com/"),

    # --- PhD ---
    ("PhD positions", "FindAPhD: Astrophysics", "https://www.findaphd.com/phds/astrophysics/"),
    ("PhD positions", "FindAPhD: Astronomy", "https://www.findaphd.com/phds/astronomy/"),

    # --- EU funding programmes ---
    ("EU funding", "MSCA Doctoral Networks", "https://marie-sklodowska-curie-actions.ec.europa.eu/actions/doctoral-networks"),
    ("EU funding", "CORDIS", "https://cordis.europa.eu/"),
    ("EU funding", "Marie Skłodowska-Curie Actions", "https://marie-sklodowska-curie-actions.ec.europa.eu/"),
    ("EU funding", "European Research Council", "https://erc.europa.eu/"),
]

OUTPUT_FILE = Path("astro_jobs.html")

# Logo (also saved as logo.svg next to this script). Edit the colours here if you like.
LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="Astro Jobs logo">
  <defs>
    <linearGradient id="astroG" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#3a55e6"/>
      <stop offset="1" stop-color="#0b1020"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="14" fill="url(#astroG)"/>
  <ellipse cx="32" cy="32" rx="24" ry="9" transform="rotate(-25 32 32)" fill="none" stroke="#8fa2ff" stroke-width="2.5" opacity=".9"/>
  <path d="M32 11 L36.5 27.5 L53 32 L36.5 36.5 L32 53 L27.5 36.5 L11 32 L27.5 27.5 Z" fill="#ffd36b"/>
  <circle cx="49" cy="19" r="3.6" fill="#ffffff"/>
</svg>"""

# ----------------------------------------------------------------------------
# 2. HTML TEMPLATE
# ----------------------------------------------------------------------------
TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Astro Jobs</title>
<link rel="icon" type="image/svg+xml" href="__FAVICON__">
<style>
  :root {
    --bg: #f3f5f9; --panel: #ffffff; --ink: #14213d; --muted: #5b6785;
    --line: #d9deea; --accent: #2f4cdd; --accent-soft: #e6eaff; --danger: #c0392b;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #0b1020; --panel: #141b33; --ink: #e8ecf8; --muted: #93a0c4;
      --line: #252f52; --accent: #8fa2ff; --accent-soft: #1d2650; --danger: #ff7b6b;
    }
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 28px 22px 60px; background: var(--bg); color: var(--ink);
    font-family: "Segoe UI", system-ui, -apple-system, Roboto, sans-serif;
  }
  .wrap { max-width: 1100px; margin: 0 auto; }
  .brand { display: flex; align-items: center; gap: 12px; }
  .brand svg { width: 46px; height: 46px; flex: none; }
  header { display: flex; flex-wrap: wrap; gap: 14px; align-items: end;
           justify-content: space-between; margin-bottom: 8px; }
  h1 { margin: 0; font-size: 1.7rem; letter-spacing: -0.02em; }
  .sub { color: var(--muted); font-size: .92rem; margin-top: 4px; }
  .tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  input, select {
    font: inherit; font-size: .95rem; padding: 10px 12px; width: 100%;
    border: 1px solid var(--line); border-radius: 10px;
    background: var(--panel); color: var(--ink);
  }
  input[type=search] { width: 220px; }
  input:focus-visible, select:focus-visible, a.tile:focus-visible, button:focus-visible {
    outline: 3px solid var(--accent); outline-offset: 2px;
  }
  button {
    font: inherit; font-size: .85rem; padding: 8px 13px; cursor: pointer;
    border: 1px solid var(--line); border-radius: 8px;
    background: var(--panel); color: var(--ink);
  }
  button:hover { background: var(--accent-soft); }
  button.primary { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }
  @media (prefers-color-scheme: dark) { button.primary { color: #0b1020; } }
  button.primary:hover { filter: brightness(1.08); background: var(--accent); }
  button.small { padding: 6px 12px; font-size: .82rem; }
  section { margin-top: 30px; }
  .sec-head { display: flex; align-items: center; justify-content: space-between;
              border-bottom: 1px solid var(--line); padding-bottom: 8px; margin-bottom: 14px; }
  h2 { margin: 0; font-size: 1.05rem; font-weight: 600; }
  h2 small { color: var(--muted); font-weight: 400; margin-left: 6px; }
  .grid { display: grid; gap: 12px;
          grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); }
  .cell { position: relative; }
  a.tile {
    display: flex; flex-direction: column; align-items: center; gap: 10px; height: 100%;
    padding: 18px 12px 14px; text-align: center; text-decoration: none;
    color: var(--ink); background: var(--panel);
    border: 1px solid var(--line); border-radius: 14px;
    transition: border-color .15s, transform .15s;
  }
  a.tile:hover { border-color: var(--accent); transform: translateY(-2px); }
  button.rm {
    position: absolute; top: 6px; right: 6px; width: 26px; height: 26px; padding: 0;
    border-radius: 50%; line-height: 1; font-size: 1rem; color: var(--muted);
    opacity: 0; transition: opacity .12s;
  }
  .cell:hover button.rm, .cell:focus-within button.rm { opacity: 1; }
  button.rm:hover { color: #fff; background: var(--danger); border-color: var(--danger); }
  @media (hover: none) { button.rm { opacity: .7; } }
  .ico { width: 48px; height: 48px; border-radius: 12px; display: grid;
         place-items: center; font-weight: 700; font-size: 1.2rem; color: #fff; overflow: hidden; }
  .ico img { width: 30px; height: 30px; }
  .ico.has-img { background: var(--accent-soft) !important; }
  .name { font-size: .92rem; font-weight: 600; line-height: 1.25; }
  .host { font-size: .74rem; color: var(--muted); word-break: break-all; }
  .empty { color: var(--muted); margin-top: 40px; text-align: center; display: none; }

  dialog { border: 1px solid var(--line); border-radius: 16px; padding: 22px;
           width: min(440px, 92vw); background: var(--panel); color: var(--ink); }
  dialog::backdrop { background: rgba(5, 10, 30, .55); }
  dialog h3 { margin: 0 0 14px; font-size: 1.15rem; }
  label { display: block; font-size: .85rem; font-weight: 600; margin: 12px 0 5px; }
  .actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 20px; }
  .err { color: var(--danger); font-size: .85rem; margin-top: 10px; min-height: 1em; }
  .note { color: var(--muted); font-size: .8rem; margin-top: 36px; text-align: center; }
  select.filter { width: auto; min-width: 160px; max-width: 100%; padding: 8px 12px; font-size: .88rem; }
  button.ck { position: absolute; top: 6px; left: 6px; width: 26px; height: 26px; padding: 0;
              border-radius: 50%; line-height: 1; font-size: .85rem; color: var(--muted); }
  button.ck[aria-pressed=true] { background: #2a7f4f; border-color: #2a7f4f; color: #fff; }
  .cell.checked a.tile { opacity: .5; }
  button.toggle[aria-pressed=true] { background: var(--accent-soft); border-color: var(--accent); }
  button.rm.ed { right: 38px; }
  button.rm.ed:hover { background: var(--accent); border-color: var(--accent); color: #fff; }
  .tabs { display: flex; gap: 6px; margin-top: 18px; border-bottom: 1px solid var(--line); }
  .tabs button { border: 0; border-radius: 8px 8px 0 0; padding: 10px 18px; font-size: .95rem;
                 font-weight: 600; background: transparent; color: var(--muted); }
  .tabs button[aria-selected=true] { color: var(--accent); box-shadow: inset 0 -3px var(--accent); }
  textarea { font: inherit; font-size: .95rem; padding: 10px 12px; width: 100%; min-height: 64px;
             border: 1px solid var(--line); border-radius: 10px; background: var(--panel); color: var(--ink); }
  .card { background: var(--panel); border: 1px solid var(--line); border-radius: 14px;
          padding: 14px 16px; margin-bottom: 10px; display: grid; gap: 6px; }
  .card.done { opacity: .6; }
  .card h3 { margin: 0; font-size: 1.02rem; }
  .card h3 a { color: var(--ink); text-decoration: none; }
  .card h3 a:hover { color: var(--accent); text-decoration: underline; }
  .row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
  .meta { color: var(--muted); font-size: .86rem; }
  .meta a { color: var(--accent); }
  .badge { font-size: .78rem; font-weight: 700; padding: 2px 10px; border-radius: 99px;
           background: var(--accent-soft); color: var(--accent); }
  .badge.soon { background: var(--danger); color: #fff; }
  select.st { width: auto; padding: 6px 10px; font-size: .85rem; }
  .spacer { flex: 1; }
  .help { font-size: .82rem; color: var(--muted); line-height: 1.5; margin-top: 10px; }
  @media (prefers-reduced-motion: reduce) { a.tile, button.rm { transition: none; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">
      __LOGO__
      <div>
        <h1>Astro Jobs</h1>
        <div class="sub" id="count"></div>
      </div>
    </div>
    <div class="tools" id="siteTools">
      <input type="search" id="q" placeholder="Filter sites…" aria-label="Filter sites">
      <select class="filter" id="groupFilter" aria-label="Show one section"></select>
      <button class="toggle" id="hideBtn" aria-pressed="false" title="Hide sites you have already checked today">Hide checked</button>
      <button class="primary" id="addBtn">+ Add site</button>
    </div>
  </header>
  <nav class="tabs" role="tablist">
    <button role="tab" id="t-sites" aria-selected="true">Sites</button>
    <button role="tab" id="t-apps" aria-selected="false">Applications</button>
    <button role="tab" id="t-profs" aria-selected="false">Professors</button>
  </nav>
  <div id="tab-sites">
  <main id="root"></main>
  <p class="empty" id="empty">No site matches that filter.</p>
  <div class="tools" style="justify-content:center; margin-top:36px">
    <button class="small" id="exportBtn">Export list</button>
    <button class="small" id="importBtn">Import list</button>
    <button class="small" id="clearChecks">Clear today’s checks</button>
    <button class="small" id="resetBtn">Restore original list</button>
    <input type="file" id="importFile" accept=".json" hidden>
  </div>
  <p class="note">Your changes are saved in this browser. Use Export list to keep a backup file.</p>
  </div>

  <div id="tab-apps" hidden>
    <div class="row" style="margin:18px 0">
      <button class="primary" id="appAdd">+ Save a position</button>
      <button class="small" id="appConn">Google connection</button>
      <select class="filter" id="appFilter" aria-label="Filter by status"></select>
      <a class="meta" id="lnkApps" target="_blank" rel="noopener" hidden>Open Google Sheet ↗</a>
      <span class="meta connLabel"></span>
    </div>
    <div id="appList"></div>
  </div>

  <div id="tab-profs" hidden>
    <div class="row" style="margin:18px 0">
      <button class="primary" id="profAdd">+ Add professor</button>
      <button class="small" id="profConn">Google connection</button>
      <select class="filter" id="profCountry" aria-label="Filter by country"></select>
      <select class="filter" id="profInst" aria-label="Filter by university"></select>
      <a class="meta" id="lnkProfs" target="_blank" rel="noopener" hidden>Open Google Sheet ↗</a>
      <span class="meta connLabel"></span>
    </div>
    <div id="profList"></div>
  </div>
</div>

<dialog id="dlg" aria-labelledby="dlgTitle">
  <h3 id="dlgTitle">Add a site</h3>
  <div>
    <label for="fGroup">Group</label>
    <select id="fGroup"></select>
    <div id="newGroupBox" hidden>
      <label for="fNewGroup">New group name</label>
      <input id="fNewGroup" type="text" placeholder="e.g. Postdocs in Germany" maxlength="60">
    </div>
    <label for="fName">Name</label>
    <input id="fName" type="text" placeholder="e.g. MPIA Jobs" maxlength="80">
    <label for="fUrl">URL</label>
    <input id="fUrl" type="text" placeholder="https://example.org/jobs" inputmode="url">
    <div class="err" id="err" role="alert"></div>
  </div>
  <div class="actions">
    <button id="cancelBtn">Cancel</button>
    <button class="primary" id="saveBtn">Add site</button>
  </div>
</dialog>

<dialog id="appDlg" aria-labelledby="appTitle">
  <h3 id="appTitle">Save a position</h3>
  <div>
    <label for="aTitle">Position title</label><input id="aTitle" type="text" maxlength="150">
    <label for="aInst">University / institution</label><input id="aInst" type="text" maxlength="120">
    <label for="aTopic">Topic</label><input id="aTopic" type="text" maxlength="200">
    <label for="aDead">Deadline</label><input id="aDead" type="date">
    <label for="aLor">Letter of recommendation (LoR)</label>
    <select id="aLor"><option>Not required</option><option>Pending</option><option>Submitted</option></select>
    <div id="lorDateBox" hidden><label for="aLorDate">LoR deadline</label><input id="aLorDate" type="date"></div>
    <label for="aUrl">Position URL</label><input id="aUrl" type="text" inputmode="url" placeholder="https://…">
    <label for="aLink">Other link, e.g. the job ad (optional)</label><input id="aLink" type="text" inputmode="url" placeholder="https://…">
    <label for="aContact">Contact name (optional)</label><input id="aContact" type="text" maxlength="100">
    <label for="aEmail">Contact email (optional)</label><input id="aEmail" type="text" inputmode="email" maxlength="120">
    <label for="aNotes">Notes</label><textarea id="aNotes" maxlength="500"></textarea>
    <div class="err" id="aErr" role="alert"></div>
  </div>
  <div class="actions"><button id="aCancel">Cancel</button><button class="primary" id="aSave">Save</button></div>
</dialog>

<dialog id="profDlg" aria-labelledby="profTitle">
  <h3 id="profTitle">Add a professor</h3>
  <div>
    <label for="pName">Name</label><input id="pName" type="text" maxlength="100">
    <label for="pInst">Institution</label><input id="pInst" type="text" maxlength="120">
    <label for="pCountry">Country</label><select id="pCountry"></select>
    <div id="pNewCountryBox" hidden>
      <label for="pNewCountry">New country name</label>
      <input id="pNewCountry" type="text" maxlength="60" list="countryList" placeholder="e.g. UK">
      <datalist id="countryList"></datalist>
    </div>
    <label for="pEmail1">Email 1</label><input id="pEmail1" type="text" inputmode="email" maxlength="120">
    <label for="pEmail2">Email 2 (optional)</label><input id="pEmail2" type="text" inputmode="email" maxlength="120">
    <label for="pArea">Research area</label><input id="pArea" type="text" maxlength="150">
    <label for="pUrl">URL (profile / group page)</label><input id="pUrl" type="text" inputmode="url" placeholder="https://…">
    <label for="pStatus">Status</label>
    <select id="pStatus"><option>Not contacted</option><option>Contacted</option><option>Replied</option><option>Reminder needed</option><option>Reminded</option></select>
    <div id="pContactRow" hidden><label for="pContact">Date first contacted</label><input id="pContact" type="date"></div>
    <div id="pRemRows" hidden>
      <label for="pRem1">Reminder 1 date</label><input id="pRem1" type="date">
      <label for="pRem2">Reminder 2 date (if you reminded again)</label><input id="pRem2" type="date">
    </div>
    <div class="err" id="pErr" role="alert"></div>
  </div>
  <div class="actions"><button id="pCancel">Cancel</button><button class="primary" id="pSave">Save</button></div>
</dialog>

<dialog id="connDlg" aria-labelledby="connTitle">
  <h3 id="connTitle">Connect Google Sheets + Calendar</h3>
  <label for="gUrl">Web app URL (from Apps Script)</label>
  <input id="gUrl" type="text" placeholder="https://script.google.com/macros/s/…/exec">
  <p class="help">One-time setup: open <b>apps_script.gs</b> and follow the steps at its top (new project, run <b>setup</b>, deploy as web app). Then paste the address here and click Test.</p>
  <div class="err" id="gMsg" role="status"></div>
  <div class="actions">
    <button id="gTest">Test</button><button id="gOff">Disconnect</button>
    <button id="gCancel">Close</button><button class="primary" id="gSave">Connect</button>
  </div>
</dialog>

<script>
const DEFAULTS = __DATA__;
const COLORS = ["#2f4cdd","#0f8b8d","#b5475f","#7a4fc7","#c2761a","#2a7f4f","#a63d8e","#3b6ea5"];
const OTHER = "__other__";
const KEY = "astroJobsState.v1";

// ---------- state (saved in the browser) ----------
let state = { custom: [], hidden: [], checked: {} };
let hideChecked = false;
let groupFilter = "";
try {
  const raw = localStorage.getItem(KEY);
  if (raw) state = Object.assign(state, JSON.parse(raw));
} catch (e) {}
const today = () => new Date().toLocaleDateString("en-CA");
const isChecked = s => state.checked && state.checked[s.url] === today();
function toggleChecked(s) {
  if (!state.checked) state.checked = {};
  if (isChecked(s)) delete state.checked[s.url]; else state.checked[s.url] = today();
  save(); render();
  siteOp({ action: "siteCheck", url: s.url, on: isChecked(s), date: today() });
}
function save() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {} }

const hostOf = u => { try { return new URL(u).host.replace(/^www\./, ""); } catch (e) { return u; } };
function allSites() {
  return DEFAULTS.filter(s => !state.hidden.includes(s.url))
                 .concat(state.custom)
                 .map(s => Object.assign({ host: hostOf(s.url) }, s));
}
const colorFor = s => { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) >>> 0; return COLORS[h % COLORS.length]; };

// ---------- render ----------
const root = document.getElementById("root");
const q = document.getElementById("q");

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function render() {
  const sites = allSites();
  const term = q.value.trim().toLowerCase();
  root.innerHTML = "";
  let shown = 0;
  const cats = [...new Set(sites.map(s => s.cat))];
  groupFilter = fillSelect(document.getElementById("groupFilter"), "All sections (" + sites.length + ")",
    cats.map(c => [c, c + " (" + sites.filter(s => s.cat === c).length + ")"]), groupFilter);
  for (const cat of cats) {
    if (groupFilter && cat !== groupFilter) continue;
    const items = sites.filter(s => s.cat === cat && (s.name + " " + s.host).toLowerCase().includes(term) && !(hideChecked && isChecked(s)));
    if (!items.length) continue;
    shown += items.length;

    const sec = el("section");
    const head = el("div", "sec-head");
    const h2 = el("h2", "", cat);
    h2.appendChild(el("small", "", String(items.length)));
    head.appendChild(h2);
    const openAll = el("button", "small", "Open all");
    openAll.title = "Opens every site in this group in new tabs (allow pop-ups if asked)";
    openAll.onclick = () => items.forEach(s => window.open(s.url, "_blank", "noopener"));
    head.appendChild(openAll);
    sec.appendChild(head);

    const grid = el("div", "grid");
    for (const s of items) {
      const cell = el("div", "cell" + (isChecked(s) ? " checked" : ""));
      const a = el("a", "tile");
      a.href = s.url; a.target = "_blank"; a.rel = "noopener";
      const ico = el("div", "ico", s.name[0].toUpperCase());
      ico.style.background = colorFor(s.name);
      const img = new Image(); img.alt = "";
      img.onload = () => { ico.textContent = ""; ico.classList.add("has-img"); ico.appendChild(img); };
      img.src = "https://www.google.com/s2/favicons?domain=" + encodeURIComponent(s.host) + "&sz=64";
      a.append(ico, el("div", "name", s.name), el("div", "host", s.host));
      const rm = el("button", "rm", "×");
      rm.title = "Remove " + s.name;
      rm.setAttribute("aria-label", "Remove " + s.name);
      rm.onclick = () => removeSite(s);
      const ed = el("button", "rm ed", "✎");
      ed.title = "Edit " + s.name; ed.setAttribute("aria-label", "Edit " + s.name);
      ed.onclick = () => editSite(s);
      const ck = el("button", "ck", "✓");
      ck.setAttribute("aria-pressed", isChecked(s));
      ck.title = isChecked(s) ? "Checked today (click to undo)" : "Mark as checked today";
      ck.setAttribute("aria-label", (isChecked(s) ? "Unmark " : "Mark checked: ") + s.name);
      ck.onclick = () => toggleChecked(s);
      cell.append(a, ck, ed, rm);
      grid.appendChild(cell);
    }
    sec.appendChild(grid);
    root.appendChild(sec);
  }
  const emptyEl = document.getElementById("empty");
  emptyEl.style.display = shown ? "none" : "block";
  emptyEl.textContent = hideChecked && !term ? "All sites checked for today. Nice work!" : "No site matches that filter.";
  document.getElementById("count").textContent = sites.length + " sites · " + sites.filter(isChecked).length + " checked today";
}
q.addEventListener("input", render);
document.getElementById("groupFilter").onchange = e => { groupFilter = e.target.value; render(); };

// ---------- remove ----------
function removeSite(s) {
  if (!confirm('Remove "' + s.name + '" from your list?')) return;
  dropSite(s); save(); render();
}
function dropSite(s) {
  const i = state.custom.findIndex(c => c.url === s.url && c.name === s.name);
  if (i >= 0) state.custom.splice(i, 1);
  else if (!state.hidden.includes(s.url)) state.hidden.push(s.url);
  siteOp({ action: "siteDrop", url: s.url, name: s.name, custom: i >= 0 });
}

// ---------- add dialog ----------
const dlg = document.getElementById("dlg");
const fGroup = document.getElementById("fGroup");
const fNewGroup = document.getElementById("fNewGroup");
const newGroupBox = document.getElementById("newGroupBox");
const fName = document.getElementById("fName");
const fUrl = document.getElementById("fUrl");
const err = document.getElementById("err");

function fillGroups() {
  const cats = [...new Set(allSites().map(s => s.cat))];
  fGroup.innerHTML = "";
  for (const c of cats) { const o = el("option", "", c); o.value = c; fGroup.appendChild(o); }
  const o = el("option", "", "Other (type a new group)…"); o.value = OTHER; fGroup.appendChild(o);
  if (!cats.length) fGroup.value = OTHER;
  toggleOther();
}
function toggleOther() {
  const other = fGroup.value === OTHER;
  newGroupBox.hidden = !other;
  if (other) fNewGroup.focus();
}
fGroup.addEventListener("change", toggleOther);

let editing = null;
const dlgTitle = document.getElementById("dlgTitle"), saveBtn = document.getElementById("saveBtn");
document.getElementById("addBtn").onclick = () => {
  editing = null; dlgTitle.textContent = "Add a site"; saveBtn.textContent = "Add site";
  fName.value = ""; fUrl.value = ""; fNewGroup.value = ""; err.textContent = "";
  fillGroups(); dlg.showModal();
};
function editSite(s) {
  editing = s; dlgTitle.textContent = "Edit site"; saveBtn.textContent = "Save changes";
  fNewGroup.value = ""; err.textContent = "";
  fillGroups(); fGroup.value = s.cat; toggleOther();
  fName.value = s.name; fUrl.value = s.url; dlg.showModal();
}
document.getElementById("cancelBtn").onclick = () => dlg.close();

function saveSite() {
  const group = (fGroup.value === OTHER ? fNewGroup.value : fGroup.value).trim();
  const name = fName.value.trim();
  let url = fUrl.value.trim();
  if (!group) return err.textContent = "Type a group name.";
  if (!name) return err.textContent = "Enter a name for the site.";
  if (!url) return err.textContent = "Enter the site's URL.";
  if (!/^https?:\/\//i.test(url)) url = "https://" + url;
  try { new URL(url); } catch (e) { return err.textContent = "That URL doesn't look valid."; }
  if (allSites().some(s => s.url === url && !(editing && s.url === editing.url && s.name === editing.name)))
    return err.textContent = "This URL is already in your list.";
  if (editing) dropSite(editing);
  else { state.hidden = state.hidden.filter(u => u !== url); siteOp({ action: "siteUnhide", url }); }
  const site = { cat: group, name: name, url: url };
  state.custom.push(site); siteOp({ action: "siteAdd", site });
  save(); render(); dlg.close();
}
document.getElementById("saveBtn").onclick = saveSite;
dlg.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.tagName !== "SELECT") { e.preventDefault(); saveSite(); } });

document.getElementById("hideBtn").onclick = e => {
  hideChecked = !hideChecked; e.currentTarget.setAttribute("aria-pressed", hideChecked); render();
};
document.getElementById("clearChecks").onclick = () => { state.checked = {}; save(); render(); siteOp({ action: "siteClearChecks" }); };

// ---------- export / import / reset ----------
document.getElementById("exportBtn").onclick = () => {
  const blob = new Blob([JSON.stringify(allSites().map(({cat, name, url}) => ({cat, name, url})), null, 2)],
                        { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "astro_jobs_sites.json"; a.click();
  URL.revokeObjectURL(a.href);
};
const importFile = document.getElementById("importFile");
document.getElementById("importBtn").onclick = () => importFile.click();
importFile.onchange = async () => {
  try {
    const list = JSON.parse(await importFile.files[0].text());
    if (!Array.isArray(list)) throw 0;
    const clean = list.filter(s => s && s.cat && s.name && s.url)
                      .map(s => ({ cat: String(s.cat), name: String(s.name), url: String(s.url) }));
    // everything in the file becomes the list: hide all defaults, store the file's sites as custom
    state.hidden = DEFAULTS.map(d => d.url);
    state.custom = clean;
    save(); render();
    siteOp({ action: "siteSet", custom: state.custom, hidden: state.hidden, checked: state.checked || {} });
  } catch (e) { alert("Could not read that file. Use a file made with Export list."); }
  importFile.value = "";
};
document.getElementById("resetBtn").onclick = () => {
  if (!confirm("Restore the original list? Your added sites and removals will be cleared.")) return;
  state.custom = []; state.hidden = []; save(); render();
  siteOp({ action: "siteSet", custom: [], hidden: [], checked: state.checked || {} });
};


// ---------- helpers ----------
const af = id => document.getElementById(id);
const todayStr = () => new Date().toLocaleDateString("en-CA");
const daysLeft = d => { const [y, m, da] = d.split("-").map(Number), t = new Date(); t.setHours(0, 0, 0, 0); return Math.round((new Date(y, m - 1, da) - t) / 864e5); };
const dueText = n => n < 0 ? "Closed" : n === 0 ? "Due today" : n + (n === 1 ? " day left" : " days left");
const httpify = u => u && !/^https?:\/\//i.test(u) ? "https://" + u : u;
const okEmail = e => !e || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e);
const key = t => (t || "").toLowerCase().replace(/[^a-z0-9]/g, "");
function normUrl(u) {
  try {
    const x = new URL(u);
    [...x.searchParams.keys()].filter(k => /^(utm_|fbclid|gclid)/i.test(k)).forEach(k => x.searchParams.delete(k));
    return x.host.replace(/^www\./i, "").toLowerCase() + x.pathname.replace(/\/+$/, "").toLowerCase() + x.search;
  } catch (e) { return u.toLowerCase(); }
}
// Builds a dropdown from [value, label] pairs; keeps the current choice only if it still exists.
function fillSelect(sel, allLabel, options, current) {
  sel.innerHTML = "";
  const all = el("option", "", allLabel); all.value = ""; sel.appendChild(all);
  for (const [v, l] of options) { const o = el("option", "", l); o.value = v; sel.appendChild(o); }
  const ok = options.some(([v]) => v === current) ? current : "";
  sel.value = ok; return ok;
}
// Distinct values of a field with counts; "usa" / "USA " count as one.
function groups(list, field) {
  const m = new Map();
  for (const x of list) {
    const v = (x[field] || "").trim(); if (!v) continue;
    const k = key(v); if (!m.has(k)) m.set(k, { label: v, n: 0 }); m.get(k).n++;
  }
  return [...m.values()].sort((a, b) => a.label.localeCompare(b.label));
}
function selectOf(values, current, label, onchange, prefix) {
  const sel = el("select", "st"); sel.setAttribute("aria-label", label);
  for (const v of values) { const o = el("option", "", (prefix || "") + v); o.value = v; sel.appendChild(o); }
  sel.value = current; sel.onchange = () => onchange(sel.value); return sel;
}

// ---------- tabs ----------
const TABS = ["sites", "apps", "profs"];
function showTab(t) {
  for (const n of TABS) { af("tab-" + n).hidden = n !== t; af("t-" + n).setAttribute("aria-selected", n === t); }
  af("siteTools").hidden = t !== "sites";
}
TABS.forEach(n => af("t-" + n).onclick = () => showTab(n));

// ---------- storage + Google link ----------
const LS = { apps: "astroJobsApps.v1", profs: "astroJobsProfs.v1", url: "astroJobsGoogleUrl.v1" };
let apps = [], profs = [], gurl = "", sheetUrls = {};
try {
  apps = JSON.parse(localStorage.getItem(LS.apps) || "[]");
  profs = JSON.parse(localStorage.getItem(LS.profs) || "[]");
  gurl = localStorage.getItem(LS.url) || "";
} catch (e) {}
const persist = () => { try { localStorage.setItem(LS.apps, JSON.stringify(apps)); localStorage.setItem(LS.profs, JSON.stringify(profs)); } catch (e) {} };
function setConn(msg) {
  const txt = msg || (gurl ? "Synced with your Google Sheets and Calendar." : "Not connected to Google: data is saved only in this browser.");
  document.querySelectorAll(".connLabel").forEach(e => e.textContent = txt);
  for (const [id, k] of [["lnkApps", "applications"], ["lnkProfs", "professors"]]) {
    const a = af(id); a.hidden = !(gurl && sheetUrls[k]); if (sheetUrls[k]) a.href = sheetUrls[k];
  }
}
// Talks to the Google script with a <script> tag (JSONP): works from a local file or Jupyter, and Google's reply confirms every save.
function jsonp(url, params) {
  return new Promise((res, rej) => {
    const cb = "gcb" + Date.now() + Math.floor(Math.random() * 1e4), sc = document.createElement("script");
    const done = () => { clearTimeout(t); delete window[cb]; sc.remove(); };
    const t = setTimeout(() => { done(); rej(new Error("timeout")); }, 20000);
    window[cb] = d => { done(); res(d); };
    sc.onerror = () => { done(); rej(new Error("blocked")); };
    sc.src = url + "?" + new URLSearchParams(Object.assign({ callback: cb }, params));
    document.head.appendChild(sc);
  });
}
// Tries the script-tag route first; if the browser blocks it, falls back to a normal request.
async function call(url, params) {
  if (/^(127\.0\.0\.1|localhost)$/.test(location.hostname)) {   // served by astro_jobs.py: it talks to Google for us
    try { return await (await fetch("/gproxy?" + new URLSearchParams(Object.assign({ u: url }, params)))).json(); } catch (e) {}
  }
  try { return await jsonp(url, params); }
  catch (e) {
    if (e.message !== "blocked") throw e;
    try { return await (await fetch(url + "?" + new URLSearchParams(params))).json(); }
    catch (e2) { window.callLog = "page: " + location.protocol + "//" + (location.host || "local file") + "; script tag blocked; fetch: " + e2.message; throw new Error("blocked"); }
  }
}
function why(e) {
  const m = e.message;
  if (m === "timeout") return "Google gave no valid reply (check access is “Anyone”, the address ends in /exec, and the latest version is deployed). Your change is kept in this browser.";
  if (m === "blocked") return "Your browser blocked the request to Google (ad blocker or privacy extension, or the page is opened inside Jupyter). Your change is kept in this browser.";
  return "Google reported: " + m + ". Your change is kept in this browser.";
}
async function sync(payload) {
  if (!gurl) return false;
  try {
    const d = await call(gurl, payload ? { payload: JSON.stringify(payload) } : {});
    if (!d || d.error) throw new Error(d && d.error ? d.error : "bad reply");
    apps = d.applications; profs = d.professors; sheetUrls = d.urls || {};
    const needPush = adoptSites(d);
    persist(); setConn(); renderAll();
    if (!(d.schema && d.schema.prof && d.schema.prof.includes("country")))
      setConn("Your Google script is out of date, so countries cannot be saved yet. Open Apps Script, paste the latest apps_script.gs and deploy a New version.");
    if (needPush) {
      state.dirty = false; save();
      const full = { action: "siteSet", kind: "sites", custom: state.custom, hidden: state.hidden, checked: state.checked || {} };
      if (!(await sync(full))) { state.dirty = true; save(); }
    }
    return true;
  } catch (e) { setConn(why(e)); return false; }
}
// Site list + checked marks follow you across devices through the same Google script.
function adoptSites(d) {
  const sv = d.sites; if (!sv) return false;
  let push = !!state.dirty;
  if (!state.synced) {  // first contact from this browser: merge instead of overwriting
    const id = x => x.url + "|" + x.name, have = new Set(sv.custom.map(id));
    state.custom = sv.custom.concat(state.custom.filter(x => !have.has(id(x))));
    state.hidden = [...new Set(sv.hidden.concat(state.hidden))];
    state.checked = Object.assign({}, state.checked, sv.checked);
    state.synced = true; push = true;
  } else if (!push) { state.custom = sv.custom; state.hidden = sv.hidden; state.checked = sv.checked; }
  save(); render(); return push;
}
let siteChain = Promise.resolve();
function siteOp(payload) {
  if (!gurl) return;
  siteChain = siteChain.then(async () => {
    if (!(await sync(Object.assign({ kind: "sites" }, payload)))) { state.dirty = true; save(); }
  });
}
async function remote(payload, localFn) { if (await sync(payload)) return; localFn(); persist(); renderAll(); }
async function addItem(kind, rec) {
  if (await sync(Object.assign({ action: "add", kind }, rec))) return;
  (kind === "app" ? apps : profs).push(Object.assign({ id: "local-" + Date.now() + Math.random().toString(36).slice(2, 6), eventId: "" }, rec));
  persist(); renderAll();
}
const change = (kind, action, item, fields) => remote(Object.assign({ action, kind, id: item.id }, fields || {}), () => {
  if (action === "delete") { if (kind === "app") apps = apps.filter(x => x !== item); else profs = profs.filter(x => x !== item); }
  else Object.assign(item, fields);
});
const renderAll = () => { renderApps(); renderProfs(); };

// ---------- applications ----------
const STATUSES = ["Interested", "Preparing", "Submitted", "Skipped"], LOR = ["Not required", "Pending", "Submitted"];
let appStatus = "";
af("appFilter").onchange = e => { appStatus = e.target.value; renderApps(); };
function renderApps() {
  const list = af("appList"); list.innerHTML = "";
  const done = a => a.status === "Submitted" || a.status === "Skipped";
  const counts = {}; apps.forEach(a => { const st = a.status || "Interested"; counts[st] = (counts[st] || 0) + 1; });
  appStatus = fillSelect(af("appFilter"), "All statuses (" + apps.length + ")", STATUSES.map(st => [st, st + " (" + (counts[st] || 0) + ")"]), appStatus);
  const sorted = apps.filter(a => !appStatus || (a.status || "Interested") === appStatus).sort((a, b) => done(a) - done(b) || (a.deadline || "").localeCompare(b.deadline || ""));
  if (!sorted.length) list.appendChild(el("p", "meta", apps.length ? "No positions with that status." : "No saved positions yet. Click “+ Save a position” when you find one."));
  for (const a of sorted) {
    const card = el("div", "card" + (done(a) ? " done" : ""));
    const main = a.url || a.otherLink, h = el("h3"), t = el(main ? "a" : "span", "", a.title);
    if (main) { t.href = main; t.target = "_blank"; t.rel = "noopener"; }
    h.appendChild(t); card.appendChild(h);
    card.appendChild(el("div", "meta", [a.institution, a.topic].filter(Boolean).join("  ·  ")));
    const dl = daysLeft(a.deadline), r1 = el("div", "row");
    r1.append(el("span", "badge" + (dl >= 0 && dl <= 3 && !done(a) ? " soon" : ""), dueText(dl)), el("span", "meta", "Deadline " + a.deadline));
    card.appendChild(r1);
    if (a.lorStatus === "Submitted") card.appendChild(el("div", "meta", "LoR: submitted ✓"));
    if (a.lorStatus === "Pending") {
      const r = el("div", "row"), l = a.lorDeadline ? daysLeft(a.lorDeadline) : null;
      r.append(el("span", "badge" + (l !== null && l >= 0 && l <= 3 ? " soon" : ""), "LoR pending"),
               el("span", "meta", l === null ? "no LoR date set (use Edit)" : "LoR due " + a.lorDeadline + " · " + dueText(l)));
      card.appendChild(r);
    }
    if (a.contact || a.email) {
      const email = a.email || (a.contact && a.contact.includes("@") ? a.contact : "");
      const name = a.contact && a.contact !== email ? a.contact : "";
      const c = el("div", "meta", "Contact: ");
      if (name) c.append(name + (email ? " · " : ""));
      if (email) { const m = el("a", "", email); m.href = "mailto:" + (email.split(/[\s,;]+/).find(x => x.includes("@")) || email); c.appendChild(m); }
      card.appendChild(c);
    }
    if (a.notes) card.appendChild(el("div", "meta", a.notes));
    const r2 = el("div", "row");
    r2.append(selectOf(STATUSES, a.status || "Interested", "Status", v => change("app", "update", a, { status: v })),
              selectOf(LOR, a.lorStatus || "Not required", "Letter of recommendation", v => change("app", "update", a, { lorStatus: v }), "LoR: "),
              el("span", "spacer"));
    for (const [href, label] of [[a.url, "Open page ↗"], [a.otherLink, "Ad link ↗"]]) {
      if (!href) continue;
      const op = el("a", "meta", label); op.href = href; op.target = "_blank"; op.rel = "noopener"; r2.appendChild(op);
    }
    const edt = el("button", "small", "Edit"); edt.onclick = () => editApp(a);
    const del = el("button", "small", "Delete");
    del.onclick = () => { if (confirm('Delete "' + a.title + '"? This also removes its Sheet row and Calendar events.')) change("app", "delete", a); };
    r2.append(edt, del); card.appendChild(r2); list.appendChild(card);
  }
}
let appEditing = null;
const lorToggle = () => { af("lorDateBox").hidden = af("aLor").value !== "Pending"; };
af("aLor").onchange = lorToggle;
af("appAdd").onclick = () => {
  for (const id of ["aTitle", "aInst", "aTopic", "aDead", "aUrl", "aLink", "aContact", "aEmail", "aNotes", "aLorDate"]) af(id).value = "";
  af("aLor").value = "Not required"; lorToggle(); af("aDead").min = todayStr();
  appEditing = null; af("appTitle").textContent = "Save a position"; af("aErr").textContent = "";
  af("appDlg").showModal(); af("aTitle").focus();
};
af("aCancel").onclick = () => af("appDlg").close();
function editApp(a) {
  appEditing = a; af("appTitle").textContent = "Edit position"; af("aErr").textContent = "";
  const map = { aTitle: "title", aInst: "institution", aTopic: "topic", aDead: "deadline", aUrl: "url", aLink: "otherLink",
                aContact: "contact", aEmail: "email", aNotes: "notes", aLorDate: "lorDeadline" };
  for (const [id, f] of Object.entries(map)) af(id).value = a[f] || "";
  af("aDead").removeAttribute("min"); af("aLor").value = a.lorStatus || "Not required"; lorToggle();
  af("appDlg").showModal();
}
af("aSave").onclick = async () => {
  const err = m => { af("aErr").textContent = m; }, v = id => af(id).value.trim();
  if (!v("aTitle")) return err("Enter the position title.");
  if (!v("aInst")) return err("Enter the institution.");
  if (!af("aDead").value) return err("Pick the deadline.");
  const url = httpify(v("aUrl")), otherLink = httpify(v("aLink")), email = v("aEmail");
  if (!okEmail(email)) return err("That email address doesn’t look right (or leave it blank).");
  const others = apps.filter(x => x !== appEditing), mine = [url, otherLink].filter(Boolean).map(normUrl);
  const sameUrl = others.find(x => [x.url, x.otherLink].filter(Boolean).some(l => mine.includes(normUrl(l))));
  if (sameUrl) return err("Already saved: “" + sameUrl.title + "” (" + sameUrl.institution + ").");
  const likely = others.find(x => key(x.institution) === key(v("aInst")) && (key(x.title) === key(v("aTitle")) || x.deadline === af("aDead").value));
  if (likely && !confirm("This looks like “" + likely.title + "” at " + likely.institution + " (deadline " + likely.deadline + "), which you already saved. Save it anyway?")) return;
  const lor = af("aLor").value;
  const rec = { title: v("aTitle"), institution: v("aInst"), topic: v("aTopic"), deadline: af("aDead").value, url, otherLink,
                contact: v("aContact"), email, notes: v("aNotes"), lorStatus: lor, lorDeadline: lor === "Pending" ? af("aLorDate").value : "" };
  af("aSave").disabled = true; af("aSave").textContent = "Saving…";
  if (appEditing) await change("app", "update", appEditing, rec); else await addItem("app", Object.assign({ status: "Interested" }, rec));
  af("aSave").disabled = false; af("aSave").textContent = "Save"; af("appDlg").close();
};

// ---------- professors ----------
const PSTAT = ["Not contacted", "Contacted", "Replied", "Reminder needed", "Reminded"];
let profCountry = "", profInst = "";
af("profCountry").onchange = e => { profCountry = e.target.value; profInst = ""; renderProfs(); };
af("profInst").onchange = e => { profInst = e.target.value; renderProfs(); };
const COUNTRIES = ["Australia", "Austria", "Belgium", "Canada", "China", "Czechia", "Denmark", "Finland", "France", "Germany", "Hong Kong",
  "Hungary", "India", "Ireland", "Israel", "Italy", "Japan", "Netherlands", "Norway", "Poland", "Portugal", "South Africa", "South Korea",
  "Spain", "Sweden", "Switzerland", "Taiwan", "UAE", "UK", "USA"];
af("countryList").innerHTML = COUNTRIES.map(c => '<option value="' + c + '">').join("");
function fillCountry(selected) {
  const sel = af("pCountry"); sel.innerHTML = "";
  const add = (v, l) => { const o = el("option", "", l); o.value = v; sel.appendChild(o); };
  add("", "Not set"); groups(profs, "country").forEach(c => add(c.label, c.label)); add(OTHER, "Other (type a new country)…");
  const m = selected && [...sel.options].find(o => o.value && o.value !== OTHER && key(o.value) === key(selected));
  sel.value = m ? m.value : "";
  af("pNewCountryBox").hidden = sel.value !== OTHER;
}
af("pCountry").onchange = () => { const o = af("pCountry").value === OTHER; af("pNewCountryBox").hidden = !o; if (o) af("pNewCountry").focus(); };
const PRANK = { "Reminder needed": 0, "Contacted": 1, "Reminded": 1, "Not contacted": 2, "Replied": 3 };
const lastContact = p => p.reminder2 || p.reminder1 || p.contactDate || "";
function renderProfs() {
  const list = af("profList"); list.innerHTML = "";
  const noCountry = p => !(p.country || "").trim();
  const copts = groups(profs, "country").map(c => [key(c.label), c.label + " (" + c.n + ")"]);
  const missing = profs.filter(noCountry).length;
  if (missing) copts.push(["__none__", "Not set (" + missing + ")"]);
  profCountry = fillSelect(af("profCountry"), "All countries (" + profs.length + ")", copts, profCountry);
  const inCountry = profs.filter(p => !profCountry || (profCountry === "__none__" ? noCountry(p) : key(p.country) === profCountry));
  profInst = fillSelect(af("profInst"), "All universities (" + inCountry.length + ")",
    groups(inCountry, "institution").map(i => [key(i.label), i.label + " (" + i.n + ")"]), profInst);
  const visible = inCountry.filter(p => !profInst || key(p.institution) === profInst);
  const sorted = visible.sort((a, b) => (PRANK[a.status] ?? 2) - (PRANK[b.status] ?? 2) || lastContact(a).localeCompare(lastContact(b)) || a.name.localeCompare(b.name));
  if (!sorted.length) list.appendChild(el("p", "meta", profs.length ? "No professors match these filters." : "No professors yet. Click “+ Add professor”."));
  for (const p of sorted) {
    const card = el("div", "card" + (p.status === "Replied" ? " done" : ""));
    const h = el("h3"), t = el(p.url ? "a" : "span", "", p.name);
    if (p.url) { t.href = p.url; t.target = "_blank"; t.rel = "noopener"; }
    h.appendChild(t); card.appendChild(h);
    card.appendChild(el("div", "meta", [p.institution, p.country, p.area].filter(Boolean).join("  ·  ")));
    const emails = [p.email1, p.email2].filter(Boolean);
    if (emails.length) {
      const c = el("div", "meta", "Email: ");
      emails.forEach((e, i) => { if (i) c.append("  ·  "); const m = el("a", "", e); m.href = "mailto:" + e; c.appendChild(m); });
      card.appendChild(c);
    }
    const tl = [];
    if (p.contactDate) tl.push("Contacted " + p.contactDate);
    if (p.reminder1) tl.push("Reminder 1: " + p.reminder1);
    if (p.reminder2) tl.push("Reminder 2: " + p.reminder2);
    if (tl.length) card.appendChild(el("div", "meta", tl.join("  ·  ")));
    const r1 = el("div", "row"), since = lastContact(p) ? -daysLeft(lastContact(p)) : null;
    if (p.status === "Reminder needed") r1.appendChild(el("span", "badge soon", "Reminder needed"));
    else if ((p.status === "Contacted" || p.status === "Reminded") && since !== null)
      r1.appendChild(el("span", "badge" + (since >= 7 ? " soon" : ""), since + (since === 1 ? " day" : " days") + " since last contact"));
    if (r1.children.length) card.appendChild(r1);
    const r2 = el("div", "row");
    r2.append(selectOf(PSTAT, p.status || "Not contacted", "Status", v => profStatus(p, v)), el("span", "spacer"));
    const edt = el("button", "small", "Edit"); edt.onclick = () => openProf(p);
    const del = el("button", "small", "Delete");
    del.onclick = () => { if (confirm('Delete "' + p.name + '" from your list?')) change("prof", "delete", p); };
    r2.append(edt, del); card.appendChild(r2); list.appendChild(card);
  }
}
function profStatus(p, v) {
  if (v === "Reminded") return openProf(p, "Reminded");
  const f = { status: v };
  if (v === "Contacted" && !p.contactDate) f.contactDate = todayStr();
  change("prof", "update", p, f);
}
let profEditing = null;
const PF = { pName: "name", pInst: "institution", pEmail1: "email1", pEmail2: "email2", pArea: "area", pUrl: "url",
             pContact: "contactDate", pRem1: "reminder1", pRem2: "reminder2" };
function profRows() {
  const s = af("pStatus").value;
  af("pContactRow").hidden = s === "Not contacted";
  af("pRemRows").hidden = !(s === "Reminded" || af("pRem1").value || af("pRem2").value);
}
af("pStatus").onchange = () => {
  const s = af("pStatus").value, t = todayStr();
  if ((s === "Contacted" || s === "Reminded") && !af("pContact").value) af("pContact").value = t;
  if (s === "Reminded") { if (!af("pRem1").value) af("pRem1").value = t; else if (!af("pRem2").value) af("pRem2").value = t; }
  profRows();
};
function openProf(p, forceStatus) {
  profEditing = p || null; af("profTitle").textContent = p ? "Edit professor" : "Add a professor"; af("pErr").textContent = "";
  for (const [id, f] of Object.entries(PF)) af(id).value = p ? (p[f] || "") : "";
  fillCountry(p ? p.country : ""); af("pNewCountry").value = "";
  af("pStatus").value = p ? (p.status || "Not contacted") : "Not contacted"; profRows();
  if (forceStatus) { af("pStatus").value = forceStatus; af("pStatus").onchange(); }
  af("profDlg").showModal(); af("pName").focus();
}
af("profAdd").onclick = () => openProf(null);
af("pCancel").onclick = () => af("profDlg").close();
af("pSave").onclick = async () => {
  const err = m => { af("pErr").textContent = m; }, v = id => af(id).value.trim();
  if (!v("pName")) return err("Enter the professor’s name.");
  if (!v("pInst")) return err("Enter the institution.");
  if (!okEmail(v("pEmail1")) || !okEmail(v("pEmail2"))) return err("An email address doesn’t look right (or leave it blank).");
  const rec = { name: v("pName"), institution: v("pInst"), email1: v("pEmail1"), email2: v("pEmail2"), area: v("pArea"),
                url: httpify(v("pUrl")), status: af("pStatus").value, contactDate: af("pContact").value,
                reminder1: af("pRem1").value, reminder2: af("pRem2").value };
  let country = af("pCountry").value === OTHER ? v("pNewCountry") : af("pCountry").value;
  if (af("pCountry").value === OTHER && !country) return err("Type the country name, or choose “Not set”.");
  const known = groups(profs, "country").find(c => key(c.label) === key(country));
  rec.country = known ? known.label : country;
  if (rec.status === "Not contacted") rec.contactDate = rec.reminder1 = rec.reminder2 = "";
  const others = profs.filter(x => x !== profEditing), mails = [rec.email1, rec.email2].filter(Boolean).map(x => x.toLowerCase());
  const dupMail = others.find(x => [x.email1, x.email2].filter(Boolean).some(m => mails.includes(m.toLowerCase())));
  if (dupMail) return err("Already saved: " + dupMail.name + " (" + dupMail.institution + ") has the same email.");
  if (others.some(x => key(x.name) === key(rec.name) && key(x.institution) === key(rec.institution))) return err("This professor is already on your list.");
  af("pSave").disabled = true; af("pSave").textContent = "Saving…";
  if (profEditing) await change("prof", "update", profEditing, rec); else await addItem("prof", rec);
  af("pSave").disabled = false; af("pSave").textContent = "Save"; af("profDlg").close();
};

// ---------- Google connection dialog ----------
const gmsg = (m, color) => { af("gMsg").style.color = color || "var(--muted)"; af("gMsg").textContent = m; };
af("appConn").onclick = af("profConn").onclick = () => { af("gUrl").value = gurl; gmsg(""); af("connDlg").showModal(); };
af("gCancel").onclick = () => af("connDlg").close();
af("gOff").onclick = () => { gurl = ""; try { localStorage.removeItem(LS.url); } catch (e) {} setConn(); af("connDlg").close(); renderAll(); };
af("gTest").onclick = async () => {
  const u = af("gUrl").value.trim(); gmsg("Testing…");
  try {
    const d = await call(u, {});
    if (d && d.error) return gmsg("Google replied with an error: " + d.error, "var(--danger)");
    gmsg("It works! Found " + d.applications.length + " position(s) and " + d.professors.length + " professor(s). Now click Connect.", "#2a7f4f");
  } catch (e) {
    gmsg(e.message === "timeout"
      ? "No valid reply. Usually: access is not set to “Anyone”, the address does not end in /exec, or the newest code was not deployed as a New version."
      : "The address works in a browser tab, but this page was blocked from loading it. Turn off ad-blocker / privacy extensions for this page, and open the HTML file in a normal browser tab (not inside Jupyter), or try another browser. Details: " + (window.callLog || "none"), "var(--danger)");
  }
};
af("gSave").onclick = async () => {
  const u = af("gUrl").value.trim();
  if (!/^https:\/\/script\.google\.com\/.+\/exec$/.test(u)) return gmsg("That doesn’t look like a web app address (it should end in /exec).", "var(--danger)");
  const isLocal = x => /^(local-|\d{12,})/.test(String(x.id)), la = apps.filter(isLocal), lp = profs.filter(isLocal);
  gurl = u; try { localStorage.setItem(LS.url, gurl); } catch (e) {}
  af("connDlg").close();
  if (!(await sync())) return;
  if (la.length + lp.length) {
    if (confirm("Upload your " + (la.length + lp.length) + " locally saved item(s) to Google?")) {
      for (const a of la) await sync(Object.assign({ action: "add", kind: "app" }, a));
      for (const p of lp) await sync(Object.assign({ action: "add", kind: "prof" }, p));
    } else { apps.push(...la); profs.push(...lp); persist(); renderAll(); }
  }
};

render();
renderAll();
setConn();
if (gurl) sync();
</script>
</body>
</html>
"""


# ----------------------------------------------------------------------------
# 3. BUILD + LAUNCH
# ----------------------------------------------------------------------------
def build_html():
    data = [
        {"cat": c, "name": n, "url": u, "host": urlparse(u).netloc.replace("www.", "")}
        for c, n, u in SITES
    ]
    favicon = "data:image/svg+xml;base64," + base64.b64encode(LOGO_SVG.encode("utf-8")).decode("ascii")
    inline = LOGO_SVG.replace("<svg ", '<svg aria-hidden="true" ', 1)
    return (TEMPLATE.replace("__DATA__", json.dumps(data, ensure_ascii=False))
                    .replace("__LOGO__", inline).replace("__FAVICON__", favicon))


def in_jupyter():
    try:
        from IPython import get_ipython
        shell = get_ipython()
        return shell is not None and shell.__class__.__name__ == "ZMQInteractiveShell"
    except ImportError:
        return False


class Handler(BaseHTTPRequestHandler):
    html = b""

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path in ("/", "/index.html"):
            return self._send(200, self.html, "text/html; charset=utf-8")
        if url.path == "/gproxy":
            q = urllib.parse.parse_qsl(url.query, keep_blank_values=True)
            target = next((v for k, v in q if k == "u"), "")
            if not target.startswith("https://script.google.com/"):
                return self._send(403, b'{"error":"only Google Apps Script addresses are allowed"}', "application/json")
            rest = urllib.parse.urlencode([(k, v) for k, v in q if k != "u"])
            try:
                req = urllib.request.Request(target + "?" + rest, headers={"User-Agent": "astro-jobs"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    body = r.read()
            except Exception as e:  # network problem, bad address, ...
                body = json.dumps({"error": "this computer could not reach Google: " + str(e)}).encode()
            return self._send(200, body, "application/json")
        self._send(404, b"not found", "text/plain")


def make_server(html):
    Handler.html = html.encode("utf-8")
    for port in range(8765, 8776):
        try:
            return ThreadingHTTPServer(("127.0.0.1", port), Handler)
        except OSError:
            continue
    raise SystemExit("No free port between 8765 and 8775. Close the other copy first.")


def main():
    html = build_html()
    OUTPUT_FILE.write_text(html, encoding="utf-8")
    Path("logo.svg").write_text(LOGO_SVG, encoding="utf-8")
    print(f"Saved dashboard file: {OUTPUT_FILE.resolve()}")
    if "--static" in sys.argv:
        return

    server = make_server(html)
    address = f"http://127.0.0.1:{server.server_address[1]}/"
    if in_jupyter():
        from IPython.display import IFrame, display
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(f"Dashboard running at {address} (open it in a browser tab if the frame below is blank)")
        display(IFrame(src=address, width="100%", height=750))
    else:
        print(f"Dashboard running at {address}   (press Ctrl+C to stop)")
        webbrowser.open(address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()
