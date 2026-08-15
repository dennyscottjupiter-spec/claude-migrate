---
title: claude-migrate — Agent Guide
status: current
updated: 2026-08-15
---

# claude-migrate — Agent Guide

Zero-dependency Python 3.9+ CLI (stdlib only) that repairs Claude Code's `--continue`/`--resume`
session history after a project folder is moved or renamed. Package lives under `src/claude_migrate/`
(src-layout), installed via setuptools with a `claude-migrate` console-script entry point.

## Build / Test / Run (verified on this machine, PowerShell 5.1, Python 3.14.3)

Install editable (required — `tests/` import `claude_migrate` as an installed package, there is no
`sys.path` hack, so tests fail with `ModuleNotFoundError` until this is run at least once per env):

```powershell
python3 -m pip install -e .
```

Run the full suite (17 tests, ~0.15s):

```powershell
python3 -m pytest tests/ -v
```

Run a single test (file::function form — this is what makes `-k` unnecessary):

```powershell
python3 -m pytest tests/test_encode.py::test_windows_path -v
```

Run the CLI (after editable install, `claude-migrate` is on PATH; `python3 -m claude_migrate` also
works via `__main__.py`):

```powershell
claude-migrate --help
claude-migrate doctor                 # read-only, safe to run anytime — prints stats only
claude-migrate scan                   # read-only — writes plan.json, touches nothing else
claude-migrate apply --dry-run        # prints intended actions, no writes
claude-migrate apply                  # WRITE PATH — see Safety below before ever running this for real
```

No lint/type-check config exists in this repo (no ruff/mypy config, no `[tool.ruff]` in
pyproject.toml) — don't invent one.

## Architecture

Five-stage pipeline, each stage a separate module, wired together only by `cli.py`:

```
encode.py (pure fn) → scanner.py (read) → search.py (read) → planner.py (build_plan) → applier.py (apply_plan)
                                                                        ↓
                                                                  report.py (print/write plan.json)
```

**The core problem**: Claude Code names each project's history folder by encoding its cwd
(`re.sub(r"[^a-zA-Z0-9_-]", "-", cwd)` — every non-alphanumeric char, not just path separators,
becomes `-`). This encoding is **one-way and lossy**: a literal hyphen inside a folder name
(`Travel-Planner`) is indistinguishable from an encoded separator. Consequently the codebase
**never tries to decode a folder name back into a path** — the only source of truth for "what was
this project's original path" is the `cwd` field recorded *inside* the `.jsonl` session files
(`scanner.first_cwd`, which reads the most-recently-modified `.jsonl` first and returns the first
`cwd` it finds).

**Planning is pure and side-effect-free.** `planner.build_plan()` only reads the filesystem — it
never writes. For every folder under `~/.claude/projects/` (except `archive/` and `memory/`, which
are permanently excluded via `_SYSTEM_DIRS`) it decides one of six actions by checking, in order:
does the recorded `cwd` still exist on disk? does its expected encoded name match the actual folder
name? if the path is gone, how many candidate directories does `search.find_candidates` turn up
(0 / 1 / 2+) when searching `search_roots` for a directory whose *leaf name* matches? Zero matches
→ `archive`; exactly one → `rename` or `merge` depending on whether the target folder already
exists; two or more → `needs_review` (a hard stop — the plan is intentionally ambiguous and must be
hand-edited). This plan is serialized to `plan.json`, a **human-editable, re-runnable contract**:
`applier.apply_plan()` takes the exact same dict shape whether it came fresh from `build_plan()` or
was loaded from a JSON file the user hand-edited after a `needs_review`.

**Applying is where all the danger lives**, concentrated entirely in `applier.py`. Key invariants:
- `apply_plan` **refuses to run at all** if any action is still `needs_review` — it returns a
  `[BLOCKED]` log instead of touching anything. This is a whole-plan gate, not per-entry.
- Every real run (`dry_run=False`) does `shutil.copytree` of the entire `projects_dir` to
  `projects.backup-<timestamp>/` **before** any mutation, unless `--no-backup` is passed.
- `.jsonl` rewrites (`rewrite_cwd_in_file`) are write-tmp-then-`os.replace` — atomic swap, never an
  in-place edit — so a crash mid-rewrite can't leave a half-written session file.
- `merge_dirs` must move **all** subdirectories out of the source, not just `.jsonl` files — session
  UUID subdirectories (which hold `subagents/`) live alongside the top-level `.jsonl`s and are easy
  to miss; a prior bug (see TASKS.md Phase 6) only moved named subdirs and silently orphaned these.
- A `rename` action re-checks at execution time whether its target folder now exists (it can appear
  mid-run if an earlier action in the same plan created it) and **self-promotes to `merge`** rather
  than clobbering or erroring.

**Windows encoding gotcha**: `cli.main()` force-reconfigures stdout to UTF-8
(`sys.stdout.reconfigure(encoding="utf-8", errors="replace")`) because the default Windows cp1252
console previously crashed on non-ASCII in printed paths — this is why `report.py` output only ever
uses ASCII box-drawing (`-`, not `─`).

**Search is scoped defensively**: `search.find_candidates` matches only by leaf directory *name*
(not full path) under `search_roots`, and prunes a fixed set of noise directories
(`node_modules`, `.git`, `dist`, `build`, `venv`, OS/system dirs, etc. — see `_PRUNE` in
`search.py`) to keep the recursive walk (`max_depth=5` by default) fast and relevant.

## Non-obvious gotchas for future changes

- Don't add a "decode folder name → path" function — it's mathematically impossible given the
  lossy encoding; this was a deliberate design choice, not an oversight.
- `tests/` depend on the package being pip-installed (editable or otherwise); there is no
  `conftest.py` path shim. If tests suddenly can't import `claude_migrate`, re-run
  `pip install -e .` before debugging further.
- `plan.json` is a public contract users hand-edit for `needs_review` entries — don't rename its
  keys (`folder`, `recorded_cwd`, `new_cwd`, `target_folder`, `action`, `status`, `rewrite_cwd`,
  `notes`, `candidates`) without updating README.md's documented schema in the same change.
- `archive` and `memory` are hardcoded as untouchable top-level folders (`planner._SYSTEM_DIRS`) —
  `archive/` is this tool's own dumping ground for orphaned history, `memory/` is a Claude Code
  folder unrelated to per-project sessions. Don't let planning logic recurse into either.
