"""
文件名: toolbar.py
模块名: code_whale.ui.toolbar
作者: Code Whale Team
版本号: 2.0.0
创建日期: 2026-05-17
修改日期: 2026-05-29
功能描述: 顶部工具栏组件，提供模型切换、工作区路径输入、更新和设置入口。
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

from code_whale.config import AVAILABLE_MODELS


class TopToolbar(QWidget):
    """
    类名: TopToolbar
    功能描述: 顶部工具栏，包含模型选择器、工作区路径输入框、更新按钮和设置按钮。
    属性:
        model_changed (Signal[str]): 模型变更信号。
        cwd_entered (Signal[str]): 工作区路径回车确认信号。
        settings_requested (Signal): 用户点击 Settings 时发出。
        update_requested (Signal): 用户点击 Update 时发出。
        model_selector (QComboBox): 模型选择器。
        cwd_line (QLineEdit): 工作区路径输入框。
    """

    model_changed = Signal(str)
    cwd_entered = Signal(str)
    settings_requested = Signal()
    update_requested = Signal()

    def __init__(self, model: str, cwd: str, parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            model (str): 当前模型名。
            cwd (str): 当前工作区路径。
            parent (QWidget | None): 父控件。
        返回值: 无
        功能描述: 构造顶部工具栏。
        """
        super().__init__(parent)
        self.model_selector = QComboBox()
        self.model_selector.addItems(AVAILABLE_MODELS)
        self.model_selector.setCurrentText(model)
        self.model_selector.currentTextChanged.connect(self.model_changed.emit)

        self.cwd_line = QLineEdit(cwd)
        self.cwd_line.returnPressed.connect(self._on_cwd_return)

        update = QPushButton("Update")
        update.clicked.connect(self.update_requested.emit)

        settings = QPushButton("Settings")
        settings.clicked.connect(self.settings_requested.emit)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("Model"))
        layout.addWidget(self.model_selector)
        layout.addWidget(QLabel("Workspace"))
        layout.addWidget(self.cwd_line, 1)
        layout.addWidget(update)
        layout.addWidget(settings)

    def set_model(self, model: str) -> None:
        """
        函数名: set_model
        参数:
            model (str): 要显示的模型名。
        返回值: 无
        功能描述: 同步更新模型选择器显示的当前模型（不发出信号）。
        """
        self.model_selector.blockSignals(True)
        self.model_selector.setCurrentText(model)
        self.model_selector.blockSignals(False)

    def set_cwd(self, cwd: str) -> None:
        """
        函数名: set_cwd
        参数:
            cwd (str): 要显示的工作区路径。
        返回值: 无
        功能描述: 同步更新工作区路径输入框的显示。
        """
        self.cwd_line.setText(cwd)

    def _on_cwd_return(self) -> None:
        """
        函数名: _on_cwd_return
        参数: 无
        返回值: 无
        功能描述: 内部槽函数，当用户在工作区输入框按下回车时发出 cwd_entered 信号。
        """
        self.cwd_entered.emit(self.cwd_line.text().strip())
