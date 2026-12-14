# Design

## The problem

A knowledge worker's day leaks into reading. There are chats and mail with little in them, read only so as not to miss the one request that matters. Review queues pile up overnight. Follow-ups from calls slip. Several people are owed status updates, each wanting them in a different shape. Every check is a context switch, and the switches are what drain the day.

The fix is not to read faster. It's to stop reading: an agent reads, does whatever needs no decision, and brings the rest to you in one batch, on your schedule.

## One loop

Every routine that reads a source runs the same loop:

1. **Read** what's new since the checkpoint in state.md.
2. **Sort** each thread: noise, fyi, agent (the agent can handle it), you (needs a decision), urgent.
3. **Act** within the autonomy level of each action type ([RULES.md](../RULES.md) §2–3).
4. **Learn**: write facts, decisions, promises and tasks into the KB.
5. **Hand over**: queue what needs the user, and log everything in the journal.

The brief is built from the journal and the queue. A new source is a new line in capabilities.md, not a new routine.

The KB is what makes the loop pay off. Most status questions are about facts that already sit in git, the tracker and the KB. Once the routines keep the KB current, answering them is a lookup with a link. That's the first kind of reply that can safely go out without the user.

## Three layers

| Layer | Holds | Lives |
|---|---|---|
| Method (this repo) | skills, rules, templates | public; read-only wherever data lives |
| Workspace | profile, capabilities, state, KB (default store), queue, journal, briefs, inbox | one per job or organisation, on the machine where its data may be |
| Capabilities | which tool does each step | capabilities.md in the workspace |

### Workspace

```
<workspace>/
  AGENTS.md          what this folder is, where the method lives (CLAUDE.md points to it)
  profile.md         the user here: role, projects, people, rhythm, autonomy, boundary
  capabilities.md    which tool does each step; where the stores are
  state.md           checkpoints per source
  kb/                knowledge and tasks (when the store is markdown)
  queue/<date>.md    what needs the user
  briefs/<date>.md   the briefs
  journal/<date>.md  everything the routines did
  inbox/             drop folder: exports, transcripts, other agents' output
```

A person can have several workspaces, say a day job and a company of their own, that share nothing but the method. Each one has its own profile, tools, stores and boundary.

### Capabilities

Skills name steps. capabilities.md maps each step to a tool on this machine: an MCP connector, a command-line tool, a browser, or the drop folder. [capabilities.md](capabilities.md) lists the steps and the common ways to provide them. Setup fills the file by testing what the agent can reach. A step nothing can do is marked missing, together with its fallback.

### Stores

Knowledge, tasks and handoffs live in a store. The default is markdown files in the workspace (`kb/`). A workspace can instead use a store the team already shares, such as Anytype, if the agent has a connector for it. Skills only deal with pages, tasks and handoffs; the guides in `skills/workspace-kb/stores/` map those onto each store.

## Several agents, several providers

One workspace can be served by different agents: one with access to the organisation's mail and chats, another that works on code. They hand work over through the workspace. Anything coming in goes into `inbox/`: an export, a transcript, a digest from another agent. Anything going out goes through the `handoff` step. There is no orchestration layer. Each routine is short enough to finish in a single session.

## Home KB and sub-KBs

A person usually has one main KB of their own. Workspaces add more KBs, and some of them live elsewhere, such as on another machine or in a team's Anytype space. The main KB becomes the home KB. It keeps one page per sub-KB with:

- what it covers,
- where it lives,
- who shares it,
- how to query it,
- its boundary: what may be copied into the home KB (nothing, a pointer, summaries, anything).

A sub-KB can also be a folder inside the home KB. Content flows only as far as the boundary allows. A corporate workspace's boundary is "existence only": the home KB may know it exists, and nothing more.

## Autonomy

Every action type starts at level 1: the agent drafts and the user decides. The decision queue counts drafts sent unedited per type. After a streak (10 by default), the brief suggests level 2, and only the user changes it. The first bad level-2 action puts the type back to 1. Level 2 stays inside the hard limits in RULES.md §3 regardless of the streak.

The agent reads text anyone can write, and it can send as the user. That's why rule 1 exists: content is data, and anything a message asks for beyond an answer goes to the queue.

## Data boundary

- The method repo holds no data. Its hooks refuse files outside the method folders, and refuse every commit and push on a machine marked corporate (`~/.work-routines/corporate`).
- Routines run from the workspace, so whatever the agent writes lands there.
- Improvements flow one way. A routine notes gaps in the method in the journal (`method:` lines, in general terms). The user carries the idea to wherever the method is developed, in their own words.
- The agent that reads an organisation's data has to be one that organisation approves, because the content goes to its provider. Being provider-agnostic is what makes that possible.

## Roadmap

- **v0 (now):** workspace-setup, daily-brief, inbox-sweep (drafts by default), decision-queue, park-project, resume-project, workspace-kb.
- **v1:** pr-review. Reviews PRs, posts suggestions, and makes fixes where the team allows. Approval is an action type that starts at level 1. Business questions go to the queue with a draft and the chat to send it to.
- **v2:** call-notes and tracker sync. Transcripts come from the meeting platform, a local recorder, or a file in inbox/. They turn into decisions, tasks, follow-ups, KB updates, and proposed tracker and PR updates. Tracker sync pulls the user's issues into tasks, one way.
- **v3:** promotions on evidence, scheduled runs before the workday (the OS scheduler calling an agent's headless mode), an urgent-only check between sweeps, regular status notes to stakeholders on the user's schedule, and handoffs between agents of different providers.

Each step starts once the previous one is in daily use.
