"""Pretty-print a migration plan to stdout."""

from __future__ import annotations

import json
from pathlib import Path


_COLOUR = {
    "ok":            "\033[32m",   # green
    "rename":        "\033[36m",   # cyan
    "merge":         "\033[33m",   # yellow
    "archive":       "\033[35m",   # magenta
    "needs_review":  "\033[31m",   # red
    "empty":         "\033[90m",   # dark-grey
    "skip":          "\033[90m",
    "RESET":         "\033[0m",
}
_NO_COLOUR = {k: "" for k in _COLOUR}


def print_plan(plan: dict, *, colour: bool = True) -> None:
    """Print a human-readable summary of the plan to stdout."""
    C = _COLOUR if colour else _NO_COLOUR
    actions = plan.get("actions", [])

    counts: dict[str, int] = {}
    for a in actions:
        counts[a["action"]] = counts.get(a["action"], 0) + 1

    print(f"\n  Projects dir : {plan['projects_dir']}")
    print(f"  Generated    : {plan['generated_at']}")
    print(f"\n  {'Action':<14}  Count")
    print(f"  {'-'*14}  -----")
    for act, n in sorted(counts.items()):
        col = C.get(act, "")
        print(f"  {col}{act:<14}{C['RESET']}  {n}")

    print(f"\n{'-' * 72}")
    for a in actions:
        act = a["action"]
        if act == "ok":
            continue
        col = C.get(act, "")
        print(f"\n  {col}[{act.upper()}]{C['RESET']}  {a['folder']}")
        if a.get("recorded_cwd"):
            print(f"    from : {a['recorded_cwd']}")
        if a.get("new_cwd"):
            print(f"    to   : {a['new_cwd']}")
        if a.get("target_folder") and a.get("target_folder") != a["folder"]:
            print(f"    dest : {a['target_folder']}")
        if a.get("candidates"):
            for c in a["candidates"]:
                print(f"    cand : {c}")
        print(f"    note : {a['notes']}")
    print()


def write_plan(plan: dict, path: Path) -> None:
    """Serialise plan to a JSON file."""
    with path.open("w", encoding="utf-8") as fh:
        json.dump(plan, fh, indent=2, ensure_ascii=False)
