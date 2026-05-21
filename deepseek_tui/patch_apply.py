from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class PatchApplyResult:
    returncode: int
    stdout: str
    stderr: str


def apply_patch_text(patch_text: str, cwd: str | Path, check_only: bool = False) -> PatchApplyResult:
    args = ["git", "apply"]
    if check_only:
        args.append("--check")
    process = subprocess.run(
        args,
        input=patch_text,
        cwd=str(cwd),
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    return PatchApplyResult(process.returncode, process.stdout, process.stderr)
