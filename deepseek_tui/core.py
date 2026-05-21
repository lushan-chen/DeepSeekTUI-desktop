"""
文件名: core.py
模块名: deepseek_tui.core
作者: DeepSeek TUI Team
版本号: 1.2.0
创建日期: 2024
修改日期: 2026-05-17
功能描述: Core 会话引擎，以 JSONL stdin/stdout 管道模式运行，处理 GUI 端发送的所有请求。
         包含对话管理、工具调用执行、命令审批、补丁管理等核心逻辑。
"""

from __future__ import annotations

import json
import sys
import threading
import uuid
from dataclasses import dataclass
from typing import Any

from deepseek_tui.config import AVAILABLE_MODELS, AppConfig, load_config
from deepseek_tui.events import read_request, write_event
from deepseek_tui.llm import PLAN_SYSTEM_PROMPT, SYSTEM_PROMPT, TOOLS, AssistantDone, DeepSeekClient, Token
from deepseek_tui.patcher import PatchManager
from deepseek_tui.shell import CommandDecision, PendingCommand, ShellRunner
from deepseek_tui.slash_commands import help_text, parse_slash_command
from deepseek_tui.workspace import Workspace


@dataclass(slots=True)
class ToolExecutionResult:
    """
    类名: ToolExecutionResult
    功能描述: 封装一次工具调用执行结果，包含成功/失败状态、摘要和详细信息。
    属性:
        call_id (str): 工具调用 ID。
        name (str): 工具名称。
        ok (bool): 是否执行成功。
        summary (str): 简短摘要。
        content (str): 详细内容。
        needs_approval (bool): 是否需要用户审批（如 run_shell_command 触发了白名单审批）。
    方法:
        to_message_content(): 将结果序列化为 JSON 消息内容。
    """

    call_id: str
    name: str
    ok: bool
    summary: str
    content: str
    needs_approval: bool = False

    def to_message_content(self) -> str:
        return json.dumps(
            {
                "ok": self.ok,
                "tool": self.name,
                "summary": self.summary,
                "content": self.content,
                "needs_approval": self.needs_approval,
            },
            ensure_ascii=False,
        )


class CoreSession:
    """
    类名: CoreSession
    功能描述: 核心会话管理器。维护 LLM 对话历史、工作区、Shell 执行环境、补丁管理器和 plan 模式状态。
             接收 GUI 端 JSONL 事件，分派处理并写入响应事件。
    属性:
        config (AppConfig): 当前运行时配置。
        shell (ShellRunner): Shell 命令执行器。
        workspace (Workspace): 工作区文件管理。
        patches (PatchManager): 补丁管理器。
        messages (list[dict]): LLM 对话历史。
        cancel_event (threading.Event): 取消信号。
        worker (Thread | None): 后台对话工作线程。
        plan_mode (bool): 是否处于 plan-only 模式。
        _current_system_prompt (str): 当前活跃的系统提示词。
        _current_tools (list): 当前活跃的工具定义列表。
    """

    def __init__(self) -> None:
        self.config = load_config()
        self.shell = ShellRunner()
        self.workspace = Workspace(self.shell.cwd)
        self.patches = PatchManager(self.workspace)
        self.messages: list[dict[str, Any]] = []
        self.cancel_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.plan_mode = False
        self._current_system_prompt = SYSTEM_PROMPT
        self._current_tools: list[dict[str, Any]] = TOOLS

    def handle(self, request: dict[str, Any]) -> None:
        """
        函数名: handle
        参数:
            request (dict[str, Any]): 来自 GUI 的请求事件字典。
        返回值: 无
        功能描述: 根据请求类型分派到对应的处理方法。
        """

        request_type = str(request.get("type", ""))
        if request_type == "chat":
            self._start_chat(str(request.get("message", "")))
        elif request_type == "cancel":
            self.cancel_event.set()
            self._write_status("Cancel requested")
        elif request_type == "set_cwd":
            self._set_cwd(str(request.get("cwd", "")))
        elif request_type == "set_model":
            self.config.model = str(request.get("model", self.config.model))
            self._write_status(f"Model set to {self.config.model}")
        elif request_type == "set_config":
            self._set_config(request)
        elif request_type == "approve_command":
            self._approve_command(str(request.get("id", "")), bool(request.get("approved", False)))
        elif request_type == "list_files":
            self._list_files()
        elif request_type == "read_file":
            self._read_file(str(request.get("path", "")))
        elif request_type == "search_files":
            self._search_files(str(request.get("query", "")))
        elif request_type == "save_file":
            self._save_file(str(request.get("path", "")), str(request.get("content", "")))
        elif request_type == "slash_command":
            self._slash_command(str(request.get("text", "")))
        elif request_type == "propose_patch":
            self._propose_patch(request)
        elif request_type == "apply_patch":
            self._apply_patch(str(request.get("id", "")))
        elif request_type == "discard_patch":
            self._discard_patch()
        elif request_type == "invalid":
            write_event("error", message=f"Invalid request: {request.get('raw', '')}")
        else:
            write_event("error", message=f"Unknown request type: {request_type}")

    def _set_cwd(self, cwd: str) -> None:
        try:
            resolved = self.shell.set_cwd(cwd)
            self.workspace.set_root(resolved)
        except ValueError as exc:
            write_event("error", message=str(exc))
            return
        self._list_files()
        self._write_status(f"Working directory set to {resolved}")

    def _set_config(self, request: dict[str, Any]) -> None:
        self.config = AppConfig(
            api_key=str(request.get("api_key", self.config.api_key)),
            base_url=str(request.get("base_url", self.config.base_url)),
            model=str(request.get("model", self.config.model)),
            command_policy=str(request.get("command_policy", self.config.command_policy)),
            provider=str(request.get("provider", self.config.provider)),
            config_source=str(request.get("config_source", self.config.config_source)),
            terminal_config_path=str(request.get("terminal_config_path", self.config.terminal_config_path)),
            terminal_settings_path=str(request.get("terminal_settings_path", self.config.terminal_settings_path)),
            locale=str(request.get("locale", self.config.locale)),
            theme=str(request.get("theme", self.config.theme)),
            sidebar_width_percent=int(request.get("sidebar_width_percent", self.config.sidebar_width_percent)),
            show_tool_details=bool(request.get("show_tool_details", self.config.show_tool_details)),
        )
        self._write_status("Runtime configuration updated")

    def _list_files(self) -> None:
        files = [
            {"path": item.path, "is_dir": item.is_dir, "size": item.size}
            for item in self.workspace.list_files()
        ]
        write_event("files", root=str(self.workspace.root), files=files)

    def _read_file(self, path: str) -> None:
        try:
            content = self.workspace.read_text(path)
        except ValueError as exc:
            write_event("error", message=str(exc))
            return
        write_event("file_content", path=path, content=content)

    def _save_file(self, path: str, content: str) -> None:
        try:
            self.workspace.write_text(path, content)
        except ValueError as exc:
            write_event("error", message=str(exc))
            return
        write_event("file_saved", path=path)

    def _search_files(self, query: str) -> None:
        write_event("search_results", query=query, results=self.workspace.search(query))

    def _slash_command(self, text: str) -> None:
        parsed = parse_slash_command(text)
        if parsed is None:
            return
        name = parsed.name
        if name in ("", "help"):
            write_event("slash_help", commands=help_text())
        elif name == "files":
            self._list_files()
        elif name == "open":
            if not parsed.args:
                write_event("error", message="Usage: /open <path>")
            else:
                self._read_file(parsed.args)
        elif name == "search":
            self._search_files(parsed.args)
        elif name == "run":
            self._prepare_or_run_command(parsed.args, "/run")
        elif name == "diff":
            patch = self.patches.pending
            write_event(
                "patch_preview",
                id=patch.id if patch else "",
                diff=patch.to_diff() if patch else "",
                instruction=patch.instruction if patch else "",
            )
        elif name == "apply":
            self._apply_patch("")
        elif name == "plan":
            if not parsed.args:
                write_event("error", message="Usage: /plan <instruction>")
            else:
                self.plan_mode = True
                write_event("plan_start", instruction=parsed.args)
                self._start_chat(parsed.args)
        elif name == "discard":
            self._discard_patch()
        elif name == "model":
            model_name = parsed.args.strip()
            if not model_name:
                write_event("error", message="Usage: /model <model_name>")
            elif model_name not in AVAILABLE_MODELS:
                write_event("error", message=f"Unknown model: {model_name}. Available: {', '.join(AVAILABLE_MODELS)}")
            else:
                self.config.model = model_name
                self._write_status(f"Model switched to {model_name}")
        elif name == "theme":
            theme_name = parsed.args.strip()
            if theme_name not in ("dark", "light"):
                write_event("error", message="Usage: /theme <dark|light>")
            else:
                write_event("theme_change_requested", theme=theme_name)
        elif name == "compact":
            try:
                n = int(parsed.tokens[0]) if parsed.tokens else 10
            except ValueError:
                write_event("error", message="Usage: /compact [N]  (N must be a positive integer)")
                return
            if n < 1:
                write_event("error", message="N must be at least 1")
                return
            keep_count = n * 2
            if len(self.messages) > keep_count:
                self.messages = self.messages[-keep_count:]
                self._write_status(f"Chat history compacted, kept last {n} rounds")
            else:
                self._write_status(f"Chat history has {len(self.messages) // 2} rounds, no compaction needed")
        elif name == "clear":
            self.plan_mode = False
            write_event("clear")
        elif name == "status":
            self._write_status("Ready")
        elif name == "edit":
            write_event("edit_requested", instruction=parsed.args)
        else:
            write_event("error", message=f"Unknown slash command: /{name}")

    def _propose_patch(self, request: dict[str, Any]) -> None:
        path = str(request.get("path", ""))
        content = str(request.get("content", ""))
        instruction = str(request.get("instruction", "Manual file edit"))
        try:
            patch = self.patches.propose_replace_file(str(uuid.uuid4()), path, content, instruction)
        except ValueError as exc:
            write_event("error", message=str(exc))
            return
        write_event("patch_preview", id=patch.id, diff=patch.to_diff(), instruction=patch.instruction)

    def _apply_patch(self, patch_id: str) -> None:
        if self.patches.pending is None:
            self._write_status("No pending patch to apply")
            return
        try:
            patch = self.patches.apply(patch_id or None)
        except ValueError as exc:
            write_event("error", message=str(exc))
            return
        write_event("patch_applied", id=patch.id, files=[change.path for change in patch.changes])
        self._list_files()

    def _discard_patch(self) -> None:
        if self.patches.pending is None:
            self._write_status("No pending patch to discard")
            return
        try:
            patch = self.patches.discard()
        except ValueError as exc:
            write_event("error", message=str(exc))
            return
        write_event("patch_discarded", id=patch.id)

    def _start_chat(self, message: str) -> None:
        if not message.strip():
            return
        if self.worker and self.worker.is_alive():
            write_event("error", message="A chat request is already running")
            return

        self.cancel_event.clear()
        self.worker = threading.Thread(target=self._chat_worker, args=(message,), daemon=True)
        self.worker.start()

    def _chat_worker(self, message: str) -> None:
        if not self.config.effective_api_key:
            write_event("error", message="DeepSeek API key is missing. Set it in Settings or DEEPSEEK_API_KEY.")
            return

        self.messages.append({"role": "user", "content": message})
        self._write_status("Thinking...")

        is_plan = self.plan_mode
        system_prompt = PLAN_SYSTEM_PROMPT if is_plan else SYSTEM_PROMPT
        tools_param: list[dict[str, Any]] = [] if is_plan else TOOLS
        self._current_system_prompt = system_prompt
        self._current_tools = tools_param

        try:
            client = DeepSeekClient(self.config)
            while True:
                final = self._run_model_round(client, system_prompt, tools_param)
                if final is None:
                    write_event("message_done", content="", mode="plan" if is_plan else "execute")
                    return

                assistant_message: dict[str, Any] = {"role": "assistant", "content": final.content or ""}
                if final.reasoning_content:
                    assistant_message["reasoning_content"] = final.reasoning_content
                if final.tool_calls:
                    assistant_message["tool_calls"] = final.tool_calls
                self.messages.append(assistant_message)

                if not final.tool_calls:
                    write_event("message_done", content=final.content, mode="plan" if is_plan else "execute")
                    if is_plan:
                        self.plan_mode = False
                        write_event("plan_ready", content=final.content)
                    return

                results = [self._handle_tool_call(tool_call) for tool_call in final.tool_calls]
                for result in results:
                    self.messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": result.call_id,
                            "content": result.to_message_content(),
                        }
                    )
                    event_type = "tool_result" if result.ok else "tool_error"
                    write_event(
                        event_type,
                        id=result.call_id,
                        name=result.name,
                        ok=result.ok,
                        summary=result.summary,
                        content=result.content,
                        needs_approval=result.needs_approval,
                    )

                if any(result.needs_approval for result in results):
                    write_event("message_done", content="", mode="waiting_approval")
                    self._write_status("Waiting for approval")
                    return

            if is_plan:
                self.plan_mode = False

        except Exception as exc:
            write_event("error", message=str(exc))

    def _run_model_round(
        self,
        client: DeepSeekClient,
        system_prompt: str,
        tools_param: list[dict[str, Any]],
    ) -> AssistantDone | None:
        """
        函数名: _run_model_round
        参数:
            client (DeepSeekClient): 已配置的 LLM 客户端。
            system_prompt (str): 当前轮次使用的系统提示词。
            tools_param (list[dict[str, Any]]): 当前轮次使用的工具定义列表。
        返回值:
            AssistantDone | None: 模型完成后的聚合结果，被取消时返回 None。
        功能描述: 执行一轮模型调用，消费流式事件直到 AssistantDone 或被取消。
        """

        final: AssistantDone | None = None
        for event in client.stream_chat(
            self.messages,
            system_prompt=system_prompt,
            tools=tools_param,
        ):
            if self.cancel_event.is_set():
                self._write_status("Cancelled")
                return None
            if isinstance(event, Token):
                write_event("token", text=event.text)
            elif isinstance(event, AssistantDone):
                final = event
        return final

    def _handle_tool_call(self, tool_call: dict[str, Any]) -> ToolExecutionResult:
        """
        函数名: _handle_tool_call
        参数:
            tool_call (dict[str, Any]): LLM 返回的工具调用字典。
        返回值:
            ToolExecutionResult: 工具执行结果对象。
        功能描述: 解析工具调用参数并按工具名分派到对应的 _tool_* 处理方法。
        """

        call_id = str(tool_call.get("id") or str(uuid.uuid4()))
        function = tool_call.get("function") or {}
        name = str(function.get("name") or "")
        try:
            arguments = json.loads(function.get("arguments") or "{}")
        except json.JSONDecodeError as exc:
            return ToolExecutionResult(call_id, name or "unknown", False, f"Invalid tool arguments: {exc}", "")

        if name == "run_shell_command":
            return self._tool_run_shell_command(call_id, arguments)
        elif name == "list_project_files":
            return self._tool_list_project_files(call_id, arguments)
        elif name == "read_project_file":
            return self._tool_read_project_file(call_id, arguments)
        elif name == "search_project_files":
            return self._tool_search_project_files(call_id, arguments)
        elif name == "propose_file_change":
            return self._tool_propose_file_change(call_id, arguments)
        return ToolExecutionResult(call_id, name or "unknown", False, f"Unsupported tool call: {name}", "")

    def _tool_list_project_files(self, call_id: str, arguments: dict[str, Any]) -> ToolExecutionResult:
        """
        函数名: _tool_list_project_files
        参数:
            call_id (str): 工具调用 ID。
            arguments (dict[str, Any]): 工具参数（含 max_items）。
        返回值:
            ToolExecutionResult: 列出文件的结果。
        功能描述: 列出工作区文件和目录，并向 GUI 发送 files 事件。
        """

        try:
            max_items = int(arguments.get("max_items", 500))
        except (TypeError, ValueError):
            max_items = 500
        max_items = max(1, min(max_items, 2000))
        files = [
            {"path": item.path, "is_dir": item.is_dir, "size": item.size}
            for item in self.workspace.list_files(max_items=max_items)
        ]
        write_event("files", root=str(self.workspace.root), files=files)
        summary = f"Listed {len(files)} workspace item(s)"
        return ToolExecutionResult(
            call_id,
            "list_project_files",
            True,
            summary,
            json.dumps({"root": str(self.workspace.root), "files": files}, ensure_ascii=False),
        )

    def _tool_read_project_file(self, call_id: str, arguments: dict[str, Any]) -> ToolExecutionResult:
        """
        函数名: _tool_read_project_file
        参数:
            call_id (str): 工具调用 ID。
            arguments (dict[str, Any]): 工具参数（含 path）。
        返回值:
            ToolExecutionResult: 读取文件的结果。
        功能描述: 读取工作区指定文件内容，并向 GUI 发送 file_content 事件。
        """

        path = str(arguments.get("path", ""))
        try:
            content = self.workspace.read_text(path)
        except ValueError as exc:
            return ToolExecutionResult(call_id, "read_project_file", False, str(exc), "")
        write_event("file_content", path=path, content=content)
        summary = f"Read {path} ({len(content)} characters)"
        return ToolExecutionResult(call_id, "read_project_file", True, summary, content)

    def _tool_search_project_files(self, call_id: str, arguments: dict[str, Any]) -> ToolExecutionResult:
        """
        函数名: _tool_search_project_files
        参数:
            call_id (str): 工具调用 ID。
            arguments (dict[str, Any]): 工具参数（含 query）。
        返回值:
            ToolExecutionResult: 搜索结果。
        功能描述: 在工作区文件中搜索指定关键词，并向 GUI 发送 search_results 事件。
        """

        query = str(arguments.get("query", ""))
        results = self.workspace.search(query)
        write_event("search_results", query=query, results=results)
        summary = f"Found {len(results)} match(es) for {query!r}"
        return ToolExecutionResult(
            call_id,
            "search_project_files",
            True,
            summary,
            json.dumps({"query": query, "results": results}, ensure_ascii=False),
        )

    def _tool_propose_file_change(self, call_id: str, arguments: dict[str, Any]) -> ToolExecutionResult:
        """
        函数名: _tool_propose_file_change
        参数:
            call_id (str): 工具调用 ID。
            arguments (dict[str, Any]): 工具参数（path、content、instruction）。
        返回值:
            ToolExecutionResult: 提案结果（含 diff 预览）。
        功能描述: 创建文件变更提案，生成 diff 预览并发送 patch_preview 事件。
        """

        path = str(arguments.get("path", ""))
        content = str(arguments.get("content", ""))
        instruction = str(arguments.get("instruction", "AI proposed file change"))
        try:
            patch = self.patches.propose_replace_file(str(uuid.uuid4()), path, content, instruction)
        except ValueError as exc:
            return ToolExecutionResult(call_id, "propose_file_change", False, str(exc), "")
        diff = patch.to_diff()
        write_event("patch_preview", id=patch.id, diff=diff, instruction=patch.instruction)
        summary = f"Prepared diff preview for {path}"
        return ToolExecutionResult(
            call_id,
            "propose_file_change",
            True,
            summary,
            json.dumps({"id": patch.id, "path": path, "instruction": instruction, "diff": diff}, ensure_ascii=False),
        )

    def _tool_run_shell_command(self, call_id: str, arguments: dict[str, Any]) -> ToolExecutionResult:
        """
        函数名: _tool_run_shell_command
        参数:
            call_id (str): 工具调用 ID。
            arguments (dict[str, Any]): 工具参数（command、purpose）。
        返回值:
            ToolExecutionResult: 命令执行结果。
        功能描述: 准备并执行 PowerShell 命令，需要审批时设置 needs_approval 标志。
        """

        command = str(arguments.get("command", "")).strip()
        purpose = str(arguments.get("purpose", ""))
        prepared = self.shell.prepare(command)
        if isinstance(prepared, PendingCommand):
            write_event(
                "command_pending",
                id=prepared.id,
                command=prepared.command,
                cwd=prepared.cwd,
                reason=prepared.reason,
                purpose=purpose,
            )
            summary = f"Command requires approval: {prepared.reason}"
            return ToolExecutionResult(call_id, "run_shell_command", True, summary, prepared.command, needs_approval=True)
        return self._run_command_for_tool(prepared, call_id=call_id)

    def _prepare_or_run_command(self, command: str, purpose: str) -> None:
        prepared = self.shell.prepare(command)
        if isinstance(prepared, PendingCommand):
            write_event(
                "command_pending",
                id=prepared.id,
                command=prepared.command,
                cwd=prepared.cwd,
                reason=prepared.reason,
                purpose=purpose,
            )
            return
        self._run_command(prepared)

    def _approve_command(self, command_id: str, approved: bool) -> None:
        item = self.shell.approve(command_id, approved)
        if item is None:
            write_event("error", message=f"Unknown pending command: {command_id}")
            return
        if not approved:
            write_event("command_output", id=command_id, stream="stderr", text="Command rejected by user")
            write_event("command_done", id=command_id, returncode=1)
            self.messages.append({"role": "user", "content": f"Command was rejected by the user: {item.command}"})
            return
        result = self._run_command_for_tool(
            CommandDecision(item.command, True, "Approved by user"),
            cwd=item.cwd,
            command_id=item.id,
            call_id=item.id,
        )
        self.messages.append(
            {
                "role": "user",
                "content": (
                    "The user approved a pending command and it has completed.\n"
                    f"Command: {item.command}\n"
                    f"Result: {result.to_message_content()}\n"
                    "Continue with the user's original task and keep the main answer concise."
                ),
            }
        )
        self._start_chat("Continue after the approved command result.")

    def _run_command(self, decision: CommandDecision, cwd: str | None = None, command_id: str | None = None) -> None:
        command_id = command_id or "auto"
        write_event("command_start", id=command_id, command=decision.command, cwd=cwd or self.shell.cwd, reason=decision.reason)

        def on_output(stream: str, text: str) -> None:
            write_event("command_output", id=command_id, stream=stream, text=text)

        try:
            returncode = self.shell.run(decision.command, on_output=on_output, cwd=cwd)
        except Exception as exc:
            write_event("error", message=str(exc))
            return

        write_event("command_done", id=command_id, returncode=returncode)

    def _run_command_for_tool(
        self,
        decision: CommandDecision,
        cwd: str | None = None,
        command_id: str | None = None,
        call_id: str | None = None,
    ) -> ToolExecutionResult:
        """
        函数名: _run_command_for_tool
        参数:
            decision (CommandDecision): 已分类的命令决策。
            cwd (str | None): 工作目录。
            command_id (str | None): 命令 ID。
            call_id (str | None): 工具调用 ID。
        返回值:
            ToolExecutionResult: 命令执行结果。
        功能描述: 执行已审批的命令并收集输出，返回结构化的 ToolExecutionResult。
        """

        command_id = command_id or "auto"
        call_id = call_id or command_id
        lines: list[str] = []
        write_event("command_start", id=command_id, command=decision.command, cwd=cwd or self.shell.cwd, reason=decision.reason)

        def on_output(stream: str, text: str) -> None:
            lines.append(f"[{stream}] {text}")
            write_event("command_output", id=command_id, stream=stream, text=text)

        try:
            returncode = self.shell.run(decision.command, on_output=on_output, cwd=cwd)
        except Exception as exc:
            write_event("error", message=str(exc))
            return ToolExecutionResult(call_id, "run_shell_command", False, str(exc), "")

        write_event("command_done", id=command_id, returncode=returncode)
        content = "\n".join(lines)
        ok = returncode == 0
        summary = f"Command exited with {returncode}: {decision.command}"
        return ToolExecutionResult(call_id, "run_shell_command", ok, summary, content)

    def _write_status(self, message: str) -> None:
        write_event(
            "status",
            message=message,
            cwd=self.shell.cwd,
            model=self.config.model,
            provider=self.config.provider,
            config_source=self.config.effective_config_source,
        )


def run_core() -> int:
    session = CoreSession()
    session._write_status("Core ready")
    session._list_files()
    for line in sys.stdin:
        request = read_request(line)
        if request is not None:
            session.handle(request)
    return 0
