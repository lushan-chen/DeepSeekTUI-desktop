"""
文件名: update_dialog.py
模块名: code_whale.ui.update_dialog
作者: Code Whale Team
版本号: 1.0.0
创建日期: 2026-05-29
功能描述: 更新对话框，展示更新进度、日志信息和操作结果。
         支持检查更新和执行更新两种模式。
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QTextEdit,
    QLabel,
    QMessageBox,
    QWidget,
)

from code_whale.update_manager import UpdateManager, UpdateStatus


class UpdateWorkerThread(QThread):
    """
    类名: UpdateWorkerThread
    功能描述: 后台更新工作线程，用于执行更新操作并发送进度信号。
    信号:
        progress (str): 进度日志信号。
        finished (UpdateStatus): 更新完成信号。
    """

    progress = Signal(str)
    finished = Signal(object)

    def __init__(self, action: str = "check", parent: QThread | None = None) -> None:
        """
        函数名: __init__
        参数:
            action (str): 操作类型，"check" 检查更新，"update" 执行更新。
            parent (QThread | None): 父对象。
        返回值: 无
        功能描述: 初始化更新工作线程。
        """

        super().__init__(parent)
        self.action = action

    def run(self) -> None:
        """
        函数名: run
        参数: 无
        返回值: 无
        功能描述: 线程执行函数，根据 action 执行检查或更新操作。
        """

        manager = UpdateManager(progress_callback=lambda msg: self.progress.emit(msg))

        if self.action == "check":
            status = manager.check_for_updates()
        else:
            status = manager.perform_update()

        self.finished.emit(status)


class UpdateDialog(QDialog):
    """
    类名: UpdateDialog
    功能描述: 更新对话框，显示更新进度日志和操作结果，支持检查更新和执行更新。
    属性:
        log_text (QTextEdit): 日志文本显示区域。
        worker_thread (UpdateWorkerThread | None): 当前工作线程。
        update_manager (UpdateManager): 更新管理器实例。
    方法:
        check_for_updates(): 开始检查更新。
        perform_update(): 开始执行更新。
        _on_progress(): 处理进度日志。
        _on_finished(): 处理更新完成。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            parent (QWidget | None): 父窗口。
        返回值: 无
        功能描述: 构造更新对话框。
        """

        super().__init__(parent)
        self.setWindowTitle("Code Whale - 更新")
        self.setMinimumSize(500, 400)
        self.setModal(True)

        self.worker_thread: UpdateWorkerThread | None = None
        self.update_manager = UpdateManager()

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(self.log_text.font())

        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("font-weight: bold;")

        self.check_btn = QPushButton("检查更新")
        self.check_btn.clicked.connect(self._on_check_clicked)

        self.update_btn = QPushButton("执行更新")
        self.update_btn.clicked.connect(self._on_update_clicked)
        self.update_btn.setEnabled(False)

        self.close_btn = QPushButton("关闭")
        self.close_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.check_btn)
        btn_layout.addWidget(self.update_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(self.close_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("更新日志"))
        layout.addWidget(self.log_text, 1)
        layout.addWidget(self.status_label)
        layout.addLayout(btn_layout)

    def _on_check_clicked(self) -> None:
        """
        函数名: _on_check_clicked
        参数: 无
        返回值: 无
        功能描述: 用户点击检查更新按钮时的处理函数。
        """

        self.check_btn.setEnabled(False)
        self.update_btn.setEnabled(False)
        self._start_worker("check")

    def _on_update_clicked(self) -> None:
        """
        函数名: _on_update_clicked
        参数: 无
        返回值: 无
        功能描述: 用户点击执行更新按钮时的处理函数。
        """

        reply = QMessageBox.question(
            self,
            "确认更新",
            "是否确认执行更新？更新将拉取远程仓库的最新代码。\n\n"
            "如果存在本地未提交的修改，将被自动暂存。\n"
            "更新完成后需要重启程序以应用新版本。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.check_btn.setEnabled(False)
            self.update_btn.setEnabled(False)
            self._start_worker("update")

    def _start_worker(self, action: str) -> None:
        """
        函数名: _start_worker
        参数:
            action (str): 操作类型，"check" 或 "update"。
        返回值: 无
        功能描述: 启动后台工作线程执行操作。
        """

        self.log_text.clear()
        self._append_log(f"开始操作: {action}")

        self.worker_thread = UpdateWorkerThread(action=action)
        self.worker_thread.progress.connect(self._on_progress)
        self.worker_thread.finished.connect(self._on_finished)
        self.worker_thread.start()

    def _on_progress(self, message: str) -> None:
        """
        函数名: _on_progress
        参数:
            message (str): 进度日志消息。
        返回值: 无
        功能描述: 处理进度更新，显示到日志区域。
        """

        self._append_log(message)

    def _on_finished(self, status: UpdateStatus) -> None:
        """
        函数名: _on_finished
        参数:
            status (UpdateStatus): 更新结果对象。
        返回值: 无
        功能描述: 处理更新完成事件，根据结果更新 UI 和显示结果对话框。
        """

        self.check_btn.setEnabled(True)

        if status.success:
            self.status_label.setText("操作成功")
            self.status_label.setStyleSheet("font-weight: bold; color: green;")
            if status.has_update:
                self.update_btn.setEnabled(True)
        else:
            self.status_label.setText("操作失败")
            self.status_label.setStyleSheet("font-weight: bold; color: red;")

        if status.success and not status.has_update and self.worker_thread and self.worker_thread.action == "update":
            self.update_btn.setEnabled(True)

        if not status.success:
            QMessageBox.critical(self, "更新失败", status.message)
        elif status.success and status.has_update and self.worker_thread and self.worker_thread.action == "update":
            reply = QMessageBox.information(
                self,
                "更新成功",
                f"{status.message}\n\n是否需要重启程序？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.Yes:
                import sys
                import os
                python = sys.executable
                os.execl(python, python, *sys.argv)

    def _append_log(self, message: str) -> None:
        """
        函数名: _append_log
        参数:
            message (str): 日志消息。
        返回值: 无
        功能描述: 追加日志消息到文本区域并自动滚动。
        """

        self.log_text.append(f"[{self._timestamp()}] {message}")
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _timestamp(self) -> str:
        """
        函数名: _timestamp
        参数: 无
        返回值:
            str: 当前时间戳字符串 (HH:MM:SS)。
        功能描述: 生成当前时间的格式化字符串。
        """

        from datetime import datetime
        return datetime.now().strftime("%H:%M:%S")
