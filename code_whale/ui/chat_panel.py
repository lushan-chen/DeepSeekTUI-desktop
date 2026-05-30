"""
文件名: chat_panel.py
模块名: code_whale.ui.chat_panel
作者: Code Whale Refactor
版本号: 1.1.0
创建日期: 2026-05-17
功能描述: 中央面板的对话部分，包含对话显示、输入组合器（Composer）、slash 命令补全、
         发送/停止/新建对话按钮，以及组合器底部状态栏。
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QEvent, Signal
from PySide6.QtGui import QFont, QKeyEvent, QTextCursor
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from code_whale.slash_commands import COMMANDS
from code_whale.theme import get_colors

_MAX_CHAT_LINES = 10_000


def _trim_chat(widget: QTextEdit, max_lines: int = _MAX_CHAT_LINES) -> None:
    """
    函数名: _trim_chat
    参数:
        widget (QTextEdit): 需要裁剪的聊天文本控件。
        max_lines (int): 允许保留的最大行数（block 数），默认 _MAX_CHAT_LINES。
    返回值: 无
    功能描述: 当聊天控件的 block 数超过 max_lines 时，从顶部批量移除多余的行，
              防止长时间对话会话导致内存膨胀。裁剪仅在消息边界处触发，
              避免在流式输出过程中打断正在渲染的内容。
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


class ComposerInput(QPlainTextEdit):
    """
    类名: ComposerInput
    功能描述: 增强版的 QPlainTextEdit，Enter 发送消息，Shift+Enter 换行。
    属性:
        submit_requested (Signal): Enter 按下时发出。
    """
    submit_requested = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """
        函数名: keyPressEvent
        参数:
            event (QKeyEvent): 键盘事件。
        返回值: 无
        功能描述: 拦截 Enter 键发出 submit_requested 信号；Shift+Enter 执行默认换行行为。
        """
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if event.modifiers() & Qt.ShiftModifier:
                super().keyPressEvent(event)
                return
            self.submit_requested.emit()
            return
        super().keyPressEvent(event)


class ChatPanel(QWidget):
    """
    类名: ChatPanel
    功能描述: 聊天面板，封装对话区与输入组合器，对外暴露发送/停止/新建对话/输入变更等信号。
    属性:
        send_requested (Signal[str]): 当用户点击 Send 或按下 Ctrl+Enter 时发出，参数为输入文本。
        stop_requested (Signal): 用户点击 Stop 时发出。
        new_chat_requested (Signal): 用户点击 "新建对话" 时发出。
        chat (QTextEdit): 对话内容显示区。
        input (QPlainTextEdit): 输入框。
        composer_status (QLabel): 组合器底部的状态文本。
        send (QPushButton): 发送按钮。
        stop (QPushButton): 停止按钮。
    """

    send_requested = Signal(str, str)
    stop_requested = Signal()
    new_chat_requested = Signal()
    execute_plan_requested = Signal()
    revise_plan_requested = Signal()
    execute_mode_requested = Signal()

    def __init__(self, model: str, cwd: str, theme: str = "dark", parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            model (str): 当前模型名，用于底部状态栏显示。
            cwd (str): 当前工作区，用于底部状态栏显示。
            theme (str): 主题名，用于决定角色颜色。
            parent (QWidget | None): 父控件。
        返回值: 无
        功能描述: 构造对话面板及其子控件，并接通快捷键 Ctrl+Enter / Ctrl+L。
        """
        super().__init__(parent)
        self._colors = get_colors(theme)
        self._streaming = False
        self._plan_ready = False
        self._busy = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)

        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.setFont(QFont("Consolas", 10))
        outer.addWidget(self.chat, 1)

        composer = QFrame()
        composer.setObjectName("Composer")
        composer_layout = QVBoxLayout(composer)
        composer_layout.setContentsMargins(10, 10, 10, 10)
        composer_layout.setSpacing(6)

        self.slash_list = QListWidget(self)
        self.slash_list.setObjectName("SlashPopup")
        self.slash_list.setMaximumHeight(200)
        self.slash_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.slash_list.hide()
        self.slash_list.installEventFilter(self)
        self.slash_list.itemClicked.connect(self._slash_item_clicked)
        for name, description in COMMANDS.items():
            self.slash_list.addItem(f"/{name}  {description}")

        mode_row = QHBoxLayout()
        mode_label = QLabel("Mode")
        mode_label.setObjectName("MetaTitle")
        self.plan_btn = QPushButton("Plan")
        self.plan_btn.setCheckable(True)
        self.plan_btn.setToolTip("Plan only. The assistant analyzes and waits for confirmation before execution.")
        self.execute_btn = QPushButton("Execute")
        self.execute_btn.setCheckable(True)
        self.execute_btn.setChecked(True)
        self.execute_btn.setToolTip("Execute mode. The assistant may request approved tools and shell commands.")
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_group.addButton(self.plan_btn)
        self.mode_group.addButton(self.execute_btn)
        self.mode_hint = QLabel("Execute mode: Enter sends, Shift+Enter adds a new line.")
        self.mode_hint.setObjectName("StatusLabel")
        self.plan_btn.toggled.connect(self._mode_changed)
        mode_row.addWidget(mode_label)
        mode_row.addWidget(self.plan_btn)
        mode_row.addWidget(self.execute_btn)
        mode_row.addWidget(self.mode_hint, 1)
        composer_layout.addLayout(mode_row)

        self.input = ComposerInput()
        self.input.setPlaceholderText("Ask, or type / for commands. (Enter to send, Shift+Enter for newline)")
        self.input.setFixedHeight(96)
        self.input.textChanged.connect(self._input_changed)
        self.input.submit_requested.connect(self._emit_send)
        composer_layout.addWidget(self.input)

        bottom = QHBoxLayout()
        self.composer_status = QLabel(f"{model} · {cwd}")
        self.revise_plan = QPushButton("Revise Plan")
        self.revise_plan.setEnabled(False)
        self.revise_plan.clicked.connect(self._revise_plan)
        self.execute_plan = QPushButton("Execute Plan")
        self.execute_plan.setObjectName("Primary")
        self.execute_plan.setEnabled(False)
        self.execute_plan.clicked.connect(self.execute_plan_requested.emit)
        self.new_chat = QPushButton("New Chat")
        self.new_chat.clicked.connect(self.new_chat_requested.emit)
        self.stop = QPushButton("Stop")
        self.stop.clicked.connect(self.stop_requested.emit)
        self.stop.setEnabled(False)
        self.send = QPushButton("Send")
        self.send.setObjectName("Primary")
        self.send.clicked.connect(self._emit_send)
        bottom.addWidget(self.composer_status, 1)
        bottom.addWidget(self.revise_plan)
        bottom.addWidget(self.execute_plan)
        bottom.addWidget(self.new_chat)
        bottom.addWidget(self.stop)
        bottom.addWidget(self.send)
        composer_layout.addLayout(bottom)

        outer.addWidget(composer)

    def set_status(self, status_text: str) -> None:
        """
        函数名: set_status
        参数:
            status_text (str): 组合器底部要显示的状态文本。
        返回值: 无
        功能描述: 更新组合器底部的状态标签。
        """
        self.composer_status.setText(status_text)

    def set_busy(self, busy: bool) -> None:
        """
        函数名: set_busy
        参数:
            busy (bool): True 表示正在等待 LLM 响应，禁用发送及 Plan/Execute 相关按钮。
        返回值: 无
        功能描述: 根据是否处于"等待响应中"切换按钮可用状态。busy 时禁用 send/plan_btn/execute_btn/execute_plan/revise_plan，
                  stop 按钮启用；非 busy 时恢复 send/plan_btn/execute_btn 启用。
        """
        self.send.setEnabled(not busy)
        self.stop.setEnabled(busy)
        self.plan_btn.setEnabled(not busy)
        self.execute_btn.setEnabled(not busy)
        self.execute_plan.setEnabled((not busy) and self._plan_ready)
        self.revise_plan.setEnabled((not busy) and self._plan_ready)
        self._busy = busy

    def append_role(self, role: str, text: str, color_key: str) -> None:
        """
        函数名: append_role
        参数:
            role (str): 角色名（You / System / Error 等），将在 [..] 中显示。
            text (str): 消息正文。
            color_key (str): 颜色键，对应 theme.get_colors 返回字典里的键名；
                              若键名不存在则按字符串直接作为颜色值使用（向后兼容）。
        返回值: 无
        功能描述: 在对话区追加一段带角色标签的彩色消息。
        """
        color = self._colors.get(color_key, color_key)
        self._streaming = False
        self.chat.moveCursor(QTextCursor.End)
        self.chat.setTextColor(color)
        self.chat.insertPlainText(f"\n[{role}]\n")
        self.chat.setTextColor(self._colors["role_assistant"])
        self.chat.insertPlainText(text.rstrip() + "\n")
        self.chat.moveCursor(QTextCursor.End)
        _trim_chat(self.chat)

    def begin_stream(self, role: str = "Assistant", color_key: str = "role_assistant") -> None:
        """
        函数名: begin_stream
        参数:
            role (str): 角色名称，默认 "Assistant"。
            color_key (str): 角色颜色键名。
        返回值: 无
        功能描述: 标记流式输出的开始，在聊天区追加角色标签头。若已在流式中则忽略。
        """
        if self._streaming:
            return
        color = self._colors.get(color_key, color_key)
        self.chat.moveCursor(QTextCursor.End)
        self.chat.setTextColor(color)
        self.chat.insertPlainText(f"\n[{role}]\n")
        self.chat.setTextColor(self._colors["role_assistant"])
        self._streaming = True

    def append_assistant_token(self, text: str) -> None:
        """
        函数名: append_assistant_token
        参数:
            text (str): 流式增量 token。
        返回值: 无
        功能描述: 在对话区追加助手的流式增量内容（不带角色标签）。
        """
        if not self._streaming:
            self.begin_stream()
        self.chat.moveCursor(QTextCursor.End)
        self.chat.setTextColor(self._colors["role_assistant"])
        self.chat.insertPlainText(text)
        self.chat.moveCursor(QTextCursor.End)

    def end_stream(self) -> None:
        """
        函数名: end_stream
        参数: 无
        返回值: 无
        功能描述: 结束流式输出，追加换行并复位 streaming 标志。
        """
        if self._streaming:
            self.chat.insertPlainText("\n")
            _trim_chat(self.chat)
        self._streaming = False

    def set_plan_ready(self, ready: bool) -> None:
        """
        函数名: set_plan_ready
        参数:
        ready (bool): True 启用 Execute Plan / Revise Plan 按钮。
        返回值: 无
        功能描述: 根据 Plan 模式是否产生结果，启用或禁用 Execute Plan / Revise Plan 按钮并更新提示文字。
        """
        self._plan_ready = ready
        self.execute_plan.setEnabled(ready and self.send.isEnabled())
        self.revise_plan.setEnabled(ready and self.send.isEnabled())
        if ready:
            self.mode_hint.setText("Plan ready: review it, then Execute Plan or Revise Plan.")
        else:
            self._mode_changed()

    def clear_chat(self) -> None:
        """
        函数名: clear_chat
        参数: 无
        返回值: 无
        功能描述: 清空对话内容显示区。
        """
        self.chat.clear()
        self._streaming = False

    def apply_theme(self, theme: str) -> None:
        """
        函数名: apply_theme
        参数:
            theme (str): 主题名（dark/light/system）。
        返回值: 无
        功能描述: 应用主题颜色到对话面板，后续 append_role 会按新主题着色。
        """
        self._colors = get_colors(theme)

    def _emit_send(self) -> None:
        """
        函数名: _emit_send
        参数: 无
        返回值: 无
        功能描述: 内部槽函数，读取输入框文本，清空后通过 send_requested 信号发出。
        """
        text = self.input.toPlainText().strip()
        if not text:
            return
        self.input.clear()
        self.slash_list.hide()
        self.send_requested.emit(text, self.current_mode())

    def eventFilter(self, obj: object, event: QEvent) -> bool:
        """
        函数名: eventFilter
        参数:
            obj (object): 事件目标对象。
            event (QEvent): 事件对象。
        返回值:
            bool: True 表示事件已处理。
        功能描述: 拦截 slash_list 的键盘事件，实现上下键导航和回车选择。
        """
        if obj is self.slash_list and event.type() == QEvent.KeyPress:
            key = event.key()
            if key == Qt.Key_Escape:
                self.slash_list.hide()
                self.input.setFocus()
                return True
            if key in (Qt.Key_Return, Qt.Key_Enter):
                item = self.slash_list.currentItem()
                if item:
                    self._slash_item_clicked(item)
                return True
            if key == Qt.Key_Up:
                row = self.slash_list.currentRow()
                if row > 0:
                    self.slash_list.setCurrentRow(row - 1)
                return True
            if key == Qt.Key_Down:
                row = self.slash_list.currentRow()
                if row < self.slash_list.count() - 1:
                    self.slash_list.setCurrentRow(row + 1)
                elif row == -1 and self.slash_list.count() > 0:
                    self.slash_list.setCurrentRow(0)
                return True
        return super().eventFilter(obj, event)

    def resizeEvent(self, event: object) -> None:
        """
        函数名: resizeEvent
        参数:
            event (QResizeEvent): 窗口大小变化事件。
        返回值: 无
        功能描述: 窗口大小变化时重新定位 slash 命令浮层。
        """
        super().resizeEvent(event)
        if self.slash_list.isVisible():
            self._position_slash_popup()

    def _position_slash_popup(self) -> None:
        """
        函数名: _position_slash_popup
        参数: 无
        返回值: 无
        功能描述: 将 slash 命令浮层定位在 Composer 上方，向上展开，不挤占对话窗口。
        """
        composer = self.findChild(QFrame, "Composer")
        if composer is None:
            return
        pos = composer.mapTo(self, composer.rect().topLeft())
        list_height = min(200, self.slash_list.sizeHint().height() + 6)
        self.slash_list.setGeometry(
            pos.x() + 10,
            pos.y() - list_height - 2,
            composer.width() - 20,
            list_height,
        )
        self.slash_list.raise_()

    def _filter_commands(self, prefix: str) -> None:
        """
        函数名: _filter_commands
        参数:
            prefix (str): 过滤前缀（不含 /）。
        返回值: 无
        功能描述: 根据用户输入前缀过滤 slash 命令列表内容。
        """
        self.slash_list.clear()
        for name, description in COMMANDS.items():
            if not prefix or name.startswith(prefix):
                self.slash_list.addItem(f"/{name}  {description}")
        if self.slash_list.count() > 0:
            self.slash_list.setCurrentRow(0)

    def _input_changed(self) -> None:
        """
        函数名: _input_changed
        参数: 无
        返回值: 无
        功能描述: 输入内容改变时根据是否处于 slash 命令前缀决定是否显示浮层命令菜单。
        """
        text = self.input.toPlainText().strip()
        if text == "/" or (text.startswith("/") and " " not in text):
            prefix = text[1:]
            self._filter_commands(prefix)
            self._position_slash_popup()
            self.slash_list.show()
            self.slash_list.setFocus()
        else:
            self.slash_list.hide()

    def _slash_item_clicked(self, item: QListWidgetItem) -> None:
        """
        函数名: _slash_item_clicked
        参数:
            item (QListWidgetItem): 被点击的 slash 命令列表项。
        返回值: 无
        功能描述: 将所选命令填入输入框并隐藏补全列表。
        """
        command = item.text().split()[0]
        self.input.setPlainText(command + " ")
        self.input.setFocus()
        self.slash_list.hide()

    def current_mode(self) -> str:
        """
        函数名: current_mode
        返回值:
            str: "plan" 或 "execute"。
        功能描述: 返回当前 Composer 模式（Plan 或 Execute）。
        """
        return "plan" if self.plan_btn.isChecked() else "execute"

    def set_mode(self, mode: str) -> None:
        """
        函数名: set_mode
        参数:
            mode (str): "plan" 或 "execute"。
        返回值: 无
        功能描述: 程序化设置 Composer 模式并更新提示文字。
        """
        previous = self.current_mode()
        if mode == "plan":
            self.plan_btn.setChecked(True)
        else:
            self.execute_btn.setChecked(True)
        if previous == self.current_mode():
            self._mode_changed()

    def _mode_changed(self) -> None:
        """
        函数名: _mode_changed
        参数: 无
        返回值: 无
        功能描述: 当 Plan/Execute 模式切换时更新底部提示文字。
        """
        if self.current_mode() == "plan":
            self.mode_hint.setText("Plan mode: analysis only; execution waits for confirmation.")
        else:
            if self._plan_ready and not self._busy:
                self.mode_hint.setText("Executing approved plan...")
                self.execute_mode_requested.emit()
            else:
                self.mode_hint.setText("Execute mode: Enter sends, Shift+Enter adds a new line.")

    def _revise_plan(self) -> None:
        """
        函数名: _revise_plan
        参数: 无
        返回值: 无
        功能描述: 切换到 Plan 模式并聚焦输入框，发出 revise_plan_requested 信号供外部处理。
        """
        self.set_mode("plan")
        self.input.setFocus()
        self.revise_plan_requested.emit()
