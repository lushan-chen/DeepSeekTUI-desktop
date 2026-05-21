"""
文件名: __init__.py
模块名: deepseek_tui.ui
作者: DeepSeek TUI Refactor
版本号: 1.0.0
创建日期: 2026-05-17
功能描述: deepseek_tui.ui 包的入口，对外暴露 run_app 函数用于启动桌面 GUI。
         本包内部按职责拆分为多个 UI 组件模块。
"""

from __future__ import annotations

from deepseek_tui.ui.main_window import run_app

__all__ = ["run_app"]
