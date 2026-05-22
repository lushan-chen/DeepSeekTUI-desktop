import pytest

from deepseek_tui.patcher import PatchManager
from deepseek_tui.workspace import Workspace


def test_patch_preview_does_not_write_until_apply(tmp_path):
    target = tmp_path / "README.md"
    target.write_text("before", encoding="utf-8")
    manager = PatchManager(Workspace(tmp_path))

    patch = manager.propose_replace_file("p1", "README.md", "after", "test")

    assert target.read_text(encoding="utf-8") == "before"
    diff = patch.to_diff()
    assert "--- a/README.md" in diff
    assert "+++ b/README.md" in diff
    assert "@@ -1 +1 @@" in diff
    assert "-before" in diff
    assert "+after" in diff
    assert diff.splitlines()[0] == "--- a/README.md"
    assert diff.splitlines()[1] == "+++ b/README.md"

    manager.apply("p1")

    assert target.read_text(encoding="utf-8") == "after"


def test_patch_blocks_path_escape(tmp_path):
    manager = PatchManager(Workspace(tmp_path))

    with pytest.raises(ValueError):
        manager.propose_replace_file("p1", "../escape.txt", "bad", "test")


def test_patch_apply_detects_file_changed_after_preview(tmp_path):
    target = tmp_path / "README.md"
    target.write_text("before", encoding="utf-8")
    manager = PatchManager(Workspace(tmp_path))
    manager.propose_replace_file("p1", "README.md", "after", "test")

    target.write_text("external change", encoding="utf-8")

    with pytest.raises(ValueError, match="File changed since preview"):
        manager.apply("p1")

    assert target.read_text(encoding="utf-8") == "external change"


def test_patch_preview_supports_multiple_files(tmp_path):
    (tmp_path / "a.txt").write_text("one", encoding="utf-8")
    (tmp_path / "b.txt").write_text("two", encoding="utf-8")
    manager = PatchManager(Workspace(tmp_path))

    patch = manager.propose_replace_files(
        "p1",
        [("a.txt", "ONE"), ("b.txt", "TWO")],
        "multi",
    )

    diff_lines = patch.to_diff().splitlines()
    assert "--- a/a.txt" in diff_lines
    assert "+++ b/a.txt" in diff_lines
    assert "--- a/b.txt" in diff_lines
    assert "+++ b/b.txt" in diff_lines

    manager.apply("p1")

    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "ONE"
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == "TWO"
