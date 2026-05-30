"""
文件名: patcher.py
模块名: code_whale.patcher
作者: Code Whale Team
版本号: 1.1.0
创建日期: 2024
修改日期: 2026-05-26
功能描述: 补丁管理模块。提供文件变更提案、预览（unified diff）和应用功能，
         支持单文件/多文件补丁、并发修改检测、路径沙箱安全校验。
         包含 FileChange、PendingPatch 数据类和 PatchManager 管理器，
         负责文件变更的提案、diff 预览生成、安全应用与丢弃操作。
"""

from __future__ import annotations

import difflib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from code_whale.workspace import Workspace


@dataclass(slots=True)
class FileChange:
    """
    类名: FileChange
    功能描述: 单个文件的变更记录，包含变更前后的完整内容。
    属性:
        path (str): 工作区相对路径。
        before (str): 变更前的文件内容（新文件为空字符串）。
        after (str): 变更后的文件内容。
    """

    path: str
    before: str
    after: str


@dataclass(slots=True)
class PendingPatch:
    """
    类名: PendingPatch
    功能描述: 待应用的补丁，包含一组文件变更和元信息。
         支持生成 unified diff 预览，使用生成器模式降低大文件内存开销。
    属性:
        id (str): 补丁唯一标识。
        instruction (str): 变更说明/指令。
        changes (list[FileChange]): 文件变更列表。
    方法:
        to_diff(): 生成 unified diff 格式的预览文本。
    """

    id: str
    instruction: str
    changes: list[FileChange]

    def to_diff(self) -> str:
        """
        函数名: to_diff
        参数: 无
        返回值:
            str: unified diff 格式的预览文本；无变更时返回空字符串。
        功能描述: 将所有文件变更转换为 unified diff 格式。
                 使用内部生成器逐文件产出 diff 片段，避免中间列表的内存开销，
                 对大文件和多文件场景显著降低内存峰值。
        """
        return "".join(self._iter_diff_parts()).rstrip("\n")

    def _iter_diff_parts(self) -> Iterator[str]:
        """
        函数名: _iter_diff_parts
        参数: 无
        返回值:
            Iterator[str]: 逐段产出 diff 文本片段的生成器。
        功能描述: 遍历每个 FileChange，以生成器方式逐段产出 unified diff 文本。
                 避免将全部 diff 行物化为中间列表，降低大文件场景的内存峰值。
        """
        for change in self.changes:
            before_lines = change.before.splitlines()
            after_lines = change.after.splitlines()
            diff_lines = difflib.unified_diff(
                before_lines,
                after_lines,
                fromfile=f"a/{change.path}",
                tofile=f"b/{change.path}",
                lineterm="",
            )
            first = next(diff_lines, None)
            if first is not None:
                yield first
                yield "\n"
                for line in diff_lines:
                    yield line
                    yield "\n"
            elif before_lines == after_lines:
                yield f"--- a/{change.path}\n+++ b/{change.path}\n"


class PatchManager:
    """
    类名: PatchManager
    功能描述: 补丁管理器。管理文件变更的提案、预览、应用和丢弃操作。
         apply() 方法通过单次 resolve() 和直接文件读写消除冗余 I/O，
         对每个文件仅调用一次 resolve()，验证阶段跳过 is_text_file 检查。
    属性:
        workspace (Workspace): 工作区实例。
        pending (PendingPatch | None): 当前待应用的补丁。
    方法:
        propose_replace_file(patch_id, path, after, instruction): 提案单文件替换。
        propose_replace_files(patch_id, changes, instruction): 提案多文件替换。
        set_pending(patch): 直接设置待应用补丁。
        apply(patch_id): 应用待处理补丁到磁盘。
        discard(): 丢弃待处理补丁并返回。
        clear(): 静默清除待处理补丁。
    """

    def __init__(self, workspace: Workspace) -> None:
        """
        函数名: __init__
        参数:
            workspace (Workspace): 工作区实例。
        返回值: 无
        功能描述: 初始化补丁管理器，绑定工作区。
        """
        self.workspace = workspace
        self.pending: PendingPatch | None = None

    def propose_replace_file(
        self, patch_id: str, path: str, after: str, instruction: str,
    ) -> PendingPatch:
        """
        函数名: propose_replace_file
        参数:
            patch_id (str): 补丁唯一标识。
            path (str): 目标文件的相对路径。
            after (str): 变更后的文件内容。
            instruction (str): 变更说明。
        返回值:
            PendingPatch: 创建的待应用补丁。
        功能描述: 创建单文件替换补丁提案，委托给 propose_replace_files 实现。
        """
        return self.propose_replace_files(patch_id, [(path, after)], instruction)

    def propose_replace_files(
        self,
        patch_id: str,
        changes: list[tuple[str, str]],
        instruction: str,
    ) -> PendingPatch:
        """
        函数名: propose_replace_files
        参数:
            patch_id (str): 补丁唯一标识。
            changes (list[tuple[str, str]]): (路径, 新内容) 元组列表。
            instruction (str): 变更说明。
        返回值:
            PendingPatch: 创建的待应用补丁。
        功能描述: 创建多文件替换补丁提案。读取各文件当前内容作为 before 快照，
                 校验路径非空且无重复，将补丁设为当前待处理状态。
        """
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
        """
        函数名: set_pending
        参数:
            patch (PendingPatch): 要设置的待应用补丁。
        返回值:
            PendingPatch: 已设置的补丁。
        功能描述: 直接设置待应用补丁，验证所有变更路径在工作区内合法。
        """
        for change in patch.changes:
            self.workspace.resolve(change.path)
        self.pending = patch
        return patch

    def apply(self, patch_id: str | None = None) -> PendingPatch:
        """
        函数名: apply
        参数:
            patch_id (str | None): 可选的补丁 ID 校验值。
        返回值:
            PendingPatch: 已应用的补丁。
        功能描述: 将待处理补丁应用到磁盘。对每个文件：
                 1. 仅调用一次 resolve() 获取绝对路径（消除原先 3 次 resolve 的冗余）；
                 2. 新建文件场景仅检查文件是否仍不存在，跳过完整读取；
                 3. 已有文件场景直接用 resolved.read_text() 验证，
                    跳过 workspace.read_text() 的 is_text_file 检查（减少一次磁盘 I/O）；
                 4. 使用预解析的 resolved 路径直接写入，避免 write_text() 再次 resolve。
                 应用完成后清除待处理状态。
        """
        if self.pending is None:
            raise ValueError("No pending patch")
        if patch_id and patch_id != self.pending.id:
            raise ValueError(f"Pending patch id mismatch: {patch_id}")
        patch = self.pending
        for change in patch.changes:
            resolved = self.workspace.resolve(change.path)
            if change.before == "":
                if resolved.exists():
                    raise ValueError(
                        f"File changed since preview was created: {change.path}"
                    )
            else:
                if not resolved.exists():
                    raise ValueError(
                        f"File changed since preview was created: {change.path}"
                    )
                current = resolved.read_text(encoding="utf-8", errors="replace")
                if current != change.before:
                    raise ValueError(
                        f"File changed since preview was created: {change.path}"
                    )
            resolved.parent.mkdir(parents=True, exist_ok=True)
            resolved.write_text(change.after, encoding="utf-8")
        self.pending = None
        return patch

    def discard(self) -> PendingPatch:
        """
        函数名: discard
        参数: 无
        返回值:
            PendingPatch: 被丢弃的补丁。
        功能描述: 丢弃当前待处理补丁并返回该补丁对象。无待处理补丁时抛出 ValueError。
        """
        if self.pending is None:
            raise ValueError("No pending patch")
        patch = self.pending
        self.pending = None
        return patch

    def clear(self) -> None:
        """
        函数名: clear
        参数: 无
        返回值: 无
        功能描述: 静默清除当前待处理补丁，无论是否存在。
        """
        self.pending = None


def normalize_change_path(path: str | Path) -> str:
    """
    函数名: normalize_change_path
    参数:
        path (str | Path): 待规范化的文件路径。
    返回值:
        str: 规范化后的相对路径（正斜杠分隔，无前导斜杠）。
    功能描述: 将路径中的反斜杠替换为正斜杠并去除前导斜杠，用于统一路径表示。
    """
    return str(path).replace("\\", "/").lstrip("/")
