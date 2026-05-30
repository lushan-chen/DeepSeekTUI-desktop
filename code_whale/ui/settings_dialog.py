"""
文件名: settings_dialog.py
模块名: code_whale.ui.settings_dialog
作者: Code Whale Refactor
版本号: 1.1.0
创建日期: 2026-05-17
功能描述: 设置对话框，用于编辑桌面应用的运行配置（API key、Base URL、模型、命令策略、主题等）。
         新版在原有基础上新增了主题选择项，支持 dark / light / system。
"""

from __future__ import annotations

import os

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from code_whale.config import (
    AVAILABLE_MODELS,
    DEFAULT_BASE_URL,
    AppConfig,
    config_path,
)
from code_whale.theme import available_themes


class SettingsDialog(QDialog):
    """
    类名: SettingsDialog
    功能描述: 设置对话框，用户可在此修改 API key、Base URL、模型、命令策略与主题。
    属性:
        api_key (QLineEdit): API key 输入框（隐藏式）。
        base_url (QLineEdit): API Base URL 输入框。
        model (QComboBox): 模型选择框。
        policy (QComboBox): 命令执行策略选择框。
        theme (QComboBox): 主题选择框（新增）。
    方法:
        to_config(existing): 将当前对话框中的值与已有配置合并，返回新的 AppConfig。
    """

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            config (AppConfig): 当前生效的配置对象，用于初始化各输入控件。
            parent (QWidget | None): 父控件，默认为 None。
        返回值: 无
        功能描述: 构造设置对话框，根据传入配置初始化各输入控件。
        """
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(620)

        self.api_key = QLineEdit(config.api_key)
        self.api_key.setEchoMode(QLineEdit.Password)
        self.api_key.setPlaceholderText("Empty uses terminal config or CODE_WHALE_API_KEY")
        self.base_url = QLineEdit(config.base_url or DEFAULT_BASE_URL)
        self.model = QComboBox()
        self.model.addItems(AVAILABLE_MODELS)
        self.model.setCurrentText(config.model)
        self.policy = QComboBox()
        self.policy.addItems(["whitelist"])
        self.policy.setCurrentText(config.command_policy or "whitelist")

        self.theme = QComboBox()
        self.theme.addItems(available_themes())
        self.theme.setCurrentText(config.theme or "dark")

        self.auto_accept_command = QCheckBox("Auto Accept Command Execution")
        self.auto_accept_command.setChecked(config.auto_accept_command)
        self.auto_accept_command.setToolTip("When enabled, commands will be automatically approved and executed without manual review")

        source = QLabel(config.effective_config_source)
        source.setWordWrap(True)
        env = QLabel("Active" if os.environ.get("CODE_WHALE_API_KEY") else "Not set")

        form = QFormLayout()
        form.addRow("API key override", self.api_key)
        form.addRow("Base URL", self.base_url)
        form.addRow("Model", self.model)
        form.addRow("Command policy", self.policy)
        form.addRow("Theme", self.theme)
        form.addRow(self.auto_accept_command)
        form.addRow("Configuration source", source)
        form.addRow("CODE_WHALE_API_KEY", env)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def to_config(self, existing: AppConfig) -> AppConfig:
        """
        函数名: to_config
        参数:
            existing (AppConfig): 已有的配置对象，未在本对话框中覆盖的字段从此处继承。
        返回值:
            AppConfig: 合并后的新配置对象。
        功能描述: 将对话框中用户编辑过的值与已有配置合并并返回新的 AppConfig 实例。
        """
        return AppConfig(
            api_key=self.api_key.text().strip(),
            base_url=self.base_url.text().strip() or DEFAULT_BASE_URL,
            model=self.model.currentText(),
            command_policy=self.policy.currentText(),
            provider=existing.provider,
            config_source=f"desktop:{config_path()}",
            terminal_config_path=existing.terminal_config_path,
            terminal_settings_path=existing.terminal_settings_path,
            locale=existing.locale,
            theme=self.theme.currentText() or existing.theme,
            sidebar_width_percent=existing.sidebar_width_percent,
            show_tool_details=existing.show_tool_details,
            auto_accept_command=self.auto_accept_command.isChecked(),
        )
