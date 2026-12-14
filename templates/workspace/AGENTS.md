# {{name}}: a work-routines workspace

This folder holds the private data of one job or organisation: {{name}}. The method (skills, rules, templates) lives in a separate repo at `{{repo}}`, and is only ever read from there.

## At the start of every session

Read, in this order:

1. `{{repo}}/RULES.md`: the rules every routine follows.
2. `profile.md`: who the user is here, autonomy levels, limits, boundary.
3. `capabilities.md`: which tool does each step on this machine.

## Routines

The skills live in `{{repo}}/skills/` and are linked into this folder for agents that load project skills. If your agent doesn't load skills, open the skill's SKILL.md and follow it.

| The user says | Skill |
|---|---|
| "start the day", "brief" | daily-brief |
| "sweep", "anything new?" | inbox-sweep |
| "go through the queue", "1 send, 2 skip" | decision-queue |
| "park <project>" | park-project |
| "resume <project>" | resume-project |
| "what do we know about…", "remember…", "add a task" | workspace-kb |
| "set up", "update my tools" | workspace-setup |

## Data

Everything this workspace knows stays here, and in the stores capabilities.md names. Never write into `{{repo}}`.

Boundary: {{boundary}}
