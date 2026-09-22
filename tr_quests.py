#!/usr/bin/env python3
"""
Tamriel Rebuilt quest scraper for UESP + standalone HTML checklist.
Output: tr_quests.json, tr_quests.csv, tr_quests.html
"""
import csv
import json
import re
import sys
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

BASE = "https://en.uesp.net"
PAGE = "Tamriel_Rebuilt:Quests"
HEADERS = {"User-Agent": "TR-quest-list-scraper/5.0 (personal, non-commercial use)"}

QUEST_HREF = re.compile(r"^/wiki/Tamriel_Rebuilt:[^#?]+$")
SKIP_TITLES = {"Tamriel_Rebuilt:Quests"}
HEADER_RE = re.compile(r"^(?P<giver>.+?)['’]s?\s+Quests\b[,\s]*(?P<place>.*)$")


def fetch_html() -> str:
    try:
        r = requests.get(
            f"{BASE}/w/api.php",
            params={
                "action": "parse",
                "page": PAGE,
                "prop": "text",
                "format": "json",
                "formatversion": 2,
                "redirects": 1,
            },
            headers=HEADERS,
            timeout=30,
        )
        r.raise_for_status()
        return r.json()["parse"]["text"]
    except (requests.RequestException, KeyError, ValueError) as e:
        print(f"[!] API request failed ({e}), falling back to plain HTML...", file=sys.stderr)
        r = requests.get(f"{BASE}/wiki/{PAGE}", headers=HEADERS, timeout=30)
        r.raise_for_status()
        return r.text


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def heading_text(tag) -> str:
    headline = tag.select_one(".mw-headline")
    if headline:
        text = headline.get_text()
    else:
        tag_copy = BeautifulSoup(str(tag), "html.parser")
        for edit in tag_copy.select(".mw-editsection, style, script"):
            edit.decompose()
        text = tag_copy.get_text()

    text = norm(text)
    return re.sub(r"^\d+(\.\d+)*\s*", "", text).strip()


def quest_link(scope):
    for a in scope.find_all("a", href=True):
        href = a["href"]
        if not QUEST_HREF.match(href) or "redlink=1" in href:
            continue
        if "new" in (a.get("class") or []):
            continue
        title = unquote(href.removeprefix("/wiki/"))
        if title in SKIP_TITLES or title.startswith("Tamriel_Rebuilt:Category"):
            continue
        return a
    return None


def parse_quests(html: str) -> list:
    soup = BeautifulSoup(html, "html.parser")
    for junk in soup.select("#toc, .toc, .navbox, .mw-editsection"):
        junk.decompose()

    rows, seen = [], set()
    h2 = h3 = None
    header = giver = place = ""
    q_id = 0

    for el in soup.select("h2, h3, h4, tr, li"):
        if el.name in ("h2", "h3", "h4"):
            text = heading_text(el)
            if el.name == "h2":
                h2 = text or "Other Quests"
                h3 = None
            else:
                h3 = text
            header = giver = place = ""
            continue

        if h2 is None:
            continue

        if el.name == "tr":
            if el.find("tr") or el.find("li"):
                continue
            text = norm(el.get_text())
            if not text:
                continue
            header = text
            m = HEADER_RE.match(text)
            giver, place = (m["giver"].strip(), m["place"].strip(" ,")) if m else ("", "")
            continue

        a = quest_link(el)
        if a is None or el.find_parent(["h2", "h3", "h4"]):
            continue

        full = norm(el.get_text())
        name = norm(a.get_text())
        if not full.startswith(name):
            continue

        description = full[len(name):].lstrip(" :–-").strip()
        key = (h2, h3, header, name)
        if key in seen:
            continue
        seen.add(key)

        q_id += 1
        rows.append(
            {
                "id": f"q_{q_id}",
                "section": h2,
                "group": h3 or h2 or "Other",
                "header": header,
                "giver": giver,
                "place": place,
                "name": name,
                "description": description,
                "url": BASE + a["href"],
            }
        )

    return rows


HTML_APP_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Quest Journal - Tamriel Rebuilt</title>
<script>
  (function () {
    var theme = "light";
    try {
      theme = localStorage.getItem("tr_theme") || "light";
    } catch (e) {}
    document.documentElement.dataset.theme = theme;
  })();
</script>
<style>
  :root {
    --bg: #e5dbc2;
    --bg-glass: rgba(229, 219, 194, 0.94);
    --paper: #f2ead6;
    --paper-2: #eadfc4;
    --ink: #2a2117;
    --muted: #6a5c46;
    --line: #b5a47c;
    --line-soft: rgba(110, 90, 50, 0.22);
    --accent: #2f5f52;
    --accent-ink: #f4efe1;
    --danger: #8a2431;
    --done-bg: #dbe6d0;
    --done-ink: #2f5f3a;
    --skip-bg: #ddd4be;
    --sub-s: 30%;
    --sub-l: 84%;
    --sub-fg-l: 20%;
    --bar-l: 40%;
    --shadow: 0 1px 3px rgba(60, 40, 10, 0.18);
    --serif: "Palatino Linotype", "Palatino", "Book Antiqua", "URW Palladio L", Georgia, serif;
    --sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    color-scheme: light;
  }
  :root[data-theme="dark"] {
    --bg: #1a1815;
    --bg-glass: rgba(26, 24, 21, 0.94);
    --paper: #24211c;
    --paper-2: #2d2923;
    --ink: #ebe3d0;
    --muted: #a89c85;
    --line: #4d4536;
    --line-soft: rgba(200, 180, 130, 0.14);
    --accent: #7fbfa9;
    --accent-ink: #11201b;
    --danger: #e08c96;
    --done-bg: #22342a;
    --done-ink: #9fd3b6;
    --skip-bg: #2a2722;
    --sub-s: 24%;
    --sub-l: 21%;
    --sub-fg-l: 84%;
    --bar-l: 55%;
    --shadow: 0 1px 3px rgba(0, 0, 0, 0.5);
    color-scheme: dark;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }
  html { scroll-padding-top: 14rem; }
  body {
    font-family: var(--serif);
    font-size: 16px;
    line-height: 1.55;
    background: var(--bg);
    color: var(--ink);
    padding-bottom: 4rem;
  }
  .hidden { display: none !important; }
  :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

  button {
    font-family: var(--sans);
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--ink);
    background: var(--paper-2);
    border: 1px solid var(--line);
    border-radius: 5px;
    padding: 0.35rem 0.7rem;
    cursor: pointer;
    transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
  }
  button:hover { background: var(--line-soft); }
  button.active { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
  button.btn-success { color: var(--done-ink); border-color: var(--done-ink); background: transparent; }
  button.btn-success:hover { background: var(--done-ink); color: var(--paper); }
  button.btn-danger { color: var(--danger); border-color: var(--danger); background: transparent; }
  button.btn-danger:hover { background: var(--danger); color: var(--paper); }

  .topbar {
    position: sticky;
    top: 0;
    z-index: 100;
    background: var(--bg-glass);
    backdrop-filter: blur(8px);
    border-bottom: 3px double var(--line);
    padding: 0.8rem 1.25rem 0.9rem;
  }
  .topbar-inner { max-width: 1040px; margin: 0 auto; display: grid; gap: 0.6rem; }
  .title-row { display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; flex-wrap: wrap; }
  h1 { font-size: 1.45rem; font-weight: 700; letter-spacing: 0.01em; }
  h1 small { font-size: 0.9rem; font-weight: 400; color: var(--muted); margin-left: 0.5rem; }
  .tools { display: flex; gap: 0.4rem; flex-wrap: wrap; }

  .bar { display: flex; height: 8px; background: var(--line-soft); border-radius: 4px; overflow: hidden; }
  #progressDone { background: var(--accent); width: 0; transition: width 0.3s ease; }
  #progressSkipped { background: var(--muted); opacity: 0.6; width: 0; transition: width 0.3s ease; }
  .stats { display: flex; justify-content: space-between; margin-top: 0.3rem; font-family: var(--sans); font-size: 0.8rem; color: var(--muted); font-variant-numeric: tabular-nums; }

  .controls { display: flex; gap: 0.6rem; flex-wrap: wrap; align-items: center; }
  input[type="search"] {
    flex: 1 1 240px;
    font-family: var(--sans);
    font-size: 0.9rem;
    color: var(--ink);
    background: var(--paper);
    border: 1px solid var(--line);
    border-radius: 5px;
    padding: 0.45rem 0.75rem;
  }
  .filter-btns { display: flex; }
  .filter-btns button { border-radius: 0; margin-left: -1px; }
  .filter-btns button:first-child { border-radius: 5px 0 0 5px; margin-left: 0; }
  .filter-btns button:last-child { border-radius: 0 5px 5px 0; }
  .count { font-weight: 400; opacity: 0.75; margin-left: 0.25rem; font-variant-numeric: tabular-nums; }

  main { max-width: 1040px; margin: 0 auto; padding: 0 1.25rem; }
  .kind-title {
    font-size: 1.6rem;
    font-weight: 700;
    margin: 2.2rem 0 0.9rem;
    padding-bottom: 0.3rem;
    border-bottom: 3px double var(--line);
  }
  #emptyState { max-width: 1040px; margin: 3rem auto; padding: 0 1.25rem; text-align: center; color: var(--muted); }

  summary { list-style: none; cursor: pointer; user-select: none; }
  summary::-webkit-details-marker { display: none; }
  .chev { display: inline-block; width: 1em; color: var(--muted); transition: transform 0.15s ease; }
  .chev::before { content: "\\25B8"; }
  details[open] > summary .chev { transform: rotate(90deg); }

  .badge {
    font-family: var(--sans);
    font-size: 0.75rem;
    font-weight: 600;
    padding: 0.1rem 0.55rem;
    border-radius: 999px;
    border: 1px solid var(--line);
    background: var(--paper);
    color: var(--muted);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .badge.complete { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }

  details.group {
    background: var(--paper);
    border: 1px solid var(--line);
    border-radius: 4px;
    margin-bottom: 0.9rem;
    box-shadow: var(--shadow);
    overflow: hidden;
  }
  .group-summary {
    display: grid;
    grid-template-columns: 1fr auto;
    align-items: center;
    gap: 0.5rem 0.75rem;
    padding: 0.75rem 1rem 0;
    background: var(--paper-2);
  }
  .group-main { display: flex; align-items: center; gap: 0.5rem; min-width: 0; }
  .group-name { font-size: 1.12rem; font-weight: 700; }
  .group-actions { display: flex; gap: 0.35rem; flex-wrap: wrap; justify-content: flex-end; }
  .group-actions button { font-size: 0.75rem; padding: 0.25rem 0.55rem; }
  .group-bar { grid-column: 1 / -1; height: 3px; margin: 0 -1rem; background: var(--line-soft); }
  .group-bar span { display: block; height: 100%; width: 0; background: var(--accent); transition: width 0.25s ease; }

  details.sub-group { border-top: 1px solid var(--line); }
  .sub-header {
    --h: 35;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    padding: 0.5rem 0.85rem;
    font-size: 0.95rem;
    font-weight: 700;
    background: hsl(var(--h) var(--sub-s) var(--sub-l));
    color: hsl(var(--h) 45% var(--sub-fg-l));
    border-left: 5px solid hsl(var(--h) 42% var(--bar-l));
  }
  .sub-header.neutral { background: var(--paper-2); color: var(--ink); border-left-color: var(--line); }
  .sub-header:hover { filter: brightness(0.97); }
  .sub-title { display: flex; align-items: baseline; gap: 0.35rem; min-width: 0; }
  .sub-header-actions { display: flex; align-items: center; gap: 0.6rem; flex-shrink: 0; }
  .bulk-mini-btn-group { display: flex; gap: 0.2rem; }
  .btn-mini { width: 1.7rem; height: 1.6rem; padding: 0; font-size: 0.8rem; line-height: 1; background: var(--paper); }

  .quest-list { list-style: none; }
  .quest-item {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 0.85rem;
    padding: 0.7rem 1rem;
    border-top: 1px solid var(--line-soft);
  }
  .quest-item:first-child { border-top: 0; }
  .quest-item:hover { background: var(--line-soft); }
  .quest-item.is-done { background: var(--done-bg); }
  .quest-item.is-done .quest-title a { text-decoration: line-through; text-decoration-thickness: 1px; color: var(--done-ink); }
  .quest-item.is-skipped { background: var(--skip-bg); }
  .quest-item.is-skipped .quest-content { opacity: 0.6; }

  .state-selector { display: inline-flex; align-self: start; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; background: var(--paper); }
  .state-btn { width: 1.9rem; height: 1.9rem; padding: 0; border: 0; border-radius: 0; background: transparent; color: var(--muted); font-size: 0.85rem; }
  .state-btn + .state-btn { border-left: 1px solid var(--line); }
  .state-btn.s-todo.active { background: var(--line); color: var(--ink); }
  .state-btn.s-done.active { background: var(--accent); color: var(--accent-ink); }
  .state-btn.s-skipped.active { background: var(--muted); color: var(--paper); }

  .quest-title { font-size: 1.02rem; font-weight: 700; }
  .quest-title a { color: var(--ink); text-decoration: none; }
  .quest-title a:hover { text-decoration: underline; text-underline-offset: 3px; }
  .quest-desc { max-width: 68ch; margin-top: 0.15rem; font-size: 0.93rem; color: var(--muted); }

  @media (max-width: 640px) {
    .group-summary { grid-template-columns: 1fr; }
    .group-actions { justify-content: flex-start; padding-bottom: 0.4rem; }
    .sub-header { flex-wrap: wrap; }
    h1 small { display: block; margin: 0; }
  }
  @media (prefers-reduced-motion: reduce) {
    * { transition: none !important; }
  }
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-inner">
    <div class="title-row">
      <h1>Quest Journal <small>Tamriel Rebuilt</small></h1>
      <div class="tools">
        <button type="button" onclick="toggleTheme()" title="Switch between light and dark theme">Theme</button>
        <button type="button" onclick="exportJSON()" title="Save progress to a JSON file">Export</button>
        <button type="button" onclick="document.getElementById('importFile').click()" title="Load progress from a JSON file">Import</button>
        <input type="file" id="importFile" class="hidden" accept=".json" onchange="importJSON(event)">
        <button type="button" class="btn-danger" onclick="resetAllProgress()" title="Delete all saved progress">Reset</button>
      </div>
    </div>

    <div>
      <div class="bar">
        <div id="progressDone"></div>
        <div id="progressSkipped"></div>
      </div>
      <div class="stats">
        <span id="statsSummary">Completed 0 of 0, skipped 0</span>
        <span id="statsPercent">0%</span>
      </div>
    </div>

    <div class="controls">
      <input type="search" id="searchInput" placeholder="Search quests, descriptions, NPCs or locations..." oninput="applyFilters()">
      <div class="filter-btns">
        <button type="button" data-filter="all" onclick="setFilter('all')">All<span class="count" data-count="all"></span></button>
        <button type="button" class="active" data-filter="todo" onclick="setFilter('todo')">To do<span class="count" data-count="todo"></span></button>
        <button type="button" data-filter="done" onclick="setFilter('done')">Done<span class="count" data-count="done"></span></button>
        <button type="button" data-filter="skipped" onclick="setFilter('skipped')">Skipped<span class="count" data-count="skipped"></span></button>
      </div>
      <div class="tools">
        <button type="button" onclick="setAllOpen(true)">Expand all</button>
        <button type="button" onclick="setAllOpen(false)">Collapse all</button>
      </div>
    </div>
  </div>
</header>

<main id="appContainer"></main>
<p id="emptyState" class="hidden">No quests match this filter. Change the filter or clear the search.</p>

<script>
const RAW_QUESTS = {quests_json};
const THEME_KEY = "tr_theme";

let userState = {};
let currentFilter = "todo";

function h(tag, props, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k === "class") el.className = v;
    else if (k === "style") el.style.cssText = v;
    else if (k === "dataset") Object.assign(el.dataset, v);
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v);
  }
  el.append(...children.flat().filter(c => c != null));
  return el;
}

function locationHue(headerName) {
  const parts = headerName.split(",");
  let location = parts[parts.length - 1].trim();
  if (location.includes(":")) location = location.split(":")[0].trim();
  if (!location) return null;

  let hash = 0;
  const s = location.toLowerCase();
  for (let i = 0; i < s.length; i++) {
    hash = s.charCodeAt(i) + ((hash << 5) - hash);
  }
  return Math.abs(hash) % 360;
}

/* ---------- Synchronizacja z serwerem ---------- */
async function loadProgress() {
  try {
    const res = await fetch('/api/load');
    if (res.ok) {
      userState = await res.json();
    }
  } catch (e) {
    console.error("Failed to load data from server:", e);
    userState = {};
  }
}

async function saveProgress() {
  try {
    await fetch('/api/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(userState)
    });
  } catch (e) {
    console.error("Failed to save data to server:", e);
  }
}

function toggleTheme() {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem(THEME_KEY, next); } catch (e) {}
}

function paintEl(el, st) {
  el.classList.toggle("is-done", st === "done");
  el.classList.toggle("is-skipped", st === "skipped");
  el.querySelectorAll(".state-btn").forEach(b => {
    const on = b.dataset.state === st;
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", String(on));
  });
}

function applyStates(ids, state) {
  ids.forEach(id => {
    if (state === "todo") delete userState[id];
    else userState[id] = state;
    const el = document.getElementById(`item_${id}`);
    if (el) paintEl(el, state);
  });
  saveProgress();
  updateStats();
  applyFilters();
}

function setQuestState(id, state) { applyStates([id], state); }
function setGroupState(ids, state) { applyStates(ids, state); }

async function resetAllProgress() {
  if (!confirm("Reset all progress saved on the server?")) return;
  userState = {};
  await saveProgress();
  renderApp();
  applyFilters();
}

function exportJSON() {
  const blob = new Blob([JSON.stringify(userState, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `tr_progress_${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
}

function importJSON(event) {
  const file = event.target.files[0];
  if (!file) return;

  const reader = new FileReader();
  reader.onload = async e => {
    try {
      const imported = JSON.parse(e.target.result);
      if (typeof imported !== "object" || imported === null || Array.isArray(imported)) {
        throw new Error("invalid structure");
      }
      const clean = {};
      for (const [id, st] of Object.entries(imported)) {
        if (st === "done" || st === "skipped") clean[id] = st;
      }
      userState = clean;
      await saveProgress();
      renderApp();
      applyFilters();
    } catch (err) {
      alert("Invalid JSON file.");
    }
    event.target.value = "";
  };
  reader.readAsText(file);
}

function setBadge(badge, done, total) {
  badge.textContent = `${done} / ${total}`;
  badge.classList.toggle("complete", total > 0 && done === total);
}

function updateStats() {
  const total = RAW_QUESTS.length;
  let done = 0, skipped = 0;
  for (const q of RAW_QUESTS) {
    const st = userState[q.id];
    if (st === "done") done++;
    else if (st === "skipped") skipped++;
  }
  const todo = total - done - skipped;
  const pct = total ? (done / total) * 100 : 0;

  document.getElementById("progressDone").style.width = pct + "%";
  document.getElementById("progressSkipped").style.width = (total ? (skipped / total) * 100 : 0) + "%";
  document.getElementById("statsSummary").textContent = `Completed ${done} of ${total}, skipped ${skipped}`;
  document.getElementById("statsPercent").textContent = `${pct.toFixed(1)}%`;

  const counts = { all: total, todo, done, skipped };
  document.querySelectorAll("[data-count]").forEach(el => { el.textContent = counts[el.dataset.count]; });

  document.querySelectorAll(".group").forEach(g => {
    const ids = g._ids || [];
    const gDone = ids.filter(id => userState[id] === "done").length;
    setBadge(g.querySelector(".group-badge"), gDone, ids.length);
    g.querySelector(".group-bar span").style.width = (ids.length ? (gDone / ids.length) * 100 : 0) + "%";
  });

  document.querySelectorAll(".sub-group").forEach(s => {
    const ids = s._ids || [];
    const sDone = ids.filter(id => userState[id] === "done").length;
    setBadge(s.querySelector(".sub-badge"), sDone, ids.length);
  });
}

function stateBtn(id, state, glyph, label) {
  return h("button", {
    type: "button",
    class: `state-btn s-${state}`,
    title: label,
    "aria-label": label,
    dataset: { state },
    onclick: () => setQuestState(id, state),
  }, glyph);
}

function createQuestItemNode(q) {
  const li = h("li", {
      class: "quest-item",
      id: `item_${q.id}`,
      dataset: {
        id: q.id,
        search: [q.name, q.description, q.giver, q.place, q.header].join(" ").toLowerCase(),
      },
    },
    h("div", { class: "state-selector", role: "group", "aria-label": "Quest status" },
      stateBtn(q.id, "todo", "◯", "To do"),
      stateBtn(q.id, "done", "✓", "Done"),
      stateBtn(q.id, "skipped", "↷", "Skip")),
    h("div", { class: "quest-content" },
      h("div", { class: "quest-title" },
        h("a", { href: q.url, target: "_blank", rel: "noopener" }, q.name)),
      q.description ? h("div", { class: "quest-desc" }, q.description) : null));
  paintEl(li, userState[q.id] || "todo");
  return li;
}

function stopToggle(e) {
  e.stopPropagation();
  e.preventDefault();
}

function miniBtn(glyph, cls, title, ids, state) {
  return h("button", {
    type: "button",
    class: `btn-mini ${cls}`,
    title,
    "aria-label": title,
    onclick: () => setGroupState(ids, state),
  }, glyph);
}

function buildSubGroup(sectionTitle, groupName, headerName, quests, openKeys) {
  const ids = quests.map(q => q.id);
  const key = `${sectionTitle}|${groupName}|${headerName}`;
  const el = h("details", { class: "sub-group", dataset: { key } });
  el.open = openKeys.has(key);
  el._ids = ids;

  const hue = locationHue(headerName);
  const summary = h("summary", {
      class: "sub-header" + (hue === null ? " neutral" : ""),
      style: hue === null ? "" : `--h: ${hue}`,
    },
    h("span", { class: "sub-title" }, h("span", { class: "chev", "aria-hidden": "true" }), headerName),
    h("div", { class: "sub-header-actions", onclick: stopToggle },
      h("div", { class: "bulk-mini-btn-group" },
        miniBtn("◯", "btn-todo", "Mark the whole sub-group as to do", ids, "todo"),
        miniBtn("✓", "btn-done", "Mark the whole sub-group as done", ids, "done"),
        miniBtn("↷", "btn-skip", "Skip the whole sub-group", ids, "skipped")),
      h("span", { class: "badge sub-badge" }, `0 / ${ids.length}`)));

  el.append(summary, h("ul", { class: "quest-list" }, quests.map(createQuestItemNode)));
  return el;
}

function buildGroup(sectionTitle, groupName, headers, openKeys) {
  const ids = [...headers.values()].flat().map(q => q.id);
  const key = `${sectionTitle}|${groupName}`;
  const groupEl = h("details", { class: "group", dataset: { key } });
  groupEl.open = openKeys.has(key);
  groupEl._ids = ids;

  const summary = h("summary", { class: "group-summary" },
    h("div", { class: "group-main" },
      h("span", { class: "chev", "aria-hidden": "true" }),
      h("span", { class: "group-name" }, groupName),
      h("span", { class: "badge group-badge" }, `0 / ${ids.length}`)),
    h("div", { class: "group-actions", onclick: stopToggle },
      h("button", { type: "button", class: "btn-success", title: "Mark all quests in this group as done",
        onclick: () => setGroupState(ids, "done") }, "✓ Complete all"),
      h("button", { type: "button", title: "Skip all quests in this group",
        onclick: () => setGroupState(ids, "skipped") }, "↷ Skip all"),
      h("button", { type: "button", title: "Reset all quests in this group to to-do",
        onclick: () => setGroupState(ids, "todo") }, "↺ Clear")),
    h("div", { class: "group-bar" }, h("span")));
  groupEl.append(summary);

  for (const [headerName, quests] of headers) {
    if (headerName) {
      groupEl.append(buildSubGroup(sectionTitle, groupName, headerName, quests, openKeys));
    } else {
      groupEl.append(h("ul", { class: "quest-list" }, quests.map(createQuestItemNode)));
    }
  }
  return groupEl;
}

function renderApp() {
  const container = document.getElementById("appContainer");
  const openKeys = new Set([...container.querySelectorAll("details[open]")].map(d => d.dataset.key));
  container.replaceChildren();

  const tree = new Map();
  for (const q of RAW_QUESTS) {
    const sec = q.section || "Other Quests";
    const grp = q.group || "Other";
    const hdr = q.header || "";
    if (!tree.has(sec)) tree.set(sec, new Map());
    const groups = tree.get(sec);
    if (!groups.has(grp)) groups.set(grp, new Map());
    const headers = groups.get(grp);
    if (!headers.has(hdr)) headers.set(hdr, []);
    headers.get(hdr).push(q);
  }

  for (const [sectionTitle, groups] of tree) {
    const sectionEl = h("section", { class: "kind" }, h("h2", { class: "kind-title" }, sectionTitle));
    for (const [groupName, headers] of groups) {
      sectionEl.append(buildGroup(sectionTitle, groupName, headers, openKeys));
    }
    container.append(sectionEl);
  }

  updateStats();
}

function setFilter(filter) {
  currentFilter = filter;
  document.querySelectorAll(".filter-btns button").forEach(b => {
    const on = b.dataset.filter === filter;
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", String(on));
  });
  applyFilters();
}

function setAllOpen(open) {
  document.querySelectorAll("details:not(.hidden)").forEach(d => { d.open = open; });
}

function applyFilters() {
  const term = document.getElementById("searchInput").value.trim().toLowerCase();

  document.querySelectorAll(".group").forEach(groupEl => {
    groupEl.querySelectorAll(".quest-item").forEach(item => {
      const st = userState[item.dataset.id] || "todo";
      const visible = (currentFilter === "all" || currentFilter === st) &&
        (!term || item.dataset.search.includes(term));
      item.classList.toggle("hidden", !visible);
    });

    groupEl.querySelectorAll(".sub-group").forEach(subEl => {
      const any = subEl.querySelector(".quest-item:not(.hidden)") !== null;
      subEl.classList.toggle("hidden", !any);
      if (term) subEl.open = any;
    });

    const anyInGroup = groupEl.querySelector(".quest-item:not(.hidden)") !== null;
    groupEl.classList.toggle("hidden", !anyInGroup);
    if (term) groupEl.open = anyInGroup;
  });

  document.querySelectorAll(".kind").forEach(sec => {
    sec.classList.toggle("hidden", sec.querySelector(".group:not(.hidden)") === null);
  });
  document.getElementById("emptyState")
    .classList.toggle("hidden", document.querySelector(".group:not(.hidden)") !== null);
}

async function init() {
  await loadProgress();
  renderApp();
  applyFilters();
}

init();
</script>
</body>
</html>
"""


def save(rows) -> None:
    with open("tr_quests.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

    with open("tr_quests.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["id", "section", "group", "header", "giver", "place", "name", "description", "url"],
        )
        w.writeheader()
        w.writerows(rows)

    quests_json = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    app_html = HTML_APP_TEMPLATE.replace("{quests_json}", quests_json)
    with open("tr_quests.html", "w", encoding="utf-8") as f:
        f.write(app_html)

    print(f"[+] Save complete: {len(rows)} quests -> tr_quests.html")


def run_scraper():
    data = parse_quests(fetch_html())
    if not data:
        sys.exit("[!] Scraper failed: No quest data found.")
    save(data)


if __name__ == "__main__":
    run_scraper()