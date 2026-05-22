"""
Right-side workbench panel.

The container owns the tabs only; focused tab classes hold editor, diff,
terminal, and activity behavior.
"""

from __future__ import annotations

import html as _html

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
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
        self.moveCursor(QTextCursor.End)
        self.insertPlainText(text + "\n")
        self.moveCursor(QTextCursor.End)


class ActivityTab(QWidget):
    approve_command_requested = Signal(bool)
    apply_patch_requested = Signal()
    discard_patch_requested = Signal()
    run_app_requested = Signal()
    auto_accept_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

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

        action_bar.addStretch(1)
        layout.addLayout(action_bar)

        self.approval = CommandApproval()
        self.approval.approve.clicked.connect(lambda: self.approve_command_requested.emit(True))
        self.approval.reject.clicked.connect(lambda: self.approve_command_requested.emit(False))
        layout.addWidget(self.approval)

        self.activity_log = QTextEdit()
        self.activity_log.setReadOnly(True)
        self.activity_log.setFont(QFont("Consolas", 9))
        self.activity_log.setMaximumHeight(60)
        layout.addWidget(self.activity_log)

        self.step_tree = QTreeWidget()
        self.step_tree.setHeaderLabels(["Step", "Status"])
        self.step_tree.setColumnWidth(0, 360)
        layout.addWidget(self.step_tree, 1)

    def set_patch_enabled(self, enabled: bool) -> None:
        self.apply_diff_btn.setEnabled(enabled)
        self.discard_diff_btn.setEnabled(enabled)

    def append(self, text: str) -> None:
        self.activity_log.moveCursor(QTextCursor.End)
        self.activity_log.insertPlainText(text + "\n")
        self.activity_log.moveCursor(QTextCursor.End)

    def add_step(self, title: str, detail: str = "", status: str = "info", update_last: str = "") -> None:
        if update_last:
            count = self.step_tree.topLevelItemCount()
            for i in range(count - 1, -1, -1):
                item = self.step_tree.topLevelItem(i)
                if item is not None and item.text(1) == update_last:
                    item.setText(0, title)
                    item.setText(1, status)
                    self.step_tree.scrollToItem(item)
                    return

        item = QTreeWidgetItem([title, status])
        if detail:
            item.addChild(QTreeWidgetItem([detail, ""]))
        self.step_tree.addTopLevelItem(item)
        self.step_tree.scrollToItem(item)

    def clear_steps(self) -> None:
        self.step_tree.clear()

    def auto_accept_enabled(self) -> bool:
        return self.auto_accept_cb.isChecked()


class RightPanel(QWidget):
    preview_change_requested = Signal()
    approve_command_requested = Signal(bool)
    apply_patch_requested = Signal()
    discard_patch_requested = Signal()
    run_app_requested = Signal()
    auto_accept_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Activity")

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

        self.tabs.addTab(self.editor_tab, "Editor")
        self.tabs.addTab(self.diff_tab, "Diff")
        self.tabs.addTab(self.terminal_tab, "Terminal Output")
        self.tabs.addTab(self.activity_tab, "Activity")
        self.show_activity()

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
        self.editor_tab.clear()
        self.diff_tab.clear()
        self.terminal_tab.clear()
        self.activity_tab.approval.clear()
        self.activity_tab.set_patch_enabled(False)
        self.activity_tab.clear_steps()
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

    def append(self, text: str) -> None:
        self.activity_tab.append(text)

    def add_step(self, title: str, detail: str = "", status: str = "info", update_last: str = "") -> None:
        self.activity_tab.add_step(title, detail, status, update_last)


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
