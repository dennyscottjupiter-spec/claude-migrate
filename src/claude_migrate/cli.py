"""Command-line interface for claude-migrate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .applier import apply_plan
from .planner import build_plan
from .report import print_plan, write_plan


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _default_projects_dir() -> Path:
    return Path.home() / ".claude" / "projects"


def _default_search_roots() -> list[Path]:
    return [Path.home()]


def _load_plan(plan_path: Path) -> dict:
    if not plan_path.exists():
        print(f"Error: plan file not found: {plan_path}", file=sys.stderr)
        sys.exit(1)
    with plan_path.open(encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------------------
# sub-commands
# ---------------------------------------------------------------------------


def cmd_scan(args: argparse.Namespace) -> None:
    projects_dir = Path(args.projects_dir)
    if not projects_dir.exists():
        print(f"Error: projects dir not found: {projects_dir}", file=sys.stderr)
        sys.exit(1)

    search_roots = (
        [Path(r) for r in args.search_root] if args.search_root else _default_search_roots()
    )

    print(f"Scanning {projects_dir} ...")
    print("(Searching filesystem for moved projects - this may take a few seconds.)\n")

    plan = build_plan(projects_dir, search_roots, rewrite_cwd=not args.no_rewrite)
    print_plan(plan, colour=not args.no_colour)

    out = Path(args.out)
    write_plan(plan, out)
    print(f"Plan written -> {out}")

    needs = sum(1 for a in plan["actions"] if a["action"] == "needs_review")
    if needs:
        print(
            f"\n[!] {needs} folder(s) need manual review. Edit plan.json, "
            "fill in new_cwd and target_folder, set status='auto', then re-run scan "
            "or proceed to: claude-migrate apply"
        )
    else:
        print("\nAll entries resolved automatically.")
        print("Review plan.json, then run: claude-migrate apply --plan plan.json")


def cmd_apply(args: argparse.Namespace) -> None:
    plan = _load_plan(Path(args.plan))
    projects_dir = Path(plan["projects_dir"])

    if args.dry_run:
        print("DRY RUN — no changes will be made.\n")

    log = apply_plan(
        plan,
        projects_dir,
        dry_run=args.dry_run,
        backup=not args.no_backup,
    )
    for line in log:
        print(line)

    if not args.dry_run and "[BLOCKED]" not in "\n".join(log):
        print("\n[OK] Migration complete.")
        print("Run 'claude-migrate doctor' to verify, then test --continue in your projects.")


def cmd_doctor(args: argparse.Namespace) -> None:
    projects_dir = Path(args.projects_dir)
    if not projects_dir.exists():
        print(f"Error: projects dir not found: {projects_dir}", file=sys.stderr)
        sys.exit(1)

    folders = [d for d in projects_dir.iterdir() if d.is_dir() and d.name != "archive"]
    total_jsonls = sum(1 for d in folders for _ in d.glob("*.jsonl"))
    total_bytes = sum(
        f.stat().st_size for d in folders for f in d.rglob("*.jsonl") if f.is_file()
    )
    archive = projects_dir / "archive"
    archived = sum(1 for _ in archive.iterdir()) if archive.exists() else 0

    print(f"\n  Projects dir   : {projects_dir}")
    print(f"  Project folders: {len(folders)}")
    print(f"  Session files  : {total_jsonls}")
    print(f"  Total size     : {total_bytes / 1_048_576:.1f} MB")
    print(f"  Archived       : {archived}")
    print()


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> None:
    # Force UTF-8 output on Windows (avoids cp1252 UnicodeEncodeError)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        prog="claude-migrate",
        description=(
            "Recover Claude Code session history (--continue / --resume) "
            "after moving or renaming project folders."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # --- scan ---
    p_scan = sub.add_parser("scan", help="Analyse projects dir and write a migration plan")
    p_scan.add_argument(
        "--projects-dir",
        default=str(_default_projects_dir()),
        help="Path to ~/.claude/projects  (default: auto-detected)",
    )
    p_scan.add_argument(
        "--search-root",
        action="append",
        metavar="PATH",
        help="Root directory to search when looking for moved projects (repeatable)",
    )
    p_scan.add_argument(
        "--out",
        default="plan.json",
        help="Output plan file  (default: plan.json)",
    )
    p_scan.add_argument(
        "--no-rewrite",
        action="store_true",
        help="Do not propose rewriting cwd fields inside jsonl files",
    )
    p_scan.add_argument(
        "--no-colour",
        action="store_true",
        help="Disable ANSI colour output",
    )
    p_scan.set_defaults(func=cmd_scan)

    # --- apply ---
    p_apply = sub.add_parser("apply", help="Execute a migration plan")
    p_apply.add_argument(
        "--plan",
        default="plan.json",
        help="Path to plan file  (default: plan.json)",
    )
    p_apply.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be done without changing anything",
    )
    p_apply.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip creating a timestamped backup before applying",
    )
    p_apply.set_defaults(func=cmd_apply)

    # --- doctor ---
    p_doctor = sub.add_parser("doctor", help="Show statistics about your session history")
    p_doctor.add_argument(
        "--projects-dir",
        default=str(_default_projects_dir()),
        help="Path to ~/.claude/projects  (default: auto-detected)",
    )
    p_doctor.set_defaults(func=cmd_doctor)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
