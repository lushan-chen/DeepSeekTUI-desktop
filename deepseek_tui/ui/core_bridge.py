"""
Core process bridge for the desktop UI.

This module owns the QProcess and JSONL framing so MainWindow can stay focused
on layout and high-level event handling.
"""

from __future__ import annotations

import json
from typing import Any

from PySide6.QtCore import QObject, QProcess, Signal


class CoreBridge(QObject):
    """Manage the Core subprocess and emit parsed JSONL events."""

    event_received = Signal(dict)
    stderr_received = Signal(str)
    invalid_stdout_received = Signal(str)
    started = Signal()
    start_failed = Signal(str)
    finished = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.SeparateChannels)
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.finished.connect(self._on_finished)
        self._stdout_buffer = ""
        self._stderr_buffer = ""

    def start(self, program: str, args: list[str], timeout_ms: int = 5000) -> bool:
        self.process.start(program, args)
        if not self.process.waitForStarted(timeout_ms):
            message = self.process.errorString() or "Failed to start core process"
            self.start_failed.emit(message)
            return False
        self.started.emit()
        return True

    def send(self, payload: dict[str, Any]) -> bool:
        if self.process.state() != QProcess.Running:
            return False
        line = json.dumps(payload, ensure_ascii=False) + "\n"
        self.process.write(line.encode("utf-8"))
        return True

    def stop(self, timeout_ms: int = 1500) -> None:
        if self.process.state() != QProcess.Running:
            return
        self.process.terminate()
        if not self.process.waitForFinished(timeout_ms):
            self.process.kill()

    def is_running(self) -> bool:
        return self.process.state() == QProcess.Running

    def _read_stdout(self) -> None:
        data = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._process_stdout_data(data)

    def _read_stderr(self) -> None:
        data = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
        self._process_stderr_data(data)

    def _process_stdout_data(self, data: str) -> None:
        self._stdout_buffer += data
        lines = self._stdout_buffer.split("\n")
        self._stdout_buffer = lines.pop()
        for line in lines:
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                self.invalid_stdout_received.emit(line)
                continue
            if isinstance(event, dict):
                self.event_received.emit(event)
            else:
                self.invalid_stdout_received.emit(line)

    def _process_stderr_data(self, data: str) -> None:
        self._stderr_buffer += data
        lines = self._stderr_buffer.split("\n")
        self._stderr_buffer = lines.pop()
        for line in lines:
            if line.strip():
                self.stderr_received.emit(line.strip())

    def _on_finished(self, exit_code: int, *_args: object) -> None:
        self.finished.emit(exit_code)
