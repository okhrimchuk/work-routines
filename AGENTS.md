# work-routines: notes for agents

This repo is the method: skills, rules and templates for handing a job's overhead to an AI agent. It is public, and it never holds data.

## If you were sent here to set up or run routines

Routines don't run from this folder. Read `skills/workspace-setup/SKILL.md` and follow it: it creates a workspace outside this repo, and routines run from there.

## If you're changing the method

- Never add real data: no names of real organisations, people, projects or chats, no messages, no internal URLs. Examples use the made-up Acme in `examples/acme`.
- Skills name steps (`chats.read`, `mail.reply`, `kb`), never tools. Each workspace's capabilities.md decides which tool does a step. If a skill needs a new step, add it to `docs/capabilities.md`.
- Skills follow the Agent Skills format: `skills/<name>/SKILL.md` with frontmatter `name` (same as the folder: lowercase letters, digits, hyphens) and `description` (what it does and when to use it, under 1024 characters). Supporting files go in the skill's folder.
- Keep each SKILL.md short enough to follow in one read. Rules shared by all routines belong in `RULES.md`, not in each skill.
- Write plainly: short sentences, no filler. A skill is both instructions for an agent and documentation for a person.
- `scripts/check-skills.sh` checks the frontmatter; the pre-commit hook runs it.
- Commit only from a machine that holds no workspace data. The hooks enforce this; don't bypass them.
