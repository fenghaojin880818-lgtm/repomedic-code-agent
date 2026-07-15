from pathlib import Path

import pytest

from repomedic.security import SafeWorkspace, SecurityError


def test_rejects_path_traversal(tmp_path: Path):
    workspace = SafeWorkspace(tmp_path)
    with pytest.raises(SecurityError):
        workspace.read_text("../secret.txt")


def test_replace_requires_unique_match(tmp_path: Path):
    (tmp_path / "module.py").write_text("x = 1\nx = 1\n", encoding="utf-8")
    workspace = SafeWorkspace(tmp_path)
    with pytest.raises(ValueError, match="exactly once"):
        workspace.replace_text("module.py", "x = 1", "x = 2")


def test_ignored_git_directory_is_not_exposed(tmp_path: Path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("secret", encoding="utf-8")
    (tmp_path / "app.py").write_text("print('ok')", encoding="utf-8")
    workspace = SafeWorkspace(tmp_path)
    assert workspace.list_files("*") == ["app.py"]

