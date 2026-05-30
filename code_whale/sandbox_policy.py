from __future__ import annotations

from dataclasses import asdict

from code_whale.shell import classify_command


def check_command(command: str) -> dict[str, str | bool]:
    decision = classify_command(command)
    return asdict(decision)
