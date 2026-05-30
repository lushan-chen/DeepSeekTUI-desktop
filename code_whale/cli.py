from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, Sequence

from . import auth
from .config import AppConfig, AVAILABLE_MODELS, load_config, save_config
from .config_provider import (
    KNOWN_PROVIDERS,
    flatten_config,
    get_config_value,
    redact_key,
    set_config_value,
    terminal_config_path,
    unset_config_value,
)
from .diagnostics import build_diagnostic_report
from .llm import AssistantDone, CodeWhaleClient, Token, Usage
from .model_registry import list_models, resolve_model
from .patch_apply import apply_patch_text
from .sandbox_policy import check_command
from .session_store import create_session, fork_session, list_sessions, load_session
from .shell import ShellRunner, classify_command
from .workspace import Workspace


_ANSI = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "cyan": "\033[36m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "red": "\033[31m",
    "magenta": "\033[35m",
}


NOT_IMPLEMENTED_COMMANDS = {
    "mcp",
    "features",
    "serve",
    "completions",
    "completion",
    "metrics",
    "update",
    "thread",
    "mcp-server",
    "app-server",
    "eval",
    "setup",
}


def _c(text: str, color: str) -> str:
    return f"{_ANSI.get(color, '')}{text}{_ANSI['reset']}"


def _json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _not_implemented(name: str) -> int:
    print(f"{name}: not implemented yet in the Python parity layer", file=sys.stderr)
    return 78


def _format_usage(usage: Usage) -> str:
    """
    函数名: _format_usage
    参数:
        usage (Usage): API 调用返回的 token 用量统计对象。
    返回值:
        str: 格式化后的 token 消耗摘要字符串（带 ANSI 颜色）。
    功能描述: 将 Usage 对象格式化为可读的 token 消耗信息行，包含 prompt / completion / total 三项。
    """

    return _c(
        f"[tokens] prompt: {usage.prompt_tokens}  completion: {usage.completion_tokens}  total: {usage.total_tokens}",
        "dim",
    )


def _usage_to_dict(usage: Usage | None) -> dict[str, int] | None:
    """
    函数名: _usage_to_dict
    参数:
        usage (Usage | None): token 用量统计对象，None 表示无数据。
    返回值:
        dict[str, int] | None: 包含 prompt_tokens / completion_tokens / total_tokens 的字典，或 None。
    功能描述: 将 Usage 数据类转换为可序列化的字典，用于 JSON 输出。
    """

    if usage is None:
        return None
    return {
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens,
    }


def cmd_chat(args: argparse.Namespace, config: AppConfig) -> int:
    prompt = args.prompt or (" ".join(args.prompt_args) if getattr(args, "prompt_args", None) else "")
    if not config.effective_api_key:
        print(_c("[error] Code Whale API key is not configured. Run 'code-whale login' or set CODE_WHALE_API_KEY.", "red"))
        return 2

    client = CodeWhaleClient(config, workspace_path=str(args.workspace or Path.cwd()))
    history: list[dict[str, str]] = []

    def _round(user_text: str) -> AssistantDone | None:
        history.append({"role": "user", "content": user_text})
        full: list[str] = []
        assistant_done: AssistantDone | None = None
        if not getattr(args, "json", False):
            print(_c("assistant>", "green"), end=" ", flush=True)
        for event in client.stream_chat(history):
            if isinstance(event, Token):
                if not getattr(args, "json", False):
                    sys.stdout.write(event.text)
                    sys.stdout.flush()
                full.append(event.text)
            elif isinstance(event, AssistantDone):
                assistant_done = event
                if not full and event.content:
                    if not getattr(args, "json", False):
                        sys.stdout.write(event.content)
                        sys.stdout.flush()
                    full.append(event.content)
        if not getattr(args, "json", False):
            print()
            if assistant_done and assistant_done.usage:
                print(_format_usage(assistant_done.usage))
        content = "".join(full)
        assistant_msg: dict[str, Any] = {"role": "assistant", "content": content}
        if assistant_done and assistant_done.reasoning_content:
            assistant_msg["reasoning_content"] = assistant_done.reasoning_content
        history.append(assistant_msg)
        return assistant_done

    if prompt:
        done = _round(prompt)
        if getattr(args, "json", False):
            result: dict[str, Any] = {"content": done.content if done else "", "model": config.model}
            if done and done.usage:
                result["usage"] = _usage_to_dict(done.usage)
            _json(result)
        return 0

    print(_c(f"Code Whale CLI Chat - model={config.model}", "cyan"))
    print(_c("Type ':q' or Ctrl+C to exit.", "dim"))
    try:
        while True:
            try:
                line = input(_c("you> ", "yellow"))
            except EOFError:
                break
            if line.strip() in (":q", ":quit", ":exit"):
                break
            if not line.strip():
                continue
            try:
                _round(line)
            except Exception as exc:  # noqa: BLE001
                print(_c(f"[error] {exc}", "red"))
    except KeyboardInterrupt:
        print()
    return 0


def cmd_exec(args: argparse.Namespace, config: AppConfig) -> int:
    args.prompt = " ".join(args.args).strip() if args.args else args.prompt
    if args.output_format == "stream-json":
        args.json = True
    return cmd_chat(args, config)


def cmd_files(args: argparse.Namespace, config: AppConfig) -> int:
    ws = Workspace(args.path or args.workspace or Path.cwd())
    items = ws.list_files(max_items=args.max)
    if getattr(args, "json", False):
        _json([{"path": item.path, "is_dir": item.is_dir, "size": item.size} for item in items])
        return 0
    for info in items:
        marker = _c("DIR", "magenta") if info.is_dir else _c("FILE", "cyan")
        size = "" if info.is_dir else f" ({info.size}B)"
        print(f"{marker}  {info.path}{size}")
    print(_c(f"\n{len(items)} item(s)", "dim"))
    return 0


def cmd_search(args: argparse.Namespace, config: AppConfig) -> int:
    ws = Workspace(args.path or args.workspace or Path.cwd())
    results = ws.search(args.query, max_results=args.max)
    if getattr(args, "json", False):
        _json(results)
        return 0
    if not results:
        print(_c("No matches", "dim"))
        return 0
    for row in results:
        print(f"{_c(str(row['path']), 'cyan')}:{_c(str(row['line']), 'yellow')}: {row['text']}")
    print(_c(f"\n{len(results)} match(es)", "dim"))
    return 0


def cmd_run(args: argparse.Namespace, config: AppConfig) -> int:
    runner = ShellRunner(args.cwd or args.workspace or str(Path.cwd()))
    command_parts = []
    if args.command:
        command_parts.append(args.command)
    command_parts.extend(getattr(args, "args", []))
    command = " ".join(command_parts).strip()
    decision = classify_command(command)
    if not decision.safe and not (args.yes or getattr(args, "yolo", False)):
        print(_c(f"[denied] {decision.reason}", "red"))
        print(_c("Add --yes to run anyway.", "dim"))
        return 1

    def on_output(stream: str, line: str) -> None:
        color = "red" if stream == "stderr" else "reset"
        print(_c(line, color))

    return runner.run(command, on_output=on_output)


def cmd_config(args: argparse.Namespace, config: AppConfig) -> int:
    action = getattr(args, "config_cmd", None)
    if action == "path":
        print(terminal_config_path())
        return 0
    if action == "get":
        value = get_config_value(args.key)
        if value is None:
            return 1
        print(redact_key(args.key, value))
        return 0
    if action == "set":
        set_config_value(args.key, _coerce_cli_value(args.value))
        print(f"set {args.key}")
        return 0
    if action == "unset":
        removed = unset_config_value(args.key)
        print(f"unset {args.key}" if removed else f"{args.key} was not set")
        return 0 if removed else 1
    if action == "list":
        for key, value in flatten_config():
            print(f"{key} = {redact_key(key, value)}")
        return 0

    if args.set_key:
        config.api_key = args.set_key
    if args.set_model:
        config.model = args.set_model
    if args.set_theme:
        config.theme = args.set_theme
    if args.set_key or args.set_model or args.set_theme:
        save_config(config)
        print(_c("Desktop config saved.", "green"))

    print(_c("Current config:", "cyan"))
    print(f"  provider:        {config.provider}")
    print(f"  model:           {config.model}")
    print(f"  base_url:        {config.base_url}")
    print(f"  command_policy:  {config.command_policy}")
    print(f"  theme:           {config.theme}")
    print(f"  api_key:         {'<set>' if config.effective_api_key else _c('<missing>', 'red')}")
    print(f"  source:          {config.effective_config_source}")
    return 0


def cmd_status(args: argparse.Namespace, config: AppConfig) -> int:
    ws = Workspace(args.path or args.workspace or Path.cwd())
    files = ws.list_files(max_items=10_000)
    print(_c("Code Whale Status", "cyan"))
    print(f"  workspace:     {ws.root}")
    print(f"  files indexed: {len(files)}")
    print(f"  provider:      {config.provider}")
    print(f"  model:         {config.model}")
    print(f"  api_key:       {'configured' if config.effective_api_key else _c('missing', 'red')}")
    print(f"  theme:         {config.theme}")
    return 0


def cmd_doctor(args: argparse.Namespace, config: AppConfig) -> int:
    report = build_diagnostic_report(config, args.workspace or Path.cwd())
    print("\n".join(report.lines))
    return 0


def cmd_login(args: argparse.Namespace, config: AppConfig) -> int:
    api_key = auth.read_api_key(args.api_key, stdin=args.api_key_stdin)
    if not api_key:
        print("No API key provided", file=sys.stderr)
        return 2
    provider = args.provider or config.provider
    auth.set_key(provider, api_key)
    print(f"Saved API key for {provider}")
    return 0


def cmd_logout(args: argparse.Namespace, config: AppConfig) -> int:
    provider = args.provider or config.provider
    removed = auth.clear_key(provider)
    print(f"Removed API key for {provider}" if removed else f"No API key stored for {provider}")
    return 0 if removed else 1


def cmd_auth(args: argparse.Namespace, config: AppConfig) -> int:
    provider = getattr(args, "provider", None) or config.provider
    if args.auth_cmd == "status":
        configured, source = auth.key_state(provider)
        print(f"provider: {provider}")
        print(f"api_key: {'set' if configured else 'not set'}")
        print(f"source: {source}")
        return 0
    if args.auth_cmd == "set":
        api_key = auth.read_api_key(args.api_key, stdin=args.api_key_stdin)
        if not api_key:
            print("No API key provided", file=sys.stderr)
            return 2
        auth.set_key(provider, api_key)
        print(f"Saved API key for {provider}")
        return 0
    if args.auth_cmd == "get":
        configured, source = auth.key_state(provider)
        print(f"{provider}: {'set' if configured else 'not set'} ({source})")
        return 0 if configured else 1
    if args.auth_cmd == "clear":
        removed = auth.clear_key(provider)
        print(f"cleared {provider}" if removed else f"{provider} was not set")
        return 0 if removed else 1
    if args.auth_cmd == "list":
        for provider, configured, source in auth.list_key_states():
            print(f"{provider}: {'set' if configured else 'not set'} ({source})")
        return 0
    return _not_implemented("auth")


def cmd_model(args: argparse.Namespace, config: AppConfig) -> int:
    provider = args.provider or config.provider
    if args.model_cmd == "list":
        for model in list_models(provider):
            print(model)
        return 0
    if args.model_cmd == "resolve":
        resolved = resolve_model(args.model, provider)
        if args.json:
            _json(asdict(resolved))
        else:
            print(resolved.resolved)
        return 0
    return _not_implemented("model")


def cmd_models(args: argparse.Namespace, config: AppConfig) -> int:
    provider = args.provider or config.provider
    for model in list_models(provider):
        print(model)
    return 0


def cmd_sandbox(args: argparse.Namespace, config: AppConfig) -> int:
    if args.sandbox_cmd != "check":
        return _not_implemented("sandbox")
    result = check_command(args.command)
    if args.json:
        _json(result)
    else:
        print(f"safe: {str(result['safe']).lower()}")
        print(f"reason: {result['reason']}")
        print(f"command: {result['command']}")
    return 0 if result["safe"] else 1


def cmd_apply(args: argparse.Namespace, config: AppConfig) -> int:
    patch_text = _read_patch_text(args.patch_file)
    if not patch_text.strip():
        print("No patch content provided", file=sys.stderr)
        return 2
    result = apply_patch_text(patch_text, args.cwd or Path.cwd(), check_only=args.check)
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode


def cmd_review(args: argparse.Namespace, config: AppConfig) -> int:
    command = "git diff --cached" if args.cached else "git diff"
    runner = ShellRunner(args.workspace or str(Path.cwd()))
    lines: list[str] = []
    code = runner.run(command, lambda _stream, line: lines.append(line))
    if code != 0:
        print("Unable to read git diff", file=sys.stderr)
        return code
    diff = "\n".join(lines)
    if not diff.strip():
        print("No diff to review.")
        return 0
    if not config.effective_api_key:
        print("Diff found, but no API key is configured for LLM review.", file=sys.stderr)
        return 2
    args.prompt = "Review this diff for bugs and regressions:\n\n" + diff
    args.json = False
    return cmd_chat(args, config)


def cmd_sessions(args: argparse.Namespace, config: AppConfig) -> int:
    rows = list_sessions()
    if args.json:
        _json([asdict(row) for row in rows])
        return 0
    if not rows:
        print("No saved sessions.")
        return 0
    for row in rows:
        print(f"{row.id}  {row.updated_at}  {row.title}  {row.workspace}")
    return 0


def cmd_resume(args: argparse.Namespace, config: AppConfig) -> int:
    record = load_session(args.session_id, last=args.last)
    if record is None:
        print("No matching session.", file=sys.stderr)
        return 1
    if args.json:
        _json(asdict(record))
    else:
        print(f"Session: {record.id}")
        print(f"Title: {record.title}")
        print(f"Workspace: {record.workspace}")
        print(f"Messages: {len(record.messages)}")
    return 0


def cmd_fork(args: argparse.Namespace, config: AppConfig) -> int:
    record = load_session(args.session_id, last=args.last)
    if record is None:
        print("No matching session.", file=sys.stderr)
        return 1
    forked = fork_session(record)
    print(forked.id)
    return 0


def cmd_init(args: argparse.Namespace, config: AppConfig) -> int:
    path = Path(args.workspace or Path.cwd()) / "AGENTS.md"
    if path.exists() and not args.force:
        print(f"{path} already exists", file=sys.stderr)
        return 1
    path.write_text("# AGENTS.md\n\nProject instructions for Code Whale.\n", encoding="utf-8")
    print(f"Created {path}")
    return 0


def cmd_stub(args: argparse.Namespace, config: AppConfig) -> int:
    return _not_implemented(args.cmd)


def _read_patch_text(patch_file: str | None) -> str:
    if patch_file and patch_file != "-":
        return Path(patch_file).read_text(encoding="utf-8", errors="replace")
    return sys.stdin.read()


def _coerce_cli_value(value: str) -> Any:
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    try:
        return int(value)
    except ValueError:
        return value


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="code-whale",
        description="Code Whale - desktop GUI and compatibility CLI",
    )
    parser.add_argument("--core", action="store_true", help="Run JSONL core process")
    parser.add_argument("--provider", dest="global_provider", choices=KNOWN_PROVIDERS, help="Provider override")
    parser.add_argument("--model", help="Model override")
    parser.add_argument("--workspace", "-w", help="Workspace directory")
    parser.add_argument("--yolo", action="store_true", help="Auto-approve risky shell commands")
    sub = parser.add_subparsers(dest="cmd")

    p_chat = sub.add_parser("chat", help="Interactive or one-shot chat")
    p_chat.add_argument("prompt_args", nargs="*")
    p_chat.add_argument("--prompt", "-p")
    p_chat.add_argument("--json", action="store_true")

    p_exec = sub.add_parser("exec", help="Run a non-interactive prompt")
    p_exec.add_argument("args", nargs="*")
    p_exec.add_argument("--prompt", "-p")
    p_exec.add_argument("--json", action="store_true")
    p_exec.add_argument("--auto", action="store_true")
    p_exec.add_argument("--resume")
    p_exec.add_argument("--session-id")
    p_exec.add_argument("--continue", dest="continue_session", action="store_true")
    p_exec.add_argument("--output-format", choices=["text", "stream-json"], default="text")

    p_files = sub.add_parser("files", help="List workspace files")
    p_files.add_argument("--path")
    p_files.add_argument("--max", type=int, default=500)
    p_files.add_argument("--json", action="store_true")

    p_search = sub.add_parser("search", help="Search workspace text")
    p_search.add_argument("query")
    p_search.add_argument("--path")
    p_search.add_argument("--max", type=int, default=200)
    p_search.add_argument("--json", action="store_true")

    p_run = sub.add_parser("run", help="Run a PowerShell command through policy")
    p_run.add_argument("command", nargs="?")
    p_run.add_argument("args", nargs=argparse.REMAINDER)
    p_run.add_argument("--cwd")
    p_run.add_argument("--yes", "-y", action="store_true")

    p_cfg = sub.add_parser("config", help="Read/write/list config values")
    p_cfg.add_argument("--set-key", dest="set_key")
    p_cfg.add_argument("--set-model", dest="set_model")
    p_cfg.add_argument("--set-theme", dest="set_theme", choices=["dark", "light", "system"])
    cfg_sub = p_cfg.add_subparsers(dest="config_cmd")
    cfg_get = cfg_sub.add_parser("get")
    cfg_get.add_argument("key")
    cfg_set = cfg_sub.add_parser("set")
    cfg_set.add_argument("key")
    cfg_set.add_argument("value")
    cfg_unset = cfg_sub.add_parser("unset")
    cfg_unset.add_argument("key")
    cfg_sub.add_parser("list")
    cfg_sub.add_parser("path")

    p_status = sub.add_parser("status", help="Show local status")
    p_status.add_argument("--path")

    p_doctor = sub.add_parser("doctor", help="Run local diagnostics")
    p_doctor.add_argument("--workspace")

    p_login = sub.add_parser("login", help="Save a provider API key")
    p_login.add_argument("--api-key")
    p_login.add_argument("--api-key-stdin", action="store_true")
    p_login.add_argument("--provider", choices=KNOWN_PROVIDERS)

    p_logout = sub.add_parser("logout", help="Remove a provider API key")
    p_logout.add_argument("--provider", choices=KNOWN_PROVIDERS)

    p_auth = sub.add_parser("auth", help="Manage authentication credentials")
    auth_sub = p_auth.add_subparsers(dest="auth_cmd")
    for name in ("status", "get", "clear"):
        p = auth_sub.add_parser(name)
        p.add_argument("--provider", choices=KNOWN_PROVIDERS)
    p_auth_set = auth_sub.add_parser("set")
    p_auth_set.add_argument("--provider", choices=KNOWN_PROVIDERS)
    p_auth_set.add_argument("--api-key")
    p_auth_set.add_argument("--api-key-stdin", action="store_true")
    auth_sub.add_parser("list")

    p_model = sub.add_parser("model", help="Resolve or list models")
    model_sub = p_model.add_subparsers(dest="model_cmd")
    p_model_list = model_sub.add_parser("list")
    p_model_list.add_argument("--provider", choices=KNOWN_PROVIDERS)
    p_model_resolve = model_sub.add_parser("resolve")
    p_model_resolve.add_argument("model", nargs="?")
    p_model_resolve.add_argument("--provider", choices=KNOWN_PROVIDERS)
    p_model_resolve.add_argument("--json", action="store_true")

    p_models = sub.add_parser("models", help="List known models")
    p_models.add_argument("--provider", choices=KNOWN_PROVIDERS)

    p_sandbox = sub.add_parser("sandbox", help="Evaluate sandbox policy decisions")
    sandbox_sub = p_sandbox.add_subparsers(dest="sandbox_cmd")
    p_check = sandbox_sub.add_parser("check")
    p_check.add_argument("command")
    p_check.add_argument("--json", action="store_true")

    p_apply = sub.add_parser("apply", help="Apply a patch file or stdin")
    p_apply.add_argument("patch_file", nargs="?")
    p_apply.add_argument("--check", action="store_true")
    p_apply.add_argument("--cwd")

    p_review = sub.add_parser("review", help="Run an LLM review over git diff")
    p_review.add_argument("--cached", action="store_true")

    p_sessions = sub.add_parser("sessions", help="List saved sessions")
    p_sessions.add_argument("--json", action="store_true")

    for name in ("resume", "fork"):
        p = sub.add_parser(name, help=f"{name.capitalize()} a saved session")
        p.add_argument("session_id", nargs="?")
        p.add_argument("--last", action="store_true")
        p.add_argument("--json", action="store_true")

    p_init = sub.add_parser("init", help="Create a default AGENTS.md")
    p_init.add_argument("--workspace")
    p_init.add_argument("--force", action="store_true")

    for name in sorted(NOT_IMPLEMENTED_COMMANDS):
        p = sub.add_parser(name, help="Compatibility placeholder")
        p.add_argument("args", nargs=argparse.REMAINDER)

    sub.add_parser("help", help="Print help")
    return parser


def cli_main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    config = load_config()
    if args.global_provider:
        config.provider = args.global_provider
    if args.model:
        config.model = args.model

    handlers = {
        "chat": cmd_chat,
        "exec": cmd_exec,
        "files": cmd_files,
        "search": cmd_search,
        "run": cmd_run,
        "config": cmd_config,
        "status": cmd_status,
        "doctor": cmd_doctor,
        "login": cmd_login,
        "logout": cmd_logout,
        "auth": cmd_auth,
        "model": cmd_model,
        "models": cmd_models,
        "sandbox": cmd_sandbox,
        "apply": cmd_apply,
        "review": cmd_review,
        "sessions": cmd_sessions,
        "resume": cmd_resume,
        "fork": cmd_fork,
        "init": cmd_init,
        **{name: cmd_stub for name in NOT_IMPLEMENTED_COMMANDS},
    }
    if args.cmd == "help" or args.cmd is None:
        parser.print_help()
        return 0
    handler = handlers.get(args.cmd)
    if handler:
        return handler(args, config)
    parser.print_help()
    return 0


__all__ = ["cli_main"]
