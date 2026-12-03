# Changelog: shared project (`project/`)

`project/` is the team's shared, first-version codebase. It started as a copy of Alessio's work
(`members/alemarefanim/`, commit `d35ba50`, 2026-12-02). Anyone on the team may change it, but **every
change must be logged here**.

`members/alemarefanim/` stays as Alessio's personal original. Do not edit it to change the shared project.

## Rules

1. `git pull` before you start and before you push.
2. Every commit that touches `project/` adds an entry at the **top** of the log below, in the same commit.
3. One entry per change: date, your name, what changed and why, and the files touched.
4. Big or breaking changes (IR format, interfaces between stages, file layout): tell the team first.
5. Run the tests before you push: `cd project && python -m pytest tests`.

Entry template:

```
### YYYY-MM-DD · Your Name
- What changed and why.
- Files: `agents/...`, `tests/...`
```

## Log

### 2026-12-03 · Zhaoting Zhou
- Created `project/` as the shared first version: an exact copy of `members/alemarefanim/` at commit
  `d35ba50` (2442 files; `__pycache__` not copied).
- Added this changelog.
- Files: `project/` (all), `project/CHANGELOG.md`
