from __future__ import annotations

import difflib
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
            before_lines = change.before.splitlines()
            after_lines = change.after.splitlines()
            diff = list(difflib.unified_diff(
                before_lines,
                after_lines,
                fromfile=f"a/{change.path}",
                tofile=f"b/{change.path}",
                lineterm="",
            ))
            if diff:
                parts.append("\n".join(diff))
                parts.append("\n")
            elif before_lines == after_lines:
                parts.append(f"--- a/{change.path}\n+++ b/{change.path}\n")
        return "".join(parts).rstrip("\n")


class PatchManager:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace
        self.pending: PendingPatch | None = None

    def propose_replace_file(self, patch_id: str, path: str, after: str, instruction: str) -> PendingPatch:
        patch = self.propose_replace_files(patch_id, [(path, after)], instruction)
        return patch

    def propose_replace_files(
        self,
        patch_id: str,
        changes: list[tuple[str, str]],
        instruction: str,
    ) -> PendingPatch:
        file_changes: list[FileChange] = []
        seen: set[str] = set()
        for path, after in changes:
            normalized = normalize_change_path(path)
            if not normalized:
                raise ValueError("Patch path is empty")
            if normalized in seen:
                raise ValueError(f"Duplicate patch path: {normalized}")
            seen.add(normalized)
            before = ""
            resolved = self.workspace.resolve(normalized)
            if resolved.exists():
                before = self.workspace.read_text(normalized)
            file_changes.append(FileChange(normalized, before, after))
        if not file_changes:
            raise ValueError("Patch does not include any file changes")
        patch = PendingPatch(patch_id, instruction, file_changes)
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
            resolved = self.workspace.resolve(change.path)
            current = self.workspace.read_text(change.path) if resolved.exists() else ""
            if current != change.before:
                raise ValueError(f"File changed since preview was created: {change.path}")
            self.workspace.write_text(change.path, change.after)
        self.pending = None
        return patch

    def discard(self) -> PendingPatch:
        if self.pending is None:
            raise ValueError("No pending patch")
        patch = self.pending
        self.pending = None
        return patch

    def clear(self) -> None:
        self.pending = None


def normalize_change_path(path: str | Path) -> str:
    return str(path).replace("\\", "/").lstrip("/")
