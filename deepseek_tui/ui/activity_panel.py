"""
文件名: activity_panel.py
模块名: deepseek_tui.ui.activity_panel
作者: DeepSeek TUI Refactor
版本号: 1.0.0
创建日期: 2026-05-17
功能描述: 右侧活动面板，包含命令审批控件、补丁审批按钮（Apply/Discard）以及活动日志。
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from deepseek_tui.ui.approval_widget import CommandApproval


class ActivityPanel(QWidget):
    """
    类名: ActivityPanel
    功能描述: 活动面板，整合命令审批、补丁审批操作与活动日志。
    属性:
        approve_command_requested (Signal[bool]): 命令审批结果信号（True=approve）。
        apply_patch_requested (Signal): 用户点击 Apply Diff 时发出。
        discard_patch_requested (Signal): 用户点击 Discard 时发出。
        approval (CommandApproval): 内嵌的命令审批控件。
        activity_log (QTextEdit): 活动日志显示区。
    """

    approve_command_requested = Signal(bool)
    apply_patch_requested = Signal()
    discard_patch_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            parent (QWidget | None): 父控件。
        返回值: 无
        功能描述: 构造活动面板，组装审批、补丁按钮、日志区。
        """
        super().__init__(parent)
        self.setObjectName("Activity")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        title = QLabel("Activity")
        title.setObjectName("PanelTitle")
        layout.addWidget(title)

        self.approval = CommandApproval()
        self.approval.approve.clicked.connect(lambda: self.approve_command_requested.emit(True))
        self.approval.reject.clicked.connect(lambda: self.approve_command_requested.emit(False))
        layout.addWidget(self.approval)

        patch_row = QHBoxLayout()
        apply_patch = QPushButton("Apply Diff")
        apply_patch.setObjectName("Primary")
        apply_patch.clicked.connect(self.apply_patch_requested.emit)
        discard_patch = QPushButton("Discard")
        discard_patch.clicked.connect(self.discard_patch_requested.emit)
        patch_row.addWidget(apply_patch)
        patch_row.addWidget(discard_patch)
        layout.addLayout(patch_row)

        self.activity_log = QTextEdit()
        self.activity_log.setReadOnly(True)
        self.activity_log.setFont(QFont("Consolas", 9))
        layout.addWidget(self.activity_log, 1)

    def append(self, text: str) -> None:
        """
        函数名: append
        参数:
            text (str): 要追加到活动日志的一行文本。
        返回值: 无
        功能描述: 在活动日志末尾追加一行文本并滚动到底部。
        """
        self.activity_log.moveCursor(QTextCursor.End)
        self.activity_log.insertPlainText(text + "\n")
        self.activity_log.moveCursor(QTextCursor.End)
