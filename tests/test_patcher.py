import pytest

from deepseek_tui.patcher import PatchManager
from deepseek_tui.workspace import Workspace


def test_patch_preview_does_not_write_until_apply(tmp_path):
    target = tmp_path / "README.md"
    target.write_text("before", encoding="utf-8")
    manager = PatchManager(Workspace(tmp_path))

    patch = manager.propose_replace_file("p1", "README.md", "after", "test")

    assert target.read_text(encoding="utf-8") == "before"
    assert "-before" in patch.to_diff()
    assert "+after" in patch.to_diff()

    manager.apply("p1")

    assert target.read_text(encoding="utf-8") == "after"


def test_patch_blocks_path_escape(tmp_path):
    manager = PatchManager(Workspace(tmp_path))

    with pytest.raises(ValueError):
        manager.propose_replace_file("p1", "../escape.txt", "bad", "test")
