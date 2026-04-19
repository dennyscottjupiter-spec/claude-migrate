# TASKS.md — claude-migrate

## Project Overview

`claude-migrate` is a zero-dependency Python CLI that recovers Claude Code's
`--continue` / `--resume` session history after a project folder has been moved
or renamed.

---

## Why This Exists

Claude Code stores conversation history keyed on the project's working directory:

```
~/.claude/projects/<ENCODED-CWD>/<session-uuid>.jsonl
```

Every character in the path that is not alphanumeric, a hyphen, or an underscore
is replaced with `-`. Moving `Claudinho/Travel-Planner` to
`Claudinho/GitHub/Travel-Planner` changes the encoded key from
`C--Users-usuario-Claudinho-Travel-Planner` to
`C--Users-usuario-Claudinho-GitHub-Travel-Planner`. Claude Code cannot see the
old sessions from the new working directory.

The fix: read the `cwd` field **inside** each `.jsonl` file (the ground truth),
detect whether the project moved, find its new location on disk, and rename or
merge the history folder accordingly.

---

## Status: v0.1.0 — Complete (local build; PyPI pending)

---

## Completed Tasks

### Phase 1 — Research & Design
- [x] Understand Claude Code's path-encoding rule: replace all non-`[a-zA-Z0-9_-]` chars with `-`
- [x] Identify that `cwd` inside `.jsonl` is the authoritative source of truth
- [x] Map the four action types: `ok`, `rename`, `merge`, `archive`
- [x] Design the `plan.json` schema for human-editable, machine-executable plans
- [x] Design the `needs_review` flow for ambiguous moves (multiple candidates)

### Phase 2 — Core Library
- [x] `encode.py`     — path encoding (`re.sub` on non-safe chars)
- [x] `scanner.py`    — extract first `cwd` from any project directory's `.jsonl` files
- [x] `search.py`     — filesystem search for moved projects, excluding `node_modules` + noise
- [x] `planner.py`    — classify every folder into an action; produce `plan.json`
- [x] `applier.py`    — execute plan: backup, rename, merge (with UUID-subdir support), archive, rewrite cwd
- [x] `report.py`     — pretty-print plan to stdout (ASCII-safe for Windows cp1252)
- [x] `cli.py`        — argparse CLI: `scan`, `apply`, `doctor` commands; UTF-8 stdout reconfigure

### Phase 3 — Testing
- [x] `test_encode.py`   — 7 unit tests for encoding edge cases
- [x] `test_planner.py`  — 6 integration tests (ok, archive, rename, merge, empty, needs_review)
- [x] `test_applier.py`  — 4 integration tests (rewrite, rename, merge, archive)
- [x] 17/17 tests pass on Python 3.14.3

### Phase 4 — Real Migration (Thiago's machine)
- [x] Ran `claude-migrate scan` against `~/.claude/projects/`
- [x] Fixed 4 `needs_review` entries (Travel-Planner consolidation, financas-smart-v4)
- [x] Applied migration:
  - 9 folders: `ok` (no changes)
  - 5 folders: `archive` (blankt, dist, project-2, Travel-Buddy, Travel-Buddy-PPLXT)
  - 9 folders: `rename` (projects moved to GitHub/, Local-Repos/, SKILLS/, Downloads/)
  - 4 folders: `merge` (Travel-Planner history consolidated into GitHub/Travel-Planner;
    working-6months consolidated into GitHub/working-6months-each-place)
  - 1505+ `.jsonl` lines rewritten with updated `cwd` fields
- [x] Cleaned up orphan UUID subdirectories from partial merges
- [x] Backup created: `~/.claude/projects.backup-20260419_061521/`
- [x] `doctor` confirms: 22 project folders, 108 sessions, 46.7 MB, 5 archived

### Phase 5 — Packaging & Distribution
- [x] `pyproject.toml` with setuptools + `claude-migrate` entry point
- [x] `pip install -e .` — package installs cleanly, CLI works from any directory
- [x] `LICENSE` (MIT)
- [x] `README.md` with full usage docs, encoding explanation, plan.json reference
- [x] `.gitignore`
- [x] Git repository initialised and pushed to GitHub

### Phase 6 — Known Issues Fixed During Implementation
- [x] `encode_cwd` initially only replaced `\`, `/`, `:` — fixed to also replace spaces,
      dots, parentheses, etc. (regex `[^a-zA-Z0-9_-]`)
- [x] Search was descending into `node_modules/` — added prune list
- [x] `merge_dirs` wasn't moving session-UUID subdirectories (only top-level `.jsonl`)
      — fixed to move ALL subdirectories, not just named ones
- [x] Windows cp1252 stdout issue with Unicode chars — fixed via
      `sys.stdout.reconfigure(encoding='utf-8')` + all output sanitised to ASCII
- [x] Two folders renaming to same target in sequence — fixed via runtime re-check
      that promotes `rename -> merge` if target already exists

---

## Backlog / Future Work

- [ ] `claude-migrate merge <old-folder> <new-folder>` — manual merge for power users
- [ ] `claude-migrate watch` — fs-watch hook that auto-repairs after a `mv`
- [ ] `--search-depth N` flag for controlling filesystem recursion depth
- [ ] GitHub Actions CI (pytest on push)
- [ ] Publish to PyPI (`twine upload dist/*`) — requires PyPI account + API token
- [ ] macOS / Linux smoke test (paths use `/` instead of `\`; encoding tested but not E2E)
- [ ] Handle the case where a project was renamed (same parent dir, new leaf name)
      — currently archived; could be a `needs_review` with fuzzy name match

---

## How to Run

```bash
# Install (from the project root)
pip install -e .

# Scan and plan
claude-migrate scan --search-root ~/Claudinho --search-root ~/Downloads

# Review plan.json (edit needs_review entries if any)

# Dry-run
claude-migrate apply --dry-run

# Apply (creates timestamped backup automatically)
claude-migrate apply

# Verify
claude-migrate doctor
```

## How to Test

```bash
pip install pytest
pytest tests/ -v
```

---

## File Map

```
claude-migrate/
  src/claude_migrate/
    __init__.py      version string
    __main__.py      python -m entry point
    cli.py           argparse: scan / apply / doctor
    encode.py        path -> folder-name encoding
    scanner.py       read cwd from .jsonl files
    search.py        filesystem search for moved projects
    planner.py       build plan.json from projects dir
    applier.py       execute plan (backup, rename, merge, archive, rewrite)
    report.py        pretty-print plan to stdout
  tests/
    test_encode.py   7 unit tests
    test_planner.py  6 integration tests
    test_applier.py  4 integration tests
  pyproject.toml     packaging config
  README.md          user-facing docs
  TASKS.md           this file
  LICENSE            MIT
```
