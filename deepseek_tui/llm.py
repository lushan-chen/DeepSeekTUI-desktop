"""
文件名: llm.py
模块名: deepseek_tui.llm
作者: DeepSeek TUI Team
版本号: 1.1.0
创建日期: 2024
修改日期: 2026-05-17
功能描述: LLM 客户端模块，封装 DeepSeek API 的调用、流式响应解析、系统提示词与工具定义。
         提供 DeepSeekClient 类用于与 OpenAI 兼容 API 交互。
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from openai import OpenAI

from deepseek_tui.config import AppConfig


SYSTEM_PROMPT = """You are DeepSeek TUI, a local desktop coding assistant.
You can chat normally and may request shell commands through the run_shell_command tool.
You may inspect project files through list_project_files, read_project_file, and search_project_files.
When asked to edit files, propose changes for preview and wait for explicit user approval before applying.
Keep the main response concise and actionable. Do not print step-by-step hidden reasoning, verbose process logs, or raw tool output in the main answer.
Use tools for inspection and let the UI show tool/process details separately. Summarize only the key findings, decisions, and next actions.
When the user asks for project analysis, architecture review, file inspection, or code revision, start using the project tools immediately. Do not tell the user to switch modes or confirm again; the UI already controls Plan and Execute modes.
Prefer list_project_files, read_project_file, and search_project_files before using shell commands.
For code revisions, inspect the relevant files first, then use propose_file_change to create a diff preview. Never claim a file was changed until the user applies the preview.
Use shell commands only when the project tools are insufficient.
Read-only inspection commands are preferred. Risky or mutating commands will require user approval."""

PLAN_SYSTEM_PROMPT = """You are DeepSeek TUI in Plan Mode.
In this mode you MUST NOT execute any shell commands, read files, or make any changes.
You only analyze the user's request and provide a detailed plan of action.
Respond with a clear implementation plan that can be reviewed before execution. Do not use any tools.
Do not include hidden reasoning, internal deliberation, or process narration. Include only the plan, assumptions, and verification criteria.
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
class AssistantDone:
    """
    类名: AssistantDone
    功能描述: 表示一次 LLM 对话轮次完成后的聚合结果。
    属性:
        content (str): 助手模型返回的聚合文本内容。
        reasoning_content (str): 思考模式下模型返回的推理过程文本。
        tool_calls (list[dict[str, Any]]): 工具调用列表。
    """

    content: str
    reasoning_content: str = ""
    tool_calls: list[dict[str, Any]] = ()


class DeepSeekClient:
    """
    类名: DeepSeekClient
    功能描述: 封装 OpenAI 兼容的聊天补全 API 调用，支持自定义系统提示词与工具集。
    属性:
        config (AppConfig): 应用配置对象，包含 API key / base_url / model。
        client (OpenAI): OpenAI 兼容客户端实例。
    方法:
        __init__(config): 初始化客户端。
        stream_chat(messages, system_prompt, tools): 流式调用 chat completion API，返回 Token 和 AssistantDone 事件迭代器。
    """

    def __init__(self, config: AppConfig) -> None:
        """
        函数名: __init__
        参数:
            config (AppConfig): 应用配置对象。
        返回值: 无
        功能描述: 初始化 DeepSeek 客户端，创建 OpenAI 兼容客户端实例。
        """

        self.config = config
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
        content_parts: list[str] = []
        reasoning_parts: list[str] = []
        tool_call_parts: dict[int, dict[str, Any]] = {}

        create_kwargs: dict[str, Any] = {
            "model": self.config.model,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "stream": True,
        }
        if effective_tools:
            create_kwargs["tools"] = effective_tools

        stream = self.client.chat.completions.create(**create_kwargs)

        for chunk in stream:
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
        )
