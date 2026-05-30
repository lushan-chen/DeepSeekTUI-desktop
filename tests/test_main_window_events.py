import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from code_whale.ui.main_window import MainWindow


def _app():
    return QApplication.instance() or QApplication([])


class FakeRightPanel:
    def __init__(self) -> None:
        self.calls = []
        self.approval = type("Approval", (), {"pending_id": "", "clear": lambda self: None})()

    def append(self, text: str) -> None:
        self.calls.append(("append", text))

    def set_patch_enabled(self, enabled: bool) -> None:
        self.calls.append(("set_patch_enabled", enabled))

    def add_step(self, title: str, detail: str = "", status: str = "info", update_last: str = "") -> None:
        self.calls.append(("add_step", title, detail, status, update_last))

    def show_diff(self, diff: str) -> None:
        self.calls.append(("show_diff", diff))

    def clear_diff(self) -> None:
        self.calls.append(("clear_diff",))

    def reset_workspace_context(self, cwd: str) -> None:
        self.calls.append(("reset_workspace_context", cwd))

    def show_terminal(self) -> None:
        self.calls.append(("show_terminal",))

    def clear_steps(self) -> None:
        self.calls.append(("clear_steps",))


def test_patch_preview_auto_accept_sends_apply_patch():
    _app()
    window = MainWindow.__new__(MainWindow)
    window.pending_patch_id = ""
    window._auto_accept_diff = True
    window.right_panel = FakeRightPanel()
    sent = []
    window._send = sent.append

    MainWindow._handle_event(
        window,
        {
            "type": "patch_preview",
            "id": "patch1",
            "diff": "--- a/a.txt\n+++ b/a.txt",
            "instruction": "update a",
        },
    )

    assert sent == [{"type": "apply_patch", "id": "patch1"}]
    assert ("show_diff", "--- a/a.txt\n+++ b/a.txt") not in window.right_panel.calls
    assert ("set_patch_enabled", False) in window.right_panel.calls


class FakeToolbar:
    def __init__(self) -> None:
        self.cwd = ""

    def set_cwd(self, cwd: str) -> None:
        self.cwd = cwd


class FakeProjectPanel:
    def __init__(self) -> None:
        self.loading = False
        self.status = None

    def set_loading(self) -> None:
        self.loading = True

    def update_status(self, cwd: str, model: str, status: str) -> None:
        self.status = (cwd, model, status)


class FakeChatPanel:
    def __init__(self) -> None:
        self.calls = []

    def end_stream(self) -> None:
        self.calls.append(("end_stream",))

    def set_busy(self, busy: bool) -> None:
        self.calls.append(("set_busy", busy))

    def set_plan_ready(self, ready: bool) -> None:
        self.calls.append(("set_plan_ready", ready))

    def set_status(self, status: str) -> None:
        self.calls.append(("set_status", status))

    def append_role(self, role: str, text: str, color_key: str) -> None:
        self.calls.append(("append_role", role, text, color_key))


class FakeStatusBar:
    def __init__(self) -> None:
        self.message = ""

    def showMessage(self, message: str) -> None:
        self.message = message


class FakeLabel:
    def __init__(self) -> None:
        self.text = ""

    def setText(self, text: str) -> None:
        self.text = text


class FakeConfig:
    model = "Code Whale-v4-pro"


def _fake_window_for_workspace_tests():
    window = MainWindow.__new__(MainWindow)
    window.current_cwd = "C:\\old"
    window._workspace_switching = False
    window.pending_patch_id = "patch-old"
    window.pending_plan = "old plan"
    window._plan_executing = True
    window.config = FakeConfig()
    window.toolbar = FakeToolbar()
    window.project_panel = FakeProjectPanel()
    window.right_panel = FakeRightPanel()
    window.chat_panel = FakeChatPanel()
    window._status_model = FakeLabel()
    window._status_cwd = FakeLabel()
    window._status_tokens = FakeLabel()
    window.statusBar = lambda: FakeStatusBar()
    return window


def test_workspace_switch_resets_gui_context_and_sends_set_cwd(tmp_path):
    window = _fake_window_for_workspace_tests()
    sent = []
    window._send = sent.append

    MainWindow._cwd_entered(window, str(tmp_path))

    assert window.current_cwd == str(tmp_path.resolve())
    assert window._workspace_switching
    assert window.pending_patch_id == ""
    assert window.pending_plan == ""
    assert not window._plan_executing
    assert window.toolbar.cwd == str(tmp_path.resolve())
    assert window.project_panel.loading
    assert ("reset_workspace_context", str(tmp_path.resolve())) in window.right_panel.calls
    assert sent == [{"type": "set_cwd", "cwd": str(tmp_path)}]


def test_run_app_uses_direct_command_request_with_latest_cwd(tmp_path):
    window = _fake_window_for_workspace_tests()
    window.current_cwd = str(tmp_path.resolve())
    window._workspace_switching = False
    sent = []
    window._send = sent.append

    MainWindow._run_app(window)

    assert sent == [{"type": "run_command", "command": "python main.py", "purpose": "Run App"}]
    assert ("show_terminal",) in window.right_panel.calls


def test_run_app_blocks_while_workspace_switching(tmp_path):
    window = _fake_window_for_workspace_tests()
    window.current_cwd = str(tmp_path.resolve())
    window._workspace_switching = True
    sent = []
    window._send = sent.append

    MainWindow._run_app(window)

    assert sent == []
    assert any(call[0] == "add_step" and call[1] == "Run App blocked" for call in window.right_panel.calls)


def test_workspace_switch_rejects_missing_directory(tmp_path):
    window = _fake_window_for_workspace_tests()
    sent = []
    window._send = sent.append
    missing = tmp_path / "missing"

    MainWindow._cwd_entered(window, str(missing))

    assert sent == []
    assert window.current_cwd == "C:\\old"
    assert not window._workspace_switching
    assert window.toolbar.cwd == "C:\\old"
    assert any(call[0] == "add_step" and call[1] == "Workspace switch failed" for call in window.right_panel.calls)
