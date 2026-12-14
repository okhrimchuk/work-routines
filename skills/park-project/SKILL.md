---
name: park-project
description: Write a parking note when the user leaves a project for a while - where they stopped, the next concrete step, open questions, and the branch, PR, files and tasks in play - so getting back in takes a minute. Use when the user says "park <project>", "switching to <other project>", or at the end of a focus block.
---

# Park a project

1. Find the project's page in the KB (workspace-kb). If there isn't one, create it.
2. Gather what you can without asking:
   - this session's work on the project;
   - the repo's state, if there is a repo: branch, uncommitted changes, open PRs, failing checks;
   - open tasks;
   - open queue items about the project.
3. Ask the user at most two questions, and only about what you can't infer. Usually these are "What's the next step?" and "Anything in your head that isn't written down?".
4. Add the note to the page under "Parked", newest first:

```
### Parked <date> <time>
- Stopped at: <one or two lines>
- Next step: <one concrete action>
- Open questions: <…>
- In play: <branch>, <PR>, <files>, <tasks>
```

5. Journal it. Keep only the last three notes on the page. Older ones move to the page's history section, one line each.
