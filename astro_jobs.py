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
<script>try{var t=JSON.parse(localStorage.getItem("astroJobsView.v1")||"{}").theme;if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}</script>
<style>
  :root {
    --bg: #f3f5f9; --panel: #ffffff; --ink: #14213d; --muted: #5b6785;
    --line: #d9deea; --accent: #2f4cdd; --accent-soft: #e6eaff; --danger: #c0392b; --warn: #b36b00; --on-accent: #fff; color-scheme: light dark;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --bg: #0b1020; --panel: #141b33; --ink: #e8ecf8; --muted: #93a0c4; --on-accent: #0b1020;
      --line: #252f52; --accent: #8fa2ff; --accent-soft: #1d2650; --danger: #ff7b6b; --warn: #f0b429;
    }
  }
  :root[data-theme="dark"] {
    --bg: #0b1020; --panel: #141b33; --ink: #e8ecf8; --muted: #93a0c4; --on-accent: #0b1020; color-scheme: dark;
    --line: #252f52; --accent: #8fa2ff; --accent-soft: #1d2650; --danger: #ff7b6b; --warn: #f0b429;
  }
  :root[data-theme="light"] { color-scheme: light; }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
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
  button.primary { background: var(--accent); border-color: var(--accent); color: var(--on-accent); font-weight: 600; }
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
  .chips { display: flex; flex-wrap: wrap; gap: 10px; margin: 8px 0 4px; }
  .chip { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 10px 16px; min-width: 120px; }
  .chip b { display: block; font-size: 1.55rem; line-height: 1.15; }
  .chip span { font-size: .8rem; color: var(--muted); }
  .chip.hot b { color: var(--danger); }
  .tsec h2 { margin: 24px 0 10px; font-size: 1.05rem; }
  .trow { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; background: var(--panel);
          border: 1px solid var(--line); border-radius: 12px; padding: 10px 14px; margin-bottom: 8px; }
  .trow .grow { flex: 1; min-width: 180px; }
  .trow a { color: var(--accent); font-size: .85rem; }
  .badge.warn { background: var(--warn); color: #fff; }
  .card.u-red { border-left: 5px solid var(--danger); }
  .card.u-amber { border-left: 5px solid var(--warn); }
  .card.u-green { border-left: 5px solid #2a7f4f; }
  .bar { height: 6px; background: var(--line); border-radius: 4px; margin: 6px 0 4px; overflow: hidden; }
  .bar i { display: block; height: 100%; background: #2a7f4f; border-radius: 4px; }
  details.docs { font-size: .88rem; }
  details.docs summary { cursor: pointer; color: var(--muted); font-weight: 600; }
  .docrow { display: flex; align-items: center; gap: 8px; padding: 3px 0; font-weight: 400; margin: 0; }
  .docrow input { width: auto; }
  .docrow .rm2 { margin-left: auto; padding: 0 8px; border: 0; background: transparent; color: var(--muted); font-size: 1rem; }
  .tabrow { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 10px 14px; margin-top: 18px; border-bottom: 1px solid var(--line); }
  .tabrow .tabs { margin-top: 0; border-bottom: 0; flex: 1; }
  .gs { position: relative; margin-bottom: 6px; }
  .gs input { width: 240px; max-width: 100%; padding: 8px 12px; font-size: .9rem; }
  #expBtn { margin-bottom: 6px; }
  #gResults { position: absolute; right: 0; top: calc(100% + 6px); width: min(460px, 92vw); max-height: 60vh; overflow: auto;
              background: var(--panel); border: 1px solid var(--line); border-radius: 12px; box-shadow: 0 12px 30px rgba(0,0,0,.2); z-index: 20; padding: 6px; }
  .gh { font-size: .75rem; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; padding: 8px 10px 4px; }
  .gi { display: block; width: 100%; text-align: left; border: 0; background: transparent; border-radius: 8px; padding: 8px 10px; font-size: .92rem; }
  .gi small { display: block; color: var(--muted); font-size: .78rem; }
  .gi:hover, .gi:focus-visible { background: var(--accent-soft); }
  @keyframes flash { 0%, 65% { box-shadow: 0 0 0 3px var(--accent); } 100% { box-shadow: 0 0 0 0 transparent; } }
  .card.flash { animation: flash 2.2s ease-out; }
  .tline { position: relative; background: var(--panel); border: 1px solid var(--line); border-radius: 12px; margin-top: 6px; }
  .tline .axis { position: absolute; left: 8px; right: 8px; top: 26px; height: 2px; background: var(--line); }
  .tline .tick { position: absolute; top: 4px; font-size: .72rem; color: var(--muted); transform: translateX(-50%); white-space: nowrap; }
  .tmark { position: absolute; width: 16px; height: 16px; border-radius: 50%; padding: 0; border: 2px solid var(--panel); transform: translateX(-50%); cursor: pointer; }
  .tmark:hover, .tmark:focus-visible { transform: translateX(-50%) scale(1.3); }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: .78rem; color: var(--muted); margin-top: 8px; }
  .legend i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }
  .confetti { position: fixed; top: -14px; width: 8px; height: 13px; z-index: 100; pointer-events: none; animation: fall 2.3s ease-in forwards; }
  @keyframes fall { to { transform: translate(var(--dx), 108vh) rotate(720deg); } }
  .toast { position: fixed; bottom: 22px; left: 50%; transform: translateX(-50%); background: var(--ink); color: var(--bg);
           padding: 10px 20px; border-radius: 99px; z-index: 101; font-size: .92rem; box-shadow: 0 8px 24px rgba(0,0,0,.25); }
  .logadd { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
  .logadd input { width: auto; padding: 6px 8px; font-size: .85rem; }
  .logadd input[type=text] { flex: 1; min-width: 150px; }
  .docrow .meta { white-space: nowrap; }
  dialog { max-height: 92vh; overflow: auto; }
  .pickbox { max-height: 140px; overflow: auto; border: 1px solid var(--line); border-radius: 10px; padding: 6px 10px; }
  .bar.big { height: 12px; border-radius: 6px; }
  .tdone .tt { text-decoration: line-through; opacity: .55; }
  .trow input[type=checkbox] { width: 20px; height: 20px; flex: none; }
  .tag { font-size: .72rem; font-weight: 700; padding: 2px 9px; border-radius: 99px; color: #fff; }
  .chart { display: flex; align-items: flex-end; gap: 3px; height: 96px; padding: 6px 4px 0; border-bottom: 1px solid var(--line); }
  .cbar { flex: 1; min-width: 4px; border-radius: 3px 3px 0 0; background: var(--accent); }
  .cbar.low { background: var(--danger); } .cbar.mid { background: var(--warn); } .cbar.high { background: #2a7f4f; }
  .cbar.none { background: var(--line); height: 3px !important; }
  .clabels { display: flex; gap: 3px; font-size: .68rem; color: var(--muted); padding: 2px 4px; }
  .clabels span { flex: 1; min-width: 4px; text-align: center; white-space: nowrap; }
  .stars button { border: 0; background: transparent; font-size: 1.6rem; padding: 0 2px; color: var(--line); cursor: pointer; }
  .stars button[aria-pressed=true] { color: #f0b429; }
  .rvgrid { display: grid; gap: 8px; margin-top: 8px; }
  #tdQuick { flex: 1; min-width: 200px; width: auto; }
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
    <div class="tools" id="siteTools" hidden>
      <input type="search" id="q" placeholder="Filter sites…" aria-label="Filter sites">
      <select class="filter" id="groupFilter" aria-label="Show one section"></select>
      <button class="toggle" id="hideBtn" aria-pressed="false" title="Hide sites you have already checked today">Hide checked</button>
      <button class="primary" id="addBtn">+ Add site</button>
    </div>
  </header>
  <div class="tabrow">
  <nav class="tabs" role="tablist">
    <button role="tab" id="t-today" aria-selected="true">Today</button>
    <button role="tab" id="t-todo" aria-selected="false">To-do</button>
    <button role="tab" id="t-sites" aria-selected="false">Sites</button>
    <button role="tab" id="t-apps" aria-selected="false">Applications</button>
    <button role="tab" id="t-profs" aria-selected="false">Professors</button>
    <button role="tab" id="t-events" aria-selected="false">Events</button>
  </nav>
  <div class="gs">
    <input type="search" id="gSearch" placeholder="Search everything  ( / )" aria-label="Search sites, applications and professors" autocomplete="off">
    <div id="gResults" hidden></div>
  </div>
  <button class="small" id="expBtn">Export</button>
  <button class="small" id="viewBtn" style="margin-bottom:6px">◐ View</button>
  </div>
  <div id="tab-today">
    <div class="sub" id="todayDate" style="margin:18px 0 8px"></div>
    <div class="chips" id="chips"></div>
    <div id="timeline"></div>
    <div id="todayBody"></div>
  </div>

  <div id="tab-todo" hidden>
    <div class="row" style="margin:18px 0 10px">
      <button class="small" id="tdPrev" aria-label="Previous day">◀</button>
      <b id="tdLabel" style="min-width:200px;text-align:center"></b>
      <button class="small" id="tdNext" aria-label="Next day">▶</button>
      <input class="filter" type="date" id="tdPick" aria-label="Jump to a date" style="width:auto">
      <button class="small" id="tdToday">Today</button>
      <button class="small" id="tdTomorrow">Plan tomorrow</button>
      <button class="small" id="tdConn">Google connection</button>
      <a class="meta" id="lnkTodo" target="_blank" rel="noopener" hidden>Open Google Sheet ↗</a>
      <span class="meta connLabel"></span>
    </div>
    <div id="tdProgress"></div>
    <div class="row" style="margin:12px 0">
      <input id="tdQuick" type="text" maxlength="200" placeholder="Add a task and press Enter" aria-label="New task">
      <select class="filter" id="tdCat" aria-label="Category"></select>
      <button class="primary" id="tdAdd">Add</button>
      <button class="small" id="tdDetail">+ Detailed task</button>
      <button class="small" id="tdSuggest">✨ Suggest tasks</button>
    </div>
    <div id="tdList"></div>
    <div class="row" id="tdActions" style="margin:12px 0"></div>
    <div id="tdReview"></div>
    <div id="tdStats"></div>
  </div>

  <div id="tab-sites" hidden>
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
      <select class="filter" id="appPri" aria-label="Filter by priority"></select>
      <select class="filter" id="appSort" aria-label="Sort"><option value="deadline">Sort: deadline</option><option value="priority">Sort: priority</option></select>
      <button class="toggle" id="appArchBtn" aria-pressed="false">Show archived</button>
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
      <button class="toggle" id="profArchBtn" aria-pressed="false">Show archived</button>
      <a class="meta" id="lnkProfs" target="_blank" rel="noopener" hidden>Open Google Sheet ↗</a>
      <span class="meta connLabel"></span>
    </div>
    <div id="profList"></div>
  </div>

  <div id="tab-events" hidden>
    <div class="row" style="margin:18px 0">
      <button class="primary" id="evAdd">+ Add event</button>
      <button class="small" id="evConn">Google connection</button>
      <select class="filter" id="evWhen" aria-label="Upcoming or past events"></select>
      <select class="filter" id="evStatus" aria-label="Filter by status"></select>
      <select class="filter" id="evType" aria-label="Filter by type"></select>
      <select class="filter" id="evCountry" aria-label="Filter by country"></select>
      <button class="toggle" id="evArchBtn" aria-pressed="false">Show archived</button>
      <a class="meta" id="lnkEvents" target="_blank" rel="noopener" hidden>Open Google Sheet ↗</a>
      <span class="meta connLabel"></span>
    </div>
    <div id="evList"></div>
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
    <label for="aPri">Priority</label>
    <select id="aPri"><option>High</option><option selected>Medium</option><option>Low</option></select>
    <label for="aFund">Funding / stipend (optional)</label><input id="aFund" type="text" maxlength="120" placeholder="e.g. €2,400 / month, fully funded">
    <label for="aInterview">Interview date (optional)</label><input id="aInterview" type="date">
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
    <label for="pApp">Linked application (optional)</label><select id="pApp"></select>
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

<dialog id="tdDlg" aria-labelledby="tdTitle">
  <h3 id="tdTitle">Add a task</h3>
  <div>
    <label for="tText">Task</label><input id="tText" type="text" maxlength="200">
    <label for="tCat">Category</label><select id="tCat"></select>
    <div id="tNewCatBox" hidden><label for="tNewCat">New category</label><input id="tNewCat" type="text" maxlength="40"></div>
    <label for="tLinkKind">Link to something you saved (optional)</label>
    <select id="tLinkKind"><option value="">Nothing</option><option value="prof">A professor</option><option value="app">An application</option><option value="event">An event</option></select>
    <select id="tLinkItem" style="margin-top:6px" hidden></select>
    <label for="tPri">Priority (optional)</label>
    <select id="tPri"><option value="">None</option><option>High</option><option>Medium</option><option>Low</option></select>
    <label for="tNote">Note (optional)</label><input id="tNote" type="text" maxlength="200">
    <div class="err" id="tErr" role="alert"></div>
  </div>
  <div class="actions"><button id="tCancel2">Cancel</button><button class="primary" id="tSave2">Save</button></div>
</dialog>

<dialog id="tdSugDlg" aria-labelledby="sugTitle" style="width:min(560px,94vw)">
  <h3 id="sugTitle">Suggested tasks</h3>
  <p class="help" id="sugHelp"></p>
  <div id="sugList"></div>
  <div class="actions"><button id="sugClose">Close</button><button class="primary" id="sugAdd">Add selected</button></div>
</dialog>

<dialog id="evDlg" aria-labelledby="evTitle" style="width:min(560px,94vw)">
  <h3 id="evTitle">Add an event</h3>
  <div>
    <label for="eName">Event name</label><input id="eName" type="text" maxlength="160">
    <label for="eType">Type</label><select id="eType"></select>
    <div id="eNewTypeBox" hidden><label for="eNewType">New type</label><input id="eNewType" type="text" maxlength="40" placeholder="e.g. Hackathon"></div>
    <label for="eCity">City (or type Online)</label><input id="eCity" type="text" maxlength="80">
    <label for="eCountry">Country</label><select id="eCountry"></select>
    <div id="eNewCountryBox" hidden><label for="eNewCountry">New country name</label><input id="eNewCountry" type="text" maxlength="60" list="countryList" placeholder="e.g. UK"></div>
    <label for="eStart">Start date</label><input id="eStart" type="date">
    <label for="eEnd">End date (optional)</label><input id="eEnd" type="date">
    <label for="eReg">Registration deadline (optional)</label><input id="eReg" type="date">
    <label for="eAbs">Abstract deadline (optional, if you plan to present)</label><input id="eAbs" type="date">
    <label for="eFee">Registration fee (optional)</label><input id="eFee" type="text" maxlength="80" placeholder="e.g. €250, free for students">
    <label for="eFund">Funding / travel grants (optional)</label><input id="eFund" type="text" maxlength="120">
    <label for="eRole">Your role</label>
    <select id="eRole"><option>Attending</option><option>Giving a talk</option><option>Presenting a poster</option></select>
    <label for="eStatus">Status</label>
    <select id="eStatus"><option>Interested</option><option>Planning to attend</option><option>Abstract submitted</option><option>Registered</option><option>Attended</option><option>Not going</option></select>
    <label for="eTopic">Topic / area</label><input id="eTopic" type="text" maxlength="150">
    <label for="eOrg">Organiser</label><input id="eOrg" type="text" maxlength="120">
    <label for="eUrl">Link</label><input id="eUrl" type="text" inputmode="url" placeholder="https://…">
    <label for="eContact">Contact name (optional)</label><input id="eContact" type="text" maxlength="100">
    <label for="eEmail">Contact email (optional)</label><input id="eEmail" type="text" inputmode="email" maxlength="120">
    <label>Professors you could meet there (optional)</label><div class="pickbox" id="eProfs"></div>
    <label for="eNotes">Notes</label><textarea id="eNotes" maxlength="500"></textarea>
    <div class="err" id="eErr" role="alert"></div>
  </div>
  <div class="actions"><button id="eCancel">Cancel</button><button class="primary" id="eSave">Save</button></div>
</dialog>

<dialog id="mailDlg" aria-labelledby="mailTitle" style="width:min(640px,94vw)">
  <h3 id="mailTitle">Email draft</h3>
  <label for="mTpl">Template</label>
  <select id="mTpl"><option value="first">First contact</option><option value="follow">Follow-up</option></select>
  <label for="mTo">To</label><input id="mTo" type="text">
  <label for="mSub">Subject</label><input id="mSub" type="text">
  <label for="mBody">Message (you can edit it here before sending)</label>
  <textarea id="mBody" style="min-height:260px"></textarea>
  <div class="err" id="mMsg" role="status"></div>
  <div class="actions" style="flex-wrap:wrap">
    <button id="mTplEdit">Edit templates</button><button id="mCopySub">Copy subject</button><button id="mCopyBody">Copy message</button>
    <button class="primary" id="mOpen">Open in email app</button><button id="mClose">Close</button>
  </div>
</dialog>

<dialog id="tplDlg" aria-labelledby="tplTitle" style="width:min(640px,94vw)">
  <h3 id="tplTitle">Email templates</h3>
  <p class="help">Placeholders: {name} {last} {institution} {country} {area} {date} {myname}. {last} is the surname, {date} is your last contact date.</p>
  <label for="tMy">Your name</label><input id="tMy" type="text" maxlength="80">
  <label for="tS1">First contact: subject</label><input id="tS1" type="text">
  <label for="tB1">First contact: message</label><textarea id="tB1" style="min-height:150px"></textarea>
  <label for="tS2">Follow-up: subject</label><input id="tS2" type="text">
  <label for="tB2">Follow-up: message</label><textarea id="tB2" style="min-height:130px"></textarea>
  <div class="actions"><button id="tReset">Reset to defaults</button><button id="tCancel">Cancel</button><button class="primary" id="tSave">Save</button></div>
</dialog>

<dialog id="viewDlg" aria-labelledby="viewTitle">
  <h3 id="viewTitle">View options</h3>
  <label for="vTheme">Theme</label>
  <select id="vTheme"><option value="auto">Match my device</option><option value="light">Light</option><option value="dark">Dark</option></select>
  <label class="docrow" style="margin-top:16px"><input id="vFlags" type="checkbox"> Show country flags (Chrome/Edge on Windows show letters instead)</label>
  <label class="docrow"><input id="vCel" type="checkbox"> Celebrate when I mark an application Submitted</label>
  <div class="actions"><button class="primary" id="vClose">Done</button></div>
</dialog>

<dialog id="expDlg" aria-labelledby="expTitle">
  <h3 id="expTitle">Export to a spreadsheet file</h3>
  <p class="help">CSV files open in Excel, Google Sheets, Numbers and LibreOffice. Each file contains everything in that list.</p>
  <div style="display:grid;gap:8px;margin-top:12px">
    <button class="primary" id="exApps">Applications (.csv)</button>
    <button class="primary" id="exProfs">Professors (.csv)</button>
    <button class="primary" id="exEvents">Events (.csv)</button>
    <button class="primary" id="exTodo">To-do history (.csv)</button>
    <button class="primary" id="exReviews">Day reviews (.csv)</button>
    <button class="primary" id="exSites">Sites (.csv)</button>
  </div>
  <div class="actions"><button id="expClose">Close</button></div>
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


// ---------- view options ----------
const VKEY = "astroJobsView.v1";
const viewPrefs = { theme: "auto", flags: true, celebrate: true };
try { Object.assign(viewPrefs, JSON.parse(localStorage.getItem(VKEY) || "{}")); } catch (e) {}
function applyView() {
  const r = document.documentElement;
  if (viewPrefs.theme === "auto") delete r.dataset.theme; else r.dataset.theme = viewPrefs.theme;
  try { localStorage.setItem(VKEY, JSON.stringify(viewPrefs)); } catch (e) {}
}
applyView();

// ---------- helpers ----------
const isArch = x => x.archived === "1" || x.archived === true;
const liveApps = () => apps.filter(a => !isArch(a)), liveProfs = () => profs.filter(p => !isArch(p));
const liveEvents = () => events.filter(e => !isArch(e) && e.status !== "Not going");
const af = id => document.getElementById(id);
const todayStr = () => new Date().toLocaleDateString("en-CA");
const daysLeft = d => { const [y, m, da] = d.split("-").map(Number), t = new Date(); t.setHours(0, 0, 0, 0); return Math.round((new Date(y, m - 1, da) - t) / 864e5); };
const FOLLOW_UP_DAYS = 7;
const FLAG_SRC = "Australia:AU,Austria:AT,Bangladesh:BD,Belgium:BE,Brazil:BR,Canada:CA,Chile:CL,China:CN,Czechia:CZ,Czech Republic:CZ,Denmark:DK,Egypt:EG,Estonia:EE,Finland:FI,France:FR,Germany:DE,Greece:GR,Hong Kong:HK,Hungary:HU,Iceland:IS,India:IN,Indonesia:ID,Iran:IR,Ireland:IE,Israel:IL,Italy:IT,Japan:JP,Luxembourg:LU,Malaysia:MY,Mexico:MX,Nepal:NP,Netherlands:NL,Holland:NL,New Zealand:NZ,Norway:NO,Pakistan:PK,Poland:PL,Portugal:PT,Qatar:QA,Russia:RU,Saudi Arabia:SA,Singapore:SG,South Africa:ZA,South Korea:KR,Korea:KR,Spain:ES,Sri Lanka:LK,Sweden:SE,Switzerland:CH,Taiwan:TW,Thailand:TH,Turkey:TR,Turkiye:TR,UAE:AE,United Arab Emirates:AE,Ukraine:UA,UK:GB,United Kingdom:GB,Great Britain:GB,England:GB,Scotland:GB,Wales:GB,USA:US,US:US,United States:US,United States of America:US,Vietnam:VN";
let FLAGS = null;   // built on first use (needs key(), defined further down)
const flag = c => {
  if (!FLAGS) FLAGS = Object.fromEntries(FLAG_SRC.split(",").map(x => { const [n, k] = x.split(":"); return [key(n), k]; }));
  const code = viewPrefs.flags && FLAGS[key(c)]; return code ? String.fromCodePoint(...[...code].map(ch => 0x1F1E6 + ch.charCodeAt(0) - 65)) + " " : ""; };
function toast(msg) { const t = el("div", "toast", msg); t.setAttribute("role", "status"); document.body.appendChild(t); setTimeout(() => t.remove(), 2800); }
function celebrate(msg) {
  if (viewPrefs.celebrate === false || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const colors = ["#ffd36b", "#2f4cdd", "#2a7f4f", "#c0392b", "#8fa2ff", "#ff9f43"];
  for (let i = 0; i < 70; i++) {
    const c = el("i", "confetti"); c.style.left = (8 + Math.random() * 84) + "vw"; c.style.background = colors[i % colors.length];
    c.style.animationDelay = (Math.random() * 0.35) + "s"; c.style.setProperty("--dx", (Math.random() * 240 - 120) + "px");
    document.body.appendChild(c); setTimeout(() => c.remove(), 2900);
  }
  toast(msg || "Submitted! 🎉 Well done.");
}
const urgency = (d, skip) => { if (skip || !d) return ""; const n = daysLeft(d); return n < 0 ? "" : n <= 3 ? " u-red" : n <= 7 ? " u-amber" : " u-green"; };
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
const TABS = ["today", "todo", "sites", "apps", "profs", "events"];
function showTab(t) {
  if (t === "today") renderToday();
  for (const n of TABS) { af("tab-" + n).hidden = n !== t; af("t-" + n).setAttribute("aria-selected", n === t); }
  af("siteTools").hidden = t !== "sites";
}
TABS.forEach(n => af("t-" + n).onclick = () => showTab(n));

// ---------- storage + Google link ----------
const LS = { apps: "astroJobsApps.v1", profs: "astroJobsProfs.v1", events: "astroJobsEvents.v1", todos: "astroJobsTodos.v1", reviews: "astroJobsReviews.v1", url: "astroJobsGoogleUrl.v1" };
let apps = [], profs = [], events = [], todos = [], reviews = [], gurl = "", sheetUrls = {};
const SKEY = "astroJobsSettings.v1";
let settings = {};
try { settings = JSON.parse(localStorage.getItem(SKEY) || "{}"); } catch (e) {}
const keepSettings = () => { try { localStorage.setItem(SKEY, JSON.stringify(settings)); } catch (e) {} };
const saveSetting = (k, v) => { settings[k] = v; keepSettings(); if (gurl) sync({ kind: "settings", action: "set", key: k, value: v }); };
try {
  apps = JSON.parse(localStorage.getItem(LS.apps) || "[]");
  profs = JSON.parse(localStorage.getItem(LS.profs) || "[]");
  events = JSON.parse(localStorage.getItem(LS.events) || "[]");
  todos = JSON.parse(localStorage.getItem(LS.todos) || "[]");
  reviews = JSON.parse(localStorage.getItem(LS.reviews) || "[]");
  gurl = localStorage.getItem(LS.url) || "";
} catch (e) {}
const persist = () => { try { localStorage.setItem(LS.apps, JSON.stringify(apps)); localStorage.setItem(LS.profs, JSON.stringify(profs)); localStorage.setItem(LS.events, JSON.stringify(events)); localStorage.setItem(LS.todos, JSON.stringify(todos)); localStorage.setItem(LS.reviews, JSON.stringify(reviews)); } catch (e) {} };
function setConn(msg) {
  const txt = msg || (gurl ? "Synced with your Google Sheets and Calendar." : "Not connected to Google: data is saved only in this browser.");
  document.querySelectorAll(".connLabel").forEach(e => e.textContent = txt);
  for (const [id, k] of [["lnkApps", "applications"], ["lnkProfs", "professors"], ["lnkEvents", "events"], ["lnkTodo", "todo"]]) {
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
    apps = d.applications; profs = d.professors; if (d.events) events = d.events; if (d.todos) todos = d.todos; if (d.reviews) reviews = d.reviews; sheetUrls = d.urls || {};
    let missing = [];
    if (d.settings) { missing = Object.keys(settings).filter(k => !(k in d.settings)); Object.assign(settings, d.settings); keepSettings(); }
    const needPush = adoptSites(d) && !(payload && payload.action === "siteSet");   // never loop on our own upload
    persist(); setConn(); renderAll();
    if (!(d.schema && d.schema.prof && d.schema.prof.includes("log") && d.schema.app && d.schema.app.includes("archived") && d.schema.event && d.schema.todo))
      setConn("Your Google script is out of date, so newer fields (country, documents, log, archive, events, to-do…) cannot be saved yet. Open Apps Script, paste the latest apps_script.gs and deploy a New version.");
    if (needPush) {
      state.dirty = false; save();
      const full = { action: "siteSet", kind: "sites", custom: state.custom, hidden: state.hidden, checked: state.checked || {} };
      if (!(await sync(full))) { state.dirty = true; save(); }
    }
    if (!payload) for (const k of missing) await sync({ kind: "settings", action: "set", key: k, value: settings[k] });
    return true;
  } catch (e) { setConn(why(e)); return false; }
}
// Site list + checked marks follow you across devices through the same Google script.
function adoptSites(d) {
  const sv = d.sites; if (!sv) return false;
  let push = !!state.dirty || !sv.init;   // a brand-new / empty Google script gets this browser's list, never wipes it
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
  ({ app: apps, prof: profs, event: events, todo: todos })[kind].push(Object.assign({ id: "local-" + Date.now() + Math.random().toString(36).slice(2, 6), eventId: "" }, rec));
  persist(); renderAll();
}
const change = (kind, action, item, fields) => remote(Object.assign({ action, kind, id: item.id }, fields || {}), () => {
  if (action === "delete") { if (kind === "app") apps = apps.filter(x => x !== item); else if (kind === "event") events = events.filter(x => x !== item); else if (kind === "todo") todos = todos.filter(x => x !== item); else profs = profs.filter(x => x !== item); }
  else Object.assign(item, fields);
});
const renderAll = () => { renderApps(); renderProfs(); renderEvents(); renderTodo(); renderToday(); };

// ---------- 30-day timeline ----------
function renderTimeline() {
  const apps = liveApps(), profs = liveProfs(), events = liveEvents();
  const box = af("timeline"); box.innerHTML = "";
  const ev = [], add = (n, label, color, go) => { if (n >= 0 && n <= 30) ev.push({ n, label, color, go }); };
  const heat = n => n <= 3 ? "var(--danger)" : n <= 7 ? "var(--warn)" : "var(--accent)";
  for (const a of apps) {
    if (!CLOSED.includes(a.status) && a.deadline) { const n = daysLeft(a.deadline); add(n, a.title + " · application deadline " + a.deadline, heat(n), () => jump("apps", a.id)); }
    if (!CLOSED.includes(a.status) && a.lorStatus === "Pending" && a.lorDeadline) add(daysLeft(a.lorDeadline), "LoR: " + a.title + " · due " + a.lorDeadline, "#7a4fc7", () => jump("apps", a.id));
    if (!["Skipped", "Rejected"].includes(a.status) && a.interview) add(daysLeft(a.interview), "Interview: " + a.title + " · " + a.interview, "#2a7f4f", () => jump("apps", a.id));
  }
  for (const p of profs) if ((p.status === "Contacted" || p.status === "Reminded") && lastContact(p)) {
    const due = addDays(lastContact(p), FOLLOW_UP_DAYS), n = daysLeft(due);
    add(Math.max(n, 0), "Follow up: " + p.name + " · due " + due + (n < 0 ? " (overdue)" : ""), "var(--warn)", () => jump("profs", p.id));
  }
  for (const e of events) {
    const n = daysLeft(e.start), loc = [e.city, e.country].filter(Boolean).join(", ");
    if (daysLeft(evEnd(e)) >= 0) add(Math.max(n, 0), "Event: " + e.name + (loc ? " (" + loc + ")" : "") + " · " + fmtRange(e.start, e.end), "#0f8b8d", () => jump("events", e.id));
    if (evEarly(e) && e.regDeadline) add(daysLeft(e.regDeadline), "Registration deadline: " + e.name + " · " + e.regDeadline, "#d6336c", () => jump("events", e.id));
    if (evEarly(e) && e.role !== "Attending" && e.abstractDeadline) add(daysLeft(e.abstractDeadline), "Abstract deadline: " + e.name + " · " + e.abstractDeadline, "#d6336c", () => jump("events", e.id));
  }
  if (!ev.length) return;
  const sec = el("section", "tsec"); sec.appendChild(el("h2", "", "Next 30 days"));
  const wrap = el("div", "tline"), pos = n => "calc(8px + (100% - 16px) * " + (n / 30) + ")", stack = {};
  wrap.appendChild(el("div", "axis"));
  [0, 7, 14, 21, 28].forEach(n => {
    const t = el("span", "tick", n === 0 ? "Today" : new Date(Date.now() + n * 864e5).toLocaleDateString(undefined, { day: "numeric", month: "short" }));
    t.style.left = pos(n); if (n === 0) t.style.transform = "none", t.style.left = "8px"; wrap.appendChild(t);
  });
  let rows = 1;
  ev.sort((a, b) => a.n - b.n).forEach(x => {
    const k = stack[x.n] = (stack[x.n] ?? -1) + 1; rows = Math.max(rows, k + 1);
    const m = el("button", "tmark"); m.type = "button"; m.style.left = pos(x.n); m.style.top = (36 + k * 20) + "px"; m.style.background = x.color;
    m.title = x.label + " (" + (x.n === 0 ? "today" : x.n + " day" + (x.n === 1 ? "" : "s")) + ")"; m.setAttribute("aria-label", m.title); m.onclick = x.go; wrap.appendChild(m);
  });
  wrap.style.height = (36 + rows * 20 + 10) + "px"; sec.appendChild(wrap);
  const lg = el("div", "legend");
  [["var(--accent)", "Application"], ["#7a4fc7", "LoR"], ["#2a7f4f", "Interview"], ["var(--warn)", "Follow-up"], ["#0f8b8d", "Event"], ["#d6336c", "Event deadline"]].forEach(([c, l]) => { const s = el("span"); const d = el("i"); d.style.background = c; s.append(d, l); lg.appendChild(s); });
  sec.appendChild(lg); box.appendChild(sec);
}

// ---------- Today ----------
function renderToday() {
  const apps = liveApps(), profs = liveProfs(), events = liveEvents();
  af("todayDate").textContent = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const isOpen = a => !CLOSED.includes(a.status);
  const soon = [];
  for (const a of apps.filter(a => !["Skipped", "Rejected"].includes(a.status) && a.interview)) { const n = daysLeft(a.interview); if (n >= 0 && n <= 7) soon.push({ n, kind: "Interview", a, date: a.interview }); }
  for (const a of apps.filter(isOpen)) {
    if (a.deadline) { const n = daysLeft(a.deadline); if (n >= 0 && n <= 7) soon.push({ n, kind: "Application", a, date: a.deadline }); }
    if (a.lorStatus === "Pending" && a.lorDeadline) { const n = daysLeft(a.lorDeadline); if (n >= 0 && n <= 7) soon.push({ n, kind: "LoR", a, date: a.lorDeadline }); }
  }
  for (const e of events) {
    const loc = [e.city, e.country].filter(Boolean).join(", "), A = { title: e.name, institution: loc || e.type || "Event", url: e.url }, n0 = daysLeft(e.start);
    if (daysLeft(evEnd(e)) >= 0 && n0 <= 7) soon.push({ n: Math.max(n0, 0), kind: "Event", a: A, date: e.start, pre: "Event: ", note: n0 <= 0 ? "happening now" : "starts " + e.start });
    if (evEarly(e) && e.regDeadline) { const n = daysLeft(e.regDeadline); if (n >= 0 && n <= 7) soon.push({ n, kind: "Registration", a: A, date: e.regDeadline, pre: "Registration deadline: ", note: "closes " + e.regDeadline }); }
    if (evEarly(e) && e.role !== "Attending" && e.abstractDeadline) { const n = daysLeft(e.abstractDeadline); if (n >= 0 && n <= 7) soon.push({ n, kind: "Abstract", a: A, date: e.abstractDeadline, pre: "Abstract deadline: ", note: "due " + e.abstractDeadline }); }
  }
  soon.sort((x, y) => x.n - y.n);
  const follow = profs.filter(needsFollowUp).sort((a, b) => (sinceContact(b) ?? 999) - (sinceContact(a) ?? 999));
  const sites = allSites(), left = sites.filter(s => !isChecked(s));

  const chips = af("chips"); chips.innerHTML = "";
  const chip = (n, label, hot) => { const c = el("div", "chip" + (hot && n ? " hot" : "")); c.append(el("b", "", String(n)), el("span", "", label)); chips.appendChild(c); };
  chip(apps.filter(isOpen).length, "open applications");
  chip(soon.length, "due in 7 days", true);
  chip(apps.filter(a => ["Submitted", "Interview", "Offer", "Waitlisted", "Rejected"].includes(a.status)).length, "applied");
  const nIv = apps.filter(a => a.status === "Interview").length, nOf = apps.filter(a => a.status === "Offer").length;
  if (nIv) chip(nIv, "interviews"); if (nOf) chip(nOf, "offers");
  chip(events.filter(e => daysLeft(evEnd(e)) >= 0).length, "upcoming events");
  chip(profs.filter(p => p.status && p.status !== "Not contacted").length, "professors contacted");
  chip(profs.filter(p => p.status === "Replied").length, "replies");
  chip(follow.length, "need follow-up", true);
  chip((sites.length - left.length) + "/" + sites.length, "sites checked today");

  renderTimeline();
  const body = af("todayBody"); body.innerHTML = "";
  const section = (title, count) => { const sec = el("section", "tsec"); sec.appendChild(el("h2", "", title + (count !== undefined ? " (" + count + ")" : ""))); body.appendChild(sec); return sec; };
  const link = (href, label) => { const a = el("a", "", label); a.href = href; a.target = "_blank"; a.rel = "noopener"; return a; };

  if (soon.length) {
    const sec = section("Due in the next 7 days", soon.length);
    for (const x of soon) {
      const row = el("div", "trow");
      row.appendChild(el("span", "badge" + (x.n <= 3 ? " soon" : " warn"), dueText(x.n)));
      const g = el("div", "grow"); g.appendChild(el("b", "", (x.pre !== undefined ? x.pre : (x.kind === "Application" ? "" : x.kind + ": ")) + x.a.title));
      g.appendChild(el("div", "meta", x.a.institution + " · " + (x.note || (x.kind === "Interview" ? "Interview " + x.date : x.kind + " deadline " + x.date)))); row.appendChild(g);
      const href = x.a.url || x.a.otherLink; if (href) row.appendChild(link(href, "Open ↗"));
      sec.appendChild(row);
    }
  }
  if (follow.length) {
    const sec = section("Professors to follow up", follow.length);
    for (const p of follow) {
      const row = el("div", "trow"), n = sinceContact(p);
      row.appendChild(p.status === "Reminder needed" ? el("span", "badge soon", "Reminder needed") : el("span", "badge warn", n + " days, no reply"));
      const g = el("div", "grow"); g.appendChild(el("b", "", p.name));
      g.appendChild(el("div", "meta", [p.institution, p.country ? flag(p.country) + p.country : ""].filter(Boolean).join(" · "))); row.appendChild(g);
      if (p.email1) row.appendChild(link("mailto:" + p.email1, "Email ✉"));
      sec.appendChild(row);
    }
  }
  const tToday = todos.filter(t => t.date === todayStr()), tDone = tToday.filter(isDone).length;
  if (tToday.length) {
    const ts = section("To-do for today", tDone + "/" + tToday.length), bar = el("div", "bar big"), fill = el("i");
    fill.style.width = Math.round(tDone * 100 / tToday.length) + "%"; bar.appendChild(fill); ts.appendChild(bar);
    for (const t of tToday.filter(x => !isDone(x)).slice(0, 5)) { const r = el("div", "trow"); r.append(el("span", "grow", t.text), el("span", "tag", t.category)); r.lastChild.style.background = catColor(t.category); ts.appendChild(r); }
    const go = el("button", "small", "Open to-do"); go.style.marginTop = "6px"; go.onclick = () => showTab("todo"); ts.appendChild(go);
  } else if (new Date().getHours() >= 18) { const r = el("p", "meta", "Nothing planned for tomorrow yet? Open the To-do tab and plan it."); body.insertBefore(r, body.firstChild); }
  const sec = section("Sites");
  const row = el("div", "trow");
  if (left.length) {
    row.appendChild(el("span", "grow", left.length + " of " + sites.length + " sites still to check today."));
    const b = el("button", "small", "Show unchecked sites");
    b.onclick = () => { hideChecked = true; af("hideBtn").setAttribute("aria-pressed", "true"); showTab("sites"); render(); };
    row.appendChild(b);
  } else row.appendChild(el("span", "grow", "All sites checked today ✓"));
  sec.appendChild(row);
  if (!soon.length && !follow.length && !left.length) body.insertBefore(el("p", "meta", "You’re all caught up for today. 🎉"), body.firstChild);
  else if (!soon.length && !follow.length) body.insertBefore(el("p", "meta", "Nothing urgent: no deadlines in the next 7 days and no follow-ups due."), body.firstChild);
}

// ---------- applications ----------
const STATUSES = ["Interested", "Preparing", "Submitted", "Interview", "Offer", "Waitlisted", "Rejected", "Skipped"], LOR = ["Not required", "Pending", "Submitted"];
const CLOSED = ["Submitted", "Interview", "Offer", "Waitlisted", "Rejected", "Skipped"];   // no deadline pressure any more
let appStatus = "", appPri = "", appSort = "deadline", appShowArch = false, profShowArch = false;
const PRI = ["High", "Medium", "Low"];
const DEFAULT_DOCS = ["CV", "Statement of purpose", "Research proposal", "Transcripts", "English test", "References", "Passport copy", "Portal account"];
const getDocs = (a, def) => { try { const d = JSON.parse(a.docs || ""); if (Array.isArray(d) && d.length) return d; } catch (e) {} return (def || DEFAULT_DOCS).map(n => ({ n, d: 0 })); };
const openDocs = new Set();
function docsBlock(a, kind, def, label) {
  kind = kind || "app";
  const list = getDocs(a, def), got = list.filter(x => x.d).length;
  const det = el("details", "docs"); if (openDocs.has(a.id)) det.open = true;
  det.ontoggle = () => { if (det.open) openDocs.add(a.id); else openDocs.delete(a.id); };
  const bar = el("div", "bar"), fill = el("i"); fill.style.width = (list.length ? got * 100 / list.length : 0) + "%"; bar.appendChild(fill);
  det.append(el("summary", "", (label || "Documents") + " " + got + "/" + list.length), bar);
  const save = nl => change(kind, "update", a, { docs: JSON.stringify(nl) });
  list.forEach((x, i) => {
    const row = el("label", "docrow"), cb = el("input"); cb.type = "checkbox"; cb.checked = !!x.d;
    cb.onchange = () => save(list.map((y, j) => j === i ? { n: y.n, d: cb.checked ? 1 : 0 } : y));
    const rm = el("button", "rm2", "×"); rm.type = "button"; rm.title = "Remove this item";
    rm.onclick = e => { e.preventDefault(); save(list.filter((_, j) => j !== i)); };
    row.append(cb, el("span", "", x.n), rm); det.appendChild(row);
  });
  const add = el("button", "small", "+ Add item");
  add.onclick = () => { const n = (prompt("Document or task name:") || "").trim(); if (n) save(list.concat([{ n, d: 0 }])); };
  det.appendChild(add); return det;
}
af("appPri").onchange = e => { appPri = e.target.value; renderApps(); };
af("appSort").onchange = e => { appSort = e.target.value; renderApps(); };
af("appArchBtn").onclick = () => { appShowArch = !appShowArch; renderApps(); };
af("profArchBtn").onclick = () => { profShowArch = !profShowArch; renderProfs(); };
af("appFilter").onchange = e => { appStatus = e.target.value; renderApps(); };
function renderApps() {
  const list = af("appList"); list.innerHTML = "";
  const list0 = apps.filter(a => appShowArch || !isArch(a));
  af("appArchBtn").setAttribute("aria-pressed", appShowArch); af("appArchBtn").textContent = "Show archived (" + apps.filter(isArch).length + ")";
  const done = a => CLOSED.includes(a.status);
  const counts = {}; list0.forEach(a => { const st = a.status || "Interested"; counts[st] = (counts[st] || 0) + 1; });
  appStatus = fillSelect(af("appFilter"), "All statuses (" + list0.length + ")", STATUSES.map(st => [st, st + " (" + (counts[st] || 0) + ")"]), appStatus);
  const pc = {}; list0.forEach(a => { const q = a.priority || "Medium"; pc[q] = (pc[q] || 0) + 1; });
  appPri = fillSelect(af("appPri"), "All priorities", PRI.map(q => [q, q + " (" + (pc[q] || 0) + ")"]), appPri);
  const pr = a => PRI.indexOf(a.priority || "Medium");
  const sorted = list0.filter(a => (!appStatus || (a.status || "Interested") === appStatus) && (!appPri || (a.priority || "Medium") === appPri))
    .sort((a, b) => done(a) - done(b) || (appSort === "priority" ? pr(a) - pr(b) : 0) || (a.deadline || "").localeCompare(b.deadline || ""));
  if (!sorted.length) list.appendChild(el("p", "meta", list0.length ? "No positions with that status." : "No saved positions yet. Click “+ Save a position” when you find one."));
  for (const a of sorted) {
    const card = el("div", "card" + (["Skipped", "Rejected"].includes(a.status) ? " done" : "") + urgency(a.deadline, done(a)));
    card.dataset.id = a.id; if (isArch(a)) card.classList.add("done");
    const main = a.url || a.otherLink, h = el("h3"), t = el(main ? "a" : "span", "", a.title);
    if (main) { t.href = main; t.target = "_blank"; t.rel = "noopener"; }
    h.appendChild(t); card.appendChild(h);
    card.appendChild(el("div", "meta", [a.institution, a.topic].filter(Boolean).join("  ·  ")));
    const dl = daysLeft(a.deadline), r1 = el("div", "row");
    r1.append(el("span", "badge" + (dl >= 0 && dl <= 3 && !done(a) ? " soon" : ""), dueText(dl)), el("span", "meta", "Deadline " + a.deadline),
      el("span", "badge" + ({ High: " soon", Medium: " warn" }[a.priority || "Medium"] || ""), "Priority: " + (a.priority || "Medium")));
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
    const lp = profs.filter(x => x.appId === a.id);
    if (lp.length) card.appendChild(el("div", "meta", "Professor: " + lp.map(x => x.name).join(", ")));
    if (a.funding) card.appendChild(el("div", "meta", "Funding: " + a.funding));
    if (a.interview) { const n = daysLeft(a.interview); card.appendChild(el("div", "meta", "Interview: " + a.interview + (n >= 0 ? " · " + dueText(n) : " (past)"))); }
    card.appendChild(docsBlock(a));
    const r2 = el("div", "row");
    r2.append(selectOf(STATUSES, a.status || "Interested", "Status", v => {
      if (v === "Offer" && a.status !== "Offer") celebrate("Offer! 🎉 Congratulations!");
      else if (v === "Submitted" && a.status !== "Submitted") celebrate();
      else if (v === "Interview" && a.status !== "Interview") toast("Interview! 🎉 Good luck.");
      change("app", "update", a, { status: v });
    }),
              selectOf(LOR, a.lorStatus || "Not required", "Letter of recommendation", v => change("app", "update", a, { lorStatus: v }), "LoR: "),
              selectOf(PRI, a.priority || "Medium", "Priority", v => change("app", "update", a, { priority: v }), "Priority: "),
              el("span", "spacer"));
    for (const [href, label] of [[a.url, "Open page ↗"], [a.otherLink, "Ad link ↗"]]) {
      if (!href) continue;
      const op = el("a", "meta", label); op.href = href; op.target = "_blank"; op.rel = "noopener"; r2.appendChild(op);
    }
    const arch = el("button", "small", isArch(a) ? "Restore" : "Archive"); arch.onclick = () => change("app", "update", a, { archived: isArch(a) ? "" : "1" }); r2.appendChild(arch);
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
  for (const id of ["aTitle", "aInst", "aTopic", "aDead", "aUrl", "aLink", "aContact", "aEmail", "aNotes", "aLorDate", "aFund", "aInterview"]) af(id).value = "";
  af("aLor").value = "Not required"; lorToggle(); af("aPri").value = "Medium"; af("aDead").min = todayStr();
  appEditing = null; af("appTitle").textContent = "Save a position"; af("aErr").textContent = "";
  af("appDlg").showModal(); af("aTitle").focus();
};
af("aCancel").onclick = () => af("appDlg").close();
function editApp(a) {
  appEditing = a; af("appTitle").textContent = "Edit position"; af("aErr").textContent = "";
  const map = { aTitle: "title", aInst: "institution", aTopic: "topic", aDead: "deadline", aUrl: "url", aLink: "otherLink",
                aContact: "contact", aEmail: "email", aNotes: "notes", aLorDate: "lorDeadline", aFund: "funding", aInterview: "interview" };
  for (const [id, f] of Object.entries(map)) af(id).value = a[f] || "";
  af("aDead").removeAttribute("min"); af("aLor").value = a.lorStatus || "Not required"; lorToggle(); af("aPri").value = a.priority || "Medium";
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
                contact: v("aContact"), email, notes: v("aNotes"), lorStatus: lor, lorDeadline: lor === "Pending" ? af("aLorDate").value : "",
                priority: af("aPri").value, funding: v("aFund"), interview: af("aInterview").value };
  af("aSave").disabled = true; af("aSave").textContent = "Saving…";
  if (appEditing) await change("app", "update", appEditing, rec); else await addItem("app", Object.assign({ status: "Interested", docs: JSON.stringify(DEFAULT_DOCS.map(n => ({ n, d: 0 }))) }, rec));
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
  add("", "Not set"); groups(profs.concat(events), "country").forEach(c => add(c.label, c.label)); add(OTHER, "Other (type a new country)…");
  const m = selected && [...sel.options].find(o => o.value && o.value !== OTHER && key(o.value) === key(selected));
  sel.value = m ? m.value : "";
  af("pNewCountryBox").hidden = sel.value !== OTHER;
}
af("pCountry").onchange = () => { const o = af("pCountry").value === OTHER; af("pNewCountryBox").hidden = !o; if (o) af("pNewCountry").focus(); };
const PRANK = { "Reminder needed": 0, "Contacted": 1, "Reminded": 1, "Not contacted": 2, "Replied": 3 };
const addDays = (d, n) => { const [y, m, da] = d.split("-").map(Number); return new Date(y, m - 1, da + n).toLocaleDateString("en-CA"); };
function fillApps(sel) {
  const s = af("pApp"); s.innerHTML = "";
  const none = el("option", "", "None"); none.value = ""; s.appendChild(none);
  apps.slice().sort((a, b) => a.title.localeCompare(b.title)).forEach(a => { const o = el("option", "", a.title + " (" + a.institution + ")"); o.value = a.id; s.appendChild(o); });
  s.value = apps.some(a => a.id === sel) ? sel : "";
}
const lastContact = p => p.reminder2 || p.reminder1 || p.contactDate || "";
const sinceContact = p => lastContact(p) ? -daysLeft(lastContact(p)) : null;
const needsFollowUp = p => p.status === "Reminder needed" ||
  ((p.status === "Contacted" || p.status === "Reminded") && sinceContact(p) !== null && sinceContact(p) >= FOLLOW_UP_DAYS);
const profUrgency = p => p.status === "Reminder needed" ? " u-red" : needsFollowUp(p) ? " u-amber" : "";
function renderProfs() {
  const list = af("profList"); list.innerHTML = "";
  const list0 = profs.filter(p => profShowArch || !isArch(p));
  af("profArchBtn").setAttribute("aria-pressed", profShowArch); af("profArchBtn").textContent = "Show archived (" + profs.filter(isArch).length + ")";
  const noCountry = p => !(p.country || "").trim();
  const copts = groups(list0, "country").map(c => [key(c.label), flag(c.label) + c.label + " (" + c.n + ")"]);
  const missing = list0.filter(noCountry).length;
  if (missing) copts.push(["__none__", "Not set (" + missing + ")"]);
  profCountry = fillSelect(af("profCountry"), "All countries (" + list0.length + ")", copts, profCountry);
  const inCountry = list0.filter(p => !profCountry || (profCountry === "__none__" ? noCountry(p) : key(p.country) === profCountry));
  profInst = fillSelect(af("profInst"), "All universities (" + inCountry.length + ")",
    groups(inCountry, "institution").map(i => [key(i.label), i.label + " (" + i.n + ")"]), profInst);
  const visible = inCountry.filter(p => !profInst || key(p.institution) === profInst);
  const sorted = visible.sort((a, b) => (PRANK[a.status] ?? 2) - (PRANK[b.status] ?? 2) || lastContact(a).localeCompare(lastContact(b)) || a.name.localeCompare(b.name));
  if (!sorted.length) list.appendChild(el("p", "meta", list0.length ? "No professors match these filters." : "No professors yet. Click “+ Add professor”."));
  for (const p of sorted) {
    const card = el("div", "card" + (p.status === "Replied" ? " done" : "") + profUrgency(p));
    card.dataset.id = p.id; if (isArch(p)) card.classList.add("done");
    const h = el("h3"), t = el(p.url ? "a" : "span", "", p.name);
    if (p.url) { t.href = p.url; t.target = "_blank"; t.rel = "noopener"; }
    h.appendChild(t); card.appendChild(h);
    card.appendChild(el("div", "meta", [p.institution, p.country ? flag(p.country) + p.country : "", p.area].filter(Boolean).join("  ·  ")));
    const emails = [p.email1, p.email2].filter(Boolean);
    if (emails.length) {
      const c = el("div", "meta", "Email: ");
      emails.forEach((e, i) => { if (i) c.append("  ·  "); const m = el("a", "", e); m.href = "mailto:" + e; c.appendChild(m); });
      card.appendChild(c);
    }
    const pe = events.filter(ev => getProfIds(ev).includes(p.id));
    if (pe.length) card.appendChild(el("div", "meta", "Events: " + pe.map(x => x.name).join(", ")));
    const la = apps.find(x => x.id === p.appId);
    if (la) card.appendChild(el("div", "meta", "Position: " + la.title + " (" + la.institution + ")"));
    const tl = [];
    if (p.contactDate) tl.push("Contacted " + p.contactDate);
    if (p.reminder1) tl.push("Reminder 1: " + p.reminder1);
    if (p.reminder2) tl.push("Reminder 2: " + p.reminder2);
    if ((p.status === "Contacted" || p.status === "Reminded") && lastContact(p)) tl.push("Follow-up due " + addDays(lastContact(p), FOLLOW_UP_DAYS));
    if (tl.length) card.appendChild(el("div", "meta", tl.join("  ·  ")));
    const r1 = el("div", "row"), since = lastContact(p) ? -daysLeft(lastContact(p)) : null;
    if (p.status === "Reminder needed") r1.appendChild(el("span", "badge soon", "Reminder needed"));
    else if ((p.status === "Contacted" || p.status === "Reminded") && since !== null)
      r1.appendChild(el("span", "badge" + (since >= 7 ? " soon" : ""), since + (since === 1 ? " day" : " days") + " since last contact"));
    if (r1.children.length) card.appendChild(r1);
    card.appendChild(logBlock(p));
    const r2 = el("div", "row");
    r2.append(selectOf(PSTAT, p.status || "Not contacted", "Status", v => profStatus(p, v)), el("span", "spacer"));
    const mb = el("button", "small", "✉ Draft email"); mb.onclick = () => openMail(p); r2.appendChild(mb);
    const arch = el("button", "small", isArch(p) ? "Restore" : "Archive"); arch.onclick = () => change("prof", "update", p, { archived: isArch(p) ? "" : "1" }); r2.appendChild(arch);
    const edt = el("button", "small", "Edit"); edt.onclick = () => openProf(p);
    const del = el("button", "small", "Delete");
    del.onclick = () => { if (confirm('Delete "' + p.name + '" from your list?')) change("prof", "delete", p); };
    r2.append(edt, del); card.appendChild(r2); list.appendChild(card);
  }
}
const getLog = p => { try { const l = JSON.parse(p.log || "[]"); return Array.isArray(l) ? l : []; } catch (e) { return []; } };
const openLogs = new Set();
const logAdd = (p, entry) => remote({ action: "logAdd", kind: "prof", id: p.id, entry }, () => { const l = getLog(p); l.push(entry); p.log = JSON.stringify(l); });
const logDel = (p, i) => remote({ action: "logDel", kind: "prof", id: p.id, i }, () => { const l = getLog(p); l.splice(i, 1); p.log = JSON.stringify(l); });
function logBlock(p) {
  const log = getLog(p), det = el("details", "docs");
  if (openLogs.has(p.id)) det.open = true;
  det.ontoggle = () => { if (det.open) openLogs.add(p.id); else openLogs.delete(p.id); };
  det.appendChild(el("summary", "", "Conversation log (" + log.length + ")"));
  log.map((x, i) => ({ x, i })).sort((a, b) => b.x.d.localeCompare(a.x.d) || b.i - a.i).forEach(({ x, i }) => {
    const row = el("div", "docrow"), rm = el("button", "rm2", "×"); rm.type = "button"; rm.title = "Delete this note"; rm.onclick = () => logDel(p, i);
    row.append(el("span", "meta", x.d), el("span", "", x.t), rm); det.appendChild(row);
  });
  const form = el("div", "logadd"), d = el("input"), t = el("input"), add = el("button", "small", "Add note");
  d.type = "date"; d.value = todayStr(); t.type = "text"; t.maxLength = 300; t.placeholder = "e.g. replied, asked for my CV"; t.setAttribute("aria-label", "Note");
  const go = () => { const txt = t.value.trim(); if (!txt || !d.value) return; openLogs.add(p.id); logAdd(p, { d: d.value, t: txt }); };
  add.onclick = go; t.onkeydown = e => { if (e.key === "Enter") go(); };
  form.append(d, t, add); det.appendChild(form); return det;
}
function profStatus(p, v) {
  if (v === "Reminded") return openProf(p, "Reminded");
  const f = { status: v };
  if (v === "Contacted" && !p.contactDate) f.contactDate = todayStr();
  if (v === "Replied") toast("A reply, great news! 🎉");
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
  fillCountry(p ? p.country : ""); af("pNewCountry").value = ""; fillApps(p ? p.appId : "");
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
                reminder1: af("pRem1").value, reminder2: af("pRem2").value, appId: af("pApp").value };
  let country = af("pCountry").value === OTHER ? v("pNewCountry") : af("pCountry").value;
  if (af("pCountry").value === OTHER && !country) return err("Type the country name, or choose “Not set”.");
  const known = groups(profs.concat(events), "country").find(c => key(c.label) === key(country));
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

// ---------- email drafts ----------
const DEFAULT_TPL = {
  myname: "",
  s1: "Prospective PhD student interested in {area}",
  b1: "Dear Professor {last},\n\nI hope this message finds you well. My name is {myname}, and I am writing to ask whether you have openings for PhD students in your group at {institution}. I am particularly interested in {area}, and I would be glad to share my CV and research background.\n\nThank you very much for your time and consideration.\n\nBest regards,\n{myname}",
  s2: "Re: Prospective PhD student interested in {area}",
  b2: "Dear Professor {last},\n\nI am following up on my earlier email (sent {date}) about possible PhD opportunities in your group at {institution}. I understand how busy you must be, and I would be grateful for even a brief reply.\n\nThank you again for your time.\n\nBest regards,\n{myname}"
};
const getTpl = () => Object.assign({}, DEFAULT_TPL, settings.templates || {});
const lastName = n => (n || "").replace(/^(prof\.?|professor|dr\.?)\s+/i, "").trim().split(/\s+/).pop();
const fillTpl = (t, p) => t.replace(/\{(\w+)\}/g, (_, k) => ({ name: p.name, last: lastName(p.name), institution: p.institution, country: p.country || "",
  area: p.area || "your area of research", date: lastContact(p) || "earlier", myname: getTpl().myname || "[Your name]" })[k] ?? "{" + k + "}");
async function copyText(t) {
  try { await navigator.clipboard.writeText(t); return true; }
  catch (e) {
    const ta = el("textarea"); ta.value = t; ta.style.cssText = "position:fixed;opacity:0"; document.body.appendChild(ta); ta.select();
    let ok = false; try { ok = document.execCommand("copy"); } catch (_) {} ta.remove(); return ok;
  }
}
let mailProf = null;
function draft() {
  const t = getTpl(), k = af("mTpl").value === "first" ? ["s1", "b1"] : ["s2", "b2"];
  af("mSub").value = fillTpl(t[k[0]], mailProf); af("mBody").value = fillTpl(t[k[1]], mailProf);
}
function openMail(p) {
  mailProf = p; af("mTpl").value = (!p.status || p.status === "Not contacted") ? "first" : "follow";
  af("mTo").value = p.email1 || p.email2 || ""; af("mMsg").textContent = ""; draft(); af("mailDlg").showModal();
}
async function afterSend() {
  const p = mailProf, t = todayStr();
  if (!p.status || p.status === "Not contacted") {
    if (confirm("Mark " + p.name + " as Contacted today?")) { await change("prof", "update", p, { status: "Contacted", contactDate: t }); await logAdd(p, { d: t, t: "Emailed (first contact)" }); }
  } else if (af("mTpl").value === "follow" && p.status !== "Replied") {
    if (confirm("Log today as a reminder to " + p.name + "?")) { const second = !!p.reminder1; await change("prof", "update", p, Object.assign({ status: "Reminded" }, second ? { reminder2: t } : { reminder1: t })); await logAdd(p, { d: t, t: second ? "Sent reminder 2" : "Sent reminder 1" }); }
  }
}
af("mTpl").onchange = draft;
af("mClose").onclick = () => af("mailDlg").close();
af("mCopySub").onclick = async () => { af("mMsg").textContent = (await copyText(af("mSub").value)) ? "Subject copied." : "Copy failed: select the text and press Ctrl+C."; };
af("mCopyBody").onclick = async () => { const ok = await copyText(af("mBody").value); af("mMsg").textContent = ok ? "Message copied." : "Copy failed: select the text and press Ctrl+C."; if (ok) setTimeout(afterSend, 300); };
af("mOpen").onclick = () => {
  const url = "mailto:" + af("mTo").value.trim() + "?subject=" + encodeURIComponent(af("mSub").value) + "&body=" + encodeURIComponent(af("mBody").value);
  if (url.length > 1900) { af("mMsg").textContent = "Too long for an email app link. Use “Copy message” and paste it into your email."; return; }
  location.href = url; setTimeout(afterSend, 600);
};
const TPLF = { tMy: "myname", tS1: "s1", tB1: "b1", tS2: "s2", tB2: "b2" };
af("mTplEdit").onclick = () => { const t = getTpl(); for (const [id, k] of Object.entries(TPLF)) af(id).value = t[k]; af("tplDlg").showModal(); };
af("tCancel").onclick = () => af("tplDlg").close();
af("tReset").onclick = () => { for (const [id, k] of Object.entries(TPLF)) af(id).value = DEFAULT_TPL[k]; };
af("tSave").onclick = () => {
  const t = {}; for (const [id, k] of Object.entries(TPLF)) t[k] = af(id).value;
  saveSetting("templates", t); af("tplDlg").close(); if (mailProf) draft();
};

// ---------- to-do ----------
const TD_CATS = ["Professor", "Application", "Event", "Project", "Reading", "Other"];
const CAT_COLORS = ["#2f4cdd", "#0f8b8d", "#d6336c", "#7a4fc7", "#c2761a", "#2a7f4f", "#a63d8e", "#3b6ea5"];
const catColor = c => { const i = TD_CATS.indexOf(c); if (i >= 0) return CAT_COLORS[i]; let h = 0; for (const ch of c) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return CAT_COLORS[h % CAT_COLORS.length]; };
const TKEY = "astroJobsTodoPrefs.v1", todoPrefs = { target: 70, cats: [] };
try { Object.assign(todoPrefs, JSON.parse(localStorage.getItem(TKEY) || "{}")); } catch (e) {}
const saveTodoPrefs = () => { try { localStorage.setItem(TKEY, JSON.stringify(todoPrefs)); } catch (e) {} };
let tdDate = null, tdRange = 7, tdEditing = null, tdLastDay = todayStr(), tdStatsOpen = false, tdRating = 0, tdQuickCat = "Other";
const curDay = () => tdDate || todayStr();
const isDone = t => t.done === "1" || t.done === 1 || t.done === true;
const dayTasks = d => todos.filter(t => t.date === d);
const catList = () => { const seen = new Set(), out = []; TD_CATS.concat(todoPrefs.cats || [], groups(todos, "category").map(g => g.label)).forEach(c => { if (c && !seen.has(key(c))) { seen.add(key(c)); out.push(c); } }); return out; };
const dayStat = d => { const l = dayTasks(d), n = l.filter(isDone).length; return { total: l.length, done: n, pct: l.length ? Math.round(n * 100 / l.length) : null }; };
function taskLink(t) {
  const L = { prof: [profs, "profs", x => x.name], app: [apps, "apps", x => x.title], event: [events, "events", x => x.name] }[t.linkKind];
  const item = L && L[0].find(x => x.id === t.linkId); return item ? { label: L[2](item), go: () => jump(L[1], item.id) } : null;
}
function toggleTask(t, on) {
  change("todo", "update", t, { done: on ? "1" : "", doneAt: on ? new Date().toISOString() : "" });
  if (!on) return;
  const day = todayStr();
  if (t.linkKind === "prof") {
    const p = profs.find(x => x.id === t.linkId); if (!p) return;
    if ((!p.status || p.status === "Not contacted") && confirm("Mark " + p.name + " as Contacted today?"))
      change("prof", "update", p, { status: "Contacted", contactDate: day }).then(() => logAdd(p, { d: day, t: "Contacted (from to-do)" }));
    else if ((p.status === "Reminder needed" || p.status === "Contacted" || p.status === "Reminded") && confirm("Log today as a reminder to " + p.name + "?")) {
      const second = !!p.reminder1;
      change("prof", "update", p, Object.assign({ status: "Reminded" }, second ? { reminder2: day } : { reminder1: day })).then(() => logAdd(p, { d: day, t: second ? "Sent reminder 2 (from to-do)" : "Sent reminder 1 (from to-do)" }));
    }
  }
  if (t.linkKind === "app") {
    const a = apps.find(x => x.id === t.linkId);
    if (a && (a.status === "Interested" || a.status === "Preparing") && confirm('Mark "' + a.title + '" as Submitted?')) { celebrate(); change("app", "update", a, { status: "Submitted" }); }
  }
}
const addTask = (text, category, extra, day) => addItem("todo", Object.assign({ date: day || curDay(), text, category: category || "Other", linkKind: "", linkId: "", priority: "", note: "", done: "", doneAt: "", postponed: "0" }, extra || {}));
function renderTodo() {
  const day = curDay(), t0 = todayStr();
  af("tdLabel").textContent = (day === t0 ? "Today · " : day === addDays(t0, 1) ? "Tomorrow · " : day === addDays(t0, -1) ? "Yesterday · " : "") + fmtD(day, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
  af("tdPick").value = day;
  const cats = catList(); tdQuickCat = cats.includes(tdQuickCat) ? tdQuickCat : "Other";
  const cs = af("tdCat"); cs.innerHTML = ""; cats.forEach(c => { const o = el("option", "", c); o.value = c; cs.appendChild(o); });
  const nw = el("option", "", "＋ New category…"); nw.value = "__new__"; cs.appendChild(nw); cs.value = tdQuickCat;
  const PR = { High: 0, Medium: 1, Low: 2 };
  const list = dayTasks(day).map((t, i) => ({ t, i })).sort((a, b) => isDone(a.t) - isDone(b.t) || (PR[a.t.priority] ?? 3) - (PR[b.t.priority] ?? 3) || a.i - b.i).map(x => x.t);
  const total = list.length, done = list.filter(isDone).length, pct = total ? Math.round(done * 100 / total) : 0;
  const pg = af("tdProgress"); pg.innerHTML = "";
  pg.appendChild(el("div", "meta", total ? done + " of " + total + " done · " + pct + "%" + (pct === 100 ? " 🎉" : "") : "No tasks planned for this day yet."));
  const bar = el("div", "bar big"), fill = el("i"); fill.style.width = pct + "%"; bar.appendChild(fill); pg.appendChild(bar);
  const byCat = groups(list, "category");
  if (byCat.length > 1) { const r = el("div", "row"); r.style.marginTop = "6px"; byCat.forEach(c => { const l = list.filter(x => x.category === c.label); const g = el("span", "tag", c.label + " " + l.filter(isDone).length + "/" + l.length); g.style.background = catColor(c.label); r.appendChild(g); }); pg.appendChild(r); }

  const box = af("tdList"); box.innerHTML = "";
  if (!total) box.appendChild(el("p", "meta", "Type a task above, or use “Suggest tasks” to pick from your professors, applications and events."));
  for (const t of list) {
    const row = el("div", "trow" + (isDone(t) ? " tdone" : "")), cb = el("input"); cb.type = "checkbox"; cb.checked = isDone(t); cb.setAttribute("aria-label", "Done: " + t.text);
    cb.onchange = () => toggleTask(t, cb.checked);
    const g = el("div", "grow"), tt = el("div", "tt", t.text); g.appendChild(tt);
    const lk = taskLink(t); if (lk) { const b = el("button", "small", "→ " + lk.label); b.style.marginTop = "4px"; b.onclick = lk.go; g.appendChild(b); }
    if (t.note) g.appendChild(el("div", "meta", t.note));
    const cat = el("span", "tag", t.category); cat.style.background = catColor(t.category);
    row.append(cb, g, cat);
    if (t.priority) row.appendChild(el("span", "badge" + (t.priority === "High" ? " soon" : t.priority === "Medium" ? " warn" : ""), t.priority));
    if (Number(t.postponed) > 0) row.appendChild(el("span", "badge warn", "postponed " + t.postponed + "×"));
    const ed = el("button", "small", "Edit"); ed.onclick = () => openTask(t);
    const rm = el("button", "small", "×"); rm.title = "Delete task"; rm.setAttribute("aria-label", "Delete " + t.text); rm.onclick = () => change("todo", "delete", t);
    row.append(ed, rm); box.appendChild(row);
  }
  const act = af("tdActions"); act.innerHTML = "";
  const open = list.filter(x => !isDone(x));
  if (open.length) {
    const target = day < t0 ? t0 : addDays(day, 1), c = el("button", "small", "Carry over " + open.length + " unfinished → " + (target === t0 ? "today" : target === addDays(t0, 1) ? "tomorrow" : target));
    c.onclick = () => remote({ action: "todoMove", kind: "todo", ids: open.map(x => x.id), to: target }, () => open.forEach(x => { x.date = target; x.postponed = String((Number(x.postponed) || 0) + 1); }));
    const cu = el("button", "small", "Clear unfinished"); cu.onclick = () => { if (confirm("Delete the " + open.length + " unfinished task(s) of this day?")) remote({ action: "todoClear", kind: "todo", date: day, mode: "unfinished" }, () => { todos = todos.filter(x => !(x.date === day && !isDone(x))); }); };
    act.append(c, cu);
  }
  if (done) { const ct = el("button", "small", "Clear ticks"); ct.onclick = () => remote({ action: "todoClear", kind: "todo", date: day, mode: "ticks" }, () => list.forEach(x => { x.done = ""; x.doneAt = ""; })); act.appendChild(ct); }
  renderReview(day); renderTodoStats();
}
function renderReview(day) {
  const box = af("tdReview"); box.innerHTML = "";
  const rv = reviews.find(r => r.date === day) || {}, det = el("details", "docs"); det.open = !!rv.date || day === todayStr();
  det.appendChild(el("summary", "", "Day review" + (rv.rating ? " · " + "★".repeat(Number(rv.rating)) : "")));
  tdRating = Number(rv.rating) || 0;
  const stars = el("div", "stars"), btns = [1, 2, 3, 4, 5].map(n => { const b = el("button", "", "★"); b.type = "button"; b.setAttribute("aria-label", n + " star" + (n > 1 ? "s" : ""));
    b.onclick = () => { tdRating = tdRating === n ? 0 : n; btns.forEach((x, i) => x.setAttribute("aria-pressed", i < tdRating)); }; stars.appendChild(b); return b; });
  btns.forEach((x, i) => x.setAttribute("aria-pressed", i < tdRating));
  const good = el("textarea"), imp = el("textarea"); good.placeholder = "What went well today?"; imp.placeholder = "What should I improve?"; good.value = rv.good || ""; imp.value = rv.improve || ""; good.maxLength = imp.maxLength = 400;
  const nx = (rv.next || "").split(" | "), nin = [0, 1, 2].map(i => { const x = el("input"); x.type = "text"; x.maxLength = 120; x.placeholder = "Top " + (i + 1) + " for tomorrow"; x.value = nx[i] || ""; return x; });
  const save = el("button", "primary", "Save review"), toTom = el("button", "small", "Add top 3 to tomorrow’s list");
  const payload = () => ({ action: "reviewSet", kind: "review", date: day, rating: String(tdRating || ""), good: good.value.trim(), improve: imp.value.trim(), next: nin.map(x => x.value.trim()).filter(Boolean).join(" | ") });
  const keep = () => { const r = payload(); return remote(r, () => { const i = reviews.findIndex(x => x.date === day); if (i >= 0) Object.assign(reviews[i], r); else reviews.push(Object.assign({ id: "local-" + Date.now() }, r)); }); };
  save.onclick = async () => { await keep(); toast("Review saved."); };
  toTom.onclick = async () => { await keep(); const tom = addDays(day, 1); for (const x of nin.map(i => i.value.trim()).filter(Boolean)) await addTask(x, "Other", {}, tom); toast("Added to " + fmtD(tom, { day: "numeric", month: "short" }) + "."); };
  const g = el("div", "rvgrid"); g.append(stars, good, imp, ...nin); const r = el("div", "row"); r.append(save, toTom); r.style.marginTop = "8px";
  det.append(g, r); box.appendChild(det);
}
function renderTodoStats() {
  const box = af("tdStats"); box.innerHTML = "";
  const det = el("details", "docs"); det.open = tdStatsOpen; det.style.marginTop = "14px"; det.ontoggle = () => { tdStatsOpen = det.open; };
  det.appendChild(el("summary", "", "Progress & analysis"));
  const ctl = el("div", "row"); ctl.style.margin = "8px 0";
  const rg = el("select", "filter"), tg = el("select", "filter");
  [7, 14, 30].forEach(n => { const o = el("option", "", "Last " + n + " days"); o.value = n; rg.appendChild(o); }); rg.value = tdRange; rg.onchange = () => { tdRange = Number(rg.value); renderTodoStats(); };
  [50, 70, 80, 100].forEach(n => { const o = el("option", "", "Streak target: " + n + "%"); o.value = n; tg.appendChild(o); }); tg.value = todoPrefs.target; tg.onchange = () => { todoPrefs.target = Number(tg.value); saveTodoPrefs(); renderTodoStats(); };
  ctl.append(rg, tg); det.appendChild(ctl);
  const t0 = todayStr(), days = Array.from({ length: tdRange }, (_, i) => addDays(t0, i - (tdRange - 1))), st = days.map(d => Object.assign({ d }, dayStat(d)));
  const planned = st.filter(x => x.total), avg = planned.length ? Math.round(planned.reduce((a, x) => a + x.pct, 0) / planned.length) : null;
  let streak = 0; for (let i = days.length - 1; i >= 0; i--) { const x = st[i]; if (x.total && x.pct >= todoPrefs.target) streak++; else if (i === days.length - 1 && x.pct !== 100) continue; else break; }
  const chart = el("div", "chart"), labels = el("div", "clabels");
  st.forEach((x, i) => { const b = el("div", "cbar " + (x.total ? (x.pct >= 80 ? "high" : x.pct >= 50 ? "mid" : "low") : "none")); b.style.height = (x.total ? Math.max(x.pct, 4) : 3) + "%";
    b.title = fmtD(x.d, { weekday: "short", day: "numeric", month: "short" }) + ": " + (x.total ? x.done + "/" + x.total + " (" + x.pct + "%)" : "nothing planned"); chart.appendChild(b);
    labels.appendChild(el("span", "", tdRange <= 14 || i % 5 === 0 || i === st.length - 1 ? String(Number(x.d.slice(8))) : "")); });
  det.append(chart, labels);
  const chips = el("div", "chips"), chip = (v, l) => { const c = el("div", "chip"); c.append(el("b", "", String(v)), el("span", "", l)); chips.appendChild(c); };
  chip(avg === null ? "–" : avg + "%", "average completion"); chip(planned.length + "/" + tdRange, "days planned");
  if (planned.length) { const best = planned.reduce((a, x) => x.pct > a.pct ? x : a), worst = planned.reduce((a, x) => x.pct < a.pct ? x : a);
    chip(best.pct + "%", "best · " + fmtD(best.d, { day: "numeric", month: "short" })); chip(worst.pct + "%", "lowest · " + fmtD(worst.d, { day: "numeric", month: "short" })); }
  chip(streak, "day streak (≥ " + todoPrefs.target + "%)");
  const rts = reviews.filter(r => days.includes(r.date) && Number(r.rating)); if (rts.length) chip((rts.reduce((a, r) => a + Number(r.rating), 0) / rts.length).toFixed(1) + " ★", "average day rating");
  det.appendChild(chips);
  const inRange = todos.filter(t => days.includes(t.date)), cat = groups(inRange, "category");
  if (cat.length) { det.appendChild(el("h2", "", "By category")); cat.forEach(c => { const l = inRange.filter(t => t.category === c.label), d = l.filter(isDone).length, p = Math.round(d * 100 / l.length);
    const r = el("div", "trow"), b = el("div", "bar"), f = el("i"); f.style.width = p + "%"; f.style.background = catColor(c.label); b.style.flex = "1"; b.style.minWidth = "80px"; b.appendChild(f);
    r.append(el("span", "", c.label), b, el("span", "meta", d + "/" + l.length + " · " + p + "%")); det.appendChild(r); }); }
  const pp = inRange.filter(t => Number(t.postponed) > 0).sort((a, b) => Number(b.postponed) - Number(a.postponed)).slice(0, 5);
  if (pp.length) { det.appendChild(el("h2", "", "Most postponed")); pp.forEach(t => { const r = el("div", "trow"); r.append(el("span", "grow", t.text), el("span", "badge warn", t.postponed + "×")); det.appendChild(r); }); }
  det.appendChild(el("p", "meta", "Based on the last 60 days saved in the dashboard. Your Google Sheet keeps the full history."));
  box.appendChild(det);
}
af("tdPrev").onclick = () => { tdDate = addDays(curDay(), -1); renderTodo(); };
af("tdNext").onclick = () => { tdDate = addDays(curDay(), 1); renderTodo(); };
af("tdToday").onclick = () => { tdDate = null; renderTodo(); };
af("tdTomorrow").onclick = () => { tdDate = addDays(todayStr(), 1); renderTodo(); af("tdQuick").focus(); };
af("tdPick").onchange = () => { if (af("tdPick").value) { tdDate = af("tdPick").value === todayStr() ? null : af("tdPick").value; renderTodo(); } };
af("tdCat").onchange = () => {
  if (af("tdCat").value === "__new__") { const n = (prompt("New category name:") || "").trim(); if (n) { todoPrefs.cats = (todoPrefs.cats || []).concat([n]); saveTodoPrefs(); tdQuickCat = n; } }
  else tdQuickCat = af("tdCat").value; renderTodo();
};
const quickAdd = async () => { const t = af("tdQuick").value.trim(); if (!t) return; af("tdQuick").value = ""; await addTask(t, tdQuickCat); af("tdQuick").focus(); };
af("tdAdd").onclick = quickAdd; af("tdQuick").onkeydown = e => { if (e.key === "Enter") quickAdd(); };
function fillLinkItems(kind, selected) {
  const s = af("tLinkItem"); s.innerHTML = ""; s.hidden = !kind; if (!kind) return;
  const src = { prof: liveProfs().map(p => [p.id, p.name + (p.institution ? " (" + p.institution + ")" : "")]), app: liveApps().map(a => [a.id, a.title + " (" + a.institution + ")"]), event: liveEvents().map(e => [e.id, e.name])}[kind];
  src.sort((a, b) => a[1].localeCompare(b[1])).forEach(([v, l]) => { const o = el("option", "", l); o.value = v; s.appendChild(o); });
  if (!src.length) { const o = el("option", "", "(none saved yet)"); o.value = ""; s.appendChild(o); } if (selected) s.value = selected;
}
af("tLinkKind").onchange = () => fillLinkItems(af("tLinkKind").value);
af("tCat").onchange = () => { const o = af("tCat").value === OTHER; af("tNewCatBox").hidden = !o; if (o) af("tNewCat").focus(); };
function openTask(t) {
  tdEditing = t || null; af("tdTitle").textContent = t ? "Edit task" : "Add a task"; af("tErr").textContent = "";
  af("tText").value = t ? t.text : af("tdQuick").value.trim(); fillPick("tCat", "tNewCatBox", catList(), t ? t.category : tdQuickCat, ""); af("tNewCat").value = "";
  af("tLinkKind").value = t ? (t.linkKind || "") : ""; fillLinkItems(af("tLinkKind").value, t && t.linkId);
  af("tPri").value = t ? (t.priority || "") : ""; af("tNote").value = t ? (t.note || "") : ""; af("tdDlg").showModal(); af("tText").focus();
}
af("tdDetail").onclick = () => openTask(null); af("tCancel2").onclick = () => af("tdDlg").close();
af("tSave2").onclick = async () => {
  const v = id => af(id).value.trim(); if (!v("tText")) return af("tErr").textContent = "Write the task.";
  let cat = af("tCat").value === OTHER ? v("tNewCat") : af("tCat").value; if (!cat) return af("tErr").textContent = "Type the new category.";
  cat = catList().find(c => key(c) === key(cat)) || cat; if (!catList().includes(cat)) { todoPrefs.cats = (todoPrefs.cats || []).concat([cat]); saveTodoPrefs(); }
  const kind = af("tLinkKind").value, rec = { text: v("tText"), category: cat, linkKind: kind, linkId: kind ? af("tLinkItem").value : "", priority: af("tPri").value, note: v("tNote") };
  tdQuickCat = cat; af("tdDlg").close();
  if (tdEditing) await change("todo", "update", tdEditing, rec); else { af("tdQuick").value = ""; await addTask(rec.text, rec.category, rec); }
};
function suggestions(day) {
  const have = new Set(dayTasks(day).map(t => t.linkKind + ":" + t.linkId + ":" + t.text)), out = [];
  const add = (text, category, linkKind, linkId, why) => { if (!have.has(linkKind + ":" + linkId + ":" + text)) out.push({ text, category, linkKind, linkId, why }); };
  let nc = 0;
  for (const p of liveProfs()) {
    if (needsFollowUp(p)) add((p.status === "Reminder needed" ? "Send a reminder to " : "Follow up with ") + p.name, "Professor", "prof", p.id, p.status === "Reminder needed" ? "reminder needed" : sinceContact(p) + " days without a reply");
    else if ((!p.status || p.status === "Not contacted") && nc++ < 8) add("Contact " + p.name, "Professor", "prof", p.id, "not contacted yet");
  }
  for (const a of liveApps()) {
    if (!CLOSED.includes(a.status) && a.deadline) { const n = daysLeft(a.deadline); if (n >= 0 && n <= 14) add((a.status === "Preparing" ? "Finish and submit: " : "Work on: ") + a.title, "Application", "app", a.id, "deadline in " + n + " day" + (n === 1 ? "" : "s")); }
    if (!CLOSED.includes(a.status) && a.lorStatus === "Pending" && a.lorDeadline) { const n = daysLeft(a.lorDeadline); if (n >= 0 && n <= 14) add("Chase the LoR for " + a.title, "Application", "app", a.id, "LoR due in " + n + " days"); }
    if (a.interview && !["Skipped", "Rejected"].includes(a.status)) { const n = daysLeft(a.interview); if (n >= 0 && n <= 14) add("Prepare for the interview: " + a.title, "Application", "app", a.id, "interview in " + n + " days"); }
  }
  for (const e of liveEvents()) if (evEarly(e)) {
    if (e.regDeadline) { const n = daysLeft(e.regDeadline); if (n >= 0 && n <= 14) add("Register for " + e.name, "Event", "event", e.id, "registration closes in " + n + " days"); }
    if (e.role !== "Attending" && e.abstractDeadline) { const n = daysLeft(e.abstractDeadline); if (n >= 0 && n <= 14) add("Submit the abstract for " + e.name, "Event", "event", e.id, "abstract due in " + n + " days"); }
  }
  return out;
}
let sugItems = [];
af("tdSuggest").onclick = () => {
  const day = curDay(); sugItems = suggestions(day); const box = af("sugList"); box.innerHTML = "";
  af("sugHelp").textContent = sugItems.length ? "Tick the ones to add to " + fmtD(day, { weekday: "long", day: "numeric", month: "short" }) + "." : "Nothing to suggest right now: no follow-ups, near deadlines or open registrations that aren’t already on this day’s list.";
  sugItems.forEach((x, i) => { const l = el("label", "docrow"), cb = el("input"); cb.type = "checkbox"; cb.dataset.i = i; const t = el("span", "", x.text); t.appendChild(el("small", "meta", "  · " + x.why)); l.append(cb, t); box.appendChild(l); });
  af("sugAdd").hidden = !sugItems.length; af("tdSugDlg").showModal();
};
af("sugClose").onclick = () => af("tdSugDlg").close();
af("sugAdd").onclick = async () => {
  const picks = [...af("sugList").querySelectorAll("input:checked")].map(c => sugItems[Number(c.dataset.i)]); af("tdSugDlg").close();
  for (const x of picks) await addTask(x.text, x.category, { linkKind: x.linkKind, linkId: x.linkId });
  if (picks.length) toast(picks.length + " task" + (picks.length > 1 ? "s" : "") + " added.");
};
const dayTick = () => { const t = todayStr(); if (t !== tdLastDay) { tdLastDay = t; renderTodo(); renderToday(); } };
setInterval(dayTick, 60000); document.addEventListener("visibilitychange", () => { if (!document.hidden) dayTick(); });
const tdKey = t => (t.date || "") + (t.text || "");
af("exTodo").onclick = () => downloadCsv("todo-history", ["Date", "Task", "Category", "Priority", "Done", "Done at", "Postponed", "Linked to", "Note"],
  todos.slice().sort((a, b) => a.date.localeCompare(b.date)).map(t => { const l = taskLink(t); return [t.date, t.text, t.category, t.priority, isDone(t) ? "yes" : "no", t.doneAt, t.postponed, l ? l.label : "", t.note]; }));
af("exReviews").onclick = () => downloadCsv("day-reviews", ["Date", "Rating", "Went well", "To improve", "Top 3 for tomorrow"],
  reviews.slice().sort((a, b) => a.date.localeCompare(b.date)).map(r => [r.date, r.rating, r.good, r.improve, r.next]));

// ---------- events ----------
const DEFAULT_TYPES = ["Conference", "Workshop", "Seminar / talk", "Summer school", "Webinar"];
const DEFAULT_EVDOCS = ["Abstract", "Registration", "Travel", "Accommodation", "Visa", "Poster or slides"];
const ROLES = ["Attending", "Giving a talk", "Presenting a poster"];
const EVSTAT = ["Interested", "Planning to attend", "Abstract submitted", "Registered", "Attended", "Not going"];
let evWhen = "", evStatus = "", evType = "", evCountry = "", evShowArch = false, evEditing = null;
const evEnd = e => e.end || e.start, evPast = e => daysLeft(evEnd(e)) < 0, evEarly = e => e.status === "Interested" || e.status === "Planning to attend";
const getProfIds = e => { try { const l = JSON.parse(e.profIds || "[]"); return Array.isArray(l) ? l : []; } catch (x) { return []; } };
const fmtD = (d, o) => { const [y, m, da] = d.split("-").map(Number); return new Date(y, m - 1, da).toLocaleDateString(undefined, o || { day: "numeric", month: "short", year: "numeric" }); };
function fmtRange(s, e) {
  if (!s) return ""; if (!e || e === s) return fmtD(s);
  const toDate = d => { const [y, m, da] = d.split("-").map(Number); return new Date(y, m - 1, da); };
  try { return new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric" }).formatRange(toDate(s), toDate(e)); }
  catch (x) { return fmtD(s) + " – " + fmtD(e); }
}
const typeLabels = () => { const seen = new Set(), out = []; DEFAULT_TYPES.concat(groups(events, "type").map(g => g.label)).forEach(l => { if (!seen.has(key(l))) { seen.add(key(l)); out.push(l); } }); return out; };
const openPost = new Set();
function postBlock(e) {
  const det = el("details", "docs"); if (openPost.has(e.id)) det.open = true;
  det.ontoggle = () => { if (det.open) openPost.add(e.id); else openPost.delete(e.id); };
  det.appendChild(el("summary", "", "After the event" + (e.postNotes ? " ✓" : "")));
  const ta = el("textarea"); ta.maxLength = 1200; ta.value = e.postNotes || ""; ta.placeholder = "What you learned, who you met, who to email…"; ta.setAttribute("aria-label", "Notes after the event");
  const save = el("button", "small", "Save notes"); save.style.marginTop = "6px";
  save.onclick = () => { openPost.add(e.id); change("event", "update", e, { postNotes: ta.value.trim() }); };
  det.append(ta, save); return det;
}
function renderEvents() {
  const list = af("evList"); list.innerHTML = "";
  af("evArchBtn").setAttribute("aria-pressed", evShowArch); af("evArchBtn").textContent = "Show archived (" + events.filter(isArch).length + ")";
  const base = events.filter(e => evShowArch || !isArch(e)), nPast = base.filter(evPast).length;
  evWhen = fillSelect(af("evWhen"), "Upcoming (" + (base.length - nPast) + ")", [["past", "Past (" + nPast + ")"], ["all", "All (" + base.length + ")"]], evWhen);
  const timed = base.filter(e => evWhen === "all" || (evWhen === "past" ? evPast(e) : !evPast(e)));
  const sc = {}; timed.forEach(e => { const st = e.status || "Interested"; sc[st] = (sc[st] || 0) + 1; });
  evStatus = fillSelect(af("evStatus"), "All statuses (" + timed.length + ")", EVSTAT.map(st => [st, st + " (" + (sc[st] || 0) + ")"]), evStatus);
  evType = fillSelect(af("evType"), "All types", groups(timed, "type").map(g => [key(g.label), g.label + " (" + g.n + ")"]), evType);
  evCountry = fillSelect(af("evCountry"), "All countries", groups(timed, "country").map(g => [key(g.label), flag(g.label) + g.label + " (" + g.n + ")"]), evCountry);
  const shown = timed.filter(e => (!evStatus || (e.status || "Interested") === evStatus) && (!evType || key(e.type) === evType) && (!evCountry || key(e.country) === evCountry))
    .sort((a, b) => evWhen === "past" ? b.start.localeCompare(a.start) : a.start.localeCompare(b.start));
  if (!shown.length) list.appendChild(el("p", "meta", events.length ? "No events match these filters." : "No events yet. Click “+ Add event”."));
  for (const e of shown) {
    const dead = evPast(e) || e.status === "Not going" || e.status === "Attended";
    const card = el("div", "card" + (e.status === "Not going" ? " done" : "") + urgency(e.start, dead));
    card.dataset.id = e.id; if (isArch(e)) card.classList.add("done");
    const h = el("h3"), t = el(e.url ? "a" : "span", "", e.name);
    if (e.url) { t.href = e.url; t.target = "_blank"; t.rel = "noopener"; }
    h.append(t, " ", el("span", "badge", e.type || "Event")); card.appendChild(h);
    const where = [e.city, e.country ? flag(e.country) + e.country : ""].filter(Boolean).join(", ");
    card.appendChild(el("div", "meta", [where, fmtRange(e.start, e.end)].filter(Boolean).join("  ·  ")));
    const r1 = el("div", "row"), n = daysLeft(e.start), nEnd = daysLeft(evEnd(e));
    r1.append(el("span", "badge" + (nEnd >= 0 && n <= 3 && !dead ? " soon" : ""), nEnd < 0 ? "Ended" : n <= 0 ? "Happening now" : n === 1 ? "Starts tomorrow" : "Starts in " + n + " days"), el("span", "badge", e.role || "Attending"));
    card.appendChild(r1);
    for (const [label, d, live] of [["Registration deadline", e.regDeadline, evEarly(e)], ["Abstract deadline", e.abstractDeadline, evEarly(e) && e.role !== "Attending"]]) {
      if (!d) continue; const k = daysLeft(d);
      card.appendChild(el("div", "meta", label + ": " + d + (k < 0 ? " (passed)" : live ? " · " + dueText(k) : "")));
    }
    if (e.fee || e.funding) card.appendChild(el("div", "meta", [e.fee && "Fee: " + e.fee, e.funding && "Funding: " + e.funding].filter(Boolean).join("  ·  ")));
    if (e.topic || e.organizer) card.appendChild(el("div", "meta", [e.topic, e.organizer && "Organiser: " + e.organizer].filter(Boolean).join("  ·  ")));
    if (e.contact || e.email) {
      const c = el("div", "meta", "Contact: "); if (e.contact) c.append(e.contact + (e.email ? " · " : ""));
      if (e.email) { const m = el("a", "", e.email); m.href = "mailto:" + e.email; c.appendChild(m); } card.appendChild(c);
    }
    if (e.notes) card.appendChild(el("div", "meta", e.notes));
    const meet = getProfIds(e).map(id => profs.find(p => p.id === id)).filter(Boolean);
    if (meet.length) card.appendChild(el("div", "meta", "Meet: " + meet.map(p => p.name).join(", ")));
    card.appendChild(docsBlock(e, "event", DEFAULT_EVDOCS, "Checklist"));
    card.appendChild(postBlock(e));
    const r2 = el("div", "row");
    r2.append(selectOf(EVSTAT, e.status || "Interested", "Status", v => change("event", "update", e, { status: v })),
              selectOf(ROLES, e.role || "Attending", "Your role", v => change("event", "update", e, { role: v }), "Role: "), el("span", "spacer"));
    if (e.url) { const op = el("a", "meta", "Open page ↗"); op.href = e.url; op.target = "_blank"; op.rel = "noopener"; r2.appendChild(op); }
    const arch = el("button", "small", isArch(e) ? "Restore" : "Archive"); arch.onclick = () => change("event", "update", e, { archived: isArch(e) ? "" : "1" });
    const edt = el("button", "small", "Edit"); edt.onclick = () => openEvent(e);
    const del = el("button", "small", "Delete"); del.onclick = () => { if (confirm('Delete "' + e.name + '"? This also removes its Calendar events.')) change("event", "delete", e); };
    r2.append(arch, edt, del); card.appendChild(r2); list.appendChild(card);
  }
}
["evWhen", "evStatus", "evType", "evCountry"].forEach(id => af(id).onchange = e => { ({ evWhen: v => evWhen = v, evStatus: v => evStatus = v, evType: v => evType = v, evCountry: v => evCountry = v })[id](e.target.value); renderEvents(); });
af("evArchBtn").onclick = () => { evShowArch = !evShowArch; renderEvents(); };
function fillPick(selId, boxId, labels, selected, none) {
  const sel = af(selId); sel.innerHTML = "";
  const add = (v, l) => { const o = el("option", "", l); o.value = v; sel.appendChild(o); };
  if (none) add("", none); labels.forEach(l => add(l, l)); add(OTHER, "Other (type a new one)…");
  const m = selected && [...sel.options].find(o => o.value && o.value !== OTHER && key(o.value) === key(selected));
  sel.value = m ? m.value : (none ? "" : sel.options[0].value); af(boxId).hidden = sel.value !== OTHER;
}
af("eType").onchange = () => { const o = af("eType").value === OTHER; af("eNewTypeBox").hidden = !o; if (o) af("eNewType").focus(); };
af("eCountry").onchange = () => { const o = af("eCountry").value === OTHER; af("eNewCountryBox").hidden = !o; if (o) af("eNewCountry").focus(); };
function openEvent(e) {
  evEditing = e || null; af("evTitle").textContent = e ? "Edit event" : "Add an event"; af("eErr").textContent = "";
  const map = { eName: "name", eCity: "city", eStart: "start", eEnd: "end", eReg: "regDeadline", eAbs: "abstractDeadline", eFee: "fee", eFund: "funding",
                eTopic: "topic", eOrg: "organizer", eUrl: "url", eContact: "contact", eEmail: "email", eNotes: "notes" };
  for (const [id, f] of Object.entries(map)) af(id).value = e ? (e[f] || "") : "";
  fillPick("eType", "eNewTypeBox", typeLabels(), e ? e.type : "Conference", "");
  fillPick("eCountry", "eNewCountryBox", groups(profs.concat(events), "country").map(g => g.label), e ? e.country : "", "Not set");
  af("eNewType").value = ""; af("eNewCountry").value = "";
  af("eRole").value = e ? (e.role || "Attending") : "Attending"; af("eStatus").value = e ? (e.status || "Interested") : "Interested";
  const sel = new Set(e ? getProfIds(e) : []), box = af("eProfs"); box.innerHTML = "";
  if (!profs.length) box.appendChild(el("span", "meta", "No professors saved yet."));
  profs.slice().sort((a, b) => a.name.localeCompare(b.name)).forEach(p => {
    const l = el("label", "docrow"), cb = el("input"); cb.type = "checkbox"; cb.value = p.id; cb.checked = sel.has(p.id);
    l.append(cb, el("span", "", p.name + (p.institution ? " (" + p.institution + ")" : ""))); box.appendChild(l);
  });
  af("evDlg").showModal(); af("eName").focus();
}
af("evAdd").onclick = () => openEvent(null);
af("eCancel").onclick = () => af("evDlg").close();
af("eSave").onclick = async () => {
  const err = m => { af("eErr").textContent = m; }, v = id => af(id).value.trim();
  if (!v("eName")) return err("Enter the event name.");
  if (!af("eStart").value) return err("Pick the start date.");
  if (af("eEnd").value && af("eEnd").value < af("eStart").value) return err("The end date is before the start date.");
  if (!okEmail(v("eEmail"))) return err("That email address doesn’t look right (or leave it blank).");
  let type = af("eType").value === OTHER ? v("eNewType") : af("eType").value, country = af("eCountry").value === OTHER ? v("eNewCountry") : af("eCountry").value;
  if (!type) return err("Type the new event type.");
  if (af("eCountry").value === OTHER && !country) return err("Type the country name, or choose “Not set”.");
  type = typeLabels().find(l => key(l) === key(type)) || type;
  const kc = groups(profs.concat(events), "country").find(g => key(g.label) === key(country)); if (kc) country = kc.label;
  const others = events.filter(x => x !== evEditing);
  if (others.some(x => key(x.name) === key(v("eName")) && x.start === af("eStart").value)) return err("This event (same name and start date) is already saved.");
  const rec = { name: v("eName"), type, city: v("eCity"), country, start: af("eStart").value, end: af("eEnd").value, regDeadline: af("eReg").value, abstractDeadline: af("eAbs").value,
                fee: v("eFee"), funding: v("eFund"), topic: v("eTopic"), organizer: v("eOrg"), url: httpify(v("eUrl")), contact: v("eContact"), email: v("eEmail"),
                role: af("eRole").value, status: af("eStatus").value, notes: v("eNotes"),
                profIds: JSON.stringify([...af("eProfs").querySelectorAll("input:checked")].map(c => c.value)) };
  af("eSave").disabled = true; af("eSave").textContent = "Saving…";
  if (evEditing) await change("event", "update", evEditing, rec);
  else await addItem("event", Object.assign({ docs: JSON.stringify(DEFAULT_EVDOCS.map(n => ({ n, d: 0 }))) }, rec));
  af("eSave").disabled = false; af("eSave").textContent = "Save"; af("evDlg").close();
};

// ---------- search everything ----------
function jump(tab, id) {
  const target = ({ apps, profs, events })[tab].find(x => x.id === id);
  if (target && isArch(target)) { if (tab === "apps") appShowArch = true; else if (tab === "events") evShowArch = true; else profShowArch = true; }
  if (tab === "apps") { appStatus = ""; appPri = ""; renderApps(); }
  else if (tab === "events") { evWhen = "all"; evStatus = ""; evType = ""; evCountry = ""; renderEvents(); }
  else { profCountry = ""; profInst = ""; renderProfs(); }
  showTab(tab); af("gResults").hidden = true;
  const card = document.querySelector("#" + ({ apps: "appList", profs: "profList", events: "evList" })[tab] + ' [data-id="' + CSS.escape(id) + '"]');
  if (card) { card.scrollIntoView({ block: "center", behavior: "smooth" }); card.classList.add("flash"); setTimeout(() => card.classList.remove("flash"), 2300); }
}
function runSearch() {
  const terms = af("gSearch").value.trim().toLowerCase().split(/\s+/).filter(Boolean), box = af("gResults");
  box.innerHTML = ""; if (!terms.length) { box.hidden = true; return; }
  const hit = (...v) => { const h = v.join(" ").toLowerCase(); return terms.every(t => h.includes(t)); };
  const groupsOut = [
    ["Sites", allSites().filter(s => hit(s.name, s.host, s.cat)).map(s => ({ label: s.name, sub: s.cat + " · opens in a new tab", go: () => window.open(s.url, "_blank", "noopener") }))],
    ["Applications", apps.filter(a => hit(a.title, a.institution, a.topic, a.notes, a.funding, a.contact, a.email, a.status)).map(a => ({ label: a.title, sub: a.institution + (isArch(a) ? " · archived" : "") + " · " + (a.status || "Interested") + " · deadline " + a.deadline, go: () => jump("apps", a.id) }))],
    ["Professors", profs.filter(p => hit(p.name, p.institution, p.area, p.country, p.email1, p.email2, p.status, p.log)).map(p => ({ label: p.name, sub: [p.institution, p.country, p.status, isArch(p) ? "archived" : ""].filter(Boolean).join(" · "), go: () => jump("profs", p.id) }))],
    ["Events", events.filter(e => hit(e.name, e.type, e.city, e.country, e.topic, e.organizer, e.notes, e.postNotes, e.status, e.fee, e.funding)).map(e => ({ label: e.name,
      sub: [e.type, [e.city, e.country].filter(Boolean).join(", "), fmtRange(e.start, e.end), evPast(e) ? "past" : "", isArch(e) ? "archived" : ""].filter(Boolean).join(" · "), go: () => jump("events", e.id) }))]
  ];
  let total = 0;
  for (const [title, items] of groupsOut) {
    if (!items.length) continue; total += items.length;
    box.appendChild(el("div", "gh", title + " (" + items.length + ")"));
    for (const it of items.slice(0, 6)) { const b = el("button", "gi", it.label); b.type = "button"; b.appendChild(el("small", "", it.sub)); b.onclick = it.go; box.appendChild(b); }
    if (items.length > 6) box.appendChild(el("div", "meta", "…and " + (items.length - 6) + " more. Add more words to narrow the search."));
  }
  if (!total) box.appendChild(el("div", "meta", "No matches."));
  box.hidden = false;
}
af("gSearch").oninput = runSearch; af("gSearch").onfocus = runSearch;
af("gSearch").onkeydown = e => {
  if (e.key === "Escape") { af("gSearch").value = ""; af("gResults").hidden = true; af("gSearch").blur(); }
  if (e.key === "Enter") { const first = af("gResults").querySelector(".gi"); if (first) first.click(); }
};
document.addEventListener("click", e => { if (!e.target.closest(".gs")) af("gResults").hidden = true; });
document.addEventListener("keydown", e => {
  if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); af("gSearch").focus(); }
});

// ---------- view dialog ----------
af("viewBtn").onclick = () => { af("vTheme").value = viewPrefs.theme; af("vFlags").checked = viewPrefs.flags; af("vCel").checked = viewPrefs.celebrate; af("viewDlg").showModal(); };
af("vClose").onclick = () => af("viewDlg").close();
af("vTheme").onchange = () => { viewPrefs.theme = af("vTheme").value; applyView(); };
af("vFlags").onchange = () => { viewPrefs.flags = af("vFlags").checked; applyView(); renderAll(); };
af("vCel").onchange = () => { viewPrefs.celebrate = af("vCel").checked; applyView(); };

// ---------- export ----------
function csvCell(v) { let t = String(v ?? ""); if (/^[=+\-@\t\r]/.test(t)) t = "'" + t; return '"' + t.replace(/"/g, '""') + '"'; }
function downloadCsv(name, header, rows) {
  const text = "\ufeff" + [header].concat(rows).map(r => r.map(csvCell).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a"); a.href = url; a.download = name + "-" + todayStr() + ".csv";
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1500);
}
af("expBtn").onclick = () => af("expDlg").showModal();
af("expClose").onclick = () => af("expDlg").close();
af("exApps").onclick = () => downloadCsv("applications",
  ["Title", "Institution", "Topic", "Deadline", "Priority", "Status", "LoR", "LoR deadline", "Interview", "Funding", "Documents done", "URL", "Other link", "Contact", "Email", "Notes", "Archived"],
  apps.slice().sort((a, b) => (a.deadline || "").localeCompare(b.deadline || "")).map(a => { const d = getDocs(a);
    return [a.title, a.institution, a.topic, a.deadline, a.priority || "Medium", a.status || "Interested", a.lorStatus || "Not required", a.lorDeadline, a.interview, a.funding,
            d.filter(x => x.d).length + "/" + d.length, a.url, a.otherLink, a.contact, a.email, a.notes, isArch(a) ? "yes" : ""]; }));
af("exProfs").onclick = () => downloadCsv("professors",
  ["Name", "Institution", "Country", "Area", "Email 1", "Email 2", "URL", "Status", "Contacted", "Reminder 1", "Reminder 2", "Follow-up due", "Linked application", "Archived", "Log"],
  profs.slice().sort((a, b) => (a.country || "").localeCompare(b.country || "") || a.institution.localeCompare(b.institution) || a.name.localeCompare(b.name)).map(p => {
    const la = apps.find(x => x.id === p.appId), fu = (p.status === "Contacted" || p.status === "Reminded") && lastContact(p) ? addDays(lastContact(p), FOLLOW_UP_DAYS) : "";
    return [p.name, p.institution, p.country, p.area, p.email1, p.email2, p.url, p.status, p.contactDate, p.reminder1, p.reminder2, fu, la ? la.title : "", isArch(p) ? "yes" : "", getLog(p).map(x => x.d + ": " + x.t).join(" | ")]; }));
af("exEvents").onclick = () => downloadCsv("events",
  ["Name", "Type", "City", "Country", "Start", "End", "Registration deadline", "Abstract deadline", "Fee", "Funding", "Role", "Status", "Topic", "Organiser", "URL", "Contact", "Email", "Checklist done", "Professors", "Notes", "After the event", "Archived"],
  events.slice().sort((a, b) => a.start.localeCompare(b.start)).map(e => { const d = getDocs(e, DEFAULT_EVDOCS);
    return [e.name, e.type, e.city, e.country, e.start, e.end, e.regDeadline, e.abstractDeadline, e.fee, e.funding, e.role, e.status, e.topic, e.organizer, e.url, e.contact, e.email,
            d.filter(x => x.d).length + "/" + d.length, getProfIds(e).map(id => (profs.find(p => p.id === id) || {}).name).filter(Boolean).join(" | "), e.notes, e.postNotes, isArch(e) ? "yes" : ""]; }));
af("exSites").onclick = () => downloadCsv("sites", ["Section", "Name", "URL"], allSites().map(s => [s.cat, s.name, s.url]));

// ---------- Google connection dialog ----------
const gmsg = (m, color) => { af("gMsg").style.color = color || "var(--muted)"; af("gMsg").textContent = m; };
af("appConn").onclick = af("profConn").onclick = af("evConn").onclick = af("tdConn").onclick = () => { af("gUrl").value = gurl; gmsg(""); af("connDlg").showModal(); };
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
  const isLocal = x => /^(local-|\d{12,})/.test(String(x.id)), la = apps.filter(isLocal), lp = profs.filter(isLocal), le = events.filter(isLocal), lt = todos.filter(isLocal);
  gurl = u; try { localStorage.setItem(LS.url, gurl); } catch (e) {}
  af("connDlg").close();
  if (!(await sync())) return;
  if (la.length + lp.length + le.length + lt.length) {
    if (confirm("Upload your " + (la.length + lp.length + le.length + lt.length) + " locally saved item(s) to Google?")) {
      for (const a of la) await sync(Object.assign({ action: "add", kind: "app" }, a));
      for (const p of lp) await sync(Object.assign({ action: "add", kind: "prof" }, p));
      for (const x of le) await sync(Object.assign({ action: "add", kind: "event" }, x));
      for (const x of lt) await sync(Object.assign({ action: "add", kind: "todo" }, x));
    } else { apps.push(...la); profs.push(...lp); events.push(...le); todos.push(...lt); persist(); renderAll(); }
  }
};

render();
renderAll();
setConn();
showTab("today");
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
