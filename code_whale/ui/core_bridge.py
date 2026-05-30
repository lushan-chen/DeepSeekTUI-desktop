"""
项目名称: Code Whale
文件名: core_bridge.py
作者: Code Whale Team
版本号: 1.1.0
创建日期: 2025-01-01
修改日期: 2026-05-26
功能描述: 桌面 UI 的核心进程桥接模块，管理 QProcess 和 JSONL 帧处理，
         使 MainWindow 专注于布局和高层事件处理。使用 collections.deque
         优化了 stdout/stderr 缓冲区，避免大输出量下的字符串拼接性能问题。
"""

from __future__ import annotations

import json
from collections import deque
from typing import Any

from PySide6.QtCore import QObject, QProcess, Signal


class CoreBridge(QObject):
    """管理 Core 子进程并发射解析后的 JSONL 事件。

    属性:
        process: QProcess 实例，用于管理子进程。
        _stdout_chunks: deque[str]，stdout 数据块缓冲区，使用 deque 替代字符串拼接
                        以获得 O(1) 的 append 性能，避免大输出量下的 O(n²) 问题。
        _stderr_chunks: deque[str]，stderr 数据块缓冲区，同上。

    信号:
        event_received: 接收到有效 JSON 事件时发射。
        stderr_received: 接收到 stderr 行时发射。
        invalid_stdout_received: 接收到无法解析的 stdout 行时发射。
        started: 进程成功启动时发射。
        start_failed: 进程启动失败时发射。
        finished: 进程结束时发射。
    """

    event_received = Signal(dict)
    stderr_received = Signal(str)
    invalid_stdout_received = Signal(str)
    started = Signal()
    start_failed = Signal(str)
    finished = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        """初始化 CoreBridge 实例。

        参数:
            parent: 父 QObject，可选。
        """
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.SeparateChannels)
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.finished.connect(self._on_finished)
        self._stdout_chunks: deque[str] = deque()
        self._stderr_chunks: deque[str] = deque()

    def start(self, program: str, args: list[str], timeout_ms: int = 5000) -> bool:
        """启动子进程。

        参数:
            program: 可执行文件路径。
            args: 命令行参数列表。
            timeout_ms: 等待进程启动的超时时间（毫秒），默认 5000。

        返回值:
            bool: 启动成功返回 True，超时或失败返回 False。
        """
        self.process.start(program, args)
        if not self.process.waitForStarted(timeout_ms):
            message = self.process.errorString() or "Failed to start core process"
            self.start_failed.emit(message)
            return False
        self.started.emit()
        return True

    def send(self, payload: dict[str, Any]) -> bool:
        """向子进程发送 JSON 消息。

        参数:
            payload: 要发送的字典数据，将被序列化为 JSON 行。

        返回值:
            bool: 发送成功返回 True，进程未运行时返回 False。
        """
        if self.process.state() != QProcess.Running:
            return False
        line = json.dumps(payload, ensure_ascii=False) + "\n"
        self.process.write(line.encode("utf-8"))
        return True

    def stop(self, timeout_ms: int = 1500) -> None:
        """停止子进程。

        先尝试 terminate，超时后强制 kill。

        参数:
            timeout_ms: 等待进程结束的超时时间（毫秒），默认 1500。
        """
        if self.process.state() != QProcess.Running:
            return
        self.process.terminate()
        if not self.process.waitForFinished(timeout_ms):
            self.process.kill()

    def is_running(self) -> bool:
        """检查子进程是否正在运行。

        返回值:
            bool: 进程运行中返回 True，否则返回 False。
        """
        return self.process.state() == QProcess.Running

    def _read_stdout(self) -> None:
        """从 QProcess 读取 stdout 数据并传递给处理函数。"""
        data = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._process_stdout_data(data)

    def _read_stderr(self) -> None:
        """从 QProcess 读取 stderr 数据并传递给处理函数。"""
        data = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
        self._process_stderr_data(data)

    def _process_stdout_data(self, data: str) -> None:
        """处理 stdout 数据块，解析 JSONL 行并发射事件。

        使用 deque 缓冲区替代字符串拼接，将数据块以 O(1) 复杂度追加，
        仅在需要处理时一次性 join + split，避免反复创建新字符串。

        参数:
            data: 从子进程 stdout 读取的字符串数据。
        """
        self._stdout_chunks.append(data)
        if "\n" not in data:
            return
        text = "".join(self._stdout_chunks)
        self._stdout_chunks.clear()
        *lines, remainder = text.split("\n")
        if remainder:
            self._stdout_chunks.append(remainder)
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
        """处理 stderr 数据块，按行分割并发射 stderr_received 信号。

        使用 deque 缓冲区替代字符串拼接，与 stdout 处理保持一致的优化策略。

        参数:
            data: 从子进程 stderr 读取的字符串数据。
        """
        self._stderr_chunks.append(data)
        if "\n" not in data:
            return
        text = "".join(self._stderr_chunks)
        self._stderr_chunks.clear()
        *lines, remainder = text.split("\n")
        if remainder:
            self._stderr_chunks.append(remainder)
        for line in lines:
            if line.strip():
                self.stderr_received.emit(line.strip())

    def _on_finished(self, exit_code: int, *_args: object) -> None:
        """子进程结束时的回调，发射 finished 信号。

        参数:
            exit_code: 进程退出码。
            *_args: QProcess.finished 信号附带的额外参数（exitStatus 等）。
        """
        self.finished.emit(exit_code)
