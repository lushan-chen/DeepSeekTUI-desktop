from __future__ import annotations

import json

from deepseek_tui import core as core_module
from deepseek_tui.config import AppConfig
from deepseek_tui.core import CoreSession
from deepseek_tui.llm import AssistantDone, Token
from deepseek_tui.shell import CommandDecision, PendingCommand


class FakeClient:
    calls = 0

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def stream_chat(self, messages, system_prompt=None, tools=None):
        FakeClient.calls += 1
        if FakeClient.calls == 1:
            yield AssistantDone(
                content="",
                tool_calls=[
                    {
                        "id": "call_read",
                        "type": "function",
                        "function": {
                            "name": "read_project_file",
                            "arguments": json.dumps({"path": "README.md"}),
                        },
                    }
                ],
            )
        else:
            assert any(message.get("role") == "tool" and message.get("tool_call_id") == "call_read" for message in messages)
            yield Token("done")
            yield AssistantDone(content="done", tool_calls=[])


def test_tool_call_appends_tool_message_and_continues(monkeypatch, tmp_path):
    (tmp_path / "README.md").write_text("hello", encoding="utf-8")
    monkeypatch.setattr(core_module, "DeepSeekClient", FakeClient)
    FakeClient.calls = 0

    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))

    session._chat_worker("read README")

    assert FakeClient.calls == 2
    assert any(message.get("role") == "tool" and message.get("tool_call_id") == "call_read" for message in session.messages)
    assert session.messages[-1]["role"] == "assistant"
    assert session.messages[-1]["content"] == "done"


def test_tool_error_closes_tool_call(monkeypatch, tmp_path):
    class ErrorClient(FakeClient):
        calls = 0

        def stream_chat(self, messages, system_prompt=None, tools=None):
            ErrorClient.calls += 1
            if ErrorClient.calls == 1:
                yield AssistantDone(
                    content="",
                    tool_calls=[
                        {
                            "id": "call_missing",
                            "type": "function",
                            "function": {
                                "name": "read_project_file",
                                "arguments": json.dumps({"path": "missing.md"}),
                            },
                        }
                    ],
                )
            else:
                assert any(message.get("role") == "tool" and message.get("tool_call_id") == "call_missing" for message in messages)
                yield AssistantDone(content="handled", tool_calls=[])

    monkeypatch.setattr(core_module, "DeepSeekClient", ErrorClient)
    ErrorClient.calls = 0

    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))

    session._chat_worker("read missing")

    tool_message = next(message for message in session.messages if message.get("role") == "tool")
    assert tool_message["tool_call_id"] == "call_missing"
    assert '"ok": false' in tool_message["content"]


def test_pending_command_closes_tool_call_without_continuing(monkeypatch, tmp_path):
    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))
    monkeypatch.setattr(
        session.shell,
        "prepare",
        lambda command: PendingCommand("pending1", command, str(tmp_path), "needs approval"),
    )

    result = session._handle_tool_call(
        {
            "id": "call_shell",
            "type": "function",
            "function": {
                "name": "run_shell_command",
                "arguments": json.dumps({"command": "Remove-Item file.txt"}),
            },
        }
    )

    assert result.needs_approval
    assert result.call_id == "call_shell"
    assert result.ok


def test_auto_shell_tool_returns_output(monkeypatch, tmp_path):
    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))
    monkeypatch.setattr(session.shell, "prepare", lambda command: CommandDecision(command, True, "safe"))
    monkeypatch.setattr(session.shell, "run", lambda command, on_output, cwd=None: (on_output("stdout", "ok") or 0))

    result = session._tool_run_shell_command("call_shell", {"command": "Get-Location"})

    assert result.ok
    assert "ok" in result.content


def test_list_project_files_tool_returns_workspace_items(tmp_path):
    (tmp_path / "README.md").write_text("hello", encoding="utf-8")
    (tmp_path / "deepseek_tui").mkdir()

    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))

    result = session._handle_tool_call(
        {
            "id": "call_list",
            "type": "function",
            "function": {
                "name": "list_project_files",
                "arguments": json.dumps({"max_items": 20}),
            },
        }
    )

    assert result.ok
    assert result.name == "list_project_files"
    assert result.call_id == "call_list"
    assert "README.md" in result.content


def test_propose_file_change_tool_creates_pending_patch(tmp_path):
    (tmp_path / "README.md").write_text("old", encoding="utf-8")

    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))

    result = session._handle_tool_call(
        {
            "id": "call_patch",
            "type": "function",
            "function": {
                "name": "propose_file_change",
                "arguments": json.dumps(
                    {
                        "path": "README.md",
                        "content": "new",
                        "instruction": "update readme",
                    }
                ),
            },
        }
    )

    assert result.ok
    assert session.patches.pending is not None
    assert session.patches.pending.changes[0].path == "README.md"
    assert "new" in result.content
