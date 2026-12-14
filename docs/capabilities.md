# Capabilities

Skills name steps. Each workspace's capabilities.md says which tool does each step on that machine. This page lists the steps and the common ways to provide them. workspace-setup tests each step and records what worked.

A step can be done by:

- an MCP connector the agent has,
- a command-line tool (`gh`, `az`, `glab`, a mail CLI…),
- the agent's browser tools, if the organisation allows it,
- the drop folder: you, or another agent, put an export into inbox/ and the routine reads it from there,
- nothing yet: the step is marked missing, and the brief says so.

## Read

| Step | Returns | Used by |
|---|---|---|
| `chats.read` | new messages since a time (DMs, group chats, mentions, watched channels), each with thread, sender, time and link | inbox-sweep |
| `mail.read` | new mail since a time, each with thread, sender, recipients, time and link | inbox-sweep |
| `calendar.read` | today's events: time, title, people, link | daily-brief |
| `inbox` | files in the workspace's inbox/ folder (always available) | inbox-sweep |
| `prs.read` | PRs waiting for the user's review (v1) | pr-review |
| `transcripts.read` | new call transcripts (v2) | call-notes |
| `tracker.read` | the user's issues (v2) | tracker sync |

## Write

| Step | Does | Note |
|---|---|---|
| `chats.reply` | reply in the same thread | action types start at level 1 |
| `mail.reply` | reply in the same thread | action types start at level 1 |
| `mail.draft` | save a reply as a draft in the user's mail client | lets the user send a level-1 draft from their own mail app |
| `notify` | reach the user now | urgent items only |
| `handoff` | leave work for another agent or person | inbox/ of the receiving workspace, or a shared store |

## Stores

| Store | Holds | Default |
|---|---|---|
| `kb` | knowledge pages | markdown in the workspace's kb/ |
| `tasks` | the user's tasks | KB pages with `kind: task` |

Store guides: [skills/workspace-kb/stores/](../skills/workspace-kb/stores/).

## Common ways to provide them

### Microsoft 365 (Teams, Outlook, calendar, meeting transcripts)

- **Work IQ**: Microsoft's MCP server and CLI for Microsoft 365 data (mail, chats, meetings, files). It needs a Microsoft 365 Copilot licence and admin consent in the tenant, and was in preview in late 2026.
- An MCP server over Microsoft Graph that the organisation approves.
- **Microsoft 365 Copilot chat**, if licensed, can write a digest of chats and mail. Saved into inbox/, that digest serves `chats.read` and `mail.read`.
- **Fallback**: exports dropped into inbox/.
- Driving the Teams web app with a browser agent is fragile, and usually against acceptable-use policy. Prefer the options above.

### Google Workspace (Gmail, Calendar, Meet)

- Gmail and Calendar MCP connectors; many agents ship with them.
- Meet transcripts, when turned on, are saved to Drive.

### Slack

- A Slack MCP server or connector. Reading DMs needs user-level access, not just a bot.

### Telegram

- A bot sees only the chats it's in. A user client sees everything, so handle it with care.

### Code hosts (v1)

- `gh` (GitHub), `az repos` (Azure DevOps), `glab` (GitLab), or their MCP servers.

### Call transcripts (v2)

- The meeting platform's own transcript, if turned on.
- A local recorder with local transcription (Whisper, for example) that writes the transcript into inbox/. Record only with the participants' knowledge and within the organisation's policy. Keep the audio and the transcript on the machine where the workspace lives.
- **Fallback**: download the transcript file into inbox/.

### Notify

- A DM to yourself in the chat app, a push service, or a desktop notification.

### Running without a chat window (v3)

- `claude -p`, `codex exec`, `copilot -p`, `gemini -p`, or Grok Build's headless mode, started by launchd, cron or Task Scheduler.
