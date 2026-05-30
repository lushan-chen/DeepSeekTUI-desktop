"""
文件名: right_panel.py
模块名: code_whale.ui.right_panel
作者: Code Whale Refactor
版本号: 1.2.0
创建日期: 2026-05-17
修改日期: 2026-05-31
功能描述: 右侧工作台面板，包含编辑器、差异对比、终端和活动标签页。
         v1.1 增强了 ActivityTab：修复 add_step 更新时子节点残留问题，
         添加状态颜色指示、时间戳、步骤计数器和展开/折叠功能。
         v1.2 新增摘要刷新接口：ActivityTab 顶部添加摘要展示区域，
         RightPanel 暴露 set_summary / refresh_summary 方法及
         summary_refresh_requested 信号。
         v1.3 为 step_tree 添加横向滚动支持，当列内容超出视口宽度时
         自动显示水平滚动条。
"""

from __future__ import annotations

import html as _html
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTabWidget,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from code_whale.ui.approval_widget import CommandApproval

_MAX_TERMINAL_LINES = 10_000
_MAX_ACTIVITY_LINES = 5_000


def _trim_text_edit(widget: QTextEdit, max_lines: int) -> None:
    """
    函数名: _trim_text_edit
    参数:
        widget (QTextEdit): 需要裁剪的文本控件。
        max_lines (int): 允许保留的最大行数（block 数）。
    返回值: 无
    功能描述: 当 QTextEdit 的 block 数超过 max_lines 时，从顶部批量移除多余的行，
              防止长时间运行的会话导致内存膨胀。使用 beginEditBlock/endEditBlock
              保证裁剪在撤销栈中作为单次操作记录。
    """
    doc = widget.document()
    excess = doc.blockCount() - max_lines
    if excess <= 0:
        return
    cursor = QTextCursor(doc)
    cursor.beginEditBlock()
    cursor.movePosition(QTextCursor.Start)
    for _ in range(excess):
        cursor.movePosition(QTextCursor.Down, QTextCursor.KeepAnchor)
    cursor.removeSelectedText()
    cursor.deleteChar()
    cursor.endEditBlock()


class EditorTab(QWidget):
    preview_change_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.current_file = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        toolbar = QHBoxLayout()
        self.file_label = QLabel("No file open")
        toolbar.addWidget(self.file_label, 1)

        preview_btn = QPushButton("Preview Change")
        preview_btn.setObjectName("Primary")
        preview_btn.setToolTip("Create a diff preview before anything is written")
        preview_btn.clicked.connect(self.preview_change_requested.emit)
        toolbar.addWidget(preview_btn)
        layout.addLayout(toolbar)

        self.editor = QPlainTextEdit()
        self.editor.setFont(QFont("Consolas", 10))
        layout.addWidget(self.editor, 1)

    def open_file(self, path: str, content: str) -> None:
        self.current_file = path
        self.file_label.setText(path)
        self.editor.setPlainText(content)

    def clear(self) -> None:
        self.current_file = ""
        self.file_label.setText("No file open")
        self.editor.clear()

    def content(self) -> str:
        return self.editor.toPlainText()


class DiffTab(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.diff_view = QTextEdit()
        self.diff_view.setReadOnly(True)
        self.diff_view.setFont(QFont("Consolas", 10))
        layout.addWidget(self.diff_view, 1)

    def show_diff(self, diff_text: str) -> None:
        if diff_text:
            self.diff_view.setPlainText(diff_text)
        else:
            self.diff_view.setPlainText("No pending diff")

    def clear(self) -> None:
        self.diff_view.clear()


class TerminalTab(QTextEdit):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Consolas", 9))

    def append_output(self, text: str) -> None:
        """
        函数名: append_output
        参数:
            text (str): 要追加到终端输出区的文本。
        返回值: 无
        功能描述: 在终端输出末尾追加文本并自动滚动到底部。
                  当总行数超过 _MAX_TERMINAL_LINES (10000) 时，
                  自动裁剪顶部多余行以防止内存膨胀。
        """
        self.moveCursor(QTextCursor.End)
        self.insertPlainText(text + "\n")
        self.moveCursor(QTextCursor.End)
        _trim_text_edit(self, _MAX_TERMINAL_LINES)


class ActivityTab(QWidget):
    """
    类名: ActivityTab
    功能描述: 活动标签页，集中展示操作步骤树、命令审批面板和活动日志。
             v1.1 增加了状态颜色指示、时间戳、步骤计数和展开/折叠功能。
             v1.2 新增摘要展示区域和摘要刷新接口。
    属性:
        summary_label (QTextEdit): 摘要展示文本区。
        run_app_btn (QPushButton): 运行应用按钮。
        apply_diff_btn (QPushButton): 应用差异按钮。
        discard_diff_btn (QPushButton): 丢弃差异按钮。
        auto_accept_cb (QCheckBox): 自动接受差异复选框。
        auto_accept_command_cb (QCheckBox): 自动接受命令复选框。
        approval (CommandApproval): 命令审批控件。
        activity_log (QTextEdit): 活动日志文本区。
        step_tree (QTreeWidget): 步骤树控件。
        step_count_label (QLabel): 步骤计数标签。
    方法:
        set_patch_enabled(enabled): 启用/禁用差异操作按钮。
        append(text): 追加活动日志文本。
        add_step(title, detail, status, update_last): 添加或更新步骤。
        clear_steps(): 清空所有步骤。
        auto_accept_enabled(): 查询自动接受差异状态。
        auto_accept_command_enabled(): 查询自动接受命令状态。
        set_summary(text): 设置摘要文本，为空时隐藏摘要区域。
        refresh_summary(text): 刷新摘要文本并发出信号。
    信号:
        approve_command_requested(bool): 命令审批信号。
        apply_patch_requested: 应用补丁信号。
        discard_patch_requested: 丢弃补丁信号。
        run_app_requested: 运行应用信号。
        auto_accept_toggled(bool): 自动接受差异切换信号。
        auto_accept_command_toggled(bool): 自动接受命令切换信号。
        summary_refresh_requested(str): 摘要刷新信号，参数为新的摘要文本。
    """

    approve_command_requested = Signal(bool)
    apply_patch_requested = Signal()
    discard_patch_requested = Signal()
    run_app_requested = Signal()
    auto_accept_toggled = Signal(bool)
    auto_accept_command_toggled = Signal(bool)
    summary_refresh_requested = Signal(str)

    _STATUS_COLORS: dict[str, str] = {
        "done": "#4ec9b0",
        "running": "#569cd6",
        "error": "#f48771",
        "waiting": "#dcdcaa",
        "info": "#8fb3c9",
    }

    _STATUS_ICONS: dict[str, str] = {
        "done": "\u2713",
        "running": "\u25b6",
        "error": "\u2717",
        "waiting": "\u25cb",
        "info": "\u2139",
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            parent (QWidget | None): 父控件。
        返回值: 无
        功能描述: 构造 ActivityTab 及其内部控件布局。
        """
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        self.summary_label = QTextEdit()
        self.summary_label.setReadOnly(True)
        self.summary_label.setMaximumHeight(60)
        self.summary_label.setFont(QFont("Consolas", 9))
        self.summary_label.setPlaceholderText("No summary available")
        self.summary_label.hide()
        layout.addWidget(self.summary_label)

        action_bar = QHBoxLayout()
        self.run_app_btn = QPushButton("Run App")
        self.run_app_btn.setObjectName("Primary")
        self.run_app_btn.setToolTip("Run the current project (python main.py)")
        self.run_app_btn.clicked.connect(self.run_app_requested.emit)
        action_bar.addWidget(self.run_app_btn)

        self.apply_diff_btn = QPushButton("Apply Diff")
        self.apply_diff_btn.setObjectName("Primary")
        self.apply_diff_btn.setToolTip("Apply pending patch")
        self.apply_diff_btn.setEnabled(False)
        self.apply_diff_btn.clicked.connect(self.apply_patch_requested.emit)
        action_bar.addWidget(self.apply_diff_btn)

        self.discard_diff_btn = QPushButton("Discard")
        self.discard_diff_btn.setToolTip("Discard pending patch")
        self.discard_diff_btn.setEnabled(False)
        self.discard_diff_btn.clicked.connect(self.discard_patch_requested.emit)
        action_bar.addWidget(self.discard_diff_btn)

        self.auto_accept_cb = QCheckBox("Auto Accept Diff")
        self.auto_accept_cb.setToolTip("Automatically apply diff previews without stopping for manual review")
        self.auto_accept_cb.toggled.connect(self.auto_accept_toggled.emit)
        action_bar.addWidget(self.auto_accept_cb)

        self.auto_accept_command_cb = QCheckBox("Auto Accept Command")
        self.auto_accept_command_cb.setToolTip("Automatically approve and execute commands without manual review")
        self.auto_accept_command_cb.toggled.connect(self.auto_accept_command_toggled.emit)
        action_bar.addWidget(self.auto_accept_command_cb)

        action_bar.addStretch(1)
        layout.addLayout(action_bar)

        self.approval = CommandApproval()
        self.approval.approve.clicked.connect(lambda: self.approve_command_requested.emit(True))
        self.approval.reject.clicked.connect(lambda: self.approve_command_requested.emit(False))
        layout.addWidget(self.approval)

        self.activity_log = QTextEdit()
        self.activity_log.setReadOnly(True)
        self.activity_log.setFont(QFont("Consolas", 9))
        self.activity_log.setMaximumHeight(80)

        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(self.activity_log)

        tree_container = QWidget()
        tree_layout = QVBoxLayout(tree_container)
        tree_layout.setContentsMargins(0, 0, 0, 0)
        tree_layout.setSpacing(4)

        tree_toolbar = QHBoxLayout()
        self.step_count_label = QLabel("0 steps")
        self.step_count_label.setObjectName("MetaTitle")
        tree_toolbar.addWidget(self.step_count_label, 1)

        self.expand_all_btn = QPushButton("Expand All")
        self.expand_all_btn.setToolTip("Expand all step details")
        tree_toolbar.addWidget(self.expand_all_btn)

        self.collapse_all_btn = QPushButton("Collapse All")
        self.collapse_all_btn.setToolTip("Collapse all step details")
        tree_toolbar.addWidget(self.collapse_all_btn)

        tree_layout.addLayout(tree_toolbar)

        self.step_tree = QTreeWidget()
        self.step_tree.setHeaderLabels(["Step", "Status", "Time"])
        self.step_tree.setColumnWidth(0, 320)
        self.step_tree.setColumnWidth(1, 80)
        self.step_tree.setMinimumWidth(0)
        self.step_tree.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.step_tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.step_tree.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.step_tree.header().setStretchLastSection(False)
        self.step_tree.header().setMinimumSectionSize(60)
        tree_layout.addWidget(self.step_tree, 1)

        splitter.addWidget(tree_container)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)

        self.expand_all_btn.clicked.connect(self.step_tree.expandAll)
        self.collapse_all_btn.clicked.connect(self.step_tree.collapseAll)

    def set_patch_enabled(self, enabled: bool) -> None:
        """
        函数名: set_patch_enabled
        参数:
            enabled (bool): 是否启用差异操作按钮。
        返回值: 无
        功能描述: 同时启用或禁用 Apply Diff 和 Discard 按钮。
        """
        self.apply_diff_btn.setEnabled(enabled)
        self.discard_diff_btn.setEnabled(enabled)

    def append(self, text: str) -> None:
        """
        函数名: append
        参数:
            text (str): 要追加到活动日志的文本。
        返回值: 无
        功能描述: 在活动日志末尾追加文本并自动滚动到底部。
                  当总行数超过 _MAX_ACTIVITY_LINES (5000) 时，
                  自动裁剪顶部多余行以防止内存膨胀。
        """
        self.activity_log.moveCursor(QTextCursor.End)
        self.activity_log.insertPlainText(text + "\n")
        self.activity_log.moveCursor(QTextCursor.End)
        _trim_text_edit(self.activity_log, _MAX_ACTIVITY_LINES)

    def add_step(self, title: str, detail: str = "", status: str = "info", update_last: str = "") -> None:
        """
        函数名: add_step
        参数:
            title (str): 步骤标题。
            detail (str): 步骤详情，作为子节点显示。默认为空。
            status (str): 状态标识（done/running/error/waiting/info）。默认为 "info"。
            update_last (str): 若非空，从底部向上查找原始状态等于该值的最近步骤并就地更新，
                               而非新建步骤。
        返回值: 无
        功能描述: 在步骤树中添加新步骤或更新已有步骤。每个步骤带有时间戳和状态颜色指示。
                  更新时正确替换子节点（detail）并刷新状态颜色。
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        if update_last:
            count = self.step_tree.topLevelItemCount()
            for i in range(count - 1, -1, -1):
                item = self.step_tree.topLevelItem(i)
                if item is not None and item.data(0, Qt.UserRole) == update_last:
                    while item.childCount() > 0:
                        item.removeChild(item.child(0))
                    item.setText(0, title)
                    item.setData(0, Qt.UserRole, status)
                    self._apply_step_style(item, status)
                    item.setText(2, timestamp)
                    if detail:
                        item.addChild(QTreeWidgetItem([detail, "", ""]))
                    self.step_tree.scrollToItem(item)
                    self._update_step_count()
                    return

        item = QTreeWidgetItem([title, self._format_status(status), timestamp])
        item.setData(0, Qt.UserRole, status)
        self._apply_step_style(item, status)
        if detail:
            item.addChild(QTreeWidgetItem([detail, "", ""]))
        self.step_tree.addTopLevelItem(item)
        self.step_tree.scrollToItem(item)
        self._update_step_count()

    def _format_status(self, status: str) -> str:
        """
        函数名: _format_status
        参数:
            status (str): 状态标识。
        返回值:
            str: 带图标前缀的格式化状态文本。
        功能描述: 将原始状态标识转换为带 Unicode 图标的显示文本。
        """
        icon = self._STATUS_ICONS.get(status, "")
        return f"{icon} {status}" if icon else status

    def _apply_step_style(self, item: QTreeWidgetItem, status: str) -> None:
        """
        函数名: _apply_step_style
        参数:
            item (QTreeWidgetItem): 目标树节点。
            status (str): 状态标识。
        返回值: 无
        功能描述: 根据状态为树节点设置前景色和格式化状态文本。
        """
        color = self._STATUS_COLORS.get(status, "")
        display = self._format_status(status)
        item.setText(1, display)
        if color:
            qcolor = QColor(color)
            for col in range(item.columnCount()):
                item.setForeground(col, qcolor)

    def _update_step_count(self) -> None:
        """
        函数名: _update_step_count
        参数: 无
        返回值: 无
        功能描述: 刷新步骤计数标签，显示当前顶层步骤总数。
        """
        count = self.step_tree.topLevelItemCount()
        self.step_count_label.setText(f"{count} step{'s' if count != 1 else ''}")

    def clear_steps(self) -> None:
        """
        函数名: clear_steps
        参数: 无
        返回值: 无
        功能描述: 清空步骤树并重置步骤计数。
        """
        self.step_tree.clear()
        self._update_step_count()

    def auto_accept_enabled(self) -> bool:
        """
        函数名: auto_accept_enabled
        参数: 无
        返回值:
            bool: 是否启用了自动接受差异。
        功能描述: 查询自动接受差异复选框的当前状态。
        """
        return self.auto_accept_cb.isChecked()

    def auto_accept_command_enabled(self) -> bool:
        """
        函数名: auto_accept_command_enabled
        参数: 无
        返回值:
            bool: 是否启用了自动接受命令。
        功能描述: 查询自动接受命令复选框的当前状态。
        """
        return self.auto_accept_command_cb.isChecked()

    def set_summary(self, text: str) -> None:
        """
        函数名: set_summary
        参数:
            text (str): 要设置的摘要文本。
        返回值: 无
        功能描述: 设置摘要区域的文本内容。若 text 非空则显示摘要控件，
                  否则隐藏摘要控件。
        """
        if text:
            self.summary_label.setPlainText(text)
            self.summary_label.show()
        else:
            self.summary_label.clear()
            self.summary_label.hide()

    def refresh_summary(self, text: str) -> None:
        """
        函数名: refresh_summary
        参数:
            text (str): 新的摘要文本。
        返回值: 无
        功能描述: 刷新摘要区域并同步发出 summary_refresh_requested 信号，
                  通知外部监听者摘要已更新。
        """
        self.set_summary(text)
        self.summary_refresh_requested.emit(text)


class RightPanel(QWidget):
    """
    类名: RightPanel
    功能描述: 右侧工作台面板，包含编辑器、差异对比、终端和活动标签页。
             v1.2 新增摘要刷新接口（set_summary / refresh_summary），
             允许外部设置和刷新 ActivityTab 中的摘要信息。
    属性:
        tabs (QTabWidget): 标签页容器。
        editor_tab (EditorTab): 编辑器标签页。
        diff_tab (DiffTab): 差异对比标签页。
        terminal_tab (TerminalTab): 终端输出标签页。
        activity_tab (ActivityTab): 活动标签页。
    方法:
        open_file(path, content): 打开文件。
        show_activity(): 切换到活动标签页。
        show_terminal(): 切换到终端标签页。
        show_diff(diff_text): 显示差异。
        clear_diff(): 清空差异。
        reset_workspace_context(cwd): 重置工作区上下文。
        append_output(text): 追加终端输出。
        editor_content(): 获取编辑器内容。
        set_patch_enabled(enabled): 启用/禁用差异操作按钮。
        auto_accept_enabled(): 查询自动接受差异状态。
        auto_accept_command_enabled(): 查询自动接受命令状态。
        append(text): 追加活动日志。
        add_step(title, detail, status, update_last): 添加步骤。
        clear_steps(): 清空步骤。
        set_summary(text): 设置摘要文本。
        refresh_summary(text): 刷新摘要文本并发出信号。
    信号:
        preview_change_requested: 预览变更信号。
        approve_command_requested(bool): 命令审批信号。
        apply_patch_requested: 应用补丁信号。
        discard_patch_requested: 丢弃补丁信号。
        run_app_requested: 运行应用信号。
        auto_accept_toggled(bool): 自动接受差异切换信号。
        auto_accept_command_toggled(bool): 自动接受命令切换信号。
        summary_refresh_requested(str): 摘要刷新信号，参数为新的摘要文本。
    """

    preview_change_requested = Signal()
    approve_command_requested = Signal(bool)
    apply_patch_requested = Signal()
    discard_patch_requested = Signal()
    run_app_requested = Signal()
    auto_accept_toggled = Signal(bool)
    auto_accept_command_toggled = Signal(bool)
    summary_refresh_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Activity")
        self.setFixedWidth(592)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.tabs = QTabWidget()
        root_layout.addWidget(self.tabs, 1)

        self.editor_tab = EditorTab()
        self.diff_tab = DiffTab()
        self.terminal_tab = TerminalTab()
        self.activity_tab = ActivityTab()

        self.editor_tab.preview_change_requested.connect(self.preview_change_requested.emit)
        self.activity_tab.approve_command_requested.connect(self.approve_command_requested.emit)
        self.activity_tab.apply_patch_requested.connect(self.apply_patch_requested.emit)
        self.activity_tab.discard_patch_requested.connect(self.discard_patch_requested.emit)
        self.activity_tab.run_app_requested.connect(self.run_app_requested.emit)
        self.activity_tab.auto_accept_toggled.connect(self.auto_accept_toggled.emit)
        self.activity_tab.auto_accept_command_toggled.connect(self.auto_accept_command_toggled.emit)
        self.activity_tab.summary_refresh_requested.connect(self.summary_refresh_requested.emit)

        self.tabs.addTab(self.editor_tab, "Editor")
        self.tabs.addTab(self.diff_tab, "Diff")
        self.tabs.addTab(self.terminal_tab, "Terminal Output")
        self.tabs.addTab(self.activity_tab, "Activity")
        self.show_activity()

    def sizeHint(self):
        """
        函数名: sizeHint
        参数: 无
        返回值:
            QSize: 固定宽度 740、高度 0 的尺寸提示。
        功能描述: 返回面板的首选尺寸。水平方向设为 Fixed 策略后，
                  布局系统通过此方法确定面板宽度（740 ≈ 3/6 × 1480），
                  高度设为 0 交由布局自动决定。
        """
        from PySide6.QtCore import QSize
        return QSize(592, 0)

    @property
    def current_file(self) -> str:
        return self.editor_tab.current_file

    @property
    def approval(self) -> CommandApproval:
        return self.activity_tab.approval

    @property
    def step_tree(self) -> QTreeWidget:
        return self.activity_tab.step_tree

    def open_file(self, path: str, content: str) -> None:
        self.editor_tab.open_file(path, content)
        self.tabs.setCurrentWidget(self.editor_tab)

    def show_activity(self) -> None:
        self.tabs.setCurrentWidget(self.activity_tab)

    def show_terminal(self) -> None:
        self.tabs.setCurrentWidget(self.terminal_tab)

    def show_diff(self, diff_text: str) -> None:
        self.diff_tab.show_diff(diff_text)
        self.tabs.setCurrentWidget(self.diff_tab)

    def clear_diff(self) -> None:
        self.diff_tab.clear()
        self.set_patch_enabled(False)

    def reset_workspace_context(self, cwd: str) -> None:
        """
        函数名: reset_workspace_context
        参数:
            cwd (str): 新的工作区路径。
        返回值: 无
        功能描述: 重置工作区上下文，清空编辑器、差异、终端、步骤、摘要和活动日志，
                  并切换到活动标签页。
        """
        self.editor_tab.clear()
        self.diff_tab.clear()
        self.terminal_tab.clear()
        self.activity_tab.approval.clear()
        self.activity_tab.set_patch_enabled(False)
        self.activity_tab.clear_steps()
        self.activity_tab.set_summary("")
        self.activity_tab.activity_log.clear()
        self.activity_tab.append(f"workspace switched: {cwd}")
        self.show_activity()

    def append_output(self, text: str) -> None:
        self.terminal_tab.append_output(text)

    def editor_content(self) -> str:
        return self.editor_tab.content()

    def set_patch_enabled(self, enabled: bool) -> None:
        self.activity_tab.set_patch_enabled(enabled)

    def auto_accept_enabled(self) -> bool:
        return self.activity_tab.auto_accept_enabled()

    def auto_accept_command_enabled(self) -> bool:
        return self.activity_tab.auto_accept_command_enabled()

    def append(self, text: str) -> None:
        self.activity_tab.append(text)

    def add_step(self, title: str, detail: str = "", status: str = "info", update_last: str = "") -> None:
        self.activity_tab.add_step(title, detail, status, update_last)

    def clear_steps(self) -> None:
        """
        函数名: clear_steps
        参数: 无
        返回值: 无
        功能描述: 清空步骤树并重置步骤计数，代理到 ActivityTab.clear_steps。
        """
        self.activity_tab.clear_steps()

    def set_summary(self, text: str) -> None:
        """
        函数名: set_summary
        参数:
            text (str): 要设置的摘要文本。为空时隐藏摘要区域。
        返回值: 无
        功能描述: 设置 ActivityTab 摘要区域的文本内容，代理到 ActivityTab.set_summary。
        """
        self.activity_tab.set_summary(text)

    def refresh_summary(self, text: str) -> None:
        """
        函数名: refresh_summary
        参数:
            text (str): 新的摘要文本。
        返回值: 无
        功能描述: 刷新 ActivityTab 的摘要区域并发出 summary_refresh_requested 信号，
                  代理到 ActivityTab.refresh_summary。
        """
        self.activity_tab.refresh_summary(text)


def _render_diff_html(diff_text: str) -> str:
    lines = diff_text.split("\n")
    parts: list[str] = [
        '<pre style="font-family: Consolas, monospace; font-size: 10pt; margin: 0; line-height: 1.4;">'
    ]
    for line in lines:
        escaped = _html.escape(line)
        if line.startswith("--- ") or line.startswith("+++ "):
            style = "color: #c586c0; font-weight: bold; background-color: rgba(197, 134, 192, 0.08);"
        elif line.startswith("@@ "):
            style = "color: #569cd6; font-weight: bold;"
        elif line.startswith("+"):
            style = "background-color: rgba(0, 255, 0, 0.18); color: #4ec9b0;"
        elif line.startswith("-"):
            style = "background-color: rgba(255, 0, 0, 0.18); color: #f48771;"
        else:
            style = "color: #d4d4d4;"
        parts.append(f'<span style="{style} display: block; padding: 1px 0;">{escaped}</span>\n')
    parts.append("</pre>")
    return "".join(parts)
