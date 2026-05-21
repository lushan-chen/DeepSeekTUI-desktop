"""
文件名: main.py
作者: DeepSeek TUI Team
版本号: 2.0.0
创建日期: 2024
修改日期: 2026-05-17
功能描述: DeepSeek TUI 统一入口点。根据命令行参数选择三种运行模式之一：
          1) 无参数          → 启动桌面 GUI（PySide6）
          2) --core          → 启动 JSONL 管道子进程模式（供 GUI 内部调用）
          3) 子命令(CLI)     → 启动命令行模式（chat/files/search/run/config/status）

项目名: DeepSeek TUI
功能描述: 基于 DeepSeek API 的桌面 AI 编程助手，支持 GUI 与 CLI 双形态。
"""
from __future__ import annotations

import sys

from deepseek_tui.app import run_app
from deepseek_tui.cli import cli_main
from deepseek_tui.core import run_core


def _is_core_mode() -> bool:
    """
    函数名: _is_core_mode
    返回值: bool — 是否为 --core 管道模式
    功能描述: 检查 sys.argv 中是否包含 --core 标志。
    """
    return "--core" in sys.argv


def _has_cli_subcommand() -> bool:
    """
    函数名: _has_cli_subcommand
    返回值: bool — 是否存在 CLI 子命令或帮助标志
    功能描述: 判断第一个非 --core 参数是否为已知子命令或 --help/-h。
    """
    subcommands = {
        "apply",
        "app-server",
        "auth",
        "chat",
        "completion",
        "completions",
        "config",
        "doctor",
        "eval",
        "exec",
        "features",
        "files",
        "fork",
        "help",
        "init",
        "login",
        "logout",
        "mcp",
        "mcp-server",
        "metrics",
        "model",
        "models",
        "resume",
        "review",
        "run",
        "sandbox",
        "search",
        "serve",
        "sessions",
        "setup",
        "status",
        "thread",
        "update",
    }
    value_options = {"--config", "--profile", "--provider", "--model", "--output-mode", "--log-level", "--telemetry", "--approval-policy", "--sandbox-mode", "--api-key", "--base-url", "--workspace", "-w", "-p", "--prompt"}
    flag_options = {"--mouse-capture", "--no-mouse-capture", "--skip-onboarding", "--yolo"}
    skip_next = False
    for arg in sys.argv[1:]:
        if skip_next:
            skip_next = False
            continue
        if arg == "--core":
            continue
        if arg in ("--help", "-h"):
            return True
        if arg in value_options:
            skip_next = True
            continue
        if any(arg.startswith(f"{option}=") for option in value_options):
            continue
        if arg in flag_options:
            continue
        if arg.startswith("-"):
            return False
        return arg in subcommands
    return False


def main() -> int:
    """
    函数名: main
    返回值: 进程退出码
    功能描述: 程序总入口。按优先级分发：
              --core → 管道子进程
              子命令 → CLI 模式
              其他   → 桌面 GUI
    """
    if _is_core_mode():
        return run_core()

    if _has_cli_subcommand():
        return cli_main()

    return run_app()


if __name__ == "__main__":
    raise SystemExit(main())
