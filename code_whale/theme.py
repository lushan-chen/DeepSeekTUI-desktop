"""
文件名: theme.py
模块名: code_whale.theme
作者: Code Whale Refactor
版本号: 1.2.0
创建日期: 2026-05-17
修改日期: 2026-05-17
功能描述: 主题系统模块，集中管理桌面 UI 的样式表与颜色常量。
         提供暗色/亮色两套主题，并暴露统一的接口供 UI 组件查询样式与颜色。
         v1.2 增强了 focus 高亮、QComboBox 下拉、QGroupBox、滚动条等细节。
         本模块为 Code Whale 项目级 UI 基础设施，由 ui/* 子模块共享引用。
"""
from __future__ import annotations

from typing import Final


DARK_COLORS: Final[dict[str, str]] = {
    "bg_app": "#17212b",
    "bg_panel": "#1e2b37",
    "bg_card": "#223242",
    "bg_input": "#15202a",
    "bg_hover": "#37617f",
    "border": "#31475a",
    "border_strong": "#3b566b",
    "text_primary": "#dbe8f3",
    "text_title": "#f4fbff",
    "text_muted": "#8fb3c9",
    "accent": "#2d779f",
    "role_user": "#87c3ff",
    "role_assistant": "#dbe8f3",
    "role_system": "#8fb3c9",
    "role_error": "#e38d8d",
    "role_search": "#8fb3c9",
}

LIGHT_COLORS: Final[dict[str, str]] = {
    "bg_app": "#f5f7fa",
    "bg_panel": "#ffffff",
    "bg_card": "#eef3f8",
    "bg_input": "#ffffff",
    "bg_hover": "#dbe7f3",
    "border": "#cbd6e2",
    "border_strong": "#b3c2d1",
    "text_primary": "#1f2d3d",
    "text_title": "#0d1b2a",
    "text_muted": "#5a7591",
    "accent": "#1f78c4",
    "role_user": "#1f78c4",
    "role_assistant": "#1f2d3d",
    "role_system": "#5a7591",
    "role_error": "#c0392b",
    "role_search": "#5a7591",
}


_DARK_QSS: Final[str] = """
* { outline: none; }

QMainWindow, QDialog { background: #17212b; color: #dbe8f3; }
QMenuBar, QMenu { background: #203040; color: #dbe8f3; }
QMenuBar::item:selected, QMenu::item:selected { background: #2b465b; border-radius: 4px; }
QMenu::separator { height: 1px; background: #31475a; margin: 4px 12px; }

QWidget#Sidebar, QWidget#Activity {
    background: #1e2b37;
    border: none;
    border-radius: 6px;
}
QLabel { color: #dbe8f3; }
QLabel#AppTitle { color: #f4fbff; font-size: 19px; font-weight: 600; }
QLabel#PanelTitle { color: #f4fbff; font-size: 14px; font-weight: 600; }
QLabel#MetaTitle { color: #8fb3c9; font-size: 11px; }
QLabel#StatusLabel { color: #8fb3c9; font-size: 11px; padding: 2px 6px; }

QFrame#MetaBlock, QWidget#Panel, QFrame#Composer {
    background: #223242;
    border: 1px solid #31475a;
    border-radius: 6px;
}

QGroupBox {
    color: #c8ddeb;
    border: 1px solid #3b566b;
    border-radius: 6px;
    margin-top: 12px;
    padding: 14px 8px 8px 8px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 6px;
}

QTextEdit, QPlainTextEdit, QLineEdit, QListWidget, QTreeWidget,
QTabWidget::pane {
    background: #15202a;
    color: #dbe8f3;
    border: 1px solid #31475a;
    border-radius: 6px;
    selection-background-color: #2d779f;
    selection-color: #ffffff;
}
QTextEdit:focus, QPlainTextEdit:focus, QLineEdit:focus,
QListWidget:focus, QTreeWidget:focus {
    border: 1px solid #4ca0c8;
}

QComboBox {
    background: #15202a;
    color: #dbe8f3;
    border: 1px solid #31475a;
    border-radius: 6px;
    padding: 6px 28px 6px 8px;
    min-height: 22px;
}
QComboBox:focus { border: 1px solid #4ca0c8; }
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 22px;
    border-left: 1px solid #31475a;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
}
QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #8fb3c9;
    margin: 0 6px;
}
QComboBox QAbstractItemView {
    background: #1e2b37;
    color: #dbe8f3;
    border: 1px solid #3b566b;
    selection-background-color: #2d779f;
    selection-color: #ffffff;
    outline: none;
    padding: 4px;
}

QTabBar::tab {
    background: #1e2b37;
    color: #c8ddeb;
    padding: 8px 14px;
    border: 1px solid #31475a;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #2b465b;
    color: #ffffff;
}
QTabBar::tab:hover:!selected { background: #243747; }

QPlainTextEdit, QLineEdit { padding: 6px; }

QPushButton {
    background: #2b465b;
    color: #eef8ff;
    border: 1px solid #4c7895;
    border-radius: 6px;
    padding: 7px 14px;
    min-height: 20px;
}
QPushButton:hover { background: #37617f; }
QPushButton:pressed { background: #1f3447; }
QPushButton:checked {
    background: #2d779f;
    border-color: #4ca0c8;
    color: #ffffff;
}
QPushButton:disabled { color: #7f95a4; background: #243747; border-color: #355068; }
QPushButton:focus { border: 1px solid #4ca0c8; }

QPushButton#Primary {
    background: #2d779f;
    border-color: #4ca0c8;
}
QPushButton#Primary:hover { background: #348fbe; }
QPushButton#Primary:pressed { background: #23688e; }
QPushButton#Danger { background: #7a3a3a; border-color: #b35858; color: #ffe6e6; }
QPushButton#Danger:hover { background: #944747; }
QPushButton#Danger:pressed { background: #6a2f2f; }

QCheckBox {
    color: #dbe8f3;
    spacing: 6px;
}
QCheckBox::indicator {
    background: #15202a;
    border: 1px solid #31475a;
    border-radius: 3px;
    width: 14px;
    height: 14px;
}
QCheckBox::indicator:hover {
    border-color: #4ca0c8;
}
QCheckBox::indicator:checked {
    background: #2d779f;
    border-color: #4ca0c8;
}
QCheckBox::indicator:disabled {
    background: #243747;
    border-color: #355068;
}

QStatusBar {
    background: #14202a;
    color: #9ec4d8;
    border-top: 1px solid #243747;
    padding: 2px 8px;
    font-size: 12px;
}
QStatusBar::item { border: none; }

QSplitter::handle { background: #243747; }
QSplitter::handle:hover { background: #2d779f; }
QSplitter::handle:horizontal { width: 3px; }
QSplitter::handle:vertical { height: 3px; }

QScrollBar:vertical {
    background: #1e2b37;
    width: 10px;
    margin: 0;
    border: none;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #3b566b;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover { background: #4c7895; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QScrollBar:horizontal {
    background: #1e2b37;
    height: 10px;
    margin: 0;
    border: none;
    border-radius: 5px;
}
QScrollBar::handle:horizontal {
    background: #3b566b;
    border-radius: 5px;
    min-width: 24px;
}
QScrollBar::handle:horizontal:hover { background: #4c7895; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QToolTip {
    background: #223242;
    color: #dbe8f3;
    border: 1px solid #3b566b;
    border-radius: 4px;
    padding: 4px 8px;
}

QListWidget#SlashPopup {
    background: #1e2b37;
    color: #dbe8f3;
    border: 1px solid #4c7895;
    border-radius: 8px;
    padding: 4px;
    font-size: 13px;
}
QListWidget#SlashPopup::item {
    padding: 6px 10px;
    border-radius: 4px;
}
QListWidget#SlashPopup::item:selected {
    background: #2d779f;
    color: #ffffff;
}
QListWidget#SlashPopup::item:hover:!selected {
    background: #243747;
}
"""


_LIGHT_QSS: Final[str] = """
* { outline: none; }

QMainWindow, QDialog { background: #f5f7fa; color: #1f2d3d; }
QMenuBar, QMenu { background: #ffffff; color: #1f2d3d; }
QMenuBar::item:selected, QMenu::item:selected { background: #dbe7f3; border-radius: 4px; }
QMenu::separator { height: 1px; background: #cbd6e2; margin: 4px 12px; }

QWidget#Sidebar, QWidget#Activity {
    background: #ffffff;
    border: none;
    border-radius: 6px;
}
QLabel { color: #1f2d3d; }
QLabel#AppTitle { color: #0d1b2a; font-size: 19px; font-weight: 600; }
QLabel#PanelTitle { color: #0d1b2a; font-size: 14px; font-weight: 600; }
QLabel#MetaTitle { color: #5a7591; font-size: 11px; }
QLabel#StatusLabel { color: #5a7591; font-size: 11px; padding: 2px 6px; }

QFrame#MetaBlock, QWidget#Panel, QFrame#Composer {
    background: #eef3f8;
    border: 1px solid #cbd6e2;
    border-radius: 6px;
}

QGroupBox {
    color: #1f2d3d;
    border: 1px solid #b3c2d1;
    border-radius: 6px;
    margin-top: 12px;
    padding: 14px 8px 8px 8px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 6px;
}

QTextEdit, QPlainTextEdit, QLineEdit, QListWidget, QTreeWidget,
QTabWidget::pane {
    background: #ffffff;
    color: #1f2d3d;
    border: 1px solid #cbd6e2;
    border-radius: 6px;
    selection-background-color: #1f78c4;
    selection-color: #ffffff;
}
QTextEdit:focus, QPlainTextEdit:focus, QLineEdit:focus,
QListWidget:focus, QTreeWidget:focus {
    border: 1px solid #1f78c4;
}

QComboBox {
    background: #ffffff;
    color: #1f2d3d;
    border: 1px solid #cbd6e2;
    border-radius: 6px;
    padding: 6px 28px 6px 8px;
    min-height: 22px;
}
QComboBox:focus { border: 1px solid #1f78c4; }
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 22px;
    border-left: 1px solid #cbd6e2;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
}
QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #5a7591;
    margin: 0 6px;
}
QComboBox QAbstractItemView {
    background: #ffffff;
    color: #1f2d3d;
    border: 1px solid #b3c2d1;
    selection-background-color: #1f78c4;
    selection-color: #ffffff;
    outline: none;
    padding: 4px;
}

QTabBar::tab {
    background: #eef3f8;
    color: #1f2d3d;
    padding: 8px 14px;
    border: 1px solid #cbd6e2;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
}
QTabBar::tab:selected { background: #ffffff; color: #0d1b2a; }
QTabBar::tab:hover:!selected { background: #dbe7f3; }

QPlainTextEdit, QLineEdit { padding: 6px; }

QPushButton {
    background: #ffffff;
    color: #1f2d3d;
    border: 1px solid #b3c2d1;
    border-radius: 6px;
    padding: 7px 14px;
    min-height: 20px;
}
QPushButton:hover { background: #dbe7f3; }
QPushButton:pressed { background: #b3c2d1; }
QPushButton:checked {
    background: #1f78c4;
    color: #ffffff;
    border-color: #186aaf;
}
QPushButton:disabled { color: #94a4b5; background: #eef3f8; }
QPushButton:focus { border: 1px solid #1f78c4; }

QPushButton#Primary {
    background: #1f78c4;
    color: #ffffff;
    border-color: #186aaf;
}
QPushButton#Primary:hover { background: #2389d8; }
QPushButton#Primary:pressed { background: #186aaf; }
QPushButton#Danger {
    background: #c0392b; color: #ffffff; border-color: #962d22;
}
QPushButton#Danger:hover { background: #d44638; }
QPushButton#Danger:pressed { background: #a93226; }

QCheckBox {
    color: #1f2d3d;
    spacing: 6px;
}
QCheckBox::indicator {
    background: #ffffff;
    border: 1px solid #cbd6e2;
    border-radius: 3px;
    width: 14px;
    height: 14px;
}
QCheckBox::indicator:hover {
    border-color: #1f78c4;
}
QCheckBox::indicator:checked {
    background: #1f78c4;
    border-color: #186aaf;
}
QCheckBox::indicator:disabled {
    background: #eef3f8;
    border-color: #cbd6e2;
}

QStatusBar {
    background: #ffffff;
    color: #5a7591;
    border-top: 1px solid #e0e6ed;
    padding: 2px 8px;
    font-size: 12px;
}
QStatusBar::item { border: none; }

QSplitter::handle { background: #cbd6e2; }
QSplitter::handle:hover { background: #1f78c4; }
QSplitter::handle:horizontal { width: 3px; }
QSplitter::handle:vertical { height: 3px; }

QScrollBar:vertical {
    background: #eef3f8;
    width: 10px;
    margin: 0;
    border: none;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #b3c2d1;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover { background: #5a7591; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QScrollBar:horizontal {
    background: #eef3f8;
    height: 10px;
    margin: 0;
    border: none;
    border-radius: 5px;
}
QScrollBar::handle:horizontal {
    background: #b3c2d1;
    border-radius: 5px;
    min-width: 24px;
}
QScrollBar::handle:horizontal:hover { background: #5a7591; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QToolTip {
    background: #ffffff;
    color: #1f2d3d;
    border: 1px solid #b3c2d1;
    border-radius: 4px;
    padding: 4px 8px;
}

QListWidget#SlashPopup {
    background: #ffffff;
    color: #1f2d3d;
    border: 1px solid #1f78c4;
    border-radius: 8px;
    padding: 4px;
    font-size: 13px;
}
QListWidget#SlashPopup::item {
    padding: 6px 10px;
    border-radius: 4px;
}
QListWidget#SlashPopup::item:selected {
    background: #1f78c4;
    color: #ffffff;
}
QListWidget#SlashPopup::item:hover:!selected {
    background: #eef3f8;
}
"""


def get_stylesheet(theme_name: str = "dark") -> str:
    """
    函数名: get_stylesheet
    参数:
        theme_name (str): 主题名称，取值 "dark" / "light" / "system"。
                          "system" 当前回退到 "dark"。
    返回值:
        str: 拼接好的 QSS 样式表字符串，可直接传入 QApplication.setStyleSheet。
    功能描述: 获取指定主题对应的完整 QSS 样式表。
    """
    name = (theme_name or "dark").lower()
    if name == "light":
        return _LIGHT_QSS
    return _DARK_QSS


def get_colors(theme_name: str = "dark") -> dict[str, str]:
    """
    函数名: get_colors
    参数:
        theme_name (str): 主题名称，取值 "dark" / "light" / "system"。
    返回值:
        dict[str, str]: 颜色键 -> 颜色值（16 进制字符串）。
    功能描述: 获取指定主题对应的颜色常量字典。
    """
    name = (theme_name or "dark").lower()
    if name == "light":
        return LIGHT_COLORS
    return DARK_COLORS


def available_themes() -> list[str]:
    """
    函数名: available_themes
    返回值:
        list[str]: 主题名称列表。
    功能描述: 返回当前支持的主题名称列表。
    """
    return ["dark", "light", "system"]
