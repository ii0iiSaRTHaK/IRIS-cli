from pathlib import Path

import pytest

from gagent.tools import ToolError, is_destructive, list_files, read_file, replace_in_file, run_command, search_in_files, workspace_path, write_file


def test_path_sandbox_rejects_parent_and_absolute_escape(tmp_path: Path):
    outside = tmp_path.parent / "outside.txt"
    with pytest.raises(ToolError, match="escapes"):
        workspace_path(tmp_path, "../outside.txt")
    with pytest.raises(ToolError, match="escapes"):
        workspace_path(tmp_path, str(outside))


def test_path_sandbox_rejects_symlink_escape(tmp_path: Path):
    outside = tmp_path.parent / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret")
    try:
        (tmp_path / "shortcut").symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Symlink creation unavailable on this Windows host: {exc}")
    with pytest.raises(ToolError, match="escapes"):
        read_file(tmp_path, "shortcut/secret.txt")


def test_write_and_replace_first_or_all(tmp_path: Path):
    write_file(tmp_path, "nested/example.txt", "one two one\n")
    assert replace_in_file(tmp_path, "nested/example.txt", "one", "X") == "Replaced 1 occurrence(s) in nested/example.txt."
    assert read_file(tmp_path, "nested/example.txt") == "X two one\n"
    replace_in_file(tmp_path, "nested/example.txt", "one", "Y", all=True)
    assert read_file(tmp_path, "nested/example.txt") == "X two Y\n"


def test_replace_requires_a_match(tmp_path: Path):
    write_file(tmp_path, "a.txt", "hello")
    with pytest.raises(ToolError, match="not found"):
        replace_in_file(tmp_path, "a.txt", "missing", "x")


def test_list_search_and_symlink_files(tmp_path: Path):
    write_file(tmp_path, "src/app.py", "HEALTH = True\n")
    assert "src/app.py" in list_files(tmp_path, pattern="*.py")
    assert "src/app.py:1" in search_in_files(tmp_path, "health", pattern="*.py")


def test_destructive_commands_require_approval(tmp_path: Path):
    assert is_destructive("git push origin main")
    assert "cancelled" in run_command(tmp_path, "git push origin main").lower()
    assert run_command(tmp_path, "echo ok").endswith("ok")
