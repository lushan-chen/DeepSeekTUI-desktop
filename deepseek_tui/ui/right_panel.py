"""
文件名: right_panel.py
模块名: deepseek_tui.ui.right_panel
作者: DeepSeek TUI Refactor
版本号: 1.0.0
创建日期: 2026-05-17
功能描述: 右侧多标签容器面板，包含 Editor、Diff、Terminal Output、Activity 四个标签页，
         集成文件编辑、Diff 预览、终端输出、命令审批与活动日志功能。
"""

from __future__ import annotations

import html as _html

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from deepseek_tui.ui.approval_widget import CommandApproval


class RightPanel(QWidget):
    """
    类名: RightPanel
    功能描述: 右侧多标签容器，集成编辑器、Diff 预览、终端输出和活动面板四大功能区。
    属性:
        save_requested (Signal): 用户点击 Save 时发出。
        reload_requested (Signal): 用户点击 Reload 时发出。
        preview_change_requested (Signal): 用户点击 Preview Change 时发出。
        approve_command_requested (Signal[bool]): 命令审批结果信号（True=approve, False=reject）。
        apply_patch_requested (Signal): 用户点击 Apply Diff 时发出。
        discard_patch_requested (Signal): 用户点击 Discard 时发出。
        tabs (QTabWidget): 四标签页容器。
        editor (QPlainTextEdit): Editor 标签页的文本编辑器。
        diff_view (QTextEdit): Diff 标签页的只读预览视图。
        output (QTextEdit): Terminal Output 标签页的只读输出视图。
        approval (CommandApproval): Activity 标签页内的命令审批控件。
        apply_btn (QPushButton): Apply Diff 按钮（默认禁用）。
        discard_btn (QPushButton): Discard 按钮（默认禁用）。
        activity_log (QTextEdit): Activity 标签页的活动日志。
        file_label (QLabel): 当前打开文件路径标签。
        current_file (str): 当前打开文件的路径。
    方法:
        open_file(path, content): 打开文件到 Editor 标签页。
        show_diff(diff_text): 显示 diff 到 Diff 标签页。
        clear_diff(): 清空 diff 视图。
        append_output(text): 追加终端输出。
        editor_content() -> str: 获取编辑器内容。
        set_patch_enabled(enabled): 启用/禁用 Apply 和 Discard 按钮。
        append(text): 追加活动日志。
    """

    save_requested = Signal()
    reload_requested = Signal()
    preview_change_requested = Signal()
    approve_command_requested = Signal(bool)
    apply_patch_requested = Signal()
    discard_patch_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            parent (QWidget | None): 父控件。
        返回值: 无
        功能描述: 构造右侧面板，创建四个标签页并组装所有子控件与信号连接。
        """
        super().__init__(parent)
        self.setObjectName("Activity")
        self.current_file = ""

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.tabs = QTabWidget()
        root_layout.addWidget(self.tabs, 1)

        self._build_editor_tab()
        self._build_diff_tab()
        self._build_output_tab()
        self._build_activity_tab()

    def _build_editor_tab(self) -> None:
        """
        函数名: _build_editor_tab
        参数: 无
        返回值: 无
        功能描述: 构建 Editor 标签页，包含文件路径标签、操作按钮和文本编辑器。
        """
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        toolbar = QHBoxLayout()
        self.file_label = QLabel("No file open")
        toolbar.addWidget(self.file_label, 1)

        save_btn = QPushButton("Save")
        save_btn.setObjectName("Primary")
        save_btn.clicked.connect(self.save_requested.emit)
        toolbar.addWidget(save_btn)

        reload_btn = QPushButton("Reload")
        reload_btn.clicked.connect(self.reload_requested.emit)
        toolbar.addWidget(reload_btn)

        preview_btn = QPushButton("Preview Change")
        preview_btn.clicked.connect(self.preview_change_requested.emit)
        toolbar.addWidget(preview_btn)

        layout.addLayout(toolbar)

        self.editor = QPlainTextEdit()
        self.editor.setFont(QFont("Consolas", 10))
        layout.addWidget(self.editor, 1)

        self.tabs.addTab(page, "Editor")

    def _build_diff_tab(self) -> None:
        """
        函数名: _build_diff_tab
        参数: 无
        返回值: 无
        功能描述: 构建 Diff 标签页，包含只读的 diff 预览视图。
        """
        self.diff_view = QTextEdit()
        self.diff_view.setReadOnly(True)
        self.diff_view.setFont(QFont("Consolas", 10))
        self.tabs.addTab(self.diff_view, "Diff")

    def _build_output_tab(self) -> None:
        """
        函数名: _build_output_tab
        参数: 无
        返回值: 无
        功能描述: 构建 Terminal Output 标签页，包含只读的终端输出视图。
        """
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(QFont("Consolas", 9))
        self.tabs.addTab(self.output, "Terminal Output")

    def _build_activity_tab(self) -> None:
        """
        函数名: _build_activity_tab
        参数: 无
        返回值: 无
        功能描述: 构建 Activity 标签页，包含命令审批控件、Apply/Discard 按钮和活动日志。
        """
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        self.approval = CommandApproval()
        self.approval.approve.clicked.connect(
            lambda: self.approve_command_requested.emit(True)
        )
        self.approval.reject.clicked.connect(
            lambda: self.approve_command_requested.emit(False)
        )
        layout.addWidget(self.approval)

        patch_row = QHBoxLayout()
        self.apply_btn = QPushButton("Apply Diff")
        self.apply_btn.setObjectName("Primary")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self.apply_patch_requested.emit)
        patch_row.addWidget(self.apply_btn)

        self.discard_btn = QPushButton("Discard")
        self.discard_btn.setEnabled(False)
        self.discard_btn.clicked.connect(self.discard_patch_requested.emit)
        patch_row.addWidget(self.discard_btn)

        layout.addLayout(patch_row)

        self.activity_log = QTextEdit()
        self.activity_log.setReadOnly(True)
        self.activity_log.setFont(QFont("Consolas", 9))
        self.activity_log.setMaximumHeight(120)
        layout.addWidget(self.activity_log)

        self.step_tree = QTreeWidget()
        self.step_tree.setHeaderLabels(["Step", "Status"])
        self.step_tree.setColumnWidth(0, 360)
        layout.addWidget(self.step_tree, 1)

        self._activity_tab = page
        self.tabs.addTab(self._activity_tab, "Activity")

    def open_file(self, path: str, content: str) -> None:
        """
        函数名: open_file
        参数:
            path (str): 工作区相对文件路径。
            content (str): 文件文本内容。
        返回值: 无
        功能描述: 在编辑器中打开指定文件并切换到 Editor 标签页。
        """
        self.current_file = path
        self.file_label.setText(path)
        self.editor.setPlainText(content)
        self.tabs.setCurrentIndex(0)

    def show_activity(self) -> None:
        """
        函数名: show_activity
        参数: 无
        返回值: 无
        功能描述: 将右侧面板切换到 Activity 标签页。
        """
        self.tabs.setCurrentWidget(self._activity_tab)

    def show_terminal(self) -> None:
        """
        函数名: show_terminal
        参数: 无
        返回值: 无
        功能描述: 将右侧面板切换到 Terminal Output 标签页。
        """
        self.tabs.setCurrentWidget(self.output)

    def show_diff(self, diff_text: str) -> None:
        """
        函数名: show_diff
        参数:
            diff_text (str): unified diff 文本。
        返回值: 无
        功能描述: 将 diff 文本渲染为带语法高亮的 HTML 视图并切换到 Diff 标签页。
                 删除行显示为红色背景底纹，新增行显示为绿色背景底纹。
        """
        if not diff_text:
            self.diff_view.setPlainText("No pending diff")
        else:
            self.diff_view.setHtml(_render_diff_html(diff_text))
        self.tabs.setCurrentWidget(self.diff_view)

    def clear_diff(self) -> None:
        """
        函数名: clear_diff
        参数: 无
        返回值: 无
        功能描述: 清空 diff 视图中的所有内容。
        """
        self.diff_view.clear()

    def append_output(self, text: str) -> None:
        """
        函数名: append_output
        参数:
            text (str): 要追加的终端输出文本。
        返回值: 无
        功能描述: 在 Terminal Output 标签页末尾追加文本并切换到该标签。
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
            str: 当前编辑器中的全部文本内容。
        功能描述: 返回编辑器的完整文本，供保存或差异预览使用。
        """
        return self.editor.toPlainText()

    def set_patch_enabled(self, enabled: bool) -> None:
        """
        函数名: set_patch_enabled
        参数:
            enabled (bool): True 启用按钮，False 禁用按钮。
        返回值: 无
        功能描述: 同时启用或禁用 Apply Diff 和 Discard 按钮，通常在收到或清除 patch 时调用。
        """
        self.apply_btn.setEnabled(enabled)
        self.discard_btn.setEnabled(enabled)

    def append(self, text: str) -> None:
        """
        函数名: append
        参数:
            text (str): 要追加到活动日志的文本。
        返回值: 无
        功能描述: 在 Activity 标签页的活动日志末尾追加一行文本并滚动到底部。
        """
        self.activity_log.moveCursor(QTextCursor.End)
        self.activity_log.insertPlainText(text + "\n")
        self.activity_log.moveCursor(QTextCursor.End)

    def add_step(self, title: str, detail: str = "", status: str = "info") -> None:
        """
        函数名: add_step
        参数:
            title (str): 步骤标题。
            detail (str): 步骤详细描述，为空则不添加子项。
            status (str): 步骤状态标识（"info"/"running"/"waiting"/"done"/"error"）。
        返回值: 无
        功能描述: 向步骤树中添加一个顶层步骤项，可选附带子级详情项，自动滚动到新项。
        """
        item = QTreeWidgetItem([title, status])
        if detail:
            detail_item = QTreeWidgetItem([detail, ""])
            item.addChild(detail_item)
        self.step_tree.addTopLevelItem(item)
        self.step_tree.scrollToItem(item)


def _render_diff_html(diff_text: str) -> str:
    """
    函数名: _render_diff_html
    参数:
        diff_text (str): unified diff 格式的文本。
    返回值:
        str: 带语法高亮的 HTML 字符串。
    功能描述: 将 unified diff 文本转换为带有行级背景色高亮的 HTML。
             删除行（- 开头）→ 红色底纹；新增行（+ 开头）→ 绿色底纹；
             hunk 头（@@）→ 蓝色；文件头（---/+++）→ 加粗。
    """
    lines = diff_text.split("\n")
    parts: list[str] = [
        '<pre style="font-family: Consolas, monospace; font-size: 10pt; '
        'margin: 0; line-height: 1.4;">'
    ]
    for line in lines:
        escaped = _html.escape(line)
        if line.startswith("--- ") or line.startswith("+++ "):
            parts.append(
                f'<span style="color: #c586c0; font-weight: bold;'
                f'background-color: rgba(197, 134, 192, 0.08);'
                f'display: block; padding: 1px 0;">{escaped}</span>'
            )
        elif line.startswith("@@ "):
            parts.append(
                f'<span style="color: #569cd6; font-weight: bold;'
                f'display: block; padding: 1px 0;">{escaped}</span>'
            )
        elif line.startswith("+"):
            parts.append(
                f'<span style="background-color: rgba(0, 255, 0, 0.18);'
                f'color: #4ec9b0; display: block; padding: 1px 0;">{escaped}</span>'
            )
        elif line.startswith("-"):
            parts.append(
                f'<span style="background-color: rgba(255, 0, 0, 0.18);'
                f'color: #f48771; display: block; padding: 1px 0;">{escaped}</span>'
            )
        else:
            parts.append(
                f'<span style="color: #d4d4d4; display: block; padding: 1px 0;">'
                f'{escaped}</span>'
            )
    parts.append("</pre>")
    return "".join(parts)
