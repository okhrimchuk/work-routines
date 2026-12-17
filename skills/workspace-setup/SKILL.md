---
name: workspace-setup
description: Create or update a work-routines workspace, the private folder for one job or organisation. Interviews the user (role, projects, people, rhythm, autonomy, boundary, stores), finds out which tools this agent can reach for each step (chats, mail, calendar, stores), tests them read-only, and writes profile.md and capabilities.md. Use the first time on a machine, for a new job or company, or when tools change ("set up my workspace", "I can now read Slack from here").
---

# Workspace setup

Creates a workspace: the private folder that holds one job's data. Follow the RULES.md in this skill's repo throughout. Nothing is sent or posted during setup.

## 0. The method repo

If this repo isn't on the machine yet, clone it over HTTPS: `git clone https://github.com/okhrimchuk/work-routines.git ~/work-routines`. On a corporate machine, don't sign in to the code host or store credentials for it; that way the machine can't push.

Start from what the user has already told you, in the request or earlier in the session. Ask only what's missing.

## 1. Where

- Ask for a name (short, lowercase: the job or organisation).
- Location: if the agent was opened in an empty folder outside any repo, as the README suggests, use that folder. Otherwise ask, and suggest a folder that is already backed up; on a work machine, use the organisation's synced drive.
- The location must be outside this repo and outside any git repo with a remote.
- Ask whether this is a corporate machine whose data must not leave it. If it is:
  - create the empty file `~/.work-routines/corporate`;
  - run `git config core.hooksPath .githooks` in this repo's clone. The hooks then refuse every commit and push from this machine.

## 2. Create

- Copy `templates/workspace/` from this repo into the location. If your agent can't run a copy command, create the files one by one.
- Fill the placeholders in the copied AGENTS.md: the workspace name, the absolute path of this repo, and the boundary (from step 3; come back to it).
- Make the skills loadable from the workspace. Link this repo's `skills/` folder to wherever your agent loads project skills from: `.claude/skills` for Claude Code; for other agents, check their docs. Creating that folder may need the user's approval; ask for it.
  - If links aren't possible, copy the folder, and add a line to AGENTS.md: "skills are copied; copy them again after updating the method repo".
- Start a local git repo for history, with no remote. If the folder is synced (OneDrive, Google Drive, Dropbox), keep git's own folder outside it: `git init --separate-git-dir <path outside the synced folder>`.

## 3. Interview

Go one topic at a time. The user can say "skip" and come back later. Write each answer into profile.md as you go.

1. Role, organisation domains, time zone, hours, reply languages.
2. Active projects: what each one is, and the user's part in it.
3. People:
   - who must always be surfaced,
   - who must always be asked about before anything goes to them,
   - what is usually noise.
4. Rhythm: when sweeps run, what counts as urgent, focus blocks.
5. Autonomy: show the table in profile.md. Defaults are 1 for anything sent, 2 for writes to the KB and tasks. Change only what the user asks to change.
6. Boundary:
   - corporate or not;
   - whether the user has a home KB, and what may flow into it (corporate: nothing).
7. Stores: where knowledge and tasks should live. Either the workspace's markdown `kb/` (the default) or a store the team already uses (see `skills/workspace-kb/stores/`).

## 3b. Dashboard

Fill `dashboard.json` (see the method repo's docs/dashboard.md): one entry per project or business objective, with its links, its repos (GitHub or GitLab, with the hostname for self-hosted GitLab), and a few keywords that identify its messages. Propose the entries from the interview and the repos you can see, and let the user correct them. Check that `gh` or `glab` can list the repos' PRs, read-only.

## 4. Find the tools

For each step in `docs/capabilities.md`:

1. See what you have: MCP servers and their tools, command-line tools on PATH, browser tools.
2. Pick a candidate and test it read-only:
   - `chats.read`, `mail.read`: fetch the single most recent item.
   - `calendar.read`: fetch today's events.
   - stores: run a search.

   Never send, post or write anything as a test. For write steps, record the tool and mark it "not tested; first real use is a level-1 draft".
3. Record the tool, the result and the date in capabilities.md. If nothing works:
   - mark the step missing and write its fallback (usually an export dropped into inbox/);
   - tell the user exactly what to export and where to put it.
4. If organisational data would pass through a tool or provider the user hasn't confirmed as approved, ask before testing it.

## 5. Register

If the profile names a home KB and the boundary allows it, add a page for this workspace there: what it covers, where it lives, and its boundary. For a corporate workspace, record nothing beyond the fact that it exists, and only if the user wants that.

## 6. Finish

- Write the first journal entry: setup done, what works, what's missing.
- Tell the user briefly:
  - what the agent can reach;
  - what's missing, and the fallback for it;
  - how to start: saying "start the day" runs daily-brief.

Running setup again on an existing workspace updates it: re-test the capabilities, and ask only about what changed.
