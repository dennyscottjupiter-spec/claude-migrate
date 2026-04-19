"""Locate a moved project directory by searching known filesystem roots."""

from pathlib import Path

# Directories that are never themselves project roots and should not be recursed into.
_PRUNE = {
    "node_modules",
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "venv",
    ".venv",
    "env",
    ".env",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "out",
    "coverage",
    ".cache",
    "tmp",
    "temp",
    "$Recycle.Bin",
    "System Volume Information",
    "Windows",
    "Program Files",
    "Program Files (x86)",
}


def find_candidates(old_cwd: str, search_roots: list[Path], max_depth: int = 5) -> list[Path]:
    """Search for a directory whose name matches the leaf of old_cwd.

    Parameters
    ----------
    old_cwd:      The original path recorded in the .jsonl.
    search_roots: Directories to search under (typically [Path.home()]).
    max_depth:    How many levels deep to recurse from each root.

    Returns a list of candidate Path objects, excluding old_cwd itself.
    """
    leaf = Path(old_cwd).name
    if not leaf or leaf in _PRUNE:
        return []
    old_resolved = _safe_resolve(Path(old_cwd))
    results: list[Path] = []
    seen: set[str] = set()

    for root in search_roots:
        root = root.resolve()
        if not root.exists():
            continue
        _recurse(root, leaf, old_resolved, max_depth, 0, results, seen)

    return results


def _safe_resolve(p: Path) -> Path | None:
    try:
        return p.resolve()
    except OSError:
        return None


def _recurse(
    current: Path,
    leaf: str,
    old_resolved: Path | None,
    max_depth: int,
    depth: int,
    results: list[Path],
    seen: set[str],
) -> None:
    if depth > max_depth:
        return
    try:
        entries = list(current.iterdir())
    except (PermissionError, OSError):
        return
    for entry in entries:
        if not entry.is_dir():
            continue
        if entry.name in _PRUNE:
            continue
        key = str(entry).lower()
        if key in seen:
            continue
        seen.add(key)
        if entry.name == leaf:
            resolved = _safe_resolve(entry)
            if resolved and resolved != old_resolved:
                results.append(resolved)
        else:
            _recurse(entry, leaf, old_resolved, max_depth, depth + 1, results, seen)
