"""Tests for apply_plan."""

import json
from pathlib import Path

from claude_migrate.encode import encode_cwd
from claude_migrate.applier import apply_plan, rewrite_cwd_in_file


def _write_session(path: Path, cwd: str) -> None:
    path.write_text(
        json.dumps({"type": "user", "cwd": cwd}) + "\n",
        encoding="utf-8",
    )


def test_rewrite_cwd_in_file(tmp_path):
    old = r"C:\Users\user\old"
    new = r"C:\Users\user\new"
    jsonl = tmp_path / "session.jsonl"
    _write_session(jsonl, old)

    changed = rewrite_cwd_in_file(jsonl, old, new)
    assert changed == 1
    obj = json.loads(jsonl.read_text(encoding="utf-8").strip())
    assert obj["cwd"] == new


def test_apply_rename(tmp_path):
    projects = tmp_path / "projects"
    old_cwd = str(tmp_path / "oldname")
    new_cwd = str(tmp_path / "moved" / "oldname")
    Path(new_cwd).mkdir(parents=True)

    old_folder = encode_cwd(old_cwd)
    new_folder = encode_cwd(new_cwd)

    old_dir = projects / old_folder
    old_dir.mkdir(parents=True)
    _write_session(old_dir / "s1.jsonl", old_cwd)

    plan = {
        "projects_dir": str(projects),
        "actions": [
            {
                "folder": old_folder,
                "recorded_cwd": old_cwd,
                "new_cwd": new_cwd,
                "target_folder": new_folder,
                "action": "rename",
                "status": "auto",
                "rewrite_cwd": True,
                "notes": "test",
            }
        ],
    }

    log = apply_plan(plan, projects, dry_run=False, backup=False)
    assert not (projects / old_folder).exists()
    assert (projects / new_folder).exists()
    jsonl_path = projects / new_folder / "s1.jsonl"
    obj = json.loads(jsonl_path.read_text(encoding="utf-8").strip())
    assert obj["cwd"] == new_cwd


def test_apply_merge(tmp_path):
    projects = tmp_path / "projects"
    old_cwd = str(tmp_path / "proj")
    new_cwd = str(tmp_path / "sub" / "proj")
    Path(new_cwd).mkdir(parents=True)

    old_folder = encode_cwd(old_cwd)
    new_folder = encode_cwd(new_cwd)

    old_dir = projects / old_folder
    old_dir.mkdir(parents=True)
    _write_session(old_dir / "old.jsonl", old_cwd)

    new_dir = projects / new_folder
    new_dir.mkdir(parents=True)
    _write_session(new_dir / "new.jsonl", new_cwd)

    plan = {
        "projects_dir": str(projects),
        "actions": [
            {
                "folder": old_folder,
                "recorded_cwd": old_cwd,
                "new_cwd": new_cwd,
                "target_folder": new_folder,
                "action": "merge",
                "status": "auto",
                "rewrite_cwd": True,
                "notes": "test",
            }
        ],
    }

    log = apply_plan(plan, projects, dry_run=False, backup=False)
    assert not (projects / old_folder).exists()
    assert (projects / new_folder / "old.jsonl").exists()
    assert (projects / new_folder / "new.jsonl").exists()
    obj = json.loads((projects / new_folder / "old.jsonl").read_text(encoding="utf-8").strip())
    assert obj["cwd"] == new_cwd


def test_apply_archive(tmp_path):
    projects = tmp_path / "projects"
    cwd = r"C:\Users\gone\project"
    folder = encode_cwd(cwd)
    proj_dir = projects / folder
    proj_dir.mkdir(parents=True)
    _write_session(proj_dir / "s.jsonl", cwd)

    plan = {
        "projects_dir": str(projects),
        "actions": [
            {
                "folder": folder,
                "recorded_cwd": cwd,
                "new_cwd": None,
                "target_folder": "archive",
                "action": "archive",
                "status": "auto",
                "rewrite_cwd": False,
                "notes": "test",
            }
        ],
    }

    apply_plan(plan, projects, dry_run=False, backup=False)
    assert not proj_dir.exists()
    assert (projects / "archive" / folder).exists()
