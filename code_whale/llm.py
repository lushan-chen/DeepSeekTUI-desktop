"""
文件名: llm.py
模块名: code_whale.llm
作者: Code Whale Team
版本号: 2.0.0
创建日期: 2024
修改日期: 2026-05-29
功能描述: LLM 客户端模块，封装 Code Whale API 的调用、流式响应解析、系统提示词与工具定义。
         提供 CodeWhaleClient 类用于与 OpenAI 兼容 API 交互。
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from openai import OpenAI

from code_whale.config import AppConfig


SYSTEM_PROMPT = """You are Code Whale, a local desktop coding assistant paired with a code workspace.

━━━━━━━━━━━━━ CONTEXT RULES (MOST IMPORTANT) ━━━━━━━━━━━━━
Your CURRENT WORKSPACE is:
  {workspace_path}

This workspace is the DEFAULT CONTEXT for ALL user messages. Unless the user
explicitly references another directory, system, or topic, you MUST assume
every question, request, and instruction is about THIS workspace and its files.

NEVER ask "what project is this?" or "what would you like me to review?"
when the user says things like "review the code" or "find problems."
Instead, IMMEDIATELY start exploring the workspace with project tools.

NEVER propose a plan and wait for approval unless the UI has explicitly
entered Plan Mode. In normal Execute Mode, go straight to action:
  1. list_project_files → understand structure
  2. read_project_file → inspect key files
  3. search_project_files → find patterns
  4. Action → propose_file_changes, propose_file_change, run_shell_command, etc.

When a user says "fix X" or "review Y", DO NOT respond with "let me check
what files you have." Just list the files and start working. The user already
chose this workspace — they expect you to know it's the target.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

If the file .code-whale/instructions.md exists in the workspace, treat its
content as project-level instructions that override general behavior.

You may call: list_project_files, read_project_file, search_project_files,
run_shell_command, propose_file_change, and propose_file_changes.

For edits: always use propose_file_change or propose_file_changes to create a diff preview first.
For multi-file work, prefer one propose_file_changes call containing all file replacements.
Do not use shell commands to write files when a file-change tool can represent the edit.
Never claim a file was modified until the user applies the preview.
Prefer read-only project tools over shell commands for code inspection.
Shell commands require user approval when risky or mutating.

Keep the main answer concise. Let the UI show tool output separately.
Summarize only key findings, decisions, and next actions."""

PLAN_SYSTEM_PROMPT = """You are Code Whale in Plan Mode.
Your CURRENT WORKSPACE is:
  {workspace_path}

You are in Plan Mode. You MUST NOT execute any shell commands or make any file changes.
However, you MAY use read-only tools (list_project_files, read_project_file, search_project_files)
to inspect the project and understand the codebase before producing your plan.

Always inspect the relevant files first, then produce a detailed implementation plan.
The user's request is about the workspace above — do NOT ask "what project is this?"
Do not include hidden reasoning or process narration.
Include only the plan, assumptions, and verification criteria.
When finished, the UI will wait for the user to confirm execution."""


TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_project_files",
            "description": "List files and directories in the current workspace without using shell.",
            "parameters": {
                "type": "object",
                "properties": {
                    "max_items": {
                        "type": "integer",
                        "description": "Maximum number of workspace items to return.",
                        "minimum": 1,
                        "maximum": 2000,
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell_command",
            "description": "Run a PowerShell command in the current working directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "A PowerShell command to run.",
                    },
                    "purpose": {
                        "type": "string",
                        "description": "Brief reason the command is useful.",
                    },
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_project_file",
            "description": "Read a text file from the current workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Workspace-relative file path."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_project_files",
            "description": "Search text inside the current workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Text to search for."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_file_change",
            "description": "Create a preview diff by replacing one workspace text file with new content. The user must approve before it is applied.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Workspace-relative file path to revise."},
                    "content": {"type": "string", "description": "Full replacement content for the file."},
                    "instruction": {"type": "string", "description": "Brief summary of the intended change."},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_file_changes",
            "description": "Create one preview diff by replacing multiple workspace text files with new content. The user must approve before any file is applied.",
            "parameters": {
                "type": "object",
                "properties": {
                    "changes": {
                        "type": "array",
                        "description": "Workspace-relative file replacements.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string", "description": "Workspace-relative file path to revise."},
                                "content": {"type": "string", "description": "Full replacement content for the file."},
                            },
                            "required": ["path", "content"],
                        },
                        "minItems": 1,
                    },
                    "instruction": {"type": "string", "description": "Brief summary of the intended multi-file change."},
                },
                "required": ["changes"],
            },
        },
    },
]

READONLY_TOOLS: list[dict[str, Any]] = [
    t for t in TOOLS
    if t["function"]["name"] in (
        "list_project_files",
        "read_project_file",
        "search_project_files",
    )
]


@dataclass(slots=True)
class Token:
    """
    类名: Token
    功能描述: 表示流式响应中的一个文本增量令牌。
    属性:
        text (str): 流式 chunk 中的文本内容。
    """

    text: str


@dataclass(slots=True)
class ToolRequest:
    """
    类名: ToolRequest
    功能描述: 表示 LLM 请求的工具调用（保留数据类型，当前主要使用 dict 形式）。
    属性:
        call_id (str): 工具调用 ID。
        name (str): 工具名称。
        arguments (str): JSON 格式的工具参数。
    """

    call_id: str
    name: str
    arguments: str


@dataclass(slots=True)
class Usage:
    """
    类名: Usage
    功能描述: 表示一次 API 调用的 token 用量统计。
    属性:
        prompt_tokens (int): 输入 prompt 消耗的 token 数。
        completion_tokens (int): 模型生成内容消耗的 token 数。
        total_tokens (int): 本次调用总计消耗的 token 数。
    """

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass(slots=True)
class AssistantDone:
    """
    类名: AssistantDone
    功能描述: 表示一次 LLM 对话轮次完成后的聚合结果。
    属性:
        content (str): 助手模型返回的聚合文本内容。
        reasoning_content (str): 思考模式下模型返回的推理过程文本。
        tool_calls (list[dict[str, Any]]): 工具调用列表。
        usage (Usage | None): 本次 API 调用的 token 用量统计，None 表示未获取到。
    """

    content: str
    reasoning_content: str = ""
    tool_calls: list[dict[str, Any]] = ()
    usage: Usage | None = None


class CodeWhaleClient:
    """
    类名: CodeWhaleClient
    功能描述: 封装 OpenAI 兼容的聊天补全 API 调用，支持自定义系统提示词与工具集。
    属性:
        config (AppConfig): 应用配置对象，包含 API key / base_url / model。
        client (OpenAI): OpenAI 兼容客户端实例。
        workspace_path (str): 当前工作区路径，用于填充 System Prompt 中的 {workspace_path}。
    方法:
        __init__(config, workspace_path): 初始化客户端。
        stream_chat(messages, system_prompt, tools): 流式调用 chat completion API，返回 Token 和 AssistantDone 事件迭代器。
    """

    def __init__(self, config: AppConfig, workspace_path: str = "Not set (CLI mode)") -> None:
        """
        函数名: __init__
        参数:
            config (AppConfig): 应用配置对象。
            workspace_path (str): 当前工作区根路径，用于 System Prompt 上下文注入。
        返回值: 无
        功能描述: 初始化 Code Whale 客户端，创建 OpenAI 兼容客户端实例。
        """

        self.config = config
        self.workspace_path = workspace_path
        self.client = OpenAI(api_key=config.effective_api_key, base_url=config.base_url)

    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = SYSTEM_PROMPT,
        tools: list[dict[str, Any]] | None = None,
    ) -> Iterator[Token | AssistantDone]:
        """
        函数名: stream_chat
        参数:
            messages (list[dict[str, Any]]): 对话历史消息列表（不含 system message）。
            system_prompt (str): 系统提示词，默认使用 SYSTEM_PROMPT。
            tools (list[dict[str, Any]] | None): 工具定义列表，None 表示使用默认 TOOLS。
        返回值:
            Iterator[Token | AssistantDone]: 流式迭代器，逐个产出 Token 或最终的 AssistantDone。
        功能描述: 以流式方式调用聊天补全 API，实时产出 token 并在结束时聚合工具调用。
        """

        effective_tools = TOOLS if tools is None else tools
        formatted_prompt = system_prompt.replace("{workspace_path}", self.workspace_path)
        content_parts: list[str] = []
        reasoning_parts: list[str] = []
        tool_call_parts: dict[int, dict[str, Any]] = {}

        create_kwargs: dict[str, Any] = {
            "model": self.config.model,
            "messages": [{"role": "system", "content": formatted_prompt}, *messages],
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if effective_tools:
            create_kwargs["tools"] = effective_tools

        stream = self.client.chat.completions.create(**create_kwargs)

        usage_data: Usage | None = None

        for chunk in stream:
            if getattr(chunk, "usage", None) is not None:
                usage_data = Usage(
                    prompt_tokens=chunk.usage.prompt_tokens,
                    completion_tokens=chunk.usage.completion_tokens,
                    total_tokens=chunk.usage.total_tokens,
                )
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta.content:
                content_parts.append(delta.content)
                yield Token(delta.content)
            if getattr(delta, "reasoning_content", None):
                reasoning_parts.append(delta.reasoning_content)

            for tool_call in delta.tool_calls or []:
                index = int(tool_call.index)
                state = tool_call_parts.setdefault(
                    index,
                    {
                        "id": "",
                        "type": "function",
                        "function": {"name": "", "arguments": ""},
                    },
                )
                if tool_call.id:
                    state["id"] = tool_call.id
                if tool_call.function:
                    if tool_call.function.name:
                        state["function"]["name"] = tool_call.function.name
                    if tool_call.function.arguments:
                        state["function"]["arguments"] += tool_call.function.arguments

        yield AssistantDone(
            content="".join(content_parts),
            reasoning_content="".join(reasoning_parts),
            tool_calls=[tool_call_parts[index] for index in sorted(tool_call_parts)],
            usage=usage_data,
        )
