"""
文件名: main_window.py
模块名: code_whale.ui.main_window
作者: Code Whale Team
版本号: 2.0.0
创建日期: 2026-05-17
修改日期: 2026-05-29
功能描述: 桌面应用主窗口，负责组合各 UI 子组件并桥接 Qt 信号 <-> Core 进程事件。
         同时管理 Core 子进程 (QProcess)、配置加载与保存、快捷键、主题切换。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QLabel,
    QMainWindow,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from code_whale.config import AppConfig, load_config, save_config
from code_whale.theme import get_stylesheet
from code_whale.ui.chat_panel import ChatPanel
from code_whale.ui.core_bridge import CoreBridge
from code_whale.ui.project_panel import ProjectPanel
from code_whale.ui.right_panel import RightPanel
from code_whale.ui.settings_dialog import SettingsDialog
from code_whale.ui.toolbar import TopToolbar
from code_whale.ui.update_dialog import UpdateDialog


RUN_APP_COMMAND = "python main.py"


class MainWindow(QMainWindow):
    """
    类名: MainWindow
    功能描述: 桌面应用主窗口，集成项目浏览、对话、编辑器、活动面板，并维护与 Core 子进程的双向通信。
    """

    def __init__(self) -> None:
        """
        函数名: __init__
        参数: 无
        返回值: 无
        功能描述: 初始化主窗口、加载配置、构造 UI、注册快捷键、启动 Core 子进程。
        """
        super().__init__()
        self.setWindowTitle("Code Whale Workbench")
        self.resize(1480, 920)
        self.config: AppConfig = load_config()
        self.current_cwd = ""
        self._workspace_switching = False
        self.pending_patch_id = ""
        self.pending_plan = ""
        self._plan_executing = False
        self._auto_accept_diff = False
        self._auto_accept_command = False
        self.core = CoreBridge(self)
        self.core.event_received.connect(self._handle_event)
        self.core.stderr_received.connect(self._handle_stderr)
        self.core.invalid_stdout_received.connect(self._handle_invalid_stdout)
        self.core.finished.connect(self._core_finished)

        self._setup_ui()
        self._setup_menu()
        self._setup_shortcuts()
        self._start_core()
        self.chat_panel.append_role(
            "System",
            f"Ready. Model: {self.config.model}. Type /help for commands. (Enter to send, Shift+Enter for newline)",
            "role_system",
        )

    def _setup_ui(self) -> None:
        """
        函数名: _setup_ui
        参数: 无
        返回值: 无
        功能描述: 构造主窗口的三栏布局（左: 项目面板, 中: 工具栏+聊天, 右: 右侧面板）并应用主题样式表。
        """
        self.setStyleSheet(get_stylesheet(self.config.theme))

        self.project_panel = ProjectPanel(self.current_cwd, self.config.model)
        self.project_panel.open_folder_clicked.connect(self.browse_cwd)
        self.project_panel.refresh_clicked.connect(self._refresh_files)
        self.project_panel.file_open_requested.connect(
            lambda path: self._send({"type": "read_file", "path": path})
        )

        self.toolbar = TopToolbar(self.config.model, self.current_cwd)
        self.toolbar.model_changed.connect(self._model_changed)
        self.toolbar.cwd_entered.connect(self._cwd_entered)
        self.toolbar.settings_requested.connect(self.open_settings)
        self.toolbar.update_requested.connect(self.open_update_dialog)

        self.chat_panel = ChatPanel(self.config.model, self.current_cwd, self.config.theme)
        self.chat_panel.send_requested.connect(self._on_send)
        self.chat_panel.stop_requested.connect(lambda: self._send({"type": "cancel"}))
        self.chat_panel.new_chat_requested.connect(self._on_new_chat)
        self.chat_panel.execute_plan_requested.connect(self._execute_pending_plan)
        self.chat_panel.execute_mode_requested.connect(self._execute_pending_plan)
        self.chat_panel.revise_plan_requested.connect(lambda: self.right_panel.add_step("Plan revision requested", status="waiting"))

        center = QWidget()
        center.setMinimumWidth(400)
        center_layout = QVBoxLayout(center)
        center_layout.setContentsMargins(12, 12, 12, 12)
        center_layout.setSpacing(10)
        center_layout.addWidget(self.toolbar)
        center_layout.addWidget(self.chat_panel, 1)

        self.right_panel = RightPanel()
        self.right_panel.preview_change_requested.connect(self._preview_editor_change)
        self.right_panel.approve_command_requested.connect(self._send_approval)
        self.right_panel.apply_patch_requested.connect(
            lambda: self._send({"type": "apply_patch", "id": self.pending_patch_id})
        )
        self.right_panel.discard_patch_requested.connect(
            lambda: self._send({"type": "discard_patch"})
        )
        self.right_panel.run_app_requested.connect(self._run_app)
        self.right_panel.auto_accept_toggled.connect(self._on_auto_accept_diff_toggled)
        self.right_panel.auto_accept_command_toggled.connect(self._on_auto_accept_command_toggled)

        # 从配置加载自动同意命令状态
        self._auto_accept_command = self.config.auto_accept_command
        if self.config.auto_accept_command:
            self.right_panel.activity_tab.auto_accept_command_cb.setChecked(True)

        root = QSplitter(Qt.Horizontal)
        root.addWidget(self.project_panel)
        root.addWidget(center)
        root.addWidget(self.right_panel)
        root.setSizes([296, 592, 592])
        root.setStretchFactor(0, 0)
        root.setStretchFactor(1, 1)
        root.setStretchFactor(2, 0)
        root.setCollapsible(0, False)
        root.setCollapsible(1, False)
        root.setCollapsible(2, False)
        self._root_splitter = root
        self.setCentralWidget(root)

        # 状态栏永久标签
        self._status_model = QLabel(f"Model: {self.config.model}")
        self._status_model.setObjectName("StatusLabel")
        self._status_conn = QLabel("Core: starting")
        self._status_conn.setObjectName("StatusLabel")
        self._status_cwd = QLabel(f"CWD: {self.current_cwd}")
        self._status_cwd.setObjectName("StatusLabel")
        self._status_tokens = QLabel("Tokens: 0")
        self._status_tokens.setObjectName("StatusLabel")
        self.statusBar().addPermanentWidget(self._status_model)
        self.statusBar().addPermanentWidget(self._status_conn)
        self.statusBar().addPermanentWidget(self._status_cwd)
        self.statusBar().addPermanentWidget(self._status_tokens)
        self.statusBar().showMessage("Starting core...")

    def _setup_menu(self) -> None:
        """
        函数名: _setup_menu
        参数: 无
        返回值: 无
        功能描述: 构造主菜单栏（File 菜单与 View 菜单）。
        """
        file_menu = self.menuBar().addMenu("File")
        for label, callback, shortcut in (
            ("Open Folder", self.browse_cwd, "Ctrl+O"),
            ("New Chat", self._on_new_chat, "Ctrl+N"),
            ("Settings", self.open_settings, "Ctrl+,"),
            ("Quit", self.close, "Ctrl+Q"),
        ):
            action = QAction(label, self)
            if shortcut:
                action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(callback)
            file_menu.addAction(action)

        view_menu = self.menuBar().addMenu("View")
        for label, theme in (("Dark Theme", "dark"), ("Light Theme", "light")):
            action = QAction(label, self)
            action.triggered.connect(lambda _checked=False, t=theme: self._apply_theme(t))
            view_menu.addAction(action)

        clear_action = QAction("Clear Chat", self)
        clear_action.setShortcut(QKeySequence("Ctrl+L"))
        clear_action.triggered.connect(self._on_new_chat)
        view_menu.addAction(clear_action)

    def _setup_shortcuts(self) -> None:
        """
        函数名: _setup_shortcuts
        参数: 无
        返回值: 无
        功能描述: 注册全局快捷键 Ctrl+L 清屏（菜单已绑定但额外加一个全局兜底）。
        """
        sc = QShortcut(QKeySequence("Ctrl+L"), self)
        sc.activated.connect(self._on_new_chat)

    def _apply_theme(self, theme: str) -> None:
        """
        函数名: _apply_theme
        参数:
            theme (str): 主题名 "dark" 或 "light"。
        返回值: 无
        功能描述: 切换并保存主题，刷新样式表与聊天面板的颜色映射。
        """
        self.config.theme = theme
        self.setStyleSheet(get_stylesheet(theme))
        self.chat_panel.apply_theme(theme)
        save_config(self.config)
        self.right_panel.append(f"theme: {theme}")

    def _start_core(self) -> None:
        """
        函数名: _start_core
        参数: 无
        返回值: 无
        功能描述: 启动 Core 管道子进程并发送当前运行时配置。
        """
        program = sys.executable
        if getattr(sys, "frozen", False):
            args = ["--core"]
        else:
            args = [str(Path(__file__).resolve().parents[2] / "main.py"), "--core"]
        if not self.core.start(program, args):
            self.chat_panel.append_role("System", "Failed to start core process.", "role_error")
            self._status_conn.setText("Core: failed")
            return
        self._status_conn.setText("Core: running")
        self._send({"type": "set_config", **self._runtime_config_payload()})
        if self.current_cwd:
            self._send({"type": "set_cwd", "cwd": self.current_cwd})

    def _runtime_config_payload(self) -> dict[str, Any]:
        """
        函数名: _runtime_config_payload
        参数: 无
        返回值:
            dict[str, Any]: 同步给 Core 的运行时配置字典。
        功能描述: 将当前 AppConfig 序列化为 Core 可接受的字段集。
        """
        return {
            "api_key": self.config.api_key,
            "base_url": self.config.base_url,
            "model": self.config.model,
            "command_policy": self.config.command_policy,
            "provider": self.config.provider,
            "config_source": self.config.config_source,
            "terminal_config_path": self.config.terminal_config_path,
            "terminal_settings_path": self.config.terminal_settings_path,
            "locale": self.config.locale,
            "theme": self.config.theme,
            "sidebar_width_percent": self.config.sidebar_width_percent,
            "show_tool_details": self.config.show_tool_details,
        }

    def _on_send(self, text: str, mode: str = "execute") -> None:
        """
        函数名: _on_send
        参数:
            text (str): 用户从 chat_panel 提交的原始文本。
        返回值: 无
        功能描述: 区分 slash 命令与普通对话，转发给 Core。
        """
        if text.startswith("/"):
            self._send({"type": "slash_command", "text": text})
            return
        if mode == "plan":
            self.pending_plan = ""
            self.chat_panel.set_plan_ready(False)
            self.chat_panel.append_role("You", text, "role_user")
            self.chat_panel.set_busy(True)
            self.right_panel.add_step("Plan requested", text, "running")
            self._send({"type": "plan", "message": text})
            return
        self.chat_panel.append_role("You", text, "role_user")
        self.chat_panel.set_busy(True)
        self.chat_panel.set_plan_ready(False)
        self.right_panel.add_step("User request sent", text, "running")
        self._send({"type": "chat", "message": text})

    def _on_new_chat(self) -> None:
        """
        函数名: _on_new_chat
        参数: 无
        返回值: 无
        功能描述: 通过 /clear slash 命令重置 Core 端的对话历史，由 Core 的 clear 事件触发清空。
        """
        self._send({"type": "slash_command", "text": "/clear"})
        self.right_panel.append("chat cleared")
        self.pending_plan = ""
        self._plan_executing = False
        self.chat_panel.set_plan_ready(False)
        self.right_panel.clear_steps()
        self.right_panel.set_patch_enabled(False)
        self._status_tokens.setText("Tokens: 0")

    def _refresh_files(self) -> None:
        self.project_panel.set_loading()
        self._send({"type": "list_files"})

    def browse_cwd(self) -> None:
        """
        函数名: browse_cwd
        参数: 无
        返回值: 无
        功能描述: 弹出目录选择对话框，将所选路径同步到工作区输入框并触发切换。
        """
        selected = QFileDialog.getExistingDirectory(self, "Open project folder", self.toolbar.cwd_line.text())
        if selected:
            self.toolbar.set_cwd(selected)
            self._cwd_entered(selected)

    def open_settings(self) -> None:
        """
        函数名: open_settings
        参数: 无
        返回值: 无
        功能描述: 打开设置对话框，保存用户修改并同步给 Core；根据主题字段变化即时刷新样式。
        """
        dialog = SettingsDialog(self.config, self)
        if dialog.exec() != QDialog.Accepted:
            return
        new_config = dialog.to_config(self.config)
        theme_changed = new_config.theme != self.config.theme
        self.config = new_config
        save_config(self.config)
        self.toolbar.set_model(self.config.model)
        self._send({"type": "set_config", **self._runtime_config_payload()})
        if theme_changed:
            self._apply_theme(new_config.theme)
        self.right_panel.append("settings saved")

    def open_update_dialog(self) -> None:
        """
        函数名: open_update_dialog
        参数: 无
        返回值: 无
        功能描述: 打开更新对话框，用户可在此检查更新和执行更新操作。
        """
        dialog = UpdateDialog(self)
        dialog.exec()

    def _send(self, payload: dict[str, Any]) -> None:
        """
        函数名: _send
        参数:
            payload (dict[str, Any]): 要发送给 Core 的事件字典。
        返回值: 无
        功能描述: 将事件序列化为 JSONL 一行写入 Core 进程的 stdin。
        """
        if not self.core.send(payload):
            self.chat_panel.append_role("System", "Core process is not running.", "role_error")

    def _handle_stderr(self, line: str) -> None:
        self.chat_panel.append_role("System", line, "role_error")

    def _handle_invalid_stdout(self, line: str) -> None:
        self.chat_panel.append_role("System", line, "role_error")

    def _handle_event(self, event: dict[str, Any]) -> None:
        """
        函数名: _handle_event
        参数:
            event (dict[str, Any]): Core 返回的事件字典。
        返回值: 无
        功能描述: 分派事件到对应的 UI 更新方法。
        """
        event_type = str(event.get("type", ""))
        if event_type == "status":
            self._refresh_status(str(event.get("message", "")), event)
        elif event_type == "files":
            self.current_cwd = str(event.get("root", self.current_cwd))
            self._workspace_switching = False
            self.toolbar.set_cwd(self.current_cwd)
            self.project_panel.populate(self.current_cwd, list(event.get("files", [])))
            self._refresh_status("Files loaded")
            self.right_panel.add_step("Files indexed", f"{len(event.get('files', []))} items from {self.current_cwd}", "done")
        elif event_type == "file_content":
            path = str(event.get("path", ""))
            self.right_panel.open_file(path, str(event.get("content", "")))
            self.right_panel.append(f"opened: {path}")
            self.right_panel.add_step("File opened", path, "done")
        elif event_type == "file_saved":
            self.right_panel.append(f"saved: {event.get('path', '')}")
            self.right_panel.add_step("File saved", str(event.get("path", "")), "done")
        elif event_type == "search_results":
            self._show_search_results(event)
            self.right_panel.add_step("Search completed", f"{event.get('query', '')}: {len(event.get('results', []))} result(s)", "done")
        elif event_type == "slash_help":
            self.chat_panel.append_role("Commands", str(event.get("commands", "")), "role_search")
        elif event_type == "clear":
            self.chat_panel.clear_chat()
            self.right_panel.clear_steps()
            self.chat_panel.set_plan_ready(False)
        elif event_type == "edit_requested":
            self.chat_panel.append_role(
                "System",
                "Open a file, edit it in the Editor, then click Preview Change.",
                "role_system",
            )
        elif event_type == "token":
            self.chat_panel.begin_stream("Assistant")
            self.chat_panel.append_assistant_token(str(event.get("text", "")))
        elif event_type == "message_done":
            self.chat_panel.end_stream()
            self.chat_panel.set_busy(False)
            self._refresh_status("Ready")
            if str(event.get("mode", "")) == "execute":
                if self._plan_executing:
                    self._plan_executing = False
                    self.right_panel.add_step("Plan execution completed", status="done", update_last="running")
                else:
                    self.right_panel.add_step("Assistant response completed", status="done", update_last="running")
        elif event_type == "command_pending":
            command_id = str(event.get("id", ""))
            command = str(event.get("command", ""))
            self.right_panel.append(f"approval: {command}")
            self.right_panel.add_step("Command requires approval", f"{command}\nReason: {event.get('reason', '')}", "waiting")
            if self._auto_accept_command:
                self.right_panel.append(f"auto-approving command: {command}")
                self.right_panel.add_step("Auto-approving command", command, "running")
                self._send({"type": "approve_command", "id": command_id, "approved": True})
            else:
                self.right_panel.approval.set_pending(event)
                self.right_panel.show_activity()
                self.chat_panel.append_role(
                    "System",
                    "Command approval required. Review it in the Activity panel to continue.",
                    "role_system",
                )
                self.chat_panel.end_stream()
                self.chat_panel.set_busy(False)
                self._refresh_status("Waiting for approval")
        elif event_type == "command_start":
            self.right_panel.show_terminal()
            self.right_panel.append_output(f"$ {event.get('command', '')}")
            self.right_panel.add_step("Command started", str(event.get("command", "")), "running")
        elif event_type == "command_output":
            prefix = "err" if event.get("stream") == "stderr" else "out"
            self.right_panel.append_output(f"[{prefix}] {event.get('text', '')}")
        elif event_type == "command_done":
            self.right_panel.append_output(f"[exit {event.get('returncode', '')}]")
            self.right_panel.approval.clear()
            self.right_panel.add_step("Command finished", f"exit {event.get('returncode', '')}", "done", update_last="running")
        elif event_type == "patch_preview":
            self.pending_patch_id = str(event.get("id", ""))
            instruction = str(event.get("instruction", ""))
            if self._auto_accept_diff and self.pending_patch_id:
                self.right_panel.append(f"auto-accept diff: {self.pending_patch_id}")
                self.right_panel.set_patch_enabled(False)
                self.right_panel.add_step("Auto-accepting diff", instruction, "running")
                self._send({"type": "apply_patch", "id": self.pending_patch_id})
            else:
                self.right_panel.show_diff(str(event.get("diff", "")))
                self.right_panel.append(f"diff preview: {self.pending_patch_id or 'none'}")
                self.right_panel.set_patch_enabled(True)
                self.right_panel.add_step("Patch preview ready", instruction, "waiting")
        elif event_type == "patch_applied":
            self.pending_patch_id = ""
            self.right_panel.set_patch_enabled(False)
            self.right_panel.clear_diff()
            self.right_panel.append(
                f"patch applied: {', '.join(event.get('files', []))}"
            )
            self.right_panel.add_step("Patch applied", ", ".join(event.get("files", [])), "done")
        elif event_type == "patch_discarded":
            self.pending_patch_id = ""
            self.right_panel.clear_diff()
            self.right_panel.set_patch_enabled(False)
            self.right_panel.append("patch discarded")
            self.right_panel.add_step("Patch discarded", status="done")
        elif event_type == "plan_start":
            self.right_panel.append("plan mode activated")
            self.right_panel.add_step("Plan mode started", str(event.get("instruction", "")), "running")
        elif event_type == "theme_change_requested":
            theme = str(event.get("theme", ""))
            if theme in ("dark", "light"):
                self._apply_theme(theme)
        elif event_type == "plan_ready":
            self.pending_plan = str(event.get("content", ""))
            self.chat_panel.set_busy(False)
            self.chat_panel.set_plan_ready(True)
            self.right_panel.show_activity()
            self.right_panel.add_step("Plan ready — waiting for user confirmation", status="waiting")
        elif event_type == "token_usage":
            self._handle_token_usage(event)
        elif event_type == "tool_result":
            self.right_panel.add_step(
                f"Tool completed: {event.get('name', '')}",
                f"{event.get('summary', '')}\n{event.get('content', '')}",
                "waiting" if event.get("needs_approval") else "done",
            )
        elif event_type == "tool_error":
            self.chat_panel.set_busy(False)
            self.chat_panel.end_stream()
            self.right_panel.add_step(
                f"Tool failed: {event.get('name', '')}",
                f"{event.get('summary', '')}\n{event.get('content', '')}",
                "error",
            )
        elif event_type == "error":
            if self._workspace_switching:
                self._workspace_switching = False
            self.chat_panel.set_busy(False)
            self.chat_panel.end_stream()
            self.chat_panel.append_role("Error", str(event.get("message", "")), "role_error")
            self.right_panel.append(f"error: {event.get('message', '')}")
            self.right_panel.add_step("Error", str(event.get("message", "")), "error", update_last="running")
        else:
            self.right_panel.append(json.dumps(event, ensure_ascii=False))

    def _run_app(self) -> None:
        """
        函数名: _run_app
        参数: 无
        返回值: 无
        功能描述: 通过 Core 子进程执行 python main.py 运行当前项目，
                 并在活动面板中记录状态。
        """
        self.right_panel.show_terminal()
        if self._workspace_switching:
            self.right_panel.add_step(
                "Run App blocked",
                "Wait until the new project files finish loading.",
                "error",
            )
            return
        if not self.current_cwd:
            self.right_panel.add_step("Run App blocked", "Open a project folder first.", "error")
            return
        self.right_panel.add_step("Running application...", f"{RUN_APP_COMMAND}\ncwd: {self.current_cwd}", "running")
        self._send({
            "type": "run_command",
            "command": RUN_APP_COMMAND,
            "purpose": "Run App",
        })

    def _on_auto_accept_diff_toggled(self, enabled: bool) -> None:
        self._auto_accept_diff = enabled
        self.right_panel.append(f"auto accept diff: {'on' if enabled else 'off'}")
        self.right_panel.add_step(
            "Auto Accept Diff changed",
            "Diff previews will be applied automatically." if enabled else "Diff previews require manual Apply Diff.",
            "info",
        )

    def _on_auto_accept_command_toggled(self, enabled: bool) -> None:
        """
        函数名: _on_auto_accept_command_toggled
        参数:
            enabled (bool): 是否启用自动同意命令。
        返回值: 无
        功能描述: 处理自动同意命令复选框的状态切换。
        """
        self._auto_accept_command = enabled
        self.right_panel.append(f"auto accept command: {'on' if enabled else 'off'}")
        self.right_panel.add_step(
            "Auto Accept Command changed",
            "Commands will be approved and executed automatically." if enabled else "Commands require manual approval.",
            "info",
        )

    def _preview_editor_change(self) -> None:
        """
        函数名: _preview_editor_change
        参数: 无
        返回值: 无
        功能描述: 将编辑器中当前内容提交给 Core 生成 diff 预览。
        """
        if not self.right_panel.current_file:
            self.right_panel.append("open a file before previewing changes")
            return
        self._send({
            "type": "propose_patch",
            "path": self.right_panel.current_file,
            "content": self.right_panel.editor_content(),
            "instruction": "Editor preview change",
        })

    def _show_search_results(self, event: dict[str, Any]) -> None:
        """
        函数名: _show_search_results
        参数:
            event (dict[str, Any]): Core 返回的 search_results 事件。
        返回值: 无
        功能描述: 将搜索结果格式化后追加到聊天面板。
        """
        results = list(event.get("results", []))
        query = str(event.get("query", ""))
        self.chat_panel.append_role("Search", f"{query}: {len(results)} match(es). Details are in Activity.", "role_search")
        detail_lines = [f"{result.get('path')}:{result.get('line')}: {result.get('text')}" for result in results]
        self.right_panel.add_step("Search result details", "\n".join(detail_lines) or "No matches", "done")

    def _execute_pending_plan(self) -> None:
        if not self.pending_plan:
            self.right_panel.add_step("No plan to execute", status="error")
            return
        self._plan_executing = True
        self.right_panel.add_step("Plan execution started", "The approved plan is now being executed.", "running", update_last="waiting")
        self.chat_panel.set_plan_ready(False)
        self.chat_panel.set_mode("execute")
        self.chat_panel.append_role("You", "Execute the approved plan.", "role_user")
        self.chat_panel.set_busy(True)
        self._send({"type": "execute_plan"})
        self.pending_plan = ""

    def _send_approval(self, approved: bool) -> None:
        """
        函数名: _send_approval
        参数:
            approved (bool): True 表示同意执行，False 表示拒绝。
        返回值: 无
        功能描述: 将审批结果发送给 Core 并更新活动日志。
        """
        pending = self.right_panel.approval.pending_id
        if not pending:
            return
        self._send({"type": "approve_command", "id": pending, "approved": approved})
        self.right_panel.append(("approved" if approved else "rejected") + f": {pending}")
        if not approved:
            self.right_panel.approval.clear()

    def _cwd_entered(self, cwd: str) -> None:
        """
        函数名: _cwd_entered
        参数:
            cwd (str): 用户输入的工作区路径。
        返回值: 无
        功能描述: 通知 Core 切换工作区。
        """
        if cwd:
            candidate = Path(cwd).expanduser().resolve()
            if not candidate.exists() or not candidate.is_dir():
                self.toolbar.set_cwd(self.current_cwd)
                self.right_panel.add_step("Workspace switch failed", f"Directory does not exist: {candidate}", "error")
                self._refresh_status("Workspace switch failed")
                return
            self._begin_workspace_switch(cwd)
            self._send({"type": "set_cwd", "cwd": cwd})

    def _begin_workspace_switch(self, cwd: str) -> None:
        """
        函数名: _begin_workspace_switch
        参数:
            cwd (str): 用户选择或输入的新工作区路径。
        返回值: 无
        功能描述: 在 Core 确认前先同步 GUI 的当前工作区，并清除所有旧项目上下文，避免旧文件、旧 diff、
                  旧审批命令或 Run App 操作继续绑定到上一个项目。
        """
        resolved = str(Path(cwd).expanduser().resolve())
        if resolved == self.current_cwd and not self._workspace_switching:
            return

        self.current_cwd = resolved
        self._workspace_switching = True
        self.pending_patch_id = ""
        self.pending_plan = ""
        self._plan_executing = False

        self.toolbar.set_cwd(resolved)
        self.project_panel.set_loading()
        self.right_panel.reset_workspace_context(resolved)
        self.chat_panel.end_stream()
        self.chat_panel.set_busy(False)
        self.chat_panel.set_plan_ready(False)
        self.chat_panel.set_status(f"{self.config.model} · {resolved}")
        self.chat_panel.append_role("System", f"Workspace switched to: {resolved}", "role_system")
        self._status_tokens.setText("Tokens: 0")
        self._refresh_status("Switching workspace...")

    def _model_changed(self, model: str) -> None:
        """
        函数名: _model_changed
        参数:
            model (str): 用户选择的模型名。
        返回值: 无
        功能描述: 同步模型变更到 Core 并刷新状态显示。
        """
        self.config.model = model
        self._send({"type": "set_model", "model": model})
        self._refresh_status("Model changed")

    def _handle_token_usage(self, event: dict[str, Any]) -> None:
        """
        函数名: _handle_token_usage
        参数:
            event (dict[str, Any]): Core 返回的 token_usage 事件字典，包含:
                - model (str): 当前模型名称。
                - round_prompt_tokens (int): 本轮输入 token 数。
                - round_completion_tokens (int): 本轮生成 token 数。
                - round_total_tokens (int): 本轮总 token 数。
                - total_prompt_tokens (int): 会话累计输入 token 数。
                - total_completion_tokens (int): 会话累计生成 token 数。
                - total_tokens (int): 会话累计总 token 数。
                - round_count (int): 已完成的模型调用轮次数。
        返回值: 无
        功能描述: 处理 token_usage 事件，在活动面板记录本轮用量，
                 并在底部状态栏更新会话累计 token 统计信息。
        """
        model = str(event.get("model", ""))
        round_total = int(event.get("round_total_tokens", 0))
        round_prompt = int(event.get("round_prompt_tokens", 0))
        round_completion = int(event.get("round_completion_tokens", 0))
        session_total = int(event.get("total_tokens", 0))
        round_count = int(event.get("round_count", 0))

        self.right_panel.add_step(
            f"Token usage ({model})",
            f"Round: {round_total} tokens (prompt: {round_prompt}, completion: {round_completion})",
            "done",
        )

        self._status_tokens.setText(
            f"Tokens: {session_total} ({round_count}r)"
        )
        self.statusBar().showMessage(
            f"Tokens: {session_total} total across {round_count} round(s) | "
            f"Last round: {round_total} (in: {round_prompt}, out: {round_completion})"
        )

    def _refresh_status(self, status: str, event: dict[str, Any] | None = None) -> None:
        """
        函数名: _refresh_status
        参数:
            status (str): 要显示的状态文本。
            event (dict[str, Any] | None): 可选的事件字典，从中读取 model。
        返回值: 无
        功能描述: 同步刷新项目面板元信息、组合器状态栏、应用底部状态栏。
        """
        if event:
            if "model" in event:
                self.config.model = str(event["model"])
                self.toolbar.set_model(self.config.model)
        self.project_panel.update_status(self.current_cwd, self.config.model, status)
        self.chat_panel.set_status(f"{self.config.model} · {self.current_cwd}")
        self.statusBar().showMessage(status)
        self._status_model.setText(f"Model: {self.config.model}")
        self._status_cwd.setText(f"CWD: {self.current_cwd}")

    def _core_finished(self, exit_code: int, *_args: object) -> None:
        """
        函数名: _core_finished
        参数:
            exit_code (int): Core 进程的退出码。
            *_args (object): QProcess.finished 信号的其他参数（ignored）。
        返回值: 无
        功能描述: Core 子进程退出时清理 busy 状态、更新状态栏；非正常退出时追加异常提示和恢复指引。
        """
        self.chat_panel.set_busy(False)
        self.chat_panel.send.setEnabled(False)
        self._status_conn.setText("Core: stopped")
        self._refresh_status("Core stopped")

        self.right_panel.add_step("Core process stopped", f"Exit code: {exit_code}", "error", update_last="running")

        if exit_code != 0:
            self.chat_panel.append_role(
                "System",
                (
                    f"Core process stopped unexpectedly (exit code: {exit_code}).\n"
                    "To recover:\n"
                    "1. Check the terminal output for error details.\n"
                    "2. Ensure your API key and model settings are correct.\n"
                    "3. Restart the application to reconnect."
                ),
                "role_error",
            )
        self.chat_panel.set_plan_ready(False)

    def closeEvent(self, event: QCloseEvent) -> None:
        """
        函数名: closeEvent
        参数:
            event (QCloseEvent): Qt 关闭事件。
        返回值: 无
        功能描述: 关闭窗口前优雅终止 Core 子进程。
        """
        self.core.stop()
        event.accept()




def run_app() -> int:
    """
    函数名: run_app
    参数: 无
    返回值:
        int: Qt 应用退出码。
    功能描述: 创建 QApplication 与 MainWindow，进入 Qt 事件循环。
    """
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()
