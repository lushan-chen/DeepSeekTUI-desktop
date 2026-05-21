"""
文件名: app.py
作者: DeepSeek TUI Team
版本号: 2.0.0
创建日期: 2024
修改日期: 2026-05-17
功能描述: DeepSeek TUI 桌面应用启动入口（薄壳）。原 ~650 行 GUI 实现已拆分到
          `deepseek_tui/ui/` 包内的多个模块（main_window/chat_panel/...）。
          本文件仅保留向后兼容的 `run_app()` 函数，转发到新 UI 入口。

模块功能: 提供桌面 GUI 启动函数 `run_app()`，被 `main.py` 在无参数运行时调用。
"""
from __future__ import annotations

from .ui import run_app

__all__ = ["run_app"]
