"""Quest lists and progress on disk: keys, legacy migration, updates from UESP."""
import json
import os
import shutil
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import uesp

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", APP_DIR / "data"))
LEGACY_LIST = APP_DIR / "legacy" / "quests_v1.json"
LEGACY_PROGRESS = DATA_DIR / "legacy-progress.json"
KEEP_BACKUPS = 60
STATES = ("done", "skipped")
SNAPSHOT = ("page", "name", "url", "section", "group", "header", "description")

_locks = {src: threading.Lock() for src in uesp.SOURCES}


class StoreError(Exception):
    pass


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def quests_path(src: str) -> Path:
    return DATA_DIR / src / "quests.json"


def progress_path(src: str) -> Path:
    return DATA_DIR / src / "progress.json"


def read_json(path: Path, default):
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def backup(src: str, reason: str) -> None:
    folder = DATA_DIR / src
    if not folder.exists():
        return
    root = DATA_DIR / "backups"
    target = root / f"{now().replace(':', '')}-{src}-{reason}"
    shutil.copytree(folder, target, dirs_exist_ok=True)
    old = sorted(p for p in root.iterdir() if p.is_dir())
    for p in old[:-KEEP_BACKUPS]:
        shutil.rmtree(p)


def assign_keys(rows: list) -> list:
    """Key = wiki page; a page listed more than once gets its place on the list appended."""
    counts = Counter(r["page"] for r in rows)
    used = set()
    for r in rows:
        key = r["page"]
        if counts[key] > 1:
            key = f"{r['page']}@{r['section']}/{r['group']}/{r['header']}"
        base, n = key, 2
        while key in used:
            key, n = f"{base}#{n}", n + 1
        used.add(key)
        r["key"] = key
    return rows


def snapshot(quest: dict) -> dict:
    return {f: quest.get(f, "") for f in SNAPSHOT}


def load(src: str) -> tuple[dict, dict]:
    quests = read_json(quests_path(src), {"quests": [], "updated_at": None, "last_update": None})
    progress = read_json(progress_path(src), {})
    return quests, progress


def state(src: str) -> dict:
    quests, progress = load(src)
    return {
        "source": src,
        "title": uesp.SOURCES[src]["title"],
        "updated_at": quests.get("updated_at"),
        "last_update": quests.get("last_update"),
        "quests": quests["quests"],
        "progress": progress,
    }


def migrate_legacy() -> None:
    """One-off: old progress keyed by list position (q_N) -> progress keyed by wiki page."""
    if progress_path("tr").exists() or not LEGACY_PROGRESS.exists():
        return
    legacy_rows = read_json(LEGACY_LIST, None)
    legacy = read_json(LEGACY_PROGRESS, None)
    if not isinstance(legacy, dict) or not legacy_rows:
        raise StoreError("Legacy migration: unreadable legacy files")

    rows = []
    for r in legacy_rows:
        row = {k: v for k, v in r.items() if k != "id"}
        row["page"] = uesp.page_from_href(r["url"])
        rows.append(row)
    assign_keys(rows)
    by_old_id = {r["id"]: row for r, row in zip(legacy_rows, rows)}

    at = datetime.fromtimestamp(LEGACY_PROGRESS.stat().st_mtime, timezone.utc).replace(microsecond=0)
    at = at.isoformat().replace("+00:00", "Z")
    progress = {}
    for old_id, st in legacy.items():
        if st not in STATES:
            continue
        if old_id not in by_old_id:
            raise StoreError(f"Legacy migration: {old_id} is not on the legacy list")
        q = by_old_id[old_id]
        progress[q["key"]] = {"state": st, "at": at, "rev": None, **snapshot(q)}

    expected = Counter(s for s in legacy.values() if s in STATES)
    if Counter(e["state"] for e in progress.values()) != expected:
        raise StoreError("Legacy migration: state counts differ, nothing written")

    for q in rows:
        q.update(rev=None, first_seen=None)
    if not quests_path("tr").exists():
        write_json(quests_path("tr"), {"updated_at": None, "list_rev": None, "last_update": None, "quests": rows})
    write_json(progress_path("tr"), progress)
    print(f"[+] Migrated legacy progress: {dict(expected)} (baseline time {at})")


def set_state(src: str, keys: list, new_state: str) -> dict:
    if new_state not in ("todo", *STATES):
        raise StoreError(f"Unknown state {new_state}")
    with _locks[src]:
        quests, progress = load(src)
        by_key = {q["key"]: q for q in quests["quests"]}
        changed = {}
        for key in keys:
            if key not in by_key and key not in progress:
                raise StoreError(f"Unknown quest {key}")
            if new_state == "todo":
                progress.pop(key, None)
                changed[key] = None
                continue
            current = progress.get(key)
            if current and current["state"] == new_state:
                continue
            q = by_key.get(key)
            entry = {"state": new_state, "at": now(), "rev": q.get("rev") if q else None}
            entry.update(snapshot(q) if q else {f: current.get(f, "") for f in SNAPSHOT})
            progress[key] = changed[key] = entry
        write_json(progress_path(src), progress)
        return changed


def acknowledge(src: str, keys: list) -> dict:
    """Keep a changed quest skipped: its current UESP revision becomes the new reference."""
    with _locks[src]:
        quests, progress = load(src)
        by_key = {q["key"]: q for q in quests["quests"]}
        changed = {}
        for key in keys:
            entry, q = progress.get(key), by_key.get(key)
            if entry and q and q.get("rev") is not None:
                entry["rev"] = q["rev"]
                changed[key] = entry
        write_json(progress_path(src), progress)
        return changed


def restore(src: str, entries: dict) -> dict:
    """Undo: puts back the exact entries from before a change (None = quest was to do)."""
    if not isinstance(entries, dict) or any(
        e is not None and (not isinstance(e, dict) or e.get("state") not in STATES) for e in entries.values()
    ):
        raise StoreError("Invalid undo data")
    with _locks[src]:
        quests, progress = load(src)
        known = {q["key"] for q in quests["quests"]} | set(progress)
        for key, entry in entries.items():
            if key not in known:
                raise StoreError(f"Unknown quest {key}")
        for key, entry in entries.items():
            if entry is None:
                progress.pop(key, None)
            else:
                progress[key] = entry
        write_json(progress_path(src), progress)
        return entries


def replace_progress(src: str, data: dict) -> int:
    """Import: replaces all progress with a previously exported file."""
    if not isinstance(data, dict) or any(
        not isinstance(v, dict) or v.get("state") not in STATES for v in data.values()
    ):
        raise StoreError("Not an exported progress file")
    with _locks[src]:
        backup(src, "import")
        write_json(progress_path(src), data)
    return len(data)


def update(src: str) -> dict:
    """Download the current list and page revisions from UESP and reconcile progress with it."""
    lock = _locks[src]
    if not lock.acquire(blocking=False):
        raise StoreError("Update already running")
    try:
        return _update(src)
    finally:
        lock.release()


def _update(src: str) -> dict:
    source = uesp.SOURCES[src]
    old, progress = load(src)
    old_quests = old["quests"]

    rows, list_rev = uesp.fetch_list(source)
    if not rows or (old_quests and len(rows) < len(old_quests) * 0.5):
        raise StoreError(f"UESP list looks broken ({len(rows)} quests, had {len(old_quests)}); nothing changed")
    assign_keys(rows)
    new_keys = {r["key"] for r in rows}

    orphan_keys = [k for k in progress if k not in new_keys]
    lookups = [r["page"] for r in rows] + [q["page"] for q in old_quests]
    lookups += [progress[k].get("page") or k.split("@")[0] for k in orphan_keys]
    revs = uesp.page_revisions(lookups)

    def final(page):
        return revs.get(page, {}).get("page", page)

    stamp = now()
    old_first_seen = {q["key"]: q.get("first_seen") for q in old_quests}
    old_pages = {final(q["page"]) for q in old_quests}
    for r in rows:
        r["rev"] = revs.get(r["page"], {}).get("rev")
        r["first_seen"] = old_first_seen.get(r["key"], stamp)

    moved, orphaned = [], []
    for key in sorted(orphan_keys):
        entry = progress[key]
        target = final(entry.get("page") or key.split("@")[0])
        free = [r for r in rows if final(r["page"]) == target and r["key"] not in progress]
        if free:
            progress[free[0]["key"]] = progress.pop(key)
            moved.append([key, free[0]["key"]])
        else:
            orphaned.append(key)

    by_key = {r["key"]: r for r in rows}
    baselined = 0
    for key, entry in progress.items():
        q = by_key.get(key)
        if not q:
            continue
        entry.update(snapshot(q))
        if entry.get("rev") is None and q["rev"] is not None:
            rev = None
            if entry["state"] == "skipped":
                rev = uesp.revision_at(final(q["page"]), entry["at"])
                baselined += 1
            entry["rev"] = rev if rev is not None else q["rev"]

    new_pages = {final(r["page"]) for r in rows}
    summary = {
        "at": stamp,
        "total": len(rows),
        "added": [r["key"] for r in rows if old_quests and final(r["page"]) not in old_pages],
        "removed": [q["name"] for q in old_quests if final(q["page"]) not in new_pages],
        "moved": moved,
        "orphaned": orphaned,
        "baselined": baselined,
    }

    backup(src, "update")
    write_json(quests_path(src), {"updated_at": stamp, "list_rev": list_rev, "last_update": summary, "quests": rows})
    write_json(progress_path(src), progress)
    return summary
