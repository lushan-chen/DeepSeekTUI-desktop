"""
文件名: editor_panel.py
模块名: deepseek_tui.ui.editor_panel
作者: DeepSeek TUI Refactor
版本号: 1.0.0
创建日期: 2026-05-17
功能描述: 中央编辑器面板，包含 Editor / Diff / Terminal Output 三个标签页以及
         文件操作按钮（保存、重载、预览改动）。
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class EditorPanel(QWidget):
    """
    类名: EditorPanel
    功能描述: 编辑器面板，集成 Editor/Diff/Terminal Output 三个标签页与文件操作工具栏。
    属性:
        save_requested (Signal): 用户点击 Save 时发出。
        reload_requested (Signal): 用户点击 Reload 时发出。
        preview_change_requested (Signal): 用户点击 Preview Change 时发出。
        editor (QPlainTextEdit): 文本编辑器。
        diff_view (QTextEdit): diff 预览只读视图。
        output (QTextEdit): Terminal 输出只读视图。
        tabs (QTabWidget): 三标签页容器。
        file_label (QLabel): 当前打开文件路径标签。
        current_file (str): 当前打开文件路径。
    """

    save_requested = Signal()
    reload_requested = Signal()
    preview_change_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            parent (QWidget | None): 父控件。
        返回值: 无
        功能描述: 构造编辑器面板。
        """
        super().__init__(parent)
        self.current_file = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.tabs = QTabWidget()
        self.editor = QPlainTextEdit()
        self.editor.setFont(QFont("Consolas", 10))
        self.diff_view = QTextEdit()
        self.diff_view.setReadOnly(True)
        self.diff_view.setFont(QFont("Consolas", 10))
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(QFont("Consolas", 9))
        self.tabs.addTab(self.editor, "Editor")
        self.tabs.addTab(self.diff_view, "Diff")
        self.tabs.addTab(self.output, "Terminal Output")
        layout.addWidget(self.tabs, 1)

        row = QHBoxLayout()
        self.file_label = QLabel("No file open")
        save = QPushButton("Save")
        save.setObjectName("Primary")
        save.clicked.connect(self.save_requested.emit)
        reload_file = QPushButton("Reload")
        reload_file.clicked.connect(self.reload_requested.emit)
        propose = QPushButton("Preview Change")
        propose.clicked.connect(self.preview_change_requested.emit)
        row.addWidget(self.file_label, 1)
        row.addWidget(reload_file)
        row.addWidget(propose)
        row.addWidget(save)
        layout.addLayout(row)

    def open_file(self, path: str, content: str) -> None:
        """
        函数名: open_file
        参数:
            path (str): 工作区相对文件路径。
            content (str): 文件文本内容。
        返回值: 无
        功能描述: 在编辑器中打开文件并切到 Editor 标签页。
        """
        self.current_file = path
        self.file_label.setText(path)
        self.editor.setPlainText(content)
        self.tabs.setCurrentWidget(self.editor)

    def show_diff(self, diff_text: str) -> None:
        """
        函数名: show_diff
        参数:
            diff_text (str): unified diff 文本。
        返回值: 无
        功能描述: 在 Diff 标签页中显示给定 diff 并将其设为当前标签。
        """
        self.diff_view.setPlainText(diff_text or "No pending diff")
        self.tabs.setCurrentWidget(self.diff_view)

    def clear_diff(self) -> None:
        """
        函数名: clear_diff
        参数: 无
        返回值: 无
        功能描述: 清空 diff 视图。
        """
        self.diff_view.clear()

    def append_output(self, text: str) -> None:
        """
        函数名: append_output
        参数:
            text (str): 要追加的终端输出文本。
        返回值: 无
        功能描述: 在 Terminal Output 标签页追加文本并切到该标签。
        """
        self.tabs.setCurrentWidget(self.output)
        self.output.moveCursor(QTextCursor.End)
        self.output.insertPlainText(text + "\n")
        self.output.moveCursor(QTextCursor.End)

    def editor_content(self) -> str:
        """
        函数名: editor_content
        参数: 无
        返回值:
            str: 当前编辑器中的全部文本。
        功能描述: 返回编辑器内容供保存或差异预览使用。
        """
        return self.editor.toPlainText()
