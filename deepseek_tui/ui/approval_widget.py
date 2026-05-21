"""
文件名: approval_widget.py
模块名: deepseek_tui.ui.approval_widget
作者: DeepSeek TUI Refactor
版本号: 1.0.0
创建日期: 2026-05-17
功能描述: 命令审批控件，展示当前等待用户审批的 Shell 命令并提供同意/拒绝按钮。
"""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class CommandApproval(QWidget):
    """
    类名: CommandApproval
    功能描述: 命令审批面板。当 Core 端因白名单策略要求人工确认时，本控件展示命令详情并提供操作按钮。
    属性:
        pending_id (str): 当前待审批命令的 ID，为空表示无待审批命令。
        label (QLabel): 命令详情显示标签。
        approve (QPushButton): "同意"按钮。
        reject (QPushButton): "拒绝"按钮。
    方法:
        set_pending(event): 显示一条新的待审批命令。
        clear(): 清空当前显示并禁用按钮。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            parent (QWidget | None): 父控件。
        返回值: 无
        功能描述: 构造审批面板及其内部控件。
        """
        super().__init__(parent)
        self.pending_id = ""
        self.setObjectName("Panel")
        title = QLabel("Approval")
        title.setObjectName("PanelTitle")
        self.label = QLabel("No command awaiting approval")
        self.label.setWordWrap(True)
        self.approve = QPushButton("Approve")
        self.approve.setObjectName("Primary")
        self.reject = QPushButton("Reject")
        self.reject.setObjectName("Danger")
        self.approve.setEnabled(False)
        self.reject.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.approve)
        row.addWidget(self.reject)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(title)
        layout.addWidget(self.label)
        layout.addLayout(row)

    def set_pending(self, event: dict[str, Any]) -> None:
        """
        函数名: set_pending
        参数:
            event (dict[str, Any]): 来自 Core 的 command_pending 事件字典。
        返回值: 无
        功能描述: 在面板上显示新的待审批命令并启用操作按钮。
        """
        self.pending_id = str(event.get("id", ""))
        self.label.setText(
            f"{event.get('purpose') or 'Command requested'}\n\n"
            f"{event.get('command', '')}\n\n"
            f"cwd: {event.get('cwd', '')}\nreason: {event.get('reason', '')}"
        )
        self.approve.setEnabled(True)
        self.reject.setEnabled(True)

    def clear(self) -> None:
        """
        函数名: clear
        参数: 无
        返回值: 无
        功能描述: 重置审批面板到无待审批命令的初始状态。
        """
        self.pending_id = ""
        self.label.setText("No command awaiting approval")
        self.approve.setEnabled(False)
        self.reject.setEnabled(False)
