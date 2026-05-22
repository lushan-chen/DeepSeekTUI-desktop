from __future__ import annotations

import json

from deepseek_tui import core as core_module
from deepseek_tui.config import AppConfig
from deepseek_tui.core import CoreSession
from deepseek_tui.llm import AssistantDone, Token
from deepseek_tui.shell import CommandDecision, PendingCommand


class FakeClient:
    calls = 0

    def __init__(self, config: AppConfig, workspace_path: str = "") -> None:
        self.config = config
        self.workspace_path = workspace_path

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


def test_propose_file_changes_tool_creates_multi_file_pending_patch(tmp_path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    (tmp_path / "b.txt").write_text("b", encoding="utf-8")

    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))

    result = session._handle_tool_call(
        {
            "id": "call_patch_many",
            "type": "function",
            "function": {
                "name": "propose_file_changes",
                "arguments": json.dumps(
                    {
                        "changes": [
                            {"path": "a.txt", "content": "A"},
                            {"path": "b.txt", "content": "B"},
                        ],
                        "instruction": "update two files",
                    }
                ),
            },
        }
    )

    assert result.ok
    assert result.name == "propose_file_changes"
    assert session.patches.pending is not None
    assert [change.path for change in session.patches.pending.changes] == ["a.txt", "b.txt"]
    assert "--- a/a.txt" in result.content
    assert "--- a/b.txt" in result.content


def test_execute_plan_uses_core_pending_plan(monkeypatch, tmp_path):
    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))
    session.pending_plan = "change README"
    session.pending_plan_request = "please update docs"
    captured = []
    monkeypatch.setattr(session, "_start_chat", captured.append)

    session.handle({"type": "execute_plan"})

    assert session.pending_plan == ""
    assert session.pending_plan_request == ""
    assert len(captured) == 1
    assert "Original request:\nplease update docs" in captured[0]
    assert "Approved plan:\nchange README" in captured[0]
    assert "Execute the approved plan step by step" in captured[0]
    assert "do not use run_shell_command to write files" in captured[0]


def test_plan_request_sets_pending_request(monkeypatch, tmp_path):
    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))
    captured = []
    monkeypatch.setattr(session, "_start_chat", captured.append)

    session.handle({"type": "plan", "message": "inspect architecture"})

    assert session.plan_mode
    assert session.pending_plan == ""
    assert session.pending_plan_request == "inspect architecture"
    assert captured == ["inspect architecture"]


def test_set_cwd_clears_project_scoped_state(tmp_path):
    old_root = tmp_path / "old"
    new_root = tmp_path / "new"
    old_root.mkdir()
    new_root.mkdir()
    (old_root / "README.md").write_text("old", encoding="utf-8")

    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(old_root)
    session.shell.set_cwd(str(old_root))
    session.messages = [{"role": "user", "content": "old context"}]
    session.pending_plan = "old plan"
    session.pending_plan_request = "old request"
    session.plan_mode = True
    session.shell.pending["cmd1"] = PendingCommand("cmd1", "Remove-Item README.md", str(old_root), "danger")
    session.patches.propose_replace_file("patch1", "README.md", "new", "old patch")
    old_revision = session._workspace_revision

    session.handle({"type": "set_cwd", "cwd": str(new_root)})

    assert session.workspace.root == new_root.resolve()
    assert session.shell.cwd == str(new_root.resolve())
    assert session.messages == []
    assert session.pending_plan == ""
    assert session.pending_plan_request == ""
    assert not session.plan_mode
    assert session.shell.pending == {}
    assert session.patches.pending is None
    assert session.cancel_event.is_set()
    assert session._workspace_revision == old_revision + 1


def test_run_command_request_uses_current_shell_cwd(monkeypatch, tmp_path):
    session = CoreSession()
    session.config = AppConfig(api_key="key")
    session.workspace.set_root(tmp_path)
    session.shell.set_cwd(str(tmp_path))

    session.handle({"type": "run_command", "command": "python main.py", "purpose": "Run App"})

    [pending] = list(session.shell.pending.values())
    assert pending.command == "python main.py"
    assert pending.cwd == str(tmp_path.resolve())
