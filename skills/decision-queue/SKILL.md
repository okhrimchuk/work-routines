---
name: decision-queue
description: Take the user through queue/<date>.md, the items that need their decision, and carry out their answers - send or edit drafts, skip, postpone, turn into a task, or reply in their own words. Tracks unedited sends per action type in profile.md, for promotions. Use for "go through the queue", "what needs me", or when the user answers with item numbers ("1 send, 2 edit: ..., 3 skip").
---

# Decision queue

## Show

- Open items from today's queue, plus earlier items that are still open or marked "later". Urgent ones first, then oldest first.
- For each item: one line (who, what) and the draft or options. Don't repeat the context unless the user asks.
- The user can answer in any form. The short form is:
  - `<n> send`: send the draft as it is.
  - `<n> edit: <text>`, or `<n> <their own answer>`: send their version. Keep their words; fix typos only if asked.
  - `<n> skip`: no reply.
  - `<n> later`: keep it open for the next queue.
  - `<n> task`: turn it into a task instead.

## Do

For each answered item:

1. Send it through `chats.reply` or `mail.reply`, in the same thread. The user approved this message, so the level limits don't apply. RULES.md §1 still does: if the message would go to new recipients, or carry attachments the user didn't mention, confirm first.
2. Set the item's status, with the time: sent (unedited), sent (edited), skipped, later, or task.
3. Journal it.
4. Promises in the user's reply (dates, deliverables) go to the person's page, under "Owed".
5. Update the action type's streak in profile.md: an unedited send adds 1; an edited one resets it to 0. Skips don't count.

If there's no tool to send with, give the user the final text to paste, and mark the item "handed to user".

## Promotions

When a streak reaches the threshold in profile.md, say so once, after the queue is done: "status: 10 unedited in a row. Move it to level 2?" Only the user changes the level. If they say yes, edit profile.md and note the date.

When a level-2 action turns out wrong (the user says so), set that action type back to level 1 and reset its streak.
