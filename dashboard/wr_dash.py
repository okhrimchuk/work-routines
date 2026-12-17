#!/usr/bin/env python3
"""work-routines dashboard: a command center on one screen.

Standard library only (Python 3.9+). Data lives in the space's folder, never in this repo:
  <space>/dashboard.json   title, projects (links, repos, keywords), child spaces
  <space>/dashboard.db     SQLite, rebuilt by `refresh`
  <space>/feed/*.json      anything an assistant supplies: messages, mail, tasks, events,
                           done items, stats (the input contract: docs/dashboard-input.md)

A space may list child spaces ("spaces" in dashboard.json). Its page then shows a
summary column per child, and /s/<id>/<id>... opens a child on its own.

  python3 wr_dash.py serve   [--workspace DIR] [--port 8765]   http://127.0.0.1:8765
  python3 wr_dash.py refresh [--workspace DIR]   pull PRs/MRs (gh, glab), read feeds, queue, tasks
  python3 wr_dash.py state   [--workspace DIR]   print the state as JSON (for widgets and apps)
  python3 wr_dash.py check FILE...               validate feed files against the input contract
"""

import argparse
import html
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

SCHEMA = """
CREATE TABLE IF NOT EXISTS items(
  key TEXT PRIMARY KEY, source TEXT, kind TEXT, project TEXT, title TEXT, who TEXT,
  url TEXT, status TEXT, detail TEXT, ts TEXT);
CREATE TABLE IF NOT EXISTS events(
  key TEXT PRIMARY KEY, project TEXT, kind TEXT, title TEXT, url TEXT, ts TEXT);
CREATE TABLE IF NOT EXISTS stats(
  key TEXT PRIMARY KEY, source TEXT, project TEXT, kind TEXT, body TEXT);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
"""
PROGRESS_DAYS = 14
FEED_VERSION = 1
ITEM_KINDS = {"message", "mail", "task", "event", "pr", "link"}
CLASSES = {"urgent", "you", "agent", "fyi"}
SOURCE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")


def now():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.astimezone()  # no zone given: this machine's local time


def norm_ts(s):
    t = parse_ts(s)
    return iso(t) if t else (s or "")


# ---------- spaces ----------

class Space:
    def __init__(self, path, trail=()):
        self.dir = Path(path).expanduser().resolve()
        cfg_path = self.dir / "dashboard.json"
        if not cfg_path.exists():
            raise FileNotFoundError(f"No dashboard.json in {self.dir}. See docs/dashboard.md in the method repo.")
        self.cfg = json.loads(cfg_path.read_text())
        # "db" in dashboard.json moves the database, e.g. out of a synced folder (SQLite and sync don't mix)
        self.db_path = Path(os.path.expanduser(self.cfg["db"])) if self.cfg.get("db") else self.dir / "dashboard.db"
        self.trail = trail  # ids from the root to here
        self.title = self.cfg.get("title") or self.dir.name

    def db(self):
        con = sqlite3.connect(self.db_path, timeout=10)
        con.row_factory = sqlite3.Row
        con.executescript(SCHEMA)
        return con

    @property
    def projects(self):
        return self.cfg.get("projects", [])

    def children(self):
        out = []
        for c in self.cfg.get("spaces", []):
            path = Path(os.path.expanduser(c["path"]))
            path = path if path.is_absolute() else self.dir / path
            try:
                child = Space(path, self.trail + (c["id"],))
            except (FileNotFoundError, json.JSONDecodeError) as e:
                out.append((c, None, str(e)))
                continue
            if c.get("name"):
                child.title = c["name"]
            out.append((c, child, None))
        return out

    def find(self, ids):
        sp = self
        for i in ids:
            nxt = [ch for c, ch, _ in sp.children() if c["id"] == i and ch]
            if not nxt:
                return None
            sp = nxt[0]
        return sp

    def project_for(self, *texts):
        """First project whose keyword appears in the texts (case-insensitive)."""
        blob = " ".join(t for t in texts if t).lower()
        for p in self.projects:
            for kw in p.get("match", []):
                if kw and kw.lower() in blob:
                    return p["id"]
        return None

    def known_project(self, pid):
        return pid if any(p["id"] == pid for p in self.projects) else None


# ---------- code hosts ----------

def run_json(cmd):
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        msg = (out.stderr or out.stdout).strip()
        raise RuntimeError(msg.splitlines()[-1] if msg else f"exit {out.returncode}")
    return json.loads(out.stdout or "null")


def ci_from_rollup(rollup):
    if not rollup:
        return "none"
    states = [(c.get("conclusion") or c.get("state") or c.get("status") or "").upper() for c in rollup]
    if any(s in ("FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE") for s in states):
        return "failed"
    if any(s in ("", "PENDING", "QUEUED", "IN_PROGRESS", "EXPECTED", "WAITING") for s in states):
        return "running"
    return "passed"


def fetch_github(repo, since, me_cache, hostname=None):
    """github.com, or GitHub Enterprise when hostname is given (gh must be signed in to that host)."""
    host_args = ["--hostname", hostname] if hostname else []
    full = f"{hostname}/{repo}" if hostname else repo
    if ("github", hostname) not in me_cache:
        me_cache[("github", hostname)] = run_json(["gh", "api", *host_args, "user"]).get("login", "")
    me = me_cache[("github", hostname)]
    open_prs = run_json(["gh", "pr", "list", "--repo", full, "--state", "open", "--limit", "50", "--json",
                         "number,title,url,author,isDraft,reviewDecision,statusCheckRollup,updatedAt,reviewRequests,mergeable"])
    items = []
    for pr in open_prs:
        requested = [r.get("login") or r.get("name") for r in pr.get("reviewRequests") or []]
        review = {"APPROVED": "approved", "CHANGES_REQUESTED": "changes requested",
                  "REVIEW_REQUIRED": "needs review"}.get(pr.get("reviewDecision") or "", "no review")
        detail = {"ci": ci_from_rollup(pr.get("statusCheckRollup")), "review": review,
                  "draft": pr.get("isDraft", False), "conflicts": pr.get("mergeable") == "CONFLICTING",
                  "mine": pr["author"]["login"] == me, "review_requested": me in requested,
                  "number": pr["number"], "repo": repo}
        items.append({"key": pr["url"], "kind": "pr", "title": pr["title"], "who": pr["author"]["login"],
                      "url": pr["url"], "status": "open", "detail": detail, "ts": pr.get("updatedAt")})
    merged = run_json(["gh", "pr", "list", "--repo", full, "--state", "merged", "--limit", "100",
                       "--search", f"merged:>={since:%Y-%m-%d}", "--json", "number,title,url,mergedAt"])
    events = [{"key": m["url"], "kind": "pr_merged", "title": m["title"], "url": m["url"], "ts": m["mergedAt"]}
              for m in merged]
    return items, events


def fetch_gitlab(hostname, repo, since, me_cache):
    host_args = ["--hostname", hostname] if hostname else []
    if ("gitlab", hostname) not in me_cache:
        me_cache[("gitlab", hostname)] = run_json(["glab", "api", *host_args, "user"]).get("username", "")
    me = me_cache[("gitlab", hostname)]
    pid = quote(repo, safe="")
    mrs = run_json(["glab", "api", *host_args, f"projects/{pid}/merge_requests?state=opened&per_page=50"])
    items = []
    for mr in mrs:
        full = run_json(["glab", "api", *host_args, f"projects/{pid}/merge_requests/{mr['iid']}"])
        pipe = (full.get("head_pipeline") or {}).get("status") or "none"
        ci = {"success": "passed", "failed": "failed", "canceled": "failed", "none": "none",
              "skipped": "passed", "manual": "running"}.get(pipe, "running")
        dms = mr.get("detailed_merge_status") or ""
        review = {"mergeable": "approved", "not_approved": "needs review", "requested_changes": "changes requested",
                  "discussions_not_resolved": "open threads"}.get(dms, "no review")
        reviewers = [r.get("username") for r in mr.get("reviewers") or []]
        detail = {"ci": ci, "review": review, "draft": mr.get("draft", False),
                  "conflicts": mr.get("has_conflicts", False), "mine": mr["author"]["username"] == me,
                  "review_requested": me in reviewers, "number": mr["iid"], "repo": repo, "mr": True}
        items.append({"key": mr["web_url"], "kind": "pr", "title": mr["title"], "who": mr["author"]["username"],
                      "url": mr["web_url"], "status": "open", "detail": detail, "ts": mr.get("updated_at")})
    merged = run_json(["glab", "api", *host_args,
                       f"projects/{pid}/merge_requests?state=merged&updated_after={iso(since)}&per_page=100"])
    events = [{"key": m["web_url"], "kind": "pr_merged", "title": m["title"], "url": m["web_url"], "ts": m.get("merged_at")}
              for m in merged if m.get("merged_at") and parse_ts(m["merged_at"]) >= since]
    return items, events


# ---------- the input contract ----------

def validate_feed(data):
    """Problems with a feed document, as a list of strings (empty means valid)."""
    errs = []
    if not isinstance(data, dict):
        return ["the feed must be a JSON object"]
    if data.get("version", FEED_VERSION) != FEED_VERSION:
        errs.append(f"version must be {FEED_VERSION}")
    if not SOURCE_RE.match(str(data.get("source", ""))):
        errs.append("source is required: lowercase letters, digits, - or _ (it names the file)")
    if data.get("generated") and not parse_ts(data["generated"]):
        errs.append("generated must be an ISO 8601 time")
    for name, fields in (("items", ("kind", "title")), ("done", ("title", "ts")), ("stats", ("label", "value")),
                         ("breakdowns", ("title", "rows"))):
        val = data.get(name, [])
        if not isinstance(val, list):
            errs.append(f"{name} must be a list")
            continue
        for n, it in enumerate(val):
            if not isinstance(it, dict):
                errs.append(f"{name}[{n}] must be an object")
                continue
            for f in fields:
                if it.get(f) in (None, ""):
                    errs.append(f"{name}[{n}].{f} is required")
            if it.get("url") and not str(it["url"]).startswith(("http://", "https://")):
                errs.append(f"{name}[{n}].url must start with http:// or https://")
            for tf in ("ts", "due"):
                if it.get(tf) and not parse_ts(it[tf]):
                    errs.append(f"{name}[{n}].{tf} must be an ISO 8601 date or time")
            if name == "items":
                if it.get("kind") not in ITEM_KINDS:
                    errs.append(f"items[{n}].kind must be one of {', '.join(sorted(ITEM_KINDS))}")
                if it.get("class") and it["class"] not in CLASSES:
                    errs.append(f"items[{n}].class must be one of {', '.join(sorted(CLASSES))}")
            if name == "stats" and not isinstance(it.get("value"), (int, float, str)):
                errs.append(f"stats[{n}].value must be a number or short text")
            if name == "breakdowns" and not (isinstance(it.get("rows"), list) and all(
                    isinstance(r, dict) and "label" in r and isinstance(r.get("value"), (int, float)) for r in it["rows"])):
                errs.append(f"breakdowns[{n}].rows must be a list of {{label, value (number)}}")
    return errs[:30]


def read_feed(sp, path):
    data = json.loads(path.read_text())
    errs = validate_feed(data)
    if errs:
        raise ValueError("; ".join(errs[:3]))
    src = data["source"]
    items, events, stats = [], [], []

    def proj(it, *texts):
        return sp.known_project(it.get("project")) or sp.project_for(it.get("project"), *texts)

    for n, it in enumerate(data.get("items", [])):
        kind = it["kind"]
        status = it.get("class") or it.get("status") or ("you" if kind in ("message", "mail") else "open")
        detail = {"where": it.get("where", ""), "due": it.get("due", ""), "note": it.get("note", "")}
        if kind == "pr":
            detail.update({k: it.get(k) for k in ("ci", "review", "draft", "conflicts", "mine", "review_requested", "number")})
        items.append({"key": f"{src}:{it.get('id') or it.get('url') or n}", "kind": kind,
                      "project": proj(it, it["title"], it.get("where"), it.get("who")),
                      "title": it["title"], "who": it.get("who", ""), "url": it.get("url", ""), "status": status,
                      "detail": detail, "ts": norm_ts(it.get("due") or it.get("ts"))})
    for n, d in enumerate(data.get("done", [])):
        events.append({"key": f"{src}:{d.get('id') or d.get('url') or d['title'] + d['ts']}",
                       "kind": d.get("kind") or "done", "title": d["title"], "url": d.get("url", ""),
                       "ts": norm_ts(d["ts"]), "project": proj(d, d["title"])})
    for n, s in enumerate(data.get("stats", [])):
        stats.append({"key": f"{src}:stat:{n}", "kind": "stat", "project": proj(s), "body": s})
    for n, b in enumerate(data.get("breakdowns", [])):
        stats.append({"key": f"{src}:breakdown:{n}", "kind": "breakdown", "project": proj(b), "body": b})
    return items, events, stats, data.get("generated")


def write_feed(sp, data):
    """Validate and store a feed document for this space (used by POST /api/feed)."""
    errs = validate_feed(data)
    if errs:
        return errs
    data.setdefault("version", FEED_VERSION)
    data.setdefault("generated", iso(now()))
    feed = sp.dir / "feed"
    feed.mkdir(exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=feed, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, feed / f"{data['source']}.json")
    return []


# ---------- workspace files ----------

QUEUE_HEAD = re.compile(r"^## (\d+)\. (.+)$")


def read_queue(sp):
    items, events = [], []
    for f in sorted((sp.dir / "queue").glob("*.md")):
        cur = None
        for line in f.read_text().splitlines() + ["## 0. end"]:
            m = QUEUE_HEAD.match(line)
            if m:
                if cur:
                    st = cur["status"].split()[0].lower() if cur["status"] else "open"
                    project = sp.project_for(cur["title"], cur["context"])
                    if st in ("open", "later"):
                        items.append({"key": cur["key"], "kind": "queue", "title": cur["title"], "who": "",
                                      "url": cur["url"], "status": st, "detail": {}, "ts": f.stem, "project": project})
                    else:
                        events.append({"key": cur["key"], "kind": "queue_done", "title": cur["title"],
                                       "url": cur["url"], "ts": f.stem + "T12:00:00Z", "project": project})
                cur = {"key": f"{f.name}#{m.group(1)}", "title": m.group(2), "url": "", "status": "", "context": ""}
            elif cur:
                if line.startswith("Status:"):
                    cur["status"] = line.split(":", 1)[1].strip()
                elif line.startswith("Source:"):
                    u = re.search(r"https?://\S+", line)
                    cur["url"] = u.group(0).rstrip(",.)") if u else ""
                elif line.startswith("Context:"):
                    cur["context"] = line
    return items, events


def frontmatter(text):
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    meta = {}
    for line in text[3:end].splitlines():
        if ":" in line and not line.startswith("#"):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def read_tasks(sp):
    items, events = [], []
    for f in sorted((sp.dir / "kb" / "tasks").glob("*.md")):
        fm = frontmatter(f.read_text())
        title = fm.get("title") or f.stem
        project = sp.known_project(fm.get("project")) or sp.project_for(fm.get("project"), title)
        if fm.get("status", "open") == "done":
            events.append({"key": f"task:{f.name}", "kind": "task_done", "title": title, "url": fm.get("source", ""),
                           "ts": (fm.get("updated") or "")[:10] + "T12:00:00Z", "project": project})
        else:
            items.append({"key": f"task:{f.name}", "kind": "task", "title": title, "who": "",
                          "url": fm.get("source", ""), "status": fm.get("status", "open"),
                          "detail": {"due": fm.get("due", "")}, "ts": norm_ts(fm.get("due", "")), "project": project})
    return items, events


# ---------- refresh ----------

def store(con, source, items=(), events=(), stats=(), default_project=None):
    con.execute("DELETE FROM items WHERE source = ?", (source,))
    con.execute("DELETE FROM stats WHERE source = ?", (source,))
    for it in items:
        con.execute("INSERT OR REPLACE INTO items VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (it["key"], source, it["kind"], it.get("project") or default_project, it.get("title", ""),
                     it.get("who", ""), it.get("url", ""), it.get("status", ""), json.dumps(it.get("detail", {})),
                     it.get("ts") or ""))
    for ev in events:
        con.execute("INSERT OR REPLACE INTO events VALUES (?,?,?,?,?,?)",
                    (ev["key"], ev.get("project") or default_project, ev["kind"], ev.get("title", ""),
                     ev.get("url", ""), ev.get("ts") or iso(now())))
    for s in stats:
        con.execute("INSERT OR REPLACE INTO stats VALUES (?,?,?,?,?)",
                    (s["key"], source, s.get("project"), s["kind"], json.dumps(s["body"], ensure_ascii=False)))


def refresh(sp, code=True, deep=True):
    """Refresh this space (and, if deep, its children). code=False skips gh/glab, for a quick feed update."""
    since = now() - timedelta(days=PROGRESS_DAYS)
    errors, me_cache = {}, {}
    con = sp.db()
    sources = []
    for p in sp.projects:
        for r in p.get("repos", []):
            host, repo = r.get("host", "github"), r["repo"]
            name = f"{host}:{r.get('hostname', '')}/{repo}" if r.get("hostname") else f"{host}:{repo}"
            sources.append(name)
            if not code:
                continue
            try:
                if host == "gitlab":
                    items, events = fetch_gitlab(r.get("hostname"), repo, since, me_cache)
                else:
                    items, events = fetch_github(repo, since, me_cache, r.get("hostname"))
                with con:
                    store(con, name, items, events, default_project=p["id"])
            except Exception as e:  # keep the last good data, show the error
                errors[name] = str(e)[:200]
    feed_dir = sp.dir / "feed"
    for f in sorted(feed_dir.glob("*.json")) if feed_dir.exists() else []:
        name = f"feed:{f.stem}"
        sources.append(name)
        try:
            items, events, stats, generated = read_feed(sp, f)
            with con:
                store(con, name, items, events, stats)
                con.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (f"generated:{f.stem}", generated or ""))
        except Exception as e:
            errors[name] = str(e)[:200]
    for name, reader in (("queue", read_queue), ("tasks", read_tasks)):
        sources.append(name)
        try:
            items, events = reader(sp)
            with con:
                store(con, name, items, events)
        except Exception as e:
            errors[name] = str(e)[:200]
    with con:
        marks = ",".join("?" * len(sources))
        con.execute(f"DELETE FROM items WHERE source NOT IN ({marks})", sources)
        con.execute(f"DELETE FROM stats WHERE source NOT IN ({marks})", sources)
        con.execute("INSERT OR REPLACE INTO meta VALUES ('refreshed', ?)", (iso(now()),))
        if code:
            con.execute("INSERT OR REPLACE INTO meta VALUES ('errors', ?)", (json.dumps(errors),))
    con.close()
    if deep:
        for c, child, err in sp.children():
            if child:
                for k, v in refresh(child, code).items():
                    errors[f"{c['id']}/{k}"] = v
            else:
                errors[c["id"]] = err
    return errors


# ---------- state ----------

def is_message(i):
    return i["kind"] in ("message", "mail")


def is_open_task(i):
    return i["kind"] == "task" and i["status"] not in ("done", "cancelled")


def is_upcoming(i, horizon_days=14):
    t = parse_ts(i["ts"])
    return i["kind"] == "event" and t is not None and now() - timedelta(hours=2) <= t <= now() + timedelta(days=horizon_days)


def totals_of(items, events):
    week = iso(now() - timedelta(days=7))
    soon = now() + timedelta(days=3)
    return {
        "urgent": sum(1 for i in items if is_message(i) and i["status"] == "urgent"),
        "unread": sum(1 for i in items if is_message(i)),
        "queue": sum(1 for i in items if i["kind"] == "queue"),
        "reviews": sum(1 for i in items if i["kind"] == "pr" and i["detail"].get("review_requested")),
        "open_prs": sum(1 for i in items if i["kind"] == "pr"),
        "due_soon": sum(1 for i in items if is_open_task(i) and parse_ts(i["ts"]) and parse_ts(i["ts"]) <= soon),
        "merged_week": sum(1 for e in events if e["kind"] == "pr_merged" and e["ts"] >= week),
        "done_week": sum(1 for e in events if e["kind"] != "pr_merged" and e["ts"] >= week),
    }


def load(sp):
    con = sp.db()
    meta = {r["k"]: r["v"] for r in con.execute("SELECT k, v FROM meta")}
    items = [dict(r) | {"detail": json.loads(r["detail"] or "{}")} for r in con.execute("SELECT * FROM items")]
    since = iso(now() - timedelta(days=PROGRESS_DAYS))
    events = [dict(r) for r in con.execute("SELECT * FROM events WHERE ts >= ? ORDER BY ts", (since,))]
    stats = [dict(r) | {"body": json.loads(r["body"])} for r in con.execute("SELECT * FROM stats ORDER BY key")]
    con.close()
    return meta, items, events, stats


def urgency(i):
    """Lower is more pressing; used to pick what a summary shows."""
    if is_message(i):
        return {"urgent": 0, "you": 2, "agent": 4}.get(i["status"], 6)
    if i["kind"] == "queue":
        return 1
    if i["kind"] == "pr":
        t = parse_ts(i["ts"])
        if i["detail"].get("draft") or (t and t < now() - timedelta(days=30)):
            return 8  # drafts and PRs nobody touched in a month: in the project view, not the summary
        return 2 if i["detail"].get("review_requested") else (3 if i["detail"].get("mine") and i["detail"].get("ci") == "failed" else 7)
    if is_open_task(i):
        t = parse_ts(i["ts"])
        return 1 if t and t < now() + timedelta(days=1) else (3 if t and t < now() + timedelta(days=3) else 6)
    if i["kind"] == "event":
        t = parse_ts(i["ts"])
        return 3 if t and t < now() + timedelta(days=1) else 8
    return 9


def project_columns(sp, items, events, stats):
    known = {p["id"] for p in sp.projects}
    columns = [dict(p) for p in sp.projects]
    rest = lambda pid: (pid or "") not in known
    if any(rest(i["project"]) for i in items) or any(rest(s["project"]) for s in stats):
        columns.append({"id": "", "name": "Everything else", "links": []})
    for col in columns:
        pid = col["id"]
        mine = lambda x: (x["project"] or "") == pid or (pid == "" and rest(x["project"]))
        its = [i for i in items if mine(i)]
        evs = [e for e in events if mine(e)]
        col["prs"] = sorted([i for i in its if i["kind"] == "pr"],
                            key=lambda i: (not i["detail"].get("review_requested"), bool(i["detail"].get("draft")), i["ts"]))
        col["messages"] = sorted([i for i in its if is_message(i)], key=lambda i: (urgency(i), i["ts"]))
        col["queue"] = [i for i in its if i["kind"] == "queue"]
        col["tasks"] = sorted([i for i in its if is_open_task(i)], key=lambda i: i["ts"] or "9999")
        col["upcoming"] = sorted([i for i in its if is_upcoming(i)], key=lambda i: i["ts"])
        col["links_feed"] = [i for i in its if i["kind"] == "link"]
        col["stats"] = [s["body"] for s in stats if mine(s) and s["kind"] == "stat"]
        col["breakdowns"] = [s["body"] for s in stats if mine(s) and s["kind"] == "breakdown"]
        col["totals"] = totals_of(its, evs)
        col["daily"] = daily_counts(evs)
    return columns


def state(sp, depth=1):
    meta, items, events, stats = load(sp)
    st = {"title": sp.title, "trail": list(sp.trail), "refreshed": meta.get("refreshed", ""),
          "errors": json.loads(meta.get("errors", "{}")), "spaces": [],
          "columns": project_columns(sp, items, events, stats), "pins": json.loads(meta.get("pins", "[]")),
          "order": json.loads(meta.get("order", "[]"))}
    for c in st["columns"]:
        c["pinned"] = f"p:{c['id']}" in st["pins"]
    all_items, all_events = list(items), list(events)
    for c, child, err in sp.children():
        if not child:
            st["spaces"].append({"id": c["id"], "title": c.get("name") or c["id"], "error": err})
            continue
        cst = state(child, depth - 1) if depth > 0 else None
        cmeta, citems, cevents, _ = load(child)
        for sub_c, sub, _ in child.children():  # summaries count everything below a space
            if sub:
                _, si, se, _ = load(sub)
                citems += si
                cevents += se
        all_items += citems
        all_events += cevents
        st["spaces"].append({
            "id": c["id"], "title": child.title, "goal": c.get("goal") or child.cfg.get("goal", ""),
            "links": c.get("links") or child.cfg.get("links", []),
            "totals": totals_of(citems, cevents), "daily": daily_counts(cevents),
            "top": sorted([i for i in citems if urgency(i) < 6 or is_upcoming(i)], key=lambda i: (urgency(i), i["ts"]))[:8],
            "projects": [{"id": p["id"], "name": p.get("name", p["id"])} for p in child.projects],
            "children": [{"id": cc["id"], "name": cc.get("name") or cc["id"]} for cc in child.cfg.get("spaces", [])],
            "stats": [s for col in (cst["columns"] if cst else []) for s in col["stats"]][:4],
            "breakdowns": [b for col in (cst["columns"] if cst else []) for b in col["breakdowns"]][:1],
            "errors": len(json.loads(cmeta.get("errors", "{}"))),
        })
    st["totals"] = totals_of(all_items, all_events)
    return st


def daily_counts(evs):
    today = datetime.now().astimezone().date()
    counts = {today - timedelta(days=d): 0 for d in range(PROGRESS_DAYS)}
    for e in evs:
        ts = parse_ts(e["ts"])
        if ts and ts.astimezone().date() in counts:
            counts[ts.astimezone().date()] += 1
    return [counts[d] for d in sorted(counts)]


# ---------- page ----------

def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def safe_url(u):
    return u if isinstance(u, str) and re.match(r"^(https?://|/s/)", u) else ""


def link(text, url, cls=""):
    u = safe_url(url)
    c = f' class="{cls}"' if cls else ""
    ext = "" if u.startswith("/") else ' target="_blank" rel="noopener"'
    return f'<a{c} href="{esc(u)}"{ext}>{esc(text)}</a>' if u else f"<span{c}>{esc(text)}</span>"


def when(ts):
    """'3h ago' for the past, 'in 2d' / 'Thu 10:00' for the future."""
    t = parse_ts(ts)
    if not t:
        return ""
    s = (now() - t).total_seconds()
    if s >= 0:
        return f"{max(1, int(s // 60))}m ago" if s < 3600 else (f"{int(s // 3600)}h ago" if s < 86400 else f"{int(s // 86400)}d ago")
    local = t.astimezone()
    if local.date() == datetime.now().astimezone().date():
        return "today " + local.strftime("%H:%M")
    if -s < 7 * 86400:
        return local.strftime("%a %H:%M").replace(" 00:00", "")
    return local.strftime("%d %b").lstrip("0")


def pill(text, tone):
    return f'<span class="pill {tone}">{esc(text)}</span>'


def pr_row(i):
    d = i["detail"]
    pills = []
    if d.get("review_requested"):
        pills.append(pill("your review", "accent"))
    if d.get("draft"):
        pills.append(pill("draft", "muted"))
    if d.get("ci"):
        pills.append(pill("CI " + d["ci"], {"passed": "good", "failed": "bad", "running": "warn"}.get(d["ci"], "muted")))
    if d.get("review") and not d.get("draft"):
        pills.append(pill(d["review"], {"approved": "good", "changes requested": "bad"}.get(d["review"], "warn")))
    if d.get("conflicts"):
        pills.append(pill("conflicts", "bad"))
    who = "you" if d.get("mine") else i["who"]
    num = f'{esc(d.get("repo", "").split("/")[-1])}{"!" if d.get("mr") else "#"}{esc(d.get("number"))} · ' if d.get("number") else ""
    return (f'<li class="row">{link(i["title"], i["url"], "title")}'
            f'<div class="sub">{num}{esc(who)} · {esc(when(i["ts"]))} {"".join(pills)}</div></li>')


CLASS_LABEL = {"urgent": ("urgent", "bad"), "you": ("needs you", "accent"), "agent": ("draft ready", "warn"), "fyi": ("fyi", "muted")}


def msg_row(i):
    label, tone = CLASS_LABEL.get(i["status"], (i["status"], "muted"))
    where = i["detail"].get("where", "")
    icon = "✉" if i["kind"] == "mail" else "💬"
    return (f'<li class="row">{link(i["title"], i["url"], "title")}'
            f'<div class="sub"><span class="icon">{icon}</span> {esc(i["who"])}{" · " + esc(where) if where else ""}'
            f' · {esc(when(i["ts"]))} {pill(label, tone)}</div></li>')


def task_row(i):
    t = parse_ts(i["ts"])
    overdue = t and t < now()
    due = pill(("overdue " if overdue else "due ") + when(i["ts"]), "bad" if overdue else "muted") if t else ""
    note = i["detail"].get("note") or i["detail"].get("where") or ""
    return f'<li class="row">{link(i["title"], i["url"], "title")}<div class="sub">{esc(note)} {due}</div></li>'


def event_row(i):
    where = i["detail"].get("where", "")
    return (f'<li class="row"><span class="time">{esc(when(i["ts"]))}</span> {link(i["title"], i["url"], "title inline")}'
            f'{"<div class=sub>" + esc(where) + "</div>" if where else ""}</li>')


def top_row(i):
    if is_message(i):
        return msg_row(i)
    if i["kind"] == "pr":
        return pr_row(i)
    if i["kind"] == "event":
        return event_row(i)
    if i["kind"] == "queue":
        return f'<li class="row">{link(i["title"], i["url"], "title")}<div class="sub">{pill("waiting on you", "accent")}</div></li>'
    return task_row(i)


def bars(daily):
    top = max(daily + [1])
    w = 6
    rects = "".join(
        f'<rect x="{n * (w + 2)}" y="{22 - (max(2, round(20 * v / top)) if v else 2)}" width="{w}" '
        f'height="{max(2, round(20 * v / top)) if v else 2}" class="{"on" if v else "off"}"><title>{v}</title></rect>'
        for n, v in enumerate(daily))
    return f'<svg class="bars" width="{len(daily) * (w + 2)}" height="22" role="img" aria-label="done per day, last {len(daily)} days">{rects}</svg>'


def stat_tiles(stats):
    if not stats:
        return ""
    cells = "".join(f'<div class="stat"><b>{esc(s["value"])}{esc(s.get("unit", ""))}</b><span>{esc(s["label"])}</span>'
                    f'{"<small>" + esc(s["hint"]) + "</small>" if s.get("hint") else ""}</div>' for s in stats)
    return f'<div class="stats">{cells}</div>'


def breakdown(b):
    rows = sorted(b["rows"], key=lambda r: -r["value"])[:12]
    top = max([r["value"] for r in rows] + [1])
    body = "".join(f'<div class="hb"><span class="hl">{esc(r["label"])}</span><span class="track">'
                   f'<span class="fill" style="width:{100 * r["value"] / top:.0f}%"></span></span><b>{esc(r["value"])}</b></div>'
                   for r in rows)
    return f'<section><h3>{esc(b["title"])}</h3>{body}</section>'


def section(title, rows, empty=""):
    if not rows and not empty:
        return ""
    body = "".join(rows) if rows else f'<li class="empty">{esc(empty)}</li>'
    return f'<section><h3>{esc(title)} <span class="n">{len(rows)}</span></h3><ul>{body}</ul></section>'


def progress(t, daily, show_merged):
    merged = f'<b>{t["merged_week"]}</b> merged · ' if show_merged else ""
    return f'<div class="progress">{merged}<b>{t["done_week"]}</b> done this week {bars(daily)}</div>'


def chips(links):
    return "".join(link(l.get("label", l.get("url")), l.get("url"), "chip") for l in links or [])


def project_column(col):
    goal = f'<p class="goal">{esc(col.get("goal"))}</p>' if col.get("goal") else ""
    has_code = bool(col.get("repos") or col["prs"])
    parts = [f'<header><h2>{esc(col.get("name") or "Everything else")}</h2>{goal}<div class="chips">{chips(col.get("links"))}</div>'
             f'{progress(col["totals"], col["daily"], has_code)}</header>',
             stat_tiles(col["stats"]),
             section("Waiting on you", [top_row(i) for i in col["queue"]]),
             section("Unread", [msg_row(i) for i in col["messages"]]),
             section("Coming up", [event_row(i) for i in col["upcoming"]]),
             section("Pull requests" if not any(i["detail"].get("mr") for i in col["prs"]) else "Merge requests",
                     [pr_row(i) for i in col["prs"]], "None open" if col.get("repos") else ""),
             section("Tasks", [task_row(i) for i in col["tasks"]]),
             section("Links", [simple_link(i) for i in col["links_feed"]]),
             "".join(breakdown(b) for b in col["breakdowns"])]
    quiet = not "".join(parts[1:])
    return f'<article class="col{" quiet" if quiet else ""}">{"".join(parts)}</article>'


def simple_link(i):
    return f'<li class="row">{link(i["title"], i["url"], "title")}<div class="sub">{esc(i["who"])}</div></li>'


def space_column(s, base):
    href = f"{base}/{s['id']}"
    if s.get("error"):
        return f'<article class="col space"><header><h2>{esc(s["title"])}</h2><p class="goal warn">{esc(s["error"])}</p></header></article>'
    t = s["totals"]
    nums = [("urgent", t["urgent"], "bad"), ("unread", t["unread"], ""), ("waiting", t["queue"], "accent"),
            ("reviews", t["reviews"], "accent"), ("PRs", t["open_prs"], ""), ("due soon", t["due_soon"], "warn")]
    counts = "".join(f'<span class="cnt {c if v else ""}"><b>{v}</b> {esc(k)}</span>' for k, v, c in nums if v or k in ("unread",))
    inner = "".join(link(p["name"], f"{href}#p-{p['id']}", "chip sub-chip") for p in s["projects"]) + \
        "".join(link(c["name"], f"{href}/{c['id']}", "chip sub-chip") for c in s["children"])
    goal = f'<p class="goal">{esc(s["goal"])}</p>' if s.get("goal") else ""
    warn = f'<p class="goal warn">{s["errors"]} source(s) failed to refresh</p>' if s.get("errors") else ""
    return (f'<article class="col space"><header><h2>{link(s["title"] + " →", href)}</h2>{goal}{warn}'
            f'<div class="counts">{counts}</div><div class="chips">{chips(s["links"])}{inner}</div>'
            f'{progress(t, s["daily"], t["merged_week"] > 0 or t["open_prs"] > 0)}</header>'
            f'{stat_tiles(s["stats"])}'
            f'{section("Top", [top_row(i) for i in s["top"]], "" if s.get("breakdowns") else "Nothing pressing")}'
            f'{"".join(breakdown(b) for b in s.get("breakdowns", []))}</article>')


def pin_button(here, key, pinned):
    action = "/pin/" + here if here else "/pin"
    title = "Unpin" if pinned else "Pin to the top"
    return (f'<form class="pin" method="post" action="{esc(action)}"><input type="hidden" name="card" value="{esc(key)}">'
            f'<button class="{"on" if pinned else ""}" title="{title}" aria-label="{title}">{"★" if pinned else "☆"}</button></form>')


def toggle_pin(sp, key):
    """Pin a card of this space to the top, or unpin it. Pins keep the order they were made in."""
    con = sp.db()
    with con:
        row = con.execute("SELECT v FROM meta WHERE k = 'pins'").fetchone()
        pins = json.loads(row["v"]) if row else []
        pins = [p for p in pins if p != key] if key in pins else pins + [key]
        con.execute("INSERT OR REPLACE INTO meta VALUES ('pins', ?)", (json.dumps(pins),))
    con.close()
    return pins


def set_layout(sp, pins, order):
    """Store the pinned cards and the order of the rest, as the page's drag and drop left them."""
    con = sp.db()
    with con:
        con.execute("INSERT OR REPLACE INTO meta VALUES ('pins', ?)", (json.dumps(pins),))
        con.execute("INSERT OR REPLACE INTO meta VALUES ('order', ?)", (json.dumps(order),))
    con.close()


def page(st, base):
    t = st["totals"]
    tiles = [("Urgent", t["urgent"], "bad" if t["urgent"] else ""), ("Unread", t["unread"], ""),
             ("Waiting on you", t["queue"], "accent" if t["queue"] else ""),
             ("Due in 3 days", t["due_soon"], "warn" if t["due_soon"] else ""),
             ("Your reviews", t["reviews"], "accent" if t["reviews"] else ""),
             ("Open PRs", t["open_prs"], ""), ("Merged this week", t["merged_week"], "good"),
             ("Done this week", t["done_week"], "good")]
    tiles_html = "".join(f'<div class="tile {c}"><b>{v}</b><span>{esc(k)}</span></div>' for k, v, c in tiles if v or k in ("Urgent", "Unread"))
    errs = "".join(f"<li>{esc(k)}: {esc(v)}</li>" for k, v in st["errors"].items())
    errs_html = f'<details class="errors"><summary>{len(st["errors"])} source(s) failed to refresh</summary><ul>{errs}</ul></details>' if errs else ""
    crumbs = ['<a href="/">Home</a>'] if st["trail"] else []
    for n, sid in enumerate(st["trail"][:-1]):
        crumbs.append(f'<a href="/s/{"/".join(st["trail"][:n + 1])}">{esc(sid)}</a>')
    crumb_html = f'<nav>{" / ".join(crumbs)} /</nav>' if crumbs else ""
    here = "/".join(st["trail"])
    cards = [(f"s:{s['id']}", space_column(s, base)) for s in st["spaces"]]
    cards += [(f"p:{c['id']}", project_column(c).replace('<article', f'<article id="p-{esc(c["id"])}"', 1))
              for c in st["columns"]
              if c["id"] or c["messages"] or c["tasks"] or c["prs"] or c["stats"] or c["upcoming"] or c["queue"]]
    pins = st.get("pins", [])
    order = st.get("order", [])
    with_pin = lambda key, html_: html_.replace("<header>", "<header>" + pin_button(here, key, key in pins), 1).replace(
        "<article", f'<article draggable="true" data-key="{esc(key)}"', 1)
    pinned = sorted([(k, h) for k, h in cards if k in pins], key=lambda kh: pins.index(kh[0]))
    rest = [(k, h) for k, h in cards if k not in pins]
    rest.sort(key=lambda kh: order.index(kh[0]) if kh[0] in order else len(order) + cards.index(kh))
    top_row = f'<div class="pinned zone" data-zone="pins">{"".join(with_pin(k, h) for k, h in pinned)}</div>'
    cols = top_row + f'<div class="flow zone" data-zone="order">{"".join(with_pin(k, h) for k, h in rest)}</div>'
    refreshed = parse_ts(st["refreshed"])
    stamp = refreshed.astimezone().strftime("%a %H:%M") if refreshed else "never"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="refresh" content="60">
<title>{esc(st["title"])}</title><style>{CSS}</style></head><body>
<div class="top">{crumb_html}<h1>{esc(st["title"])}</h1><div class="tiles">{tiles_html}</div>
<form method="post" action="/refresh"><input type="hidden" name="back" value="{esc(base if st['trail'] else '/')}"><button>Refresh</button><small>updated {esc(stamp)}</small></form></div>
{errs_html}<main class="{'has-pins' if pinned else ''}" data-here="{esc(here)}">{cols}</main><script>{JS}</script></body></html>"""


CSS = """
:root{--bg:#0d1014;--card:#151a21;--card2:#1b222b;--line:#252d37;--fg:#e8edf2;--dim:#8a95a3;--accent:#79b8ff;--good:#56d364;--warn:#e3b341;--bad:#ff6b61}
@media (prefers-color-scheme:light){:root{--bg:#f4f6f8;--card:#fff;--card2:#f6f8fa;--line:#dde3e9;--fg:#1d2329;--dim:#5b6672;--accent:#0b62d6;--good:#1a7f37;--warn:#9a6700;--bad:#cf222e}}
*{box-sizing:border-box}html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:13px/1.4 -apple-system,BlinkMacSystemFont,"Inter","Segoe UI",sans-serif;display:flex;flex-direction:column;overflow:hidden}
a{color:inherit;text-decoration:none}a:hover{color:var(--accent)}
.top{display:flex;align-items:center;gap:16px;padding:12px 18px;border-bottom:1px solid var(--line)}
nav{color:var(--dim);white-space:nowrap}nav a:hover{color:var(--accent)}
h1{font-size:16px;margin:0;white-space:nowrap}
.tiles{display:flex;gap:8px;flex:1;flex-wrap:wrap}
.tile{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:4px 11px;display:flex;align-items:baseline;gap:7px}
.tile b{font-size:18px;font-variant-numeric:tabular-nums}.tile span{color:var(--dim)}
.tile.bad b{color:var(--bad)}.tile.accent b{color:var(--accent)}.tile.good b{color:var(--good)}.tile.warn b{color:var(--warn)}
form{display:flex;align-items:center;gap:8px}button{background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:5px 12px;cursor:pointer}
button:hover{border-color:var(--accent)}small{color:var(--dim)}
.errors{padding:6px 18px;color:var(--warn);border-bottom:1px solid var(--line)}.errors ul{margin:4px 0;padding-left:18px}
main{flex:1;display:flex;gap:12px;padding:12px 18px;min-height:0;overflow:hidden}
.flow{flex:1;min-width:0;column-width:320px;column-gap:12px;overflow-y:auto}
.pinned{flex:0 0 340px;display:flex;flex-direction:column;gap:12px;overflow-y:auto;padding-right:12px;border-right:1px dashed var(--line)}
main:not(.has-pins):not(.dragging) .pinned{display:none}
main.dragging .pinned{min-height:120px}
.pinned:empty::before{content:"Drop here to pin";color:var(--dim);padding:20px 8px;border:1px dashed var(--line);border-radius:10px;text-align:center}
.col[draggable]{cursor:grab}.col.drag-src{opacity:.35}
.drop-before{box-shadow:0 -3px 0 var(--accent)}.drop-after{box-shadow:0 3px 0 var(--accent)}
.pinned .col{margin:0;flex-shrink:0;border-color:color-mix(in srgb,var(--accent) 45%,var(--line))}
.pin{position:absolute;top:8px;right:8px;margin:0}.pin button{border:0;background:none;padding:2px 4px;color:var(--dim);font-size:15px;line-height:1;opacity:.45}
.col:hover .pin button,.pin button.on{opacity:1}.pin button.on{color:var(--warn)}.pin button:hover{color:var(--warn)}
.col header h2{padding-right:22px}
.anchor{display:none}
.col{background:var(--card);border:1px solid var(--line);border-radius:10px;display:flex;flex-direction:column;break-inside:avoid;margin:0 0 12px;max-height:calc(100vh - 110px);overflow-y:auto}
.col.quiet header{border-bottom:0}
.col.space{background:linear-gradient(180deg,var(--card2),var(--card) 140px)}
.col header{padding:10px 14px 8px;border-bottom:1px solid var(--line);position:sticky;top:0;background:inherit;z-index:1}
.col.space header{background:var(--card2)}
h2{font-size:15px;margin:0 0 4px}.goal{margin:0 0 6px;color:var(--dim)}.goal.warn{color:var(--warn)}
.counts{display:flex;flex-wrap:wrap;gap:4px 12px;margin:2px 0 8px;color:var(--dim)}.cnt b{color:var(--fg);font-size:15px}
.cnt.bad b{color:var(--bad)}.cnt.accent b{color:var(--accent)}.cnt.warn b{color:var(--warn)}
.chips{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:8px}.chip{border:1px solid var(--line);border-radius:12px;padding:1px 9px;color:var(--dim)}
.chip:hover{border-color:var(--accent)}.sub-chip{border-style:dashed}
.progress{display:flex;align-items:center;gap:6px;color:var(--dim);white-space:nowrap}.progress b{color:var(--fg)}
.bars{margin-left:auto}.bars .on{fill:var(--good)}.bars .off{fill:var(--line)}
.stats{display:grid;grid-template-columns:repeat(auto-fill,minmax(88px,1fr));gap:6px;padding:10px 14px 2px}
.stat{background:var(--card2);border:1px solid var(--line);border-radius:8px;padding:6px 8px;display:flex;flex-direction:column}
.stat b{font-size:17px;font-variant-numeric:tabular-nums}.stat span{color:var(--dim);font-size:11px}.stat small{font-size:10px}
section{padding:6px 14px}h3{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--dim);margin:4px 0 6px}
.n{color:var(--fg)}ul{list-style:none;margin:0;padding:0}
.row{padding:5px 0;border-top:1px solid var(--line)}.row:first-child{border-top:0}
.title{display:block;font-weight:500}.title.inline{display:inline}.time{color:var(--accent);font-variant-numeric:tabular-nums;margin-right:4px}
.sub{color:var(--dim);margin-top:2px;display:flex;flex-wrap:wrap;gap:4px;align-items:center}
.empty{color:var(--dim);padding:4px 0}
.pill{border-radius:10px;padding:0 7px;font-size:11px;border:1px solid currentColor}
.pill.good{color:var(--good)}.pill.bad{color:var(--bad)}.pill.warn{color:var(--warn)}.pill.accent{color:var(--accent)}.pill.muted{color:var(--dim)}
.icon{opacity:.75}
.hb{display:grid;grid-template-columns:110px 1fr 34px;gap:8px;align-items:center;padding:2px 0}
.hl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--dim)}.hb b{text-align:right;font-variant-numeric:tabular-nums;font-weight:500}
.track{background:var(--card2);border-radius:3px;height:8px;overflow:hidden}.fill{display:block;height:100%;background:var(--accent);border-radius:3px}
"""

JS = r"""
(() => {
  const main = document.querySelector("main");
  let src = null, mark = null;
  const clear = () => { if (mark) mark.classList.remove("drop-before", "drop-after"); mark = null; };
  const save = () => {
    const keys = z => [...document.querySelectorAll(`.zone[data-zone=${z}] > .col`)].map(c => c.dataset.key);
    const here = main.dataset.here;
    fetch("/order" + (here ? "/" + here : ""), {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({pins: keys("pins"), order: keys("order")})}).then(() => location.reload());
  };
  document.addEventListener("dragstart", e => {
    const card = e.target.closest && e.target.closest(".col[draggable]");
    if (!card || e.target.tagName === "A") { if (card) e.preventDefault(); return; }
    src = card; card.classList.add("drag-src"); main.classList.add("dragging");
    e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", card.dataset.key);
  });
  document.addEventListener("dragend", () => { if (src) src.classList.remove("drag-src"); main.classList.remove("dragging"); clear(); src = null; });
  document.querySelectorAll(".zone").forEach(zone => {
    zone.addEventListener("dragover", e => {
      if (!src) return; e.preventDefault();
      const card = e.target.closest(".col[draggable]");
      clear();
      if (card && card !== src) {
        const r = card.getBoundingClientRect();
        mark = card; card.classList.add(e.clientY < r.top + r.height / 2 ? "drop-before" : "drop-after");
      }
    });
    zone.addEventListener("drop", e => {
      if (!src) return; e.preventDefault();
      if (mark) mark.parentNode.insertBefore(src, mark.classList.contains("drop-before") ? mark : mark.nextSibling);
      else zone.appendChild(src);
      clear(); save();
    });
  });
  // the page reloads itself every minute; not while a card is being dragged
  document.querySelector('meta[http-equiv="refresh"]')?.remove();
  setInterval(() => { if (!src) location.reload(); }, 60000);
})();
"""


# ---------- server ----------

def serve(root, port):
    lock = threading.Lock()
    minutes = int(root.cfg.get("refresh_minutes", 15))

    def do_refresh(sp=root, code=True):
        with lock:
            return refresh(sp, code)

    def loop():
        while True:
            try:
                do_refresh()
            except Exception as e:
                print("refresh failed:", e, file=sys.stderr)
            time.sleep(minutes * 60)

    threading.Thread(target=loop, daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def send(self, code, body, ctype):
            data = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def space_at(self, path, prefix):
            ids = [p for p in path[len(prefix):].split("/") if p]
            return root.find(ids), ids

        def local_only(self):
            """Refuse requests a web page in a browser could forge: only this machine's own pages may post."""
            origin = self.headers.get("Origin")
            return not origin or urlsplit(origin).hostname in ("127.0.0.1", "localhost")

        def do_GET(self):
            path = urlsplit(self.path).path
            if path in ("/", "") or path.startswith("/s/"):
                sp, ids = (root, []) if path in ("/", "") else self.space_at(path, "/s/")
                if not sp:
                    return self.send(404, "no such space", "text/plain")
                base = "/s/" + "/".join(ids) if ids else "/s"
                self.send(200, page(state(sp), base), "text/html; charset=utf-8")
            elif path == "/api/state" or path.startswith("/api/state/"):
                sp, _ = self.space_at(path, "/api/state")
                if not sp:
                    return self.send(404, '{"error":"no such space"}', "application/json")
                self.send(200, json.dumps(state(sp), indent=1, ensure_ascii=False), "application/json")
            else:
                self.send(404, "not found", "text/plain")

        def do_POST(self):
            path = urlsplit(self.path).path
            if not self.local_only():
                return self.send(403, "only local pages may post", "text/plain")
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(min(length, 5_000_000))
            if path == "/refresh":
                do_refresh()
                back = dict(p.split("=", 1) for p in body.decode().split("&") if "=" in p).get("back", "/")
                back = back.replace("%2F", "/")
                self.send_response(303)
                self.send_header("Location", back if back.startswith("/") and not back.startswith("//") else "/")
                self.end_headers()
            elif path == "/pin" or path.startswith("/pin/"):
                sp, ids = self.space_at(path, "/pin")
                key = parse_qs(body.decode()).get("card", [""])[0]
                if not sp or not re.match(r"^[ps]:[\w.-]*$", key):
                    return self.send(400, "bad pin", "text/plain")
                toggle_pin(sp, key)
                self.send_response(303)
                self.send_header("Location", "/s/" + "/".join(ids) if ids else "/")
                self.end_headers()
            elif path == "/order" or path.startswith("/order/"):
                sp, _ = self.space_at(path, "/order")
                try:
                    data = json.loads(body)
                    lists = {k: [str(x) for x in data[k]] for k in ("pins", "order")}
                except (ValueError, KeyError, TypeError):
                    return self.send(400, '{"error":"send {pins: [...], order: [...]}"}', "application/json")
                if not sp or not all(re.match(r"^[ps]:[\w.-]*$", x) for v in lists.values() for x in v):
                    return self.send(400, '{"error":"bad card keys"}', "application/json")
                set_layout(sp, lists["pins"], lists["order"])
                self.send(200, '{"ok": true}', "application/json")
            elif path.startswith("/api/feed"):
                # POST /api/feed/<space>/<space>... with a feed document; the root space if none is named.
                if "application/json" not in (self.headers.get("Content-Type") or ""):
                    return self.send(415, '{"error":"send Content-Type: application/json"}', "application/json")
                sp, _ = self.space_at(path, "/api/feed")
                if not sp:
                    return self.send(404, '{"error":"no such space"}', "application/json")
                try:
                    data = json.loads(body)
                except ValueError:
                    return self.send(400, '{"errors":["body is not JSON"]}', "application/json")
                errs = write_feed(sp, data)
                if errs:
                    return self.send(422, json.dumps({"errors": errs}), "application/json")
                do_refresh(sp, code=False)
                self.send(200, json.dumps({"ok": True, "space": "/".join(sp.trail) or "/", "source": data["source"]}),
                          "application/json")
            else:
                self.send(404, "not found", "text/plain")

        def log_message(self, *args):
            pass

    print(f"{root.title}: http://127.0.0.1:{port}  (refreshes every {minutes} min)")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["refresh", "serve", "state", "check"])
    ap.add_argument("files", nargs="*", help="feed files, for check")
    ap.add_argument("--workspace", default=".", help="the (root) space's folder; default: current folder")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    if a.command == "check":
        bad = 0
        for f in a.files:
            try:
                errs = validate_feed(json.loads(Path(f).read_text()))
            except ValueError as e:
                errs = [f"not JSON: {e}"]
            print(f"{f}: " + ("ok" if not errs else "\n  " + "\n  ".join(errs)))
            bad += bool(errs)
        sys.exit(1 if bad else 0)
    try:
        sp = Space(a.workspace)
    except FileNotFoundError as e:
        sys.exit(str(e))
    if a.command == "refresh":
        errors = refresh(sp)
        for k, v in errors.items():
            print(f"couldn't refresh {k}: {v}", file=sys.stderr)
        print("refreshed" + (f" with {len(errors)} error(s)" if errors else ""))
    elif a.command == "state":
        print(json.dumps(state(sp), indent=1, ensure_ascii=False))
    else:
        serve(sp, a.port)


if __name__ == "__main__":
    main()
