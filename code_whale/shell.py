"""
文件名: shell.py
模块名: code_whale.shell
作者: Code Whale Team
版本号: 1.2.0
创建日期: 2024
修改日期: 2026-05-26
功能描述: Shell 命令执行与审批策略模块。提供命令危险模式分类（含链式/注入检测）、
         白名单审批流程、PowerShell 子进程启动与输出采集功能。
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


_DANGEROUS_RE = re.compile(
    r"\bRemove-Item\b"
    r"|\bMove-Item\b"
    r"|\bSet-Content\b"
    r"|\bAdd-Content\b"
    r"|\bOut-File\b"
    r"|\bNew-Item\b"
    r"|\bCopy-Item\b"
    r"|\bInvoke-WebRequest\b"
    r"|\bStart-Process\b"
    r"|\bgit\s+reset\b"
    r"|\bgit\s+checkout\b"
    r"|\bgit\s+clean\b"
    r"|\bgit\s+restore\b"
    r"|\bpip\s+install\b"
    r"|\bnpm\s+install\b"
    r"|\bdel\b"
    r"|\brm\b"
    r"|\biwr\b"
    r"|\bcurl\b"
    r"|\bwget\b",
    re.IGNORECASE,
)

_CHAIN_OR_WRITE_RE = re.compile(r"&&|\|\||;|>>|>|\||`")

_CHAIN_EXTENDED_RE = re.compile(
    r"\$\("
    r"|\$\{"
    r"|(?<!&)&(?!&)"
    r"|\n|\r"
    r"|\\n|\\r"
    r"|\x00"
    r"|\bInvoke-Expression\b"
    r"|\bIEX\b"
    r"|\bInvoke-Eval\b"
    r"|\[Convert\]::FromBase64"
    r"|\[System\.Reflection\.Assembly\]::Load"
    r"|\bStart-BitsTransfer\b"
    r"|--outfile\s*="
    r"|--output\s*="
    r"|>.*\d+[>&]",
    re.IGNORECASE,
)

_MAX_COMMAND_LENGTH = 8192

_READ_ONLY_RE = re.compile(
    r"^\s*Get-ChildItem(?:\s|$)"
    r"|^\s*Get-Location\s*$"
    r"|^\s*Get-Content\s+"
    r"|^\s*Select-String\s+"
    r"|^\s*python\s+--version\s*$"
    r"|^\s*python\s+-m\s+pip\s+show\s+[\w.\-]+(?:\s|$)"
    r"|^\s*python\s+-m\s+pip\s+list(?:\s|$)"
    r"|^\s*git\s+status(?:\s|$)"
    r"|^\s*git\s+diff(?:\s|$)"
    r"|^\s*git\s+log(?:\s|$)"
    r"|^\s*dir(?:\s|$)"
    r"|^\s*ls(?:\s|$)"
    r"|^\s*pwd\s*$"
    r"|^\s*rg(?:\s|$)",
    re.IGNORECASE,
)


@dataclass(slots=True)
class CommandDecision:
    command: str
    safe: bool
    reason: str


@dataclass(slots=True)
class PendingCommand:
    id: str
    command: str
    cwd: str
    reason: str


class ShellRunner:
    """
    类名: ShellRunner
    功能描述: Shell 命令执行器，管理待审批命令队列并提供子进程执行能力。
    属性:
        cwd (str): 当前工作目录。
        pending (dict[str, PendingCommand]): 待审批命令字典（id -> PendingCommand）。
    方法:
        set_cwd(cwd): 切换工作目录。
        prepare(command): 分类并准备命令，安全命令直接返回 CommandDecision，危险命令创建 PendingCommand。
        approve(command_id, approved): 审批待执行的命令。
        run(command, on_output, cwd): 在子进程中执行 PowerShell 命令并实时回调输出。
    """

    def __init__(self, cwd: str | None = None) -> None:
        self.cwd = str(Path(cwd or Path.cwd()).resolve())
        self.pending: dict[str, PendingCommand] = {}

    def set_cwd(self, cwd: str) -> str:
        """
        函数名: set_cwd
        参数:
            cwd (str): 新的工作目录路径。
        返回值:
            str: 解析后的工作目录绝对路径。
        功能描述: 切换 ShellRunner 的工作目录，验证路径存在且为目录。
        """

        resolved = Path(cwd).expanduser().resolve()
        if not resolved.exists() or not resolved.is_dir():
            raise ValueError(f"Working directory does not exist: {resolved}")
        self.cwd = str(resolved)
        return self.cwd

    def prepare(self, command: str) -> CommandDecision | PendingCommand:
        """
        函数名: prepare
        参数:
            command (str): 待分类的命令行文本。
        返回值:
            CommandDecision | PendingCommand: 安全命令返回 CommandDecision，危险命令创建 PendingCommand。
        功能描述: 对命令进行危险模式分类，安全命令可直接执行，危险命令创建待审批条目。
        """

        command = command.strip()
        decision = classify_command(command)
        if decision.safe:
            return decision

        item = PendingCommand(
            id=str(uuid.uuid4()),
            command=command,
            cwd=self.cwd,
            reason=decision.reason,
        )
        self.pending[item.id] = item
        return item

    def approve(self, command_id: str, approved: bool) -> PendingCommand | None:
        """
        函数名: approve
        参数:
            command_id (str): 待审批的命令 ID。
            approved (bool): True 批准执行，False 拒绝。
        返回值:
            PendingCommand | None: 批准时返回命令对象，拒绝或 ID 不存在时返回 None。
        功能描述: 根据用户决定批准或拒绝一条挂起的命令。
        """

        item = self.pending.pop(command_id, None)
        if item is None:
            return None
        if not approved:
            return item
        return item

    def run(
        self,
        command: str,
        on_output: Callable[[str, str], None],
        cwd: str | None = None,
    ) -> int:
        """
        函数名: run
        参数:
            command (str): 待执行的 PowerShell 命令。
            on_output (Callable[[str, str], None]): 输出回调，参数为 (stream_name, line)。
            cwd (str | None): 可选的工作目录，为 None 时使用 self.cwd。
        返回值:
            int: 子进程退出码。
        功能描述: 在 PowerShell 子进程中执行指定命令，通过双线程分别读取 stdout/stderr 并回调。
        """

        process = subprocess.Popen(
            [_powershell_executable(), "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
            cwd=cwd or self.cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        assert process.stdout is not None
        assert process.stderr is not None

        def pump(stream_name: str, pipe: Any) -> None:
            for line in pipe:
                on_output(stream_name, line.rstrip("\n"))

        stdout_thread = threading.Thread(target=pump, args=("stdout", process.stdout), daemon=True)
        stderr_thread = threading.Thread(target=pump, args=("stderr", process.stderr), daemon=True)
        stdout_thread.start()
        stderr_thread.start()

        returncode = process.wait()
        stdout_thread.join(timeout=1)
        stderr_thread.join(timeout=1)
        return returncode


def classify_command(command: str) -> CommandDecision:
    """
    函数名: classify_command
    参数:
        command (str): 待分类的命令行文本。
    返回值:
        CommandDecision: 包含命令、安全性及分类原因的决策对象。
    功能描述: 使用预编译正则对命令进行危险模式分类，依次检查命令长度、null 字节、
             危险模式、链式/重定向模式、扩展注入模式和只读白名单模式。
    """

    if not command.strip():
        return CommandDecision(command, False, "Empty command")

    if len(command) > _MAX_COMMAND_LENGTH:
        return CommandDecision(
            command, False, f"Command exceeds maximum length ({_MAX_COMMAND_LENGTH} characters)"
        )

    if "\x00" in command:
        return CommandDecision(command, False, "Command contains null bytes")

    if _DANGEROUS_RE.search(command):
        return CommandDecision(command, False, "Command matches a mutation or high-risk pattern")

    if _CHAIN_OR_WRITE_RE.search(command):
        return CommandDecision(command, False, "Chained, piped, or redirected commands require approval")

    if _CHAIN_EXTENDED_RE.search(command):
        return CommandDecision(command, False, "Command contains suspicious chaining, subshell, or code-injection patterns")

    if _READ_ONLY_RE.search(command):
        return CommandDecision(command, True, "Command matches the read-only whitelist")

    return CommandDecision(command, False, "Command is not on the read-only whitelist")


def _powershell_executable() -> str:
    """
    函数名: _powershell_executable
    返回值:
        str: 系统中可用的 PowerShell 可执行文件路径。
    功能描述: 按优先级查找 PowerShell 可执行文件（pwsh > powershell > 系统路径）。
    """

    for name in ("powershell.exe", "powershell", "pwsh.exe", "pwsh"):
        found = shutil.which(name)
        if found:
            return found

    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    candidates = (
        Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe",
        Path(system_root) / "Sysnative" / "WindowsPowerShell" / "v1.0" / "powershell.exe",
    )
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)

    raise FileNotFoundError("PowerShell executable was not found")
