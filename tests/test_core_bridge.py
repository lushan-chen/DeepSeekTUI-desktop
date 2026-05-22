import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from deepseek_tui.ui.core_bridge import CoreBridge


def _app():
    return QApplication.instance() or QApplication([])


def test_core_bridge_buffers_fragmented_jsonl():
    _app()
    bridge = CoreBridge()
    events = []
    bridge.event_received.connect(events.append)

    bridge._process_stdout_data('{"type": "status", ')
    bridge._process_stdout_data('"message": "ok"}\n')

    assert events == [{"type": "status", "message": "ok"}]


def test_core_bridge_emits_stderr_lines():
    _app()
    bridge = CoreBridge()
    lines = []
    bridge.stderr_received.connect(lines.append)

    bridge._process_stderr_data("first\nsecond")
    bridge._process_stderr_data("\n")

    assert lines == ["first", "second"]
