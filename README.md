# claude-migrate

> Recover `claude --continue` / `--resume` session history after moving or renaming project folders.

## The Problem

[Claude Code](https://claude.ai/code) stores conversation history under:

```
~/.claude/projects/<ENCODED-PATH>/<session-uuid>.jsonl
```

where `<ENCODED-PATH>` is your project's working directory with every `\`, `/`, and `:` replaced by `-`.

When you **rename or move a project folder**, the encoded path changes, so `claude --continue` finds nothing — it is looking in a folder whose name no longer matches your current directory.

`claude-migrate` fixes this by:

1. Reading the original `cwd` recorded inside each `.jsonl` file (the real source of truth).
2. Comparing that to what the folder name says.
3. Detecting where the project moved (filesystem search).
4. Proposing a human-readable, editable plan — then executing it on your go-ahead.

---

## Install

```bash
pip install claude-migrate
```

Python ≥ 3.9, no third-party dependencies.

---

## Quick Start

```bash
# 1. Scan your history and generate a plan
claude-migrate scan

# 2. Review the generated plan.json (optional — edit any needs_review entries)

# 3. Dry-run to preview changes
claude-migrate apply --dry-run

# 4. Apply for real (auto-creates a timestamped backup first)
claude-migrate apply

# 5. Check stats
claude-migrate doctor
```

---

## Commands

### `scan`

```
claude-migrate scan [--projects-dir PATH] [--search-root PATH ...] [--out plan.json] [--no-rewrite]
```

Analyses `~/.claude/projects/`, classifies every folder, and writes a `plan.json`.

| Flag | Default | Description |
|---|---|---|
| `--projects-dir` | `~/.claude/projects` | Override projects location |
| `--search-root` | `$HOME` | Where to search for moved projects (repeatable) |
| `--out` | `plan.json` | Output file |
| `--no-rewrite` | off | Skip proposing cwd field rewrites inside jsonl |

### `apply`

```
claude-migrate apply [--plan plan.json] [--dry-run] [--no-backup]
```

Executes the plan. Always backs up `~/.claude/projects/` to a timestamped copy first (unless `--no-backup`).

Refuses to run if any entry has `action: needs_review` — edit those entries first.

### `doctor`

```
claude-migrate doctor [--projects-dir PATH]
```

Prints a quick summary: number of project folders, session files, total size.

---

## plan.json Format

Each entry in `actions` looks like:

```json
{
  "folder": "C--Users-jane-old-name",
  "recorded_cwd": "C:\\Users\\jane\\old-name",
  "new_cwd": "C:\\Users\\jane\\GitHub\\new-name",
  "target_folder": "C--Users-jane-GitHub-new-name",
  "action": "merge",
  "status": "auto",
  "rewrite_cwd": true,
  "notes": "Auto-detected move to: ..."
}
```

**Actions:**

| action | meaning |
|---|---|
| `ok` | path still exists, nothing to do |
| `rename` | move the history folder to a new name (target folder doesn't exist) |
| `merge` | merge old history into an existing folder (target already exists) |
| `archive` | path not found anywhere → move to `~/.claude/projects/archive/` |
| `needs_review` | multiple candidate paths found; you must pick one |
| `empty` | no `.jsonl` files in folder; typically safe to ignore |

For `needs_review` entries, look at the `candidates` array, set `new_cwd` and `target_folder`, change `status` to `"auto"`, save the file, and re-run `apply`.

---

## How the Encoding Works

Claude Code derives the folder name from the working directory by replacing every `\`, `/`, and `:` with `-`:

```
C:\Users\jane\myproject  →  C--Users-jane-myproject
/Users/jane/myproject    →  -Users-jane-myproject
```

This encoding is **lossy** — hyphens inside folder names are indistinguishable from separators in the encoded form. That is why `claude-migrate` reads the `cwd` field **inside** the `.jsonl` files rather than trying to reverse-engineer the folder name.

---

## Safety

- A timestamped backup of `~/.claude/projects/` is created before any write (unless `--no-backup`).
- All file moves are done with `shutil.move` (atomic on same filesystem).
- `.jsonl` rewrites are written to a `.tmp` file and swapped in with `os.replace` (atomic).
- `--dry-run` shows every action without touching anything.

---

## Contributing

Issues and PRs welcome at <https://github.com/dennyscottjupiter-spec/claude-migrate>.

---

## License

MIT
