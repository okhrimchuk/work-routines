# Dashboard

A command center on one screen. Spaces nest: a personal home can hold a job, studies and personal matters, each a summary column that opens into its own projects. Each project column shows:

- links to the project's resources,
- unread messages and mail, each linking to the thread,
- what's waiting on you (open items in the decision queue),
- open pull requests (GitHub) or merge requests (GitLab), with CI, review, draft and conflict status, your reviews first,
- open tasks,
- progress: PRs merged and items done this week, with a bar per day for the last 14 days.

Along the top: urgent, unread, waiting on you, due in 3 days, your reviews, open PRs, merged and done this week. Feeds can add stat tiles and bar breakdowns (for example, what a personal assistant was used for).

## Arranging cards

Drag a card to move it. The pinned column on the left holds the cards you want first: drop a card there, or click its star, to pin it; drag it out, or click the star again, to unpin it. Each space keeps its own arrangement in its database; `/api/state` shows it as `pins` and `order`.

## Spaces

A space is a folder with a `dashboard.json`. A space lists its children under `spaces`:

```json
{"title": "Command center",
 "spaces": [{"id": "work", "name": "Work", "path": "~/work-ws"},
            {"id": "studies", "name": "Studies", "path": "studies"}]}
```

- On the parent's screen each child is a column: counts, what's most pressing across its projects, progress, its first stats, and chips that open its projects. Totals along the top add up all the children.
- `/s/work` opens a child on its own; `/s/work/<id>` goes deeper.
- A relative `path` is read from the parent's folder.
- Each space keeps its own database, so a work workspace keeps its data in its own folder. Its `dashboard.json` can move the database with `"db": "~/.local/share/…"`, for example out of a synced folder; SQLite and sync don't mix.

## How it works

`dashboard/wr_dash.py` uses only Python's standard library. Everything it stores stays in the workspace:

| File | What | Written by |
|---|---|---|
| `dashboard.json` | projects: name, goal, links, repos, keywords | you, or workspace-setup |
| `dashboard.db` | SQLite: current items, plus events for progress | `wr_dash.py refresh` |
| `feed/<source>.json` | unread messages and mail | inbox-sweep |

The dashboard has two kinds of source:

- **PRs and MRs come straight from `gh` and `glab`**, so they stay current without an agent. Refresh runs every `refresh_minutes` while the server is up, and on the Refresh button.
- **Messages and mail come from the feed**, because only the agent can read chats and mail (through its connectors). Each sweep rewrites `feed/<source>.json` with the threads it hasn't cleared. They're as fresh as the last sweep.

The queue (`queue/*.md`) and tasks (`kb/tasks/*.md`) are read directly from the workspace.

## Run it

```bash
python3 ~/work-routines/dashboard/wr_dash.py serve --workspace <workspace>
```

Then open http://127.0.0.1:8790. It listens only on this machine. `refresh` updates the database once without serving; `state` prints everything as JSON, and so does `/api/state` while the server runs. Widgets and apps read that.

## dashboard.json

```json
{
  "title": "Acme",
  "refresh_minutes": 15,
  "projects": [
    {
      "id": "importer",
      "name": "Importer v2",
      "goal": "Ship by Feb 15",
      "links": [{"label": "Board", "url": "https://tracker.example/importer"}],
      "repos": [
        {"host": "github", "repo": "acme/importer"},
        {"host": "gitlab", "hostname": "gitlab.example.com", "repo": "data/importer"}
      ],
      "match": ["importer", "#importer-dev"]
    }
  ]
}
```

- `repos`: `host` is `github` or `gitlab`. For GitHub Enterprise or self-hosted GitLab, add `hostname` (for example `github.example.com`). `gh` and `glab` must already be signed in on this machine.
- `match`: words that put a message, queue item or task into this project when the item doesn't name one. Anything unmatched goes to "Everything else".

## Feeds

The full input contract, for any assistant that supplies data, is in [dashboard-input.md](dashboard-input.md). In short, inbox-sweep writes one file per source, `feed/<source>.json` (for example `feed/slack.json` and `feed/gmail.json`), and replaces it on every sweep:

```json
{
  "source": "slack",
  "generated": "2026-12-17T09:04:00Z",
  "items": [
    {"kind": "message", "title": "Where are we with the CSV fix?", "who": "Dana Kim",
     "where": "DM", "url": "https://…", "ts": "2026-12-17T07:40:00Z",
     "class": "you", "project": "importer"}
  ]
}
```

- `kind`: `message` or `mail`.
- `class`: the sweep's class: `urgent`, `you`, `agent` or `fyi`. Noise is left out.
- `project` is optional; without it, `match` decides.
- The feed holds titles, names and links, the same data the workspace already keeps.

## Later

A native Mac app and widget can read `/api/state`, or `dashboard.db` directly. The page is built so that the widget can be a smaller view of the same state.
