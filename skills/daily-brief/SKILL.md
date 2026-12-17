---
name: daily-brief
description: Start-of-day (or after-lunch) entry point of a work-routines workspace. Runs inbox-sweep, then writes the brief into briefs/<date>.md and shows it - urgent items, what needs the user (the queue), what was done, updates owed to people, today's calendar and focus. Use when the user says "start the day", "brief", "what did I miss", or at a sweep time set in profile.md.
---

# Daily brief

## Before

If you haven't in this session, read the workspace's AGENTS.md, profile.md and capabilities.md, and the method repo's RULES.md (its path is in AGENTS.md).

## Steps

1. Run inbox-sweep. Later versions add pr-review and call-notes here, in that order.
2. Read:
   - today's journal and today's queue;
   - open tasks due within 3 days;
   - updates owed within 3 days (the "Owed" sections of people pages);
   - today's calendar, through `calendar.read`.
3. If the workspace has a `dashboard.json`, run `python3 <method repo>/dashboard/wr_dash.py refresh --workspace .`. It pulls PRs and merge requests and reads the feed, queue and tasks. Use its open PRs (your reviews first) in the brief.
4. Write `briefs/<date>.md` and show it. If there's already a brief today, add a new section headed with the time.

## Format

Keep it to one screen. Leave out empty sections. Every item links to its thread, page or file.

Build "Done" and "Numbers" from the journal only. "Filed" means a KB page changed; anything that was only read or counted isn't done. The numbers must add up.

```
# Brief, <weekday> <date>, <time>

Couldn't read: <source> (<why>; fallback: <what to drop into inbox/>)

## Urgent
- <who>: <what>, <why it's urgent> [link]

## Needs you: <n> → queue/<date>.md
1. <who> (<role>): <what they need> (draft ready)

## Done
- Replied to <who> about <what> (status, level 2) [link]
- Filed <decision or fact> [page]

## Owed
- <update> to <who>, due <day> (draft in queue, or: will draft on <day>)

## Today
- <time> <meeting> (<prep, if any>)
- Focus: <project> (resume note ready)

## Numbers
<n> messages in <n> threads: <n> noise, <n> fyi, <n> handled, <n> for you, <n> urgent.
Promotions to suggest: <action type> (<n> unedited in a row).
```

## After

Ask whether the user wants to go through the queue now (decision-queue).
