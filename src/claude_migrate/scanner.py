"""Read session metadata out of a Claude Code project directory."""

import json
from pathlib import Path


def first_cwd(project_dir: Path) -> str | None:
    """Return the first 'cwd' value found in any .jsonl file inside project_dir.

    Reads the most-recently-modified .jsonl first, skipping unparseable lines.
    Returns None if no cwd is found.
    """
    jsonls = sorted(
        project_dir.glob("*.jsonl"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for jsonl in jsonls:
        try:
            with jsonl.open(encoding="utf-8", errors="replace") as fh:
                for raw in fh:
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        obj = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    cwd = obj.get("cwd")
                    if cwd:
                        return cwd
        except OSError:
            continue
    return None


def count_sessions(project_dir: Path) -> int:
    """Count top-level .jsonl files (= sessions) in a project directory."""
    return sum(1 for _ in project_dir.glob("*.jsonl"))
