from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from deepseek_tui.workspace import Workspace


@dataclass(slots=True)
class FileChange:
    path: str
    before: str
    after: str


@dataclass(slots=True)
class PendingPatch:
    id: str
    instruction: str
    changes: list[FileChange]

    def to_diff(self) -> str:
        parts: list[str] = []
        for change in self.changes:
            parts.append(f"--- a/{change.path}")
            parts.append(f"+++ b/{change.path}")
            before_lines = change.before.splitlines()
            after_lines = change.after.splitlines()
            parts.append(f"@@ -1,{len(before_lines)} +1,{len(after_lines)} @@")
            parts.extend(f"-{line}" for line in before_lines)
            parts.extend(f"+{line}" for line in after_lines)
        return "\n".join(parts)


class PatchManager:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace
        self.pending: PendingPatch | None = None

    def propose_replace_file(self, patch_id: str, path: str, after: str, instruction: str) -> PendingPatch:
        before = ""
        resolved = self.workspace.resolve(path)
        if resolved.exists():
            before = self.workspace.read_text(path)
        patch = PendingPatch(patch_id, instruction, [FileChange(path, before, after)])
        self.pending = patch
        return patch

    def set_pending(self, patch: PendingPatch) -> PendingPatch:
        for change in patch.changes:
            self.workspace.resolve(change.path)
        self.pending = patch
        return patch

    def apply(self, patch_id: str | None = None) -> PendingPatch:
        if self.pending is None:
            raise ValueError("No pending patch")
        if patch_id and patch_id != self.pending.id:
            raise ValueError(f"Pending patch id mismatch: {patch_id}")
        patch = self.pending
        for change in patch.changes:
            self.workspace.write_text(change.path, change.after)
        self.pending = None
        return patch

    def discard(self) -> PendingPatch:
        if self.pending is None:
            raise ValueError("No pending patch")
        patch = self.pending
        self.pending = None
        return patch


def normalize_change_path(path: str | Path) -> str:
    return str(path).replace("\\", "/").lstrip("/")
