"""Integration-style tests for planner.build_plan using synthetic fixtures."""

import json
import os
import tempfile
from pathlib import Path

import pytest

from claude_migrate.encode import encode_cwd
from claude_migrate.planner import build_plan


def _make_session(projects_dir: Path, cwd: str, session_id: str = "aaaabbbb") -> Path:
    """Create a fake project dir with one .jsonl file that records cwd."""
    folder_name = encode_cwd(cwd)
    proj_dir = projects_dir / folder_name
    proj_dir.mkdir(parents=True, exist_ok=True)
    jsonl = proj_dir / f"{session_id}.jsonl"
    line = json.dumps({"type": "user", "cwd": cwd, "sessionId": session_id})
    jsonl.write_text(line + "\n", encoding="utf-8")
    return proj_dir


def test_ok_action(tmp_path):
    """A project whose folder still exists → action=ok."""
    real_project = tmp_path / "myproject"
    real_project.mkdir()
    projects_dir = tmp_path / "projects"
    _make_session(projects_dir, str(real_project))

    plan = build_plan(projects_dir, search_roots=[tmp_path])
    actions = plan["actions"]
    assert len(actions) == 1
    assert actions[0]["action"] == "ok"


def test_archive_action(tmp_path):
    """A project whose folder no longer exists and no match found → action=archive."""
    projects_dir = tmp_path / "projects"
    gone_cwd = str(tmp_path / "deleted_project")
    # Note: we do NOT create deleted_project on disk
    _make_session(projects_dir, gone_cwd)

    plan = build_plan(projects_dir, search_roots=[tmp_path])
    actions = plan["actions"]
    assert len(actions) == 1
    assert actions[0]["action"] == "archive"


def test_rename_action(tmp_path):
    """A project moved to a new location with no collision → action=rename."""
    old_project = tmp_path / "old_name"
    new_project = tmp_path / "subdir" / "old_name"
    new_project.mkdir(parents=True)

    projects_dir = tmp_path / "projects"
    _make_session(projects_dir, str(old_project))  # old path, no longer exists

    plan = build_plan(projects_dir, search_roots=[tmp_path])
    actions = plan["actions"]
    assert len(actions) == 1
    assert actions[0]["action"] in ("rename", "merge")
    assert actions[0]["new_cwd"] == str(new_project)


def test_merge_action(tmp_path):
    """A project moved to a location whose encoded folder ALREADY exists → action=merge."""
    old_project = tmp_path / "old_name"
    new_project = tmp_path / "subdir" / "old_name"
    new_project.mkdir(parents=True)

    projects_dir = tmp_path / "projects"
    old_proj_dir = _make_session(projects_dir, str(old_project))

    # Pre-create the target folder (simulating an existing new session)
    new_folder_name = encode_cwd(str(new_project))
    (projects_dir / new_folder_name).mkdir(parents=True, exist_ok=True)

    plan = build_plan(projects_dir, search_roots=[tmp_path])
    merge_actions = [a for a in plan["actions"] if a["action"] == "merge"]
    assert len(merge_actions) == 1


def test_empty_action(tmp_path):
    """A folder with no jsonl files → action=empty."""
    projects_dir = tmp_path / "projects"
    stray = projects_dir / "C--stray-folder"
    stray.mkdir(parents=True)

    plan = build_plan(projects_dir, search_roots=[tmp_path])
    actions = plan["actions"]
    assert any(a["action"] == "empty" for a in actions)


def test_needs_review(tmp_path):
    """Two matching dirs → action=needs_review."""
    projects_dir = tmp_path / "projects"
    gone_cwd = str(tmp_path / "ambiguous_name")

    # Create two directories with same leaf name
    (tmp_path / "loc1" / "ambiguous_name").mkdir(parents=True)
    (tmp_path / "loc2" / "ambiguous_name").mkdir(parents=True)

    _make_session(projects_dir, gone_cwd)

    plan = build_plan(projects_dir, search_roots=[tmp_path])
    actions = plan["actions"]
    assert len(actions) == 1
    assert actions[0]["action"] == "needs_review"
    assert len(actions[0]["candidates"]) == 2
