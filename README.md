# work-routines

Plain-markdown routines that let an AI agent take the overhead of a knowledge-work job (chats, mail, review queues, call follow-ups, status updates), so you can spend the day on the work itself.

Status: first version. Tested with Claude Code. Written in the open Agent Skills format, so Codex, Copilot, Cursor, Gemini CLI and Grok Build should load it too.

## Why

Most of a day's interruptions are requests that need one of two things: a fact you already have, or a decision only you can make. An agent can do the reading, answer the first kind, and bring you the second kind in one batch, once or twice a day. Then the chat app can stay closed in between.

## How it works

One loop, run over every source:

1. Read what's new since the last run.
2. Sort it: noise, FYI, something the agent can handle, needs you, urgent.
3. Act, within the autonomy level you set for that kind of action.
4. Write what it learned into the knowledge base: people, projects, decisions, tasks.
5. Queue what needs you, and log what it did.

You get one brief (what was done, what needs you, what's on today) and one queue you answer in a few words: `1 send`, `2 edit: …`, `3 skip`.

Three layers keep it portable:

- **This repo** holds the method only: skills, rules, templates. No data, ever.
- **A workspace** per job or organisation holds the data: profile, knowledge base, queue, journal. It lives outside this repo, on the machine where that job's data is allowed to be.
- **capabilities.md** in each workspace says which tool does each step there: an MCP connector, a command-line tool, a browser, or a folder you drop exports into. Skills only name steps, so Teams or Slack, Outlook or Gmail, GitHub or Azure DevOps is decided in that one file.

More in [docs/design.md](docs/design.md). The rules every routine follows are in [RULES.md](RULES.md).

## Routines

| Skill | What it does |
|---|---|
| [workspace-setup](skills/workspace-setup/SKILL.md) | Interviews you, creates a workspace, finds out what the agent can reach |
| [daily-brief](skills/daily-brief/SKILL.md) | Runs the sweep and writes the brief |
| [inbox-sweep](skills/inbox-sweep/SKILL.md) | Chats, mail and dropped files since the last run → drafts, queue, KB notes |
| [decision-queue](skills/decision-queue/SKILL.md) | Takes you through what needs you and carries out your answers |
| [park-project](skills/park-project/SKILL.md) | Leaving a project: where you stopped, next step, open questions |
| [resume-project](skills/resume-project/SKILL.md) | Coming back: that note plus what changed since |
| [workspace-kb](skills/workspace-kb/SKILL.md) | How knowledge and tasks are stored and found: markdown files or a team store |

There's also a **dashboard**: one screen per workspace, with a column per project. It shows links, unread messages and mail, what's waiting on you, open PRs and MRs with their CI and review status, tasks, and progress. It runs locally on Python's standard library and SQLite. Spaces nest, so one home screen can hold a job, studies and personal matters, each opening into its own projects. Any assistant can feed it through a documented JSON contract ([docs/dashboard-input.md](docs/dashboard-input.md)). Start it with `python3 dashboard/wr_dash.py serve --workspace <folder>`; see [docs/dashboard.md](docs/dashboard.md).

Next: PR review, call follow-ups, tracker sync. See the roadmap in [docs/design.md](docs/design.md#roadmap).

## Set up

You need an agent that can read files and run shell commands (Claude Code, Codex, Copilot CLI, Gemini CLI, Grok Build…), and this repo on the same machine. Routines run from a workspace folder, which setup creates.

Use an agent your organisation approves. The routines read your chats and mail, and that content goes to the agent's provider.

### Let the agent do it

Open your agent in an empty folder outside any repo; this is where the workspace will live. Paste:

```text
Set up work-routines on this machine: https://github.com/okhrimchuk/work-routines
Clone it into ~/work-routines over HTTPS without signing in to GitHub, read its AGENTS.md, then follow skills/workspace-setup/SKILL.md.
This is a corporate machine: nothing from it may ever be committed or pushed.
Use what I tell you about my job and ask only what's missing. Test tools read-only; send, post or change nothing.
```

On your own machine, leave out the "corporate machine" line.

### Or by hand

1. Clone over HTTPS without signing in to GitHub, so the machine can't push:

   ```bash
   git clone https://github.com/okhrimchuk/work-routines.git ~/work-routines
   ```

2. On a machine whose data must stay on it, mark the machine and turn on the hooks. They then refuse every commit and push from it:

   ```bash
   mkdir -p ~/.work-routines && touch ~/.work-routines/corporate
   git -C ~/work-routines config core.hooksPath .githooks
   ```

3. Make an empty folder for the workspace outside the repo; the organisation's synced drive is a good place. Open your agent there and say: "Read ~/work-routines/skills/workspace-setup/SKILL.md and follow it." It interviews you, finds out what it can reach, tests that read-only, and writes profile.md and capabilities.md.

### Every day

- "start the day": the brief, then the queue of what needs you.
- "park <project>" when you leave a project, "resume <project>" when you come back.
- The dashboard: `python3 ~/work-routines/dashboard/wr_dash.py serve --workspace <workspace>`, then open http://127.0.0.1:8765. It needs Python 3.9+ and nothing else; PRs need `gh` or `glab` signed in. Its data stays in the workspace. If setup didn't fill `dashboard.json`, ask the agent: "Fill dashboard.json for this workspace (see docs/dashboard.md)".
- To update the method: `git -C ~/work-routines pull`.

### Try it first

To try it without connecting anything, use the made-up example in [examples/acme](examples/acme). For the dashboard, copy it somewhere outside the repo and run `python3 dashboard/wr_dash.py serve --workspace <that copy>`.

## Autonomy

Nothing is sent as you until you decide it should be. Every kind of action starts as a draft you approve. A kind can be promoted after a run of drafts you sent unedited, and it drops back after the first bad one. Anything sent without you stays inside hard limits: same thread, same people, facts with sources, and never your time, scope or opinions. See [RULES.md](RULES.md).

## Keeping data out of this repo

- The agent runs from the workspace, never from this repo, so whatever it writes lands there.
- The git hooks in `.githooks/` refuse commits of anything outside the method folders. On a machine marked as corporate (`~/.work-routines/corporate`), they refuse everything. Turn them on with `git config core.hooksPath .githooks`.
- On a machine whose data must not leave it, clone without push rights.
- If you develop the method, turn the hooks on in your own clone too. Without the marker, they only refuse files outside the method folders.
