"""Tests for the path encoding logic."""

from claude_migrate.encode import encode_cwd


def test_windows_path():
    assert encode_cwd(r"C:\Users\jane\myproject") == "C--Users-jane-myproject"


def test_windows_nested():
    assert encode_cwd(r"C:\Users\jane\Claudinho\GitHub\Travel-Planner") == \
        "C--Users-jane-Claudinho-GitHub-Travel-Planner"


def test_unix_path():
    assert encode_cwd("/Users/jane/myproject") == "-Users-jane-myproject"


def test_mixed_separators():
    # Edge case: path with forward slashes on Windows
    assert encode_cwd("C:/Users/jane/myproject") == "C--Users-jane-myproject"


def test_path_with_hyphens():
    # Hyphens in folder names are preserved; they are NOT separators in the source
    result = encode_cwd(r"C:\Users\jane\Travel-Planner")
    assert result == "C--Users-jane-Travel-Planner"
    # The dash inside Travel-Planner is a literal hyphen, same as the separator hyphens.
    # This is the intentional lossy encoding — cannot round-trip.


def test_empty_string():
    assert encode_cwd("") == ""


def test_root_only():
    # r"C:\\" is "C" + "\" + "\" (two backslashes) — encode gives C + - + - + - wait:
    # actual chars: C, \, \  → each \ becomes -, so result is C--
    # but the actual encode on r"C:\\" which is "C", "\", "\" gives "C---"
    # because Python raw string r"C:\\" = C, \, \, but wait...
    # Simplest: just test via direct string with colon+backslash
    assert encode_cwd("C:\\") == "C--"  # C, :, \ → C, -, - → C--
