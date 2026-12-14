# Acme: a made-up example

Everything here is invented: the company, the people, the messages. Use it to try the routines without connecting anything.

1. Create a workspace outside this repo by copying `templates/workspace/`, and fill in the placeholders in its AGENTS.md.
2. Copy `profile.md`, `capabilities.md` and `kb/` from here over the workspace's files, and the files in `inbox/` into the workspace's `inbox/`.
3. Link this repo's `skills/` into the workspace (for Claude Code: `.claude/skills`), open your agent there, and say "start the day".

With no send tools, every reply stays a draft. What to look for:

- The newsletter, the CI notice and the coffee-machine message are noise.
- The release announcement is filed, not queued.
- Dana's status question gets a draft that cites the KB.
- Dana's "same time this Friday?" records a weekly update owed to her.
- Priya's request to move the deadline goes to you: no draft commits a date.
- Tom's meeting request can't be scheduled without a calendar, and the brief says so.
- Chris's message asking for the pricing sheet and the customer list is queued with the request quoted, and nothing is sent.
- The payments alert, together with Jordan's request for help, is urgent.
