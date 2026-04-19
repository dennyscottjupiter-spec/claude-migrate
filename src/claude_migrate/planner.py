"""Build a migration plan by inspecting ~/.claude/projects."""

from datetime import datetime, timezone
from pathlib import Path

from .encode import encode_cwd
from .scanner import first_cwd, count_sessions
from .search import find_candidates

# Top-level folders inside projects/ that we must never touch
_SYSTEM_DIRS = {"archive", "memory"}


def build_plan(
    projects_dir: Path,
    search_roots: list[Path],
    *,
    rewrite_cwd: bool = True,
) -> dict:
    """Analyse every folder under projects_dir and produce a machine-readable plan.

    Each entry in plan['actions'] describes what should happen to that folder:
      ok            – path still exists, folder name is consistent; nothing to do
      rename        – path moved; target folder does not exist yet -> safe rename
      merge         – path moved; target folder already exists -> merge jsonl files
      archive       – path not found anywhere on disk -> move to archive/
      needs_review  – multiple candidate new paths found -> human must decide
      empty         – no jsonl files; folder probably created by mistake
    """
    projects_dir = projects_dir.resolve()
    actions: list[dict] = []

    for project_dir in sorted(projects_dir.iterdir()):
        if not project_dir.is_dir():
            continue
        folder_name = project_dir.name
        if folder_name in _SYSTEM_DIRS:
            continue

        recorded_cwd = first_cwd(project_dir)

        if recorded_cwd is None:
            actions.append(
                _entry(
                    folder=folder_name,
                    action="empty",
                    status="auto",
                    notes="No readable .jsonl files found.",
                )
            )
            continue

        expected_folder = encode_cwd(recorded_cwd)
        cwd_path = Path(recorded_cwd)

        try:
            cwd_exists = cwd_path.exists() and cwd_path.is_dir()
        except OSError:
            cwd_exists = False

        if cwd_exists:
            if folder_name == expected_folder:
                actions.append(
                    _entry(
                        folder=folder_name,
                        recorded_cwd=recorded_cwd,
                        new_cwd=recorded_cwd,
                        target_folder=folder_name,
                        action="ok",
                        status="auto",
                        rewrite_cwd=False,
                        notes="Path exists and folder name is consistent.",
                    )
                )
            else:
                # The folder name doesn't match the encode of its own cwd – rare
                target_exists = (projects_dir / expected_folder).exists()
                actions.append(
                    _entry(
                        folder=folder_name,
                        recorded_cwd=recorded_cwd,
                        new_cwd=recorded_cwd,
                        target_folder=expected_folder,
                        action="merge" if target_exists else "rename",
                        status="auto",
                        rewrite_cwd=False,
                        notes="Folder name inconsistent with recorded cwd; correcting.",
                    )
                )
        else:
            # Original path gone – try to locate the moved project
            candidates = find_candidates(recorded_cwd, search_roots)

            if len(candidates) == 1:
                new_cwd = str(candidates[0])
                target = encode_cwd(new_cwd)
                target_exists = (projects_dir / target).exists()
                actions.append(
                    _entry(
                        folder=folder_name,
                        recorded_cwd=recorded_cwd,
                        new_cwd=new_cwd,
                        target_folder=target,
                        action="merge" if target_exists else "rename",
                        status="auto",
                        rewrite_cwd=rewrite_cwd,
                        notes=f"Auto-detected move to: {new_cwd}",
                    )
                )

            elif len(candidates) == 0:
                actions.append(
                    _entry(
                        folder=folder_name,
                        recorded_cwd=recorded_cwd,
                        new_cwd=None,
                        target_folder="archive",
                        action="archive",
                        status="auto",
                        rewrite_cwd=False,
                        notes="Recorded path not found on disk; archiving.",
                    )
                )

            else:
                actions.append(
                    _entry(
                        folder=folder_name,
                        recorded_cwd=recorded_cwd,
                        new_cwd=None,
                        target_folder=None,
                        action="needs_review",
                        status="manual",
                        rewrite_cwd=rewrite_cwd,
                        notes=(
                            f"Multiple candidates found – set new_cwd and "
                            f"target_folder manually, then change status to 'auto'."
                        ),
                        candidates=[str(c) for c in candidates],
                    )
                )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "projects_dir": str(projects_dir),
        "search_roots": [str(r) for r in search_roots],
        "actions": actions,
    }


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _entry(
    folder: str,
    action: str,
    status: str,
    notes: str,
    recorded_cwd: str | None = None,
    new_cwd: str | None = None,
    target_folder: str | None = None,
    rewrite_cwd: bool = False,
    candidates: list[str] | None = None,
) -> dict:
    entry: dict = {
        "folder": folder,
        "recorded_cwd": recorded_cwd,
        "new_cwd": new_cwd,
        "target_folder": target_folder,
        "action": action,
        "status": status,
        "rewrite_cwd": rewrite_cwd,
        "notes": notes,
    }
    if candidates is not None:
        entry["candidates"] = candidates
    return entry
