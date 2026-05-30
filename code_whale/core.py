"""
文件名: core.py
模块名: code_whale.core
作者: Code Whale Team
版本号: 2.0.0
创建日期: 2024
修改日期: 2026-05-29
功能描述: Core 会话引擎，以 JSONL stdin/stdout 管道模式运行，处理 GUI 端发送的所有请求。
         包含对话管理、工具调用执行、命令审批、补丁管理等核心逻辑。
"""

from __future__ import annotations

import json
import sys
import threading
import traceback
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from code_whale.config import AVAILABLE_MODELS, AppConfig, load_config
from code_whale.events import read_request, write_event
from code_whale.llm import (
    PLAN_SYSTEM_PROMPT,
    READONLY_TOOLS,
    SYSTEM_PROMPT,
    TOOLS,
    AssistantDone,
    CodeWhaleClient,
    Token,
    Usage,
)
from code_whale.patcher import PatchManager
from code_whale.shell import CommandDecision, PendingCommand, ShellRunner
from code_whale.slash_commands import help_text, parse_slash_command
from code_whale.workspace import Workspace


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


@dataclass(slots=True)
class SessionStats:
    """
    类名: SessionStats
    功能描述: 会话级 token 用量累计统计。跟踪每轮 API 调用的 token 消耗并计算会话总计，
             用于向 GUI 端报告 token_usage 事件，帮助用户监控 API 资源消耗。
    属性:
        total_prompt_tokens (int): 会话累计输入 prompt token 数。
        total_completion_tokens (int): 会话累计生成 completion token 数。
        total_tokens (int): 会话累计总 token 数。
        round_count (int): 已完成的模型调用轮次数。
        started_at (str): 会话统计开始时间（ISO 8601 格式）。
    方法:
        accumulate(usage): 累加一轮 API 调用的 usage 数据。
        reset(): 重置所有统计归零并开始新的计时。
        to_event_payload(): 将统计信息序列化为 token_usage 事件的 payload 字典。
    """

    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    round_count: int = 0
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def accumulate(self, usage: Usage) -> None:
        """
        函数名: accumulate
        参数:
            usage (Usage): 一轮 API 调用的 token 用量统计。
        返回值: 无
        功能描述: 将单轮 usage 的 prompt_tokens、completion_tokens、total_tokens
                 累加到会话级统计中，并将 round_count +1。
        """
        self.total_prompt_tokens += usage.prompt_tokens
        self.total_completion_tokens += usage.completion_tokens
        self.total_tokens += usage.total_tokens
        self.round_count += 1

    def reset(self) -> None:
        """
        函数名: reset
        参数: 无
        返回值: 无
        功能描述: 将所有统计归零并重新开始计时，通常在工作区切换时调用。
        """
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_tokens = 0
        self.round_count = 0
        self.started_at = datetime.now(timezone.utc).isoformat()

    def to_event_payload(self, round_usage: Usage | None = None) -> dict[str, Any]:
        """
        函数名: to_event_payload
        参数:
            round_usage (Usage | None): 当前轮次的 usage 数据，用于填充事件的 per-round 字段。
        返回值:
            dict[str, Any]: 可直接展开到 write_event 的 payload 字典。
        功能描述: 构造 token_usage 事件所需的全部字段，包括当前轮次和会话累计统计。
        """
        payload: dict[str, Any] = {
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_tokens,
            "round_count": self.round_count,
            "started_at": self.started_at,
        }
        if round_usage is not None:
            payload["round_prompt_tokens"] = round_usage.prompt_tokens
            payload["round_completion_tokens"] = round_usage.completion_tokens
            payload["round_total_tokens"] = round_usage.total_tokens
        return payload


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
        session_stats (SessionStats): 会话级 token 用量统计。
        _current_system_prompt (str): 当前活跃的系统提示词。
        _current_tools (list): 当前活跃的工具定义列表。
        _client (CodeWhaleClient | None): 缓存的 LLM 客户端实例，避免每轮对话重建。
        _client_api_key (str): 缓存客户端创建时使用的 API Key。
        _client_base_url (str): 缓存客户端创建时使用的 Base URL。
        _client_workspace (str): 缓存客户端创建时使用的工作区路径。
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
        self.pending_plan = ""
        self.pending_plan_request = ""
        self._current_system_prompt = SYSTEM_PROMPT
        self._current_tools: list[dict[str, Any]] = TOOLS
        self._workspace_revision = 0
        self._client: CodeWhaleClient | None = None
        self._client_api_key: str = ""
        self._client_base_url: str = ""
        self._client_workspace: str = ""
        self.session_stats = SessionStats()

    def handle(self, request: dict[str, Any]) -> None:
        """
        函数名: handle
        参数:
            request (dict[str, Any]): 来自 GUI 的请求事件字典。
        返回值: 无
        功能描述: 根据请求类型分派到对应的处理方法。外层包裹 try-except，
                 确保任何未预期的异常都不会导致 Core 进程崩溃，
                 而是以 error 事件形式报告给 GUI。
        """
        try:
            self._dispatch(request)
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            write_event("error", message=f"Unhandled error in request handler: {exc}")

    def _dispatch(self, request: dict[str, Any]) -> None:
        """
        函数名: _dispatch
        参数:
            request (dict[str, Any]): 来自 GUI 的请求事件字典。
        返回值: 无
        功能描述: 根据请求类型分派到对应的处理方法（内部实现，
                 由 handle() 包裹异常处理）。
        """

        request_type = str(request.get("type", ""))
        if request_type == "chat":
            self._start_chat(str(request.get("message", "")))
        elif request_type == "plan":
            self._start_plan(str(request.get("message", "")))
        elif request_type == "execute_plan":
            self._execute_plan()
        elif request_type == "cancel":
            self.cancel_event.set()
            self._write_status("Cancel requested")
        elif request_type == "set_cwd":
            self._set_cwd(str(request.get("cwd", "")))
        elif request_type == "run_command":
            self._prepare_or_run_command(str(request.get("command", "")), str(request.get("purpose", "Run command")))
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
        self._reset_project_state_for_workspace_switch()
        self._list_files()
        self._write_status(f"Working directory set to {resolved}")

    def _reset_project_state_for_workspace_switch(self) -> None:
        self._workspace_revision += 1
        self.cancel_event.set()
        self.plan_mode = False
        self.pending_plan = ""
        self.pending_plan_request = ""
        self.messages = []
        self.shell.pending.clear()
        self.patches.clear()
        self._client = None
        self.session_stats.reset()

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
                self._start_plan(parsed.args)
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
            self.pending_plan = ""
            self.pending_plan_request = ""
            self.messages = []
            self.session_stats.reset()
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

    def _start_plan(self, message: str) -> None:
        if not message.strip():
            return
        self.pending_plan = ""
        self.pending_plan_request = message
        self.plan_mode = True
        write_event("plan_start", instruction=message)
        self._start_chat(message)

    def _execute_plan(self) -> None:
        if not self.pending_plan.strip():
            write_event("error", message="No pending plan to execute")
            return
        message = (
            "The user approved this plan. Execute it now.\n\n"
            "Original request:\n"
            f"{self.pending_plan_request or '(not captured)'}\n\n"
            "Approved plan:\n"
            f"{self.pending_plan}\n\n"
            "Execute the approved plan step by step, preserving the order and intent of the plan. "
            "Begin by inspecting the workspace with list_project_files, read_project_file, and search_project_files. "
            "After each material step, continue to the next planned step until the plan is complete. "
            "When implementation requires file edits, use propose_file_changes for multi-file edits or propose_file_change for one file; "
            "do not use run_shell_command to write files. "
            "Do not ask for another mode switch or confirmation. If a shell command needs approval, request it and wait. "
            "Keep the main answer concise and leave tool/process details to Activity."
        )
        self.pending_plan = ""
        self.pending_plan_request = ""
        self.plan_mode = False
        self._start_chat(message)

    def _get_client(self) -> CodeWhaleClient:
        """
        函数名: _get_client
        参数: 无
        返回值:
            CodeWhaleClient: 复用或新建的 LLM 客户端实例。
        功能描述: 返回缓存的 CodeWhaleClient 实例。仅当 api_key、base_url 或 workspace_path
                 发生变化时才重新创建客户端，避免每轮对话都重建 HTTP 连接池。
        """

        api_key = self.config.effective_api_key
        base_url = self.config.base_url
        workspace = str(self.workspace.root)
        if (
            self._client is not None
            and self._client_api_key == api_key
            and self._client_base_url == base_url
            and self._client_workspace == workspace
        ):
            self._client.config = self.config
            return self._client
        self._client = CodeWhaleClient(self.config, workspace_path=workspace)
        self._client_api_key = api_key
        self._client_base_url = base_url
        self._client_workspace = workspace
        return self._client

    def _start_chat(self, message: str) -> None:
        if not message.strip():
            return
        if self.worker and self.worker.is_alive():
            write_event("error", message="A chat request is already running")
            return

        self.cancel_event.clear()
        revision = self._workspace_revision
        self.worker = threading.Thread(target=self._chat_worker, args=(message, revision), daemon=True)
        self.worker.start()

    def _chat_worker(self, message: str, workspace_revision: int | None = None) -> None:
        if workspace_revision is None:
            workspace_revision = self._workspace_revision
        if not self.config.effective_api_key:
            write_event("error", message="Code Whale API key is missing. Set it in Settings or CODE_WHALE_API_KEY.")
            return

        if workspace_revision != self._workspace_revision:
            return

        self.messages.append({"role": "user", "content": message})
        self._write_status("Thinking...")

        is_plan = self.plan_mode
        base_prompt = PLAN_SYSTEM_PROMPT if is_plan else SYSTEM_PROMPT
        system_prompt = base_prompt + self._build_workspace_summary()
        tools_param: list[dict[str, Any]] = READONLY_TOOLS if is_plan else TOOLS
        self._current_system_prompt = system_prompt
        self._current_tools = tools_param

        try:
            client = self._get_client()
            while True:
                if workspace_revision != self._workspace_revision:
                    return
                final = self._run_model_round(client, system_prompt, tools_param, workspace_revision)
                if workspace_revision != self._workspace_revision:
                    return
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
                        self.pending_plan = final.content
                        write_event("plan_ready", content=final.content)
                    return

                results = [self._handle_tool_call(tool_call, workspace_revision) for tool_call in final.tool_calls]
                if workspace_revision != self._workspace_revision:
                    return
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

        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            write_event("error", message=f"Chat worker failed: {exc}")

    def _run_model_round(
        self,
        client: CodeWhaleClient,
        system_prompt: str,
        tools_param: list[dict[str, Any]],
        workspace_revision: int | None = None,
    ) -> AssistantDone | None:
        """
        函数名: _run_model_round
        参数:
            client (CodeWhaleClient): 已配置的 LLM 客户端。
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
            if workspace_revision is not None and workspace_revision != self._workspace_revision:
                return None
            if self.cancel_event.is_set():
                self._write_status("Cancelled")
                return None
            if isinstance(event, Token):
                write_event("token", text=event.text)
            elif isinstance(event, AssistantDone):
                final = event
        if final is not None and final.usage is not None:
            self.session_stats.accumulate(final.usage)
            write_event(
                "token_usage",
                model=self.config.model,
                **self.session_stats.to_event_payload(final.usage),
            )
        return final

    def _handle_tool_call(self, tool_call: dict[str, Any], workspace_revision: int | None = None) -> ToolExecutionResult:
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
        if workspace_revision is not None and workspace_revision != self._workspace_revision:
            return ToolExecutionResult(call_id, name or "unknown", False, "Workspace changed; skipped stale tool call", "")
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
        elif name == "propose_file_changes":
            return self._tool_propose_file_changes(call_id, arguments)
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
        return self._prepare_file_changes(
            call_id,
            [(path, content)],
            instruction,
            tool_name="propose_file_change",
        )

    def _tool_propose_file_changes(self, call_id: str, arguments: dict[str, Any]) -> ToolExecutionResult:
        raw_changes = arguments.get("changes")
        if not isinstance(raw_changes, list):
            return ToolExecutionResult(call_id, "propose_file_changes", False, "changes must be a list", "")
        changes: list[tuple[str, str]] = []
        for index, item in enumerate(raw_changes, start=1):
            if not isinstance(item, dict):
                return ToolExecutionResult(call_id, "propose_file_changes", False, f"change {index} must be an object", "")
            path = str(item.get("path", ""))
            content = str(item.get("content", ""))
            changes.append((path, content))
        instruction = str(arguments.get("instruction", "AI proposed multi-file change"))
        return self._prepare_file_changes(
            call_id,
            changes,
            instruction,
            tool_name="propose_file_changes",
        )

    def _prepare_file_changes(
        self,
        call_id: str,
        changes: list[tuple[str, str]],
        instruction: str,
        tool_name: str,
    ) -> ToolExecutionResult:
        try:
            patch = self.patches.propose_replace_files(str(uuid.uuid4()), changes, instruction)
        except ValueError as exc:
            return ToolExecutionResult(call_id, tool_name, False, str(exc), "")
        diff = patch.to_diff()
        write_event("patch_preview", id=patch.id, diff=diff, instruction=patch.instruction)
        paths = [change.path for change in patch.changes]
        summary = f"Prepared diff preview for {len(paths)} file(s): {', '.join(paths)}"
        return ToolExecutionResult(
            call_id,
            tool_name,
            True,
            summary,
            json.dumps({"id": patch.id, "paths": paths, "instruction": instruction, "diff": diff}, ensure_ascii=False),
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

    def _build_workspace_summary(self) -> str:
        """
        函数名: _build_workspace_summary
        参数: 无
        返回值:
            str: 工作区顶层文件/目录概览文本，附加到 System Prompt。
        功能描述: 扫描工作区根目录下的顶层条目（最多 50 项），生成可读的概览文本。
        """
        import os as _os

        root = self.workspace.root
        if not root.exists() or not root.is_dir():
            return "\n\nWorkspace appears empty or inaccessible."

        entries: list[str] = []
        try:
            for name in sorted(_os.listdir(root)):
                if name.startswith(".") and name not in (".code-whale",):
                    continue
                full = root / name
                if full.is_dir():
                    entries.append(f"- {name}/ (dir)")
                else:
                    entries.append(f"- {name} (file)")
                if len(entries) >= 50:
                    remaining = len(_os.listdir(root)) - 50
                    if remaining > 0:
                        entries.append(f"... and {remaining} more items")
                    break
        except OSError:
            return "\n\nWorkspace listing failed."

        if not entries:
            return "\n\nWorkspace appears empty."

        return "\n\nWorkspace top-level entries:\n" + "\n".join(entries)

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
    """
    函数名: run_core
    参数: 无
    返回值:
        int: 进程退出码（0 表示正常退出）。
    功能描述: Core 引擎入口。创建 CoreSession 并从 stdin 逐行读取 JSONL 请求，
             每行独立处理，单条请求异常不会导致进程退出。
             对 KeyboardInterrupt 和 EOFError 进行安全退出处理。
    """
    session = CoreSession()
    write_event(
        "status",
        message="Core ready",
        cwd="",
        model=session.config.model,
        provider=session.config.provider,
        config_source=session.config.effective_config_source,
    )
    try:
        for line in sys.stdin:
            try:
                request = read_request(line)
                if request is not None:
                    session.handle(request)
            except Exception as exc:
                traceback.print_exc(file=sys.stderr)
                try:
                    write_event("error", message=f"Core loop error: {exc}")
                except Exception:
                    pass
    except KeyboardInterrupt:
        write_event("status", message="Core interrupted")
    except EOFError:
        pass
    return 0
