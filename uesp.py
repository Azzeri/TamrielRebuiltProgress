"""UESP access: quest list parsing and page revision lookups."""
import re
import sys
import time
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

BASE = "https://en.uesp.net"
API = f"{BASE}/w/api.php"
HEADERS = {"User-Agent": "quest-checklist/2.0 (personal, non-commercial use)"}
PAUSE = 0.2
BATCH = 50

SOURCES = {
    "tr": {
        "title": "Tamriel Rebuilt",
        "list_page": "Tamriel_Rebuilt:Quests",
        "prefix": "Tamriel_Rebuilt:",
    },
    "pc": {
        "title": "Project Cyrodiil",
        "list_page": "Project_Tamriel:Cyrodiil/Quests",
        "prefix": "Project_Tamriel:Cyrodiil/",
    },
    "shotn": {
        "title": "Skyrim: Home of the Nords",
        "list_page": "Project_Tamriel:Skyrim/Quests",
        "prefix": "Project_Tamriel:Skyrim/",
    },
}

HEADER_RE = re.compile(r"^(?P<giver>.+?)['’]s?\s+Quests\b[,\s]*(?P<place>.*)$")


def api_get(**params) -> dict:
    params.update(format="json", formatversion=2)
    time.sleep(PAUSE)
    r = requests.get(API, params=params, headers=HEADERS, timeout=30)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise RuntimeError(f"UESP API error: {data['error']}")
    return data


def page_from_href(href: str) -> str:
    return unquote(href.removeprefix(BASE).removeprefix("/wiki/").split("#")[0]).replace(" ", "_")


def as_title(page: str) -> str:
    return page.replace("_", " ")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def heading_text(tag) -> str:
    headline = tag.select_one(".mw-headline")
    if headline:
        text = headline.get_text()
    else:
        copy = BeautifulSoup(str(tag), "html.parser")
        for junk in copy.select(".mw-editsection, style, script"):
            junk.decompose()
        text = copy.get_text()
    return re.sub(r"^\d+(\.\d+)*\s*", "", norm(text)).strip()


def quest_link(scope, source: dict):
    href_re = re.compile(r"^/wiki/" + re.escape(source["prefix"]) + r"[^#?]+$")
    for a in scope.find_all("a", href=True):
        href = a["href"]
        if not href_re.match(href) or "redlink=1" in href or "new" in (a.get("class") or []):
            continue
        page = page_from_href(href)
        if page == source["list_page"] or ":Category" in page:
            continue
        return a
    return None


def parse_quests(html: str, source: dict) -> list:
    """Quest rows in page order: section (h2), group (h3), table header, name, description, url."""
    soup = BeautifulSoup(html, "html.parser")
    for junk in soup.select("#toc, .toc, .navbox, .mw-editsection"):
        junk.decompose()

    rows, seen = [], set()
    h2 = h3 = None
    header = giver = place = ""

    for el in soup.select("h2, h3, h4, tr, li"):
        if el.name in ("h2", "h3", "h4"):
            text = heading_text(el)
            if el.name == "h2":
                h2, h3 = text or "Other Quests", None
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
            if text:
                header = text
                m = HEADER_RE.match(text)
                giver, place = (m["giver"].strip(), m["place"].strip(" ,")) if m else ("", "")
            continue

        a = quest_link(el, source)
        if a is None or el.find_parent(["h2", "h3", "h4"]):
            continue
        full, name = norm(el.get_text()), norm(a.get_text())
        if not full.startswith(name):
            continue
        key = (h2, h3, header, name)
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "page": page_from_href(a["href"]),
            "section": h2,
            "group": h3 or h2 or "Other",
            "header": header,
            "giver": giver,
            "place": place,
            "name": name,
            "description": full[len(name):].lstrip(" :–-").strip(),
            "url": BASE + a["href"],
        })
    return rows


def fetch_list(source: dict) -> tuple[list, int]:
    data = api_get(action="parse", page=source["list_page"], prop="text|revid", redirects=1)
    rows = parse_quests(data["parse"]["text"], source)
    return rows, data["parse"].get("revid")


def page_revisions(pages: list) -> dict:
    """Map page -> {"page": final page after redirects, "rev": last revision id or None if missing}."""
    result = {}
    unique = list(dict.fromkeys(pages))
    for i in range(0, len(unique), BATCH):
        chunk = unique[i:i + BATCH]
        q = api_get(action="query", prop="info", redirects=1, titles="|".join(as_title(p) for p in chunk))["query"]
        normalized = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redirects = {r["from"]: r["to"] for r in q.get("redirects", [])}
        info = {p["title"]: p for p in q.get("pages", [])}
        for page in chunk:
            title = as_title(page)
            title = normalized.get(title, title)
            title = redirects.get(title, title)
            p = info.get(title, {})
            result[page] = {
                "page": title.replace(" ", "_"),
                "rev": None if p.get("missing") or "lastrevid" not in p else p["lastrevid"],
            }
        print(f"[*] revisions {min(i + BATCH, len(unique))}/{len(unique)}", file=sys.stderr)
    return result


def revision_at(page: str, iso_time: str):
    """Revision id of a page as it was at the given time, None when the page did not exist yet."""
    q = api_get(
        action="query", prop="revisions", titles=as_title(page),
        rvlimit=1, rvstart=iso_time, rvdir="older", rvprop="ids",
    )["query"]
    pages = q.get("pages") or [{}]
    revs = pages[0].get("revisions") or []
    return revs[0]["revid"] if revs else None
