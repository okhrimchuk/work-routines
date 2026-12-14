---
name: workspace-kb
description: Read and write a work-routines workspace's knowledge base - people, projects, decisions, topics and tasks - in whatever store capabilities.md names (markdown files by default, or a team store such as Anytype). Also covers sub-KBs registered in the user's home KB and what may flow between them. Use whenever a routine files or looks up knowledge, and for "what do we know about X", "remember this", "add a task".
---

# Workspace KB

The KB lets routines answer from facts instead of asking the user again. Every routine files through this skill.

## Page kinds

| Kind | Holds |
|---|---|
| person | role; what they usually ask for and what they actually need; how they like answers; Owed (promises, with due dates); recent threads |
| project | what it is, the user's part, status, decisions, links, Parked notes |
| decision | what was decided, by whom, when, why, with a source link |
| topic | anything else worth finding again: a system, a term, a process |
| task | one thing the user has to do: status (open, doing, waiting, done), due date, project, source |

## Rules

- Look before you write. Update the existing page rather than creating a second one for the same thing.
- When you change a page, set its `updated` date to today.
- Every fact links to its source: a message, transcript, PR, ticket or file.
- When a new fact contradicts a page, keep both, with dates, and flag it in the brief. Don't overwrite.
- Keep pages short; detail goes in links.
- Tasks are pages. The task list is generated from them and never kept by hand.
- Read the guide for the store that capabilities.md names. The guides are in `stores/`, next to this file; `markdown.md` is the default.

## Home KB and sub-KBs

A workspace KB can be a sub-KB of the user's home KB; profile.md says which. The home KB keeps one page per sub-KB: its scope, where it lives, who shares it, how to query it, and its boundary.

- The boundary decides what may flow into the home KB: nothing, a pointer, summaries, or anything. For a corporate workspace, nothing beyond the fact that it exists.
- Never copy anything from the home KB into a shared store that the user hasn't already shared with those people.
- When the user asks about something that lives in another sub-KB, say where it lives instead of guessing.
