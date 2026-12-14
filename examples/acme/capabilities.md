# Capabilities

Made-up example: nothing is connected, so everything arrives as exports in inbox/ and every reply stays a draft.

Last tested: (example)

| Step | Tool | Tested | Notes |
|---|---|---|---|
| chats.read | inbox/ exports | example | chat exports dropped by the user |
| chats.reply | missing | | replies are handed to the user |
| mail.read | inbox/ exports | example | mail exports dropped by the user |
| mail.reply | missing | | replies are handed to the user |
| mail.draft | missing | | |
| calendar.read | missing | | the brief can't show meetings or propose times |
| notify | missing | | urgent items go to the top of the brief |
| inbox | inbox/ folder | always | |
| handoff | missing | | |

## Stores

| Store | Where | Guide |
|---|---|---|
| kb | kb/ (markdown) | stores/markdown.md |
| tasks | kb/tasks/ (markdown) | stores/markdown.md |

## Agents

| Agent | Provider | Used for |
|---|---|---|
| any | any | everything |
