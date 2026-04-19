"""
Path encoding used by Claude Code.

Claude Code converts a project's cwd to a directory name by replacing every
character that is NOT alphanumeric, a hyphen, or an underscore with a hyphen.
This includes: backslash, forward slash, colon, dot, space, parentheses, etc.

The encoding is one-way (lossy). The source of truth for the original path is
always the 'cwd' field inside the .jsonl session files.
"""

import re

# Characters kept as-is in the encoded folder name
_SAFE = re.compile(r"[^a-zA-Z0-9_-]")


def encode_cwd(cwd: str) -> str:
    """Convert a filesystem path to Claude Code's project folder naming format.

    Examples
    --------
    Windows:  C:\\Users\\jane\\my project  ->  C--Users-jane-my-project
    Windows:  C:\\Users\\jane\\.claude     ->  C--Users-jane--claude
    macOS:    /Users/jane/myproject        ->  -Users-jane-myproject
    """
    return _SAFE.sub("-", cwd)
