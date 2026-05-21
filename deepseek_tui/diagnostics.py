from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from deepseek_tui.auth import key_state
from deepseek_tui.config import AppConfig
from deepseek_tui.config_provider import KNOWN_PROVIDERS, terminal_config_dir, terminal_config_path


@dataclass(slots=True)
class DiagnosticReport:
    lines: list[str]
    ok: bool


def build_diagnostic_report(config: AppConfig, workspace: str | Path) -> DiagnosticReport:
    root = Path(workspace).resolve()
    lines = [
        "DeepSeek TUI Doctor",
        "==================",
        "",
        "Version Information:",
        "  deepseek-tui-python: local",
        f"  python: {sys.version.split()[0]}",
        "",
        "Configuration:",
        f"  config path: {terminal_config_path()}",
        f"  config exists: {'yes' if terminal_config_path().exists() else 'no'}",
        f"  provider: {config.provider}",
        f"  model: {config.model}",
        f"  base_url: {config.base_url}",
        f"  workspace: {root}",
        "",
        "API Keys:",
    ]
    any_key = False
    for provider in KNOWN_PROVIDERS:
        configured, source = key_state(provider)
        any_key = any_key or configured
        mark = "✓" if configured else "·"
        lines.append(f"  {mark} {provider}: {'set' if configured else 'not set'} ({source})")
    lines.extend(
        [
            "",
            "Local Directories:",
            f"  mcp: {_dir_state(terminal_config_dir() / 'mcp.json')}",
            f"  skills: {_dir_state(terminal_config_dir() / 'skills')}",
            f"  tools: {_dir_state(terminal_config_dir() / 'tools')}",
            f"  sessions: {_dir_state(terminal_config_dir() / 'sessions')}",
            "",
            "Tool Dependencies:",
            f"  Python: {sys.executable}",
            f"  Node.js: {shutil.which('node') or 'not found'}",
            f"  git: {shutil.which('git') or 'not found'}",
            "",
            "All local checks complete.",
        ]
    )
    return DiagnosticReport(lines=lines, ok=any_key)


def _dir_state(path: Path) -> str:
    return "found" if path.exists() else "not found"
