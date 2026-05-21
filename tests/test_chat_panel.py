import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from deepseek_tui.ui.right_panel import RightPanel
from deepseek_tui.ui.chat_panel import ChatPanel


def _app():
    return QApplication.instance() or QApplication([])


def test_chat_panel_plan_execute_state():
    _app()
    panel = ChatPanel("deepseek-v4-pro", "C:/work", "dark")

    assert panel.current_mode() == "execute"
    assert not panel.execute_plan.isEnabled()

    panel.set_mode("plan")
    assert panel.current_mode() == "plan"

    panel.set_plan_ready(True)
    assert panel.execute_plan.isEnabled()
    assert panel.revise_plan.isEnabled()


def test_chat_panel_send_emits_mode():
    _app()
    panel = ChatPanel("deepseek-v4-pro", "C:/work", "dark")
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
