"""
文件名: workspace.py
模块名: code_whale.workspace
作者: Code Whale Team
版本号: 1.2.0
创建日期: 2024
修改日期: 2026-05-26
功能描述: 工作区文件管理模块。提供文件浏览、文本读写、内容搜索功能，
         支持路径沙箱（限制在工作区根目录内）、路径遍历防护和文本文件类型检测。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".pytest_cache",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    ".venv",
    "venv",
}
TEXT_SUFFIXES = {
    ".bat",
    ".cfg",
    ".css",
    ".csv",
    ".html",
    ".ini",
    ".js",
    ".json",
    ".md",
    ".ps1",
    ".py",
    ".rst",
    ".toml",
    ".ts",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}
MAX_TEXT_BYTES = 1_000_000
MAX_PATH_LENGTH = 4096
_WINDOWS_DEVICE_PREFIXES = ("\\\\.\\", "\\\\?\\", "\\Device\\", "\\??\\")


def _validate_path_input(path: str | Path) -> None:
    """
    函数名: _validate_path_input
    参数:
        path (str | Path): 待验证的路径。
    返回值: 无
    功能描述: 对路径输入进行预检，拒绝包含 null 字节、超长、
             或 Windows 设备路径前缀的恶意路径，防止路径遍历攻击。
    """
    path_str = str(path)
    if "\x00" in path_str:
        raise ValueError("Path contains null bytes")
    if len(path_str) > MAX_PATH_LENGTH:
        raise ValueError(f"Path exceeds maximum length ({MAX_PATH_LENGTH} characters)")
    if path_str.startswith(_WINDOWS_DEVICE_PREFIXES):
        raise ValueError(f"Path uses a Windows device prefix: {path_str[:10]}")


@dataclass(slots=True)
class FileInfo:
    """
    类名: FileInfo
    功能描述: 工作区文件/目录信息。
    属性:
        path (str): 工作区相对路径。
        is_dir (bool): 是否为目录。
        size (int): 文件大小（字节），目录为 0。
    """

    path: str
    is_dir: bool
    size: int


class Workspace:
    """
    类名: Workspace
    功能描述: 工作区文件管理器。封装文件浏览、文本读写、内容搜索功能，所有路径操作限制在 root 目录内。
    属性:
        root (Path): 工作区根路径。
    方法:
        set_root(root): 设置工作区根路径。
        resolve(path): 将相对路径解析为受沙箱限制的绝对路径。
        list_files(max_items): 列出工作区内文件和目录。
        read_text(path): 读取文本文件内容。
        write_text(path, content): 写入文本文件内容。
        search(query, max_results): 搜索工作区文件内容。
    """

    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root or Path.cwd()).resolve()

    def set_root(self, root: str | Path) -> str:
        """
        函数名: set_root
        参数:
            root (str | Path): 新的工作区根路径。
        返回值:
            str: 解析后的根路径。
        功能描述: 更改工作区根路径，验证路径存在且为目录。
        """

        resolved = Path(root).expanduser().resolve()
        if not resolved.exists() or not resolved.is_dir():
            raise ValueError(f"Workspace does not exist: {resolved}")
        self.root = resolved
        return str(self.root)

    def resolve(self, path: str | Path) -> Path:
        """
        函数名: resolve
        参数:
            path (str | Path): 工作区相对路径或绝对路径。
        返回值:
            Path: 工作区内的绝对路径。
        功能描述: 将给定路径解析为工作区内的绝对路径。先对输入进行安全预检
                 （null 字节、超长、设备前缀），再确保解析后不超出 root 范围。
        """

        _validate_path_input(path)
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        resolved = candidate.resolve()
        try:
            resolved.relative_to(self.root)
        except ValueError as exc:
            raise ValueError(f"Path is outside workspace: {path}") from exc
        return resolved

    def list_files(self, max_items: int = 500) -> list[FileInfo]:
        """
        函数名: list_files
        参数:
            max_items (int): 最多返回的条目数。
        返回值:
            list[FileInfo]: 文件/目录信息列表。
        功能描述: 递归列出工作区内的文件和目录（跳过 .git 等忽略目录）。
        """

        items: list[FileInfo] = []
        for current, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [name for name in sorted(dirnames) if name not in IGNORED_DIRS]
            base = Path(current)
            for dirname in dirnames:
                path = base / dirname
                items.append(FileInfo(_relative(self.root, path), True, 0))
                if len(items) >= max_items:
                    return items
            for filename in sorted(filenames):
                path = base / filename
                if _ignored_file(path):
                    continue
                try:
                    size = path.stat().st_size
                except OSError:
                    size = 0
                items.append(FileInfo(_relative(self.root, path), False, size))
                if len(items) >= max_items:
                    return items
        return items

    def read_text(self, path: str | Path) -> str:
        """
        函数名: read_text
        参数:
            path (str | Path): 工作区相对文件路径。
        返回值:
            str: 文件文本内容。
        功能描述: 读取工作区中的文本文件，非文本文件会抛出 ValueError。
        """

        resolved = self.resolve(path)
        if not resolved.exists() or not resolved.is_file():
            raise ValueError(f"File does not exist: {path}")
        if not is_text_file(resolved):
            raise ValueError(f"File is not a supported text file: {path}")
        return resolved.read_text(encoding="utf-8", errors="replace")

    def write_text(self, path: str | Path, content: str) -> None:
        """
        函数名: write_text
        参数:
            path (str | Path): 工作区相对文件路径。
            content (str): 要写入的文本内容。
        返回值: 无
        功能描述: 将文本内容写入工作区文件，自动创建父目录。
        """

        resolved = self.resolve(path)
        resolved.parent.mkdir(parents=True, exist_ok=True)
        parent_resolved = resolved.parent.resolve()
        try:
            parent_resolved.relative_to(self.root)
        except ValueError as exc:
            raise ValueError(f"Parent directory escaped workspace after creation: {path}") from exc
        resolved.write_text(content, encoding="utf-8")

    def search(self, query: str, max_results: int = 200) -> list[dict[str, str | int]]:
        """
        函数名: search
        参数:
            query (str): 搜索关键词（大小写不敏感）。
            max_results (int): 最多返回的结果数。
        返回值:
            list[dict[str, str | int]]: 匹配结果列表，每项含 path、line、text。
        功能描述: 在工作区文本文件中搜索指定关键词。
        """

        query_lower = query.lower()
        results: list[dict[str, str | int]] = []
        if not query:
            return results
        for info in self.list_files(max_items=5000):
            if info.is_dir:
                continue
            path = self.resolve(info.path)
            if not is_text_file(path):
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as fh:
                    for index, line in enumerate(fh, start=1):
                        if query_lower in line.lower():
                            results.append({"path": info.path, "line": index, "text": line.strip()})
                            if len(results) >= max_results:
                                return results
            except OSError:
                continue
        return results


def is_text_file(path: Path) -> bool:
    """
    函数名: is_text_file
    参数:
        path (Path): 待检测的文件路径。
    返回值:
        bool: True 表示为可读文本文件。
    功能描述: 判断给定路径是否为可读文本文件（排除二进制、过大文件）。
    """

    try:
        if path.stat().st_size > MAX_TEXT_BYTES:
            return False
        sample = path.read_bytes()[:4096]
    except OSError:
        return False
    if b"\x00" in sample:
        return False
    if path.suffix.lower() in TEXT_SUFFIXES:
        return True
    try:
        sample.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _relative(root: Path, path: Path) -> str:
    return str(path.relative_to(root)).replace("\\", "/")


def _ignored_file(path: Path) -> bool:
    return path.name.endswith((".pyc", ".pyo", ".exe", ".dll", ".pyd"))
