from __future__ import annotations

from dataclasses import asdict

from deepseek_tui.shell import classify_command


def check_command(command: str) -> dict[str, str | bool]:
    decision = classify_command(command)
    return asdict(decision)
