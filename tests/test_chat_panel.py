import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from code_whale.ui.right_panel import RightPanel
from code_whale.ui.chat_panel import ChatPanel
from code_whale.ui.project_panel import ProjectPanel
from code_whale.ui.right_panel import _render_diff_html


def _app():
    return QApplication.instance() or QApplication([])


def test_chat_panel_plan_execute_state():
    _app()
    panel = ChatPanel("Code Whale-v4-pro", "C:/work", "dark")

    assert panel.current_mode() == "execute"
    assert not panel.execute_plan.isEnabled()

    panel.set_mode("plan")
    assert panel.current_mode() == "plan"

    panel.set_plan_ready(True)
    assert panel.execute_plan.isEnabled()
    assert panel.revise_plan.isEnabled()


def test_chat_panel_busy_preserves_plan_ready_state():
    _app()
    panel = ChatPanel("Code Whale-v4-pro", "C:/work", "dark")

    panel.set_busy(True)
    panel.set_busy(False)

    assert not panel.execute_plan.isEnabled()
    assert not panel.revise_plan.isEnabled()

    panel.set_plan_ready(True)
    panel.set_busy(True)
    assert not panel.execute_plan.isEnabled()
    panel.set_busy(False)
    assert panel.execute_plan.isEnabled()


def test_chat_panel_switch_to_execute_requests_plan_execution():
    _app()
    panel = ChatPanel("Code Whale-v4-pro", "C:/work", "dark")
    captured = []
    panel.execute_mode_requested.connect(lambda: captured.append(True))

    panel.set_mode("plan")
    panel.set_plan_ready(True)
    panel.set_mode("execute")

    assert captured == [True]


def test_chat_panel_execute_mode_does_not_fire_without_ready_plan():
    _app()
    panel = ChatPanel("Code Whale-v4-pro", "C:/work", "dark")
    captured = []
    panel.execute_mode_requested.connect(lambda: captured.append(True))

    panel.set_mode("plan")
    panel.set_mode("execute")

    assert captured == []


def test_chat_panel_send_emits_mode():
    _app()
    panel = ChatPanel("Code Whale-v4-pro", "C:/work", "dark")
    captured = []
    panel.send_requested.connect(lambda text, mode: captured.append((text, mode)))

    panel.set_mode("plan")
    panel.input.setPlainText("analyze this")
    panel._emit_send()

    assert captured == [("analyze this", "plan")]


def test_right_panel_show_activity_selects_activity_tab():
    _app()
    panel = RightPanel()

    panel.show_activity()

    assert panel.tabs.tabText(panel.tabs.currentIndex()) == "Activity"


def test_right_panel_auto_accept_diff_signal():
    _app()
    panel = RightPanel()
    captured = []
    panel.auto_accept_toggled.connect(captured.append)

    assert not panel.auto_accept_enabled()

    panel.activity_tab.auto_accept_cb.setChecked(True)

    assert panel.auto_accept_enabled()
    assert captured == [True]


def test_right_panel_diff_tab_preserves_line_breaks():
    _app()
    panel = RightPanel()
    diff = "--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-old\n+new"

    panel.show_diff(diff)

    assert panel.diff_tab.diff_view.toPlainText().splitlines() == diff.splitlines()


def test_render_diff_html_includes_line_breaks():
    html = _render_diff_html("--- a/a.txt\n+++ b/a.txt\n-old\n+new")

    assert "</span>\n<span" in html


def test_right_panel_editor_only_previews_changes():
    _app()
    panel = RightPanel()
    captured = []
    panel.preview_change_requested.connect(lambda: captured.append(True))

    assert not hasattr(panel, "save_requested")

    panel.open_file("README.md", "hello")
    panel.editor_tab.preview_change_requested.emit()

    assert panel.current_file == "README.md"
    assert panel.editor_content() == "hello"
    assert captured == [True]


def test_project_panel_double_click_file_emits_path():
    _app()
    panel = ProjectPanel("C:/work", "Code Whale-v4-pro")
    captured = []
    panel.file_open_requested.connect(captured.append)

    panel.populate(
        "C:/work",
        [
            {"path": "src", "is_dir": True, "size": 0},
            {"path": "src/app.py", "is_dir": False, "size": 10},
        ],
    )

    src = panel.file_tree.topLevelItem(0)
    file_item = src.child(0)
    panel._item_double_clicked(src, 0)
    panel._item_double_clicked(file_item, 0)

    assert captured == ["src/app.py"]
