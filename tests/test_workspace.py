from pathlib import Path

import pytest

from deepseek_tui.workspace import Workspace, is_text_file


def test_workspace_lists_and_filters(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("ignored", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("print('ok')", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "x.pyc").write_bytes(b"123")

    files = Workspace(tmp_path).list_files()
    paths = {item.path for item in files}

    assert "src" in paths
    assert "src/app.py" in paths
    assert ".git/config" not in paths
    assert "__pycache__/x.pyc" not in paths


def test_workspace_blocks_path_escape(tmp_path):
    workspace = Workspace(tmp_path)
    with pytest.raises(ValueError):
        workspace.resolve("../outside.txt")


def test_text_file_detection(tmp_path):
    text = tmp_path / "a.txt"
    binary = tmp_path / "a.bin"
    text.write_text("hello", encoding="utf-8")
    binary.write_bytes(b"a\x00b")

    assert is_text_file(text)
    assert not is_text_file(binary)
