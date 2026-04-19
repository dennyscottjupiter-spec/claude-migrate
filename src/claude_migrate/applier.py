"""Execute a migration plan produced by planner.build_plan."""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path


# ---------------------------------------------------------------------------
# low-level file helpers
# ---------------------------------------------------------------------------


def rewrite_cwd_in_file(jsonl: Path, old_cwd: str, new_cwd: str) -> int:
    """Rewrite every 'cwd' field in a .jsonl file, atomically.

    Returns the number of lines that were changed.
    """
    tmp = jsonl.with_suffix(".tmp")
    changed = 0
    with jsonl.open(encoding="utf-8", errors="replace") as src:
        lines = src.readlines()
    with tmp.open("w", encoding="utf-8", newline="\n") as dst:
        for line in lines:
            stripped = line.rstrip("\n\r")
            if not stripped:
                dst.write("\n")
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError:
                dst.write(line if line.endswith("\n") else line + "\n")
                continue
            if obj.get("cwd") == old_cwd:
                obj["cwd"] = new_cwd
                changed += 1
            dst.write(json.dumps(obj, ensure_ascii=False) + "\n")
    os.replace(tmp, jsonl)
    return changed


def merge_dirs(
    src: Path,
    dst: Path,
    old_cwd: str | None,
    new_cwd: str | None,
    rewrite: bool,
) -> list[str]:
    """Move all session files and subdirectories from src into dst.

    Handles:
      - Top-level *.jsonl session files
      - Session-UUID subdirectories (which contain subagents/)
      - Named subdirs: subagents/, memory/

    Returns a list of human-readable log lines.
    """
    log: list[str] = []
    dst.mkdir(parents=True, exist_ok=True)

    # Move top-level .jsonl files
    for jsonl in list(src.glob("*.jsonl")):
        target = dst / jsonl.name
        if target.exists():
            target = dst / f"{jsonl.stem}__merged.jsonl"
        shutil.move(str(jsonl), str(target))
        if rewrite and old_cwd and new_cwd:
            n = rewrite_cwd_in_file(target, old_cwd, new_cwd)
            log.append(f"  rewrote cwd in {target.name} ({n} lines)")

    # Move ALL subdirectories (session-UUID dirs, subagents/, memory/, etc.)
    for subdir in list(src.iterdir()):
        if not subdir.is_dir():
            continue
        target = dst / subdir.name
        if not target.exists():
            shutil.move(str(subdir), str(target))
        else:
            # Target subdir exists: recurse one level (handles subagents/ collisions)
            for item in list(subdir.iterdir()):
                item_target = target / item.name
                if not item_target.exists():
                    shutil.move(str(item), str(item_target))
            try:
                subdir.rmdir()
            except OSError:
                pass  # Not empty: skip (UUID files won't truly collide)

    return log


# ---------------------------------------------------------------------------
# main apply function
# ---------------------------------------------------------------------------


def apply_plan(
    plan: dict,
    projects_dir: Path,
    *,
    dry_run: bool = True,
    backup: bool = True,
) -> list[str]:
    """Execute every action in plan.

    Parameters
    ----------
    plan         : dict produced by planner.build_plan (or loaded from plan.json)
    projects_dir : resolved path to ~/.claude/projects
    dry_run      : if True, only print what would be done (no writes)
    backup       : if True, copy projects_dir to a timestamped backup before any change

    Returns a list of log-line strings.
    """
    projects_dir = projects_dir.resolve()
    log: list[str] = []
    actions = plan.get("actions", [])

    # Hard-stop if anything needs manual review
    pending = [a for a in actions if a["action"] == "needs_review"]
    if pending:
        for a in pending:
            log.append(f"[BLOCKED]  {a['folder']}")
            log.append(f"           {a['notes']}")
            if a.get("candidates"):
                log.append(f"           candidates: {a['candidates']}")
        log.append("")
        log.append(
            "Action required: edit plan.json — set new_cwd, target_folder, and change "
            "status from 'manual' to 'auto' for every BLOCKED entry, then re-run apply."
        )
        return log

    # Backup
    if backup and not dry_run:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = projects_dir.parent / f"projects.backup-{ts}"
        log.append(f"[BACKUP]   {projects_dir} -> {backup_dir}")
        shutil.copytree(str(projects_dir), str(backup_dir))
        log.append("[BACKUP]   done")

    archive_dir = projects_dir / "archive"

    for action in actions:
        folder_name = action["folder"]
        act = action["action"]
        src_dir = projects_dir / folder_name

        if act in ("ok", "empty", "skip"):
            log.append(f"[SKIP]     {folder_name}  ({act})")
            continue

        if not src_dir.exists():
            log.append(f"[MISSING]  {folder_name} – source folder not found, skipping")
            continue

        if act == "rename":
            target_dir = projects_dir / action["target_folder"]
            # If target appeared (e.g. a prior action in this run created it), fall back to merge
            if target_dir.exists():
                act = "merge"
                log.append(f"[RENAME->MERGE] {folder_name} (target appeared mid-run)")
                log.append(f"           -> {action['target_folder']}")
                sub_log = merge_dirs(
                    src_dir,
                    target_dir,
                    action.get("recorded_cwd"),
                    action.get("new_cwd"),
                    action.get("rewrite_cwd", False),
                ) if not dry_run else []
                log.extend(sub_log)
                if not dry_run:
                    try:
                        src_dir.rmdir()
                    except OSError:
                        log.append(f"  [WARN] {folder_name} not empty after merge")
            else:
                log.append(f"[RENAME]   {folder_name}")
                log.append(f"           -> {action['target_folder']}")
                if not dry_run:
                    if action.get("rewrite_cwd") and action.get("recorded_cwd") and action.get("new_cwd"):
                        for jsonl in src_dir.glob("*.jsonl"):
                            n = rewrite_cwd_in_file(jsonl, action["recorded_cwd"], action["new_cwd"])
                            log.append(f"  rewrote cwd in {jsonl.name} ({n} lines)")
                    src_dir.rename(target_dir)

        elif act == "merge":
            target_dir = projects_dir / action["target_folder"]
            log.append(f"[MERGE]    {folder_name}")
            log.append(f"           -> {action['target_folder']}")
            if not dry_run:
                sub_log = merge_dirs(
                    src_dir,
                    target_dir,
                    action.get("recorded_cwd"),
                    action.get("new_cwd"),
                    action.get("rewrite_cwd", False),
                )
                log.extend(sub_log)
                try:
                    src_dir.rmdir()  # only succeeds if now empty
                except OSError:
                    log.append(f"  [WARN] {folder_name} not empty after merge – manual check needed")

        elif act == "archive":
            log.append(f"[ARCHIVE]  {folder_name}")
            log.append(f"           -> archive/{folder_name}")
            if not dry_run:
                archive_dir.mkdir(exist_ok=True)
                dest = archive_dir / folder_name
                if dest.exists():
                    dest = archive_dir / f"{folder_name}__dup"
                shutil.move(str(src_dir), str(dest))

        else:
            log.append(f"[UNKNOWN]  {folder_name}: unrecognised action '{act}'")

    return log
