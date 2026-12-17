# Dashboard input: how an assistant supplies data

The dashboard shows whatever it's given. Anything can supply it: a work-routines sweep, a personal assistant bot, a script, a cron job, another agent. This page is the whole contract. An assistant that follows it needs to know nothing else about the dashboard.

## In short

- Write one JSON document per source, a **feed**, and either:
  - save it as `<space>/feed/<source>.json`, or
  - `POST` it to `http://127.0.0.1:8765/api/feed/<space path>` while the dashboard is running.
- Each feed **replaces** the previous one from the same source. Send the full current picture every time, not changes.
- To check a file before sending it: `python3 dashboard/wr_dash.py check feed/<source>.json`.

## Spaces

A space is a folder with a `dashboard.json`. Spaces nest. For example, a personal home holds a job, studies and personal matters, and the job holds its own projects:

```
home/                      dashboard.json: spaces → work, studies, personal, assistant
├── studies/               dashboard.json + feed/
├── personal/              dashboard.json + feed/
├── assistant/             dashboard.json + feed/   (stats about the assistant itself)
└── (work is elsewhere: its workspace folder, linked by path)
```

- The home screen shows one summary column per child space: its counts, what's most pressing, progress and stats. A click opens the child on its own.
- A child space opens at `/s/<id>`, and deeper ones at `/s/<id>/<id>`.
- A feed belongs to the space whose folder holds it; its `project` fields pick a column inside that space.
- In a POST, the space path is the ids from the home space down: `/api/feed/studies`, `/api/feed/work`. `/api/feed` with no path is the home space itself.

## The feed

```json
{
  "version": 1,
  "source": "my-assistant",
  "generated": "2026-12-17T09:04:00+01:00",
  "items":      [ … things open now … ],
  "done":       [ … things finished, for progress … ],
  "stats":      [ … numbers … ],
  "breakdowns": [ … numbers by category … ]
}
```

| Field | Required | What |
|---|---|---|
| `version` | no, default 1 | contract version; this page describes 1 |
| `source` | yes | who sends it. Lowercase letters, digits, `-`, `_`. Names the file, so two senders must use different names |
| `generated` | no | when the data was collected. Shown as the source's age |
| `items` | no | what's open now: unread messages and mail, tasks, upcoming events, PRs, links |
| `done` | no | what was finished, with when. This drives "done this week" and the per-day bars |
| `stats` | no | single numbers, shown as tiles |
| `breakdowns` | no | a number per category, shown as horizontal bars |

All times are ISO 8601. A time without a zone is read as the dashboard machine's local time. A plain date (`2026-12-18`) means midnight local time.

### items

Each item has a `kind`, a `title` and, where possible, a `url`. Every item should link somewhere the user can act: the thread, the mail, the task, the event.

| Field | Kinds | What |
|---|---|---|
| `kind` | all, required | `message`, `mail`, `task`, `event`, `pr` or `link` |
| `title` | all, required | one line: the subject, the ask, the task |
| `url` | all | the deep link: chat thread, mail, task, calendar event, PR. `http(s)` only |
| `id` | all | stable id within the source. Without it, the url or position is used |
| `project` | all | the column id inside the space. Without it, the space's `match` keywords decide, and anything unmatched goes to "Everything else" |
| `who` | message, mail, pr | the sender or author |
| `where` | message, mail, event | channel, DM, mailbox, room or place |
| `ts` | all | when it was sent (messages, mail) or when it starts (events) |
| `class` | message, mail | `urgent`, `you` (needs the user), `agent` (a draft is ready) or `fyi`. Leave noise out |
| `due` | task | the due date or time; overdue tasks are marked |
| `status` | task | `open` (default), `doing`, `waiting` or `done`. Done tasks belong in `done` |
| `note` | task, event | a short second line |
| `ci`, `review`, `draft`, `conflicts`, `mine`, `review_requested`, `number` | pr | as in the built-in GitHub/GitLab view: `ci` is `passed`, `failed`, `running` or `none`; `review` is free text such as `approved` |

What shows where:
- messages and mail are listed under **Unread**, most pressing first;
- tasks under **Tasks**, by due date;
- events under **Coming up**, for the next 14 days;
- PRs under **Pull requests**;
- links under **Links**.

The space summary on the home screen picks the most pressing across all kinds: urgent messages, items waiting on the user, tasks due within a day, reviews requested, events today.

### done

```json
{"title": "Booked the dentist", "ts": "2026-12-16T18:20:00+01:00", "kind": "task_done", "project": "home", "url": "…", "id": "…"}
```

`title` and `ts` are required. `kind` is free text (`task_done`, `reminder_done`, `class_attended`, `action`) and appears in nothing but progress. Send the last 14 days; older entries are ignored. Entries are kept by `id` (or url, or title and time), so sending the same one again doesn't count it twice.

### stats

```json
{"label": "Actions, 30 days", "value": 412, "unit": "", "hint": "93% kept", "project": "usage"}
```

`label` and `value` are required. `value` is a number or very short text. `unit` is appended to the value (`%`, `€`, `h`). `hint` is a small third line. The first four stats of a space also show in its summary on the home screen.

### breakdowns

```json
{"title": "What it did, 30 days", "project": "usage",
 "rows": [{"label": "saved to KB", "value": 260}, {"label": "reminders", "value": 28}]}
```

Shown as horizontal bars, largest first, at most 12 rows.

## Rules for senders

- **Send only what the user may see on this machine.** The dashboard runs locally and shows what it's given. A source with a data boundary (a corporate workspace, a client's data) stays in its own space. Its feed never goes to a space that syncs somewhere the boundary doesn't allow.
- **Titles, names and links, not content.** A feed is an index of where to look. Message bodies, attachments and secrets don't go in it.
- **Full picture, every time.** An item missing from the new feed is gone from the screen. To clear everything, send `"items": []`.
- **Stable ids.** Use the same `id` for the same thing across sends.
- **One source name per sender.** Two senders writing the same `source` overwrite each other.
- **How often.** As often as it changes; a feed is cheap. The page reloads every minute; a POST shows up at once.

## POST

```bash
curl -s -X POST http://127.0.0.1:8765/api/feed/studies \
  -H 'Content-Type: application/json' --data @feed.json
```

| Response | Meaning |
|---|---|
| `200 {"ok": true, "space": "studies", "source": "my-assistant"}` | stored and shown |
| `422 {"errors": [...]}` | the feed broke the contract; nothing was stored |
| `404` | no such space |
| `415` | the Content-Type isn't `application/json` |
| `403` | the request came from a web page that isn't this dashboard |

The server listens only on 127.0.0.1. It refuses posts that carry another site's `Origin`, so a web page in your browser can't write to it.

## Reading back

`GET /api/state` (or `/api/state/<space path>`) returns everything the page shows as JSON: totals, the child spaces' summaries and each project column. `python3 dashboard/wr_dash.py state` prints the same. Widgets, menu-bar apps and other agents read this.

## A complete example

```json
{
  "version": 1,
  "source": "my-assistant",
  "generated": "2026-12-17T08:00:00+01:00",
  "items": [
    {"kind": "task", "id": "r-118", "title": "Renew the passport", "due": "2026-12-19", "url": "https://calendar.google.com/…", "project": "home"},
    {"kind": "event", "id": "c-55", "title": "Seminar: attachment theory", "ts": "2026-12-18T10:00:00+02:00", "where": "Zoom", "url": "https://…", "project": "classes"},
    {"kind": "message", "id": "t-9001", "title": "Can you send the slides?", "who": "Olena", "where": "Telegram", "ts": "2026-12-17T07:12:00+01:00", "class": "you", "url": "https://t.me/c/123/9001"}
  ],
  "done": [
    {"id": "r-117", "kind": "task_done", "title": "Paid the electricity bill", "ts": "2026-12-16T19:00:00+01:00", "project": "home"}
  ],
  "stats": [
    {"label": "Captures today", "value": 14},
    {"label": "Kept", "value": 93, "unit": "%", "hint": "not undone, 30 days"}
  ],
  "breakdowns": [
    {"title": "What it did, 30 days", "rows": [{"label": "saved to KB", "value": 260}, {"label": "reminders", "value": 28}]}
  ]
}
```
