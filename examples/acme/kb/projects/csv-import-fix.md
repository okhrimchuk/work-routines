---
kind: project
title: CSV import fix
updated: 2026-01-11
---

# CSV import fix

CSV imports failed on files that start with a byte-order mark. Alex wrote the fix.

## Status
- PR #431 merged on 2026-01-11 ([PR](https://git.acme.example/data/importer/pull/431)).
- Ships with the Tuesday release, 2026-01-13 ([release plan](https://wiki.acme.example/releases/4.3)).
- Ticket: IMP-88.

## Decisions
- 2026-01-09: strip the byte-order mark when reading instead of rejecting the file (Alex, with Dana). [thread](https://chat.acme.example/t/8812)
