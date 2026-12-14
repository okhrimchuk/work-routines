# Store: markdown (default)

Plain files in the workspace that any agent can read, and that open in Obsidian or any editor.

```
kb/
  people/<first-last>.md
  projects/<slug>.md
  decisions/<date>-<slug>.md
  topics/<slug>.md
  tasks/<slug>.md
```

Each page has YAML frontmatter, then a title, then the body:

```
---
kind: person | project | decision | topic | task
title: <human-readable name>
updated: <date>
# tasks only:
status: open | doing | waiting | done
due: <date>
project: <project slug>
source: <link>
---

# <title>
```

- **Links between pages**: wiki links such as `[[people/jane-doe]]` (Obsidian-compatible).
- **Filenames**: lowercase, words joined with hyphens.
- **Task list**: generate it from the frontmatter of `kb/tasks/*.md`, keeping tasks whose status isn't done, sorted by due date. Don't keep a separate list file.
