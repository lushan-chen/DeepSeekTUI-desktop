"""
文件名: update_manager.py
模块名: code_whale.update_manager
作者: Code Whale Team
版本号: 1.0.0
创建日期: 2026-05-29
功能描述: 自动更新管理器，通过 Git 实现从 GitHub 仓库拉取最新版本。
         支持版本检查、代码拉取、更新状态查询等功能。
"""

from __future__ import annotations

import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests


@dataclass(slots=True)
class UpdateStatus:
    """
    类名: UpdateStatus
    功能描述: 表示更新操作的状态和结果。
    属性:
        success (bool): 更新是否成功。
        message (str): 更新结果描述信息。
        current_version (str): 当前版本号。
        latest_version (str): 最新可用版本号。
        has_update (bool): 是否有可用更新。
    """

    success: bool = False
    message: str = ""
    current_version: str = "2.0.0"
    latest_version: str = ""
    has_update: bool = False


class UpdateManager:
    """
    类名: UpdateManager
    功能描述: 管理 Code Whale 的自动更新流程，包括版本检查、Git 拉取、进度通知等。
    属性:
        repo_url (str): GitHub 仓库地址。
        app_root (Path): 应用程序根目录。
        progress_callback (Callable | None): 进度回调函数。
    方法:
        check_for_updates(): 检查是否有可用更新。
        perform_update(): 执行 Git pull 更新。
        _run_git_command(): 执行 Git 命令。
    """

    def __init__(
        self,
        repo_url: str = "https://github.com/example/code-whale.git",
        app_root: Path | None = None,
        progress_callback: Callable[[str], None] | None = None,
    ) -> None:
        """
        函数名: __init__
        参数:
            repo_url (str): GitHub 仓库 URL。
            app_root (Path | None): 应用程序根目录，默认为项目根目录。
            progress_callback (Callable | None): 进度回调函数，接收日志字符串。
        返回值: 无
        功能描述: 初始化更新管理器。
        """

        self.repo_url = repo_url
        self.app_root = app_root or self._find_app_root()
        self.progress_callback = progress_callback

    def _find_app_root(self) -> Path:
        """
        函数名: _find_app_root
        参数: 无
        返回值:
            Path: 应用程序根目录路径。
        功能描述: 自动定位应用程序根目录（寻找包含 main.py 或 .git 的目录）。
        """

        current = Path(__file__).resolve().parent
        for _ in range(5):
            if (current / "main.py").exists() or (current / ".git").exists():
                return current
            parent = current.parent
            if parent == current:
                break
            current = parent
        return Path(__file__).resolve().parent.parent

    def _log(self, message: str) -> None:
        """
        函数名: _log
        参数:
            message (str): 日志信息。
        返回值: 无
        功能描述: 发送日志到回调函数（如有）。
        """

        if self.progress_callback:
            self.progress_callback(message)

    def _run_git_command(self, args: list[str], cwd: Path | None = None) -> tuple[bool, str]:
        """
        函数名: _run_git_command
        参数:
            args (list[str]): Git 命令参数列表。
            cwd (Path | None): 工作目录，默认为 app_root。
        返回值:
            tuple[bool, str]: (是否成功, 输出信息)。
        功能描述: 执行 Git 命令并返回结果。
        """

        try:
            result = subprocess.run(
                ["git"] + args,
                cwd=cwd or self.app_root,
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode == 0:
                return True, result.stdout.strip()
            return False, result.stderr.strip() or result.stdout.strip()
        except subprocess.TimeoutExpired:
            return False, "命令执行超时（120秒）"
        except FileNotFoundError:
            return False, "未找到 git 命令，请确保已安装 Git"
        except Exception as exc:
            return False, f"执行失败: {exc}"

    def check_for_updates(self) -> UpdateStatus:
        """
        函数名: check_for_updates
        参数: 无
        返回值:
            UpdateStatus: 更新状态对象。
        功能描述: 检查远程仓库是否有新的提交（版本更新）。
        """

        self._log("正在检查更新...")

        has_git, _ = self._run_git_command(["--version"])
        if not has_git:
            return UpdateStatus(success=False, message="未安装 Git，无法检查更新")

        is_repo, _ = self._run_git_command(["rev-parse", "--is-inside-work-tree"])
        if not is_repo:
            return UpdateStatus(success=False, message="当前目录不是 Git 仓库")

        success, remote_url = self._run_git_command(["remote", "get-url", "origin"])
        self._log(f"远程仓库: {remote_url}")

        self._log("正在获取远程更新信息...")
        success, fetch_output = self._run_git_command(["fetch", "--all"])
        if not success:
            return UpdateStatus(success=False, message=f"获取远程信息失败: {fetch_output}")

        success, count_output = self._run_git_command(
            ["rev-list", "--count", "HEAD..origin/HEAD"]
        )
        if success:
            ahead_count = int(count_output) if count_output.isdigit() else 0
            if ahead_count > 0:
                self._log(f"发现 {ahead_count} 个新提交可用")
                return UpdateStatus(
                    success=True,
                    message=f"发现 {ahead_count} 个新提交可用",
                    has_update=True,
                )

        self._log("当前已是最新版本")
        return UpdateStatus(success=True, message="当前已是最新版本", has_update=False)

    def perform_update(self) -> UpdateStatus:
        """
        函数名: perform_update
        参数: 无
        返回值:
            UpdateStatus: 更新结果对象。
        功能描述: 执行 git pull 拉取最新版本，并处理可能的冲突。
        """

        self._log("开始更新...")

        success, output = self._run_git_command(["stash", "push", "-m", "auto-stash before update"])
        if success:
            self._log("已暂存本地修改")

        success, pull_output = self._run_git_command(["pull", "--rebase"])
        if not success:
            if "conflict" in pull_output.lower():
                self._log("更新失败：存在代码冲突，请手动解决")
                return UpdateStatus(
                    success=False,
                    message=f"更新冲突: {pull_output}",
                )
            self._log(f"更新失败: {pull_output}")
            return UpdateStatus(success=False, message=f"更新失败: {pull_output}")

        self._log("代码更新成功")

        if output and "Already up to date" in output:
            self._log("当前已是最新版本")
            return UpdateStatus(success=True, message="当前已是最新版本", has_update=False)

        self._log("更新完成，请重启程序以应用新版本")
        return UpdateStatus(
            success=True,
            message="更新完成，请重启程序以应用新版本",
            has_update=True,
        )

    def update_async(self, callback: Callable[[UpdateStatus], None] | None = None) -> None:
        """
        函数名: update_async
        参数:
            callback (Callable | None): 更新完成后的回调函数。
        返回值: 无
        功能描述: 在后台线程中执行更新操作，避免阻塞 UI。
        """

        def _worker() -> None:
            status = self.perform_update()
            if callback:
                callback(status)

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()

    def check_async(self, callback: Callable[[UpdateStatus], None] | None = None) -> None:
        """
        函数名: check_async
        参数:
            callback (Callable | None): 检查完成后的回调函数。
        返回值: 无
        功能描述: 在后台线程中检查更新，避免阻塞 UI。
        """

        def _worker() -> None:
            status = self.check_for_updates()
            if callback:
                callback(status)

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
