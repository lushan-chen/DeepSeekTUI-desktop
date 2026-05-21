from __future__ import annotations

import shlex
from dataclasses import dataclass


COMMANDS: dict[str, str] = {
    "help": "Show available desktop commands.",
    "open": "Open a project file in the editor. Usage: /open <path>",
    "files": "Refresh and list workspace files.",
    "search": "Search text in the current project. Usage: /search <text>",
    "run": "Run a PowerShell command through the approval policy. Usage: /run <command>",
    "edit": "Ask AI to propose a patch for the current project. Usage: /edit <instruction>",
    "diff": "Show the current pending patch.",
    "apply": "Apply the current pending patch.",
    "plan": "Plan mode: AI analyzes without executing. Usage: /plan <instruction>",
    "discard": "Discard the current pending patch.",
    "model": "Switch the active model. Usage: /model <model_name>",
    "theme": "Switch the UI theme. Usage: /theme <dark|light>",
    "compact": "Compact chat history, keeping only the last N rounds. Usage: /compact [N]",
    "clear": "Clear the chat output.",
    "status": "Show workspace, model, and command policy status.",
}


@dataclass(slots=True)
class SlashCommand:
    name: str
    args: str
    tokens: list[str]


def parse_slash_command(text: str) -> SlashCommand | None:
    stripped = text.strip()
    if not stripped.startswith("/"):
        return None
    body = stripped[1:]
    if not body:
        return SlashCommand("", "", [])
    parts = body.split(maxsplit=1)
    name = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""
    try:
        tokens = shlex.split(args, posix=False)
    except ValueError:
        tokens = args.split()
    return SlashCommand(name, args, tokens)


def help_text() -> str:
    return "\n".join(f"/{name} - {description}" for name, description in COMMANDS.items())
