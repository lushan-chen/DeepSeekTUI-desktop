from __future__ import annotations

import json
import os
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


APP_NAME = "CodeWhale"
DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-v4-flash"
AVAILABLE_MODELS = ("deepseek-v4-flash", "deepseek-v4-pro", "deepseekcoderv3")
TERMINAL_CONFIG_PATH = Path.home() / ".code-whale" / "config.toml"
TERMINAL_UI_SETTINGS_PATH = Path(os.environ.get("APPDATA", str(Path.home()))) / "code-whale" / "settings.toml"


def config_dir() -> Path:
    root = os.environ.get("APPDATA")
    if root:
        return Path(root) / APP_NAME
    return Path.home() / ".config" / APP_NAME


def config_path() -> Path:
    return config_dir() / "settings.json"


@dataclass(slots=True)
class AppConfig:
    api_key: str = ""
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    command_policy: str = "whitelist"
    provider: str = "code-whale"
    config_source: str = "defaults"
    terminal_config_path: str = ""
    terminal_settings_path: str = ""
    locale: str = ""
    theme: str = "system"
    sidebar_width_percent: int = 28
    show_tool_details: bool = True
    auto_accept_command: bool = False

    @property
    def effective_api_key(self) -> str:
        return os.environ.get("CODE_WHALE_API_KEY", "").strip() or self.api_key.strip()

    @property
    def effective_config_source(self) -> str:
        if os.environ.get("CODE_WHALE_API_KEY", "").strip():
            return "env:CODE_WHALE_API_KEY"
        return self.config_source


def load_config() -> AppConfig:
    local = _load_local_config()
    terminal = _load_terminal_config()
    terminal_ui = _load_terminal_ui_settings()

    config = AppConfig()
    _apply_local_config(config, local)

    if terminal:
        config.api_key = str(terminal.get("api_key", config.api_key))
        config.provider = str(terminal.get("provider", config.provider) or "code-whale")
        config.model = _coerce_model(terminal.get("default_text_model", config.model))
        config.base_url = _provider_base_url(config.provider, config.base_url)
        config.config_source = f"terminal:{TERMINAL_CONFIG_PATH}"
        config.terminal_config_path = str(TERMINAL_CONFIG_PATH)

        providers = terminal.get("providers")
        if isinstance(providers, dict):
            provider_config = providers.get(config.provider)
            if isinstance(provider_config, dict) and provider_config.get("api_key"):
                config.api_key = str(provider_config["api_key"])

    if terminal_ui:
        config.locale = str(terminal_ui.get("locale", config.locale) or "")
        config.theme = str(terminal_ui.get("theme", config.theme) or "system")
        config.sidebar_width_percent = _coerce_int(terminal_ui.get("sidebar_width_percent"), 28)
        config.show_tool_details = bool(terminal_ui.get("show_tool_details", config.show_tool_details))
        config.terminal_settings_path = str(TERMINAL_UI_SETTINGS_PATH)

    if os.environ.get("CODE_WHALE_API_KEY", "").strip():
        config.config_source = "env:CODE_WHALE_API_KEY"

    return config


def save_config(config: AppConfig) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "api_key": config.api_key,
        "base_url": config.base_url,
        "model": config.model,
        "command_policy": config.command_policy,
        "theme": config.theme,
    }
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _coerce_model(value: Any) -> str:
    model = str(value or DEFAULT_MODEL)
    if model in AVAILABLE_MODELS:
        return model
    return DEFAULT_MODEL


def _load_local_config() -> dict[str, Any]:
    path = config_path()
    if not path.exists():
        return {}

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}

    return data if isinstance(data, dict) else {}


def _load_terminal_config() -> dict[str, Any]:
    if not TERMINAL_CONFIG_PATH.exists():
        return {}

    try:
        data = tomllib.loads(TERMINAL_CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}

    return data if isinstance(data, dict) else {}


def _load_terminal_ui_settings() -> dict[str, Any]:
    if not TERMINAL_UI_SETTINGS_PATH.exists():
        return {}

    try:
        data = tomllib.loads(TERMINAL_UI_SETTINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}

    return data if isinstance(data, dict) else {}


def _apply_local_config(config: AppConfig, data: dict[str, Any]) -> None:
    if not data:
        return
    config.api_key = str(data.get("api_key", config.api_key))
    config.base_url = str(data.get("base_url", config.base_url)) or DEFAULT_BASE_URL
    config.model = _coerce_model(data.get("model", config.model))
    config.command_policy = str(data.get("command_policy", config.command_policy)) or "whitelist"
    if "theme" in data:
        config.theme = str(data.get("theme") or config.theme)
    config.config_source = f"desktop:{config_path()}"


def _provider_base_url(provider: str, fallback: str) -> str:
    if provider == "code-whale":
        return DEFAULT_BASE_URL
    if provider == "nvidia-nim":
        return "https://integrate.api.nvidia.com/v1"
    return fallback or DEFAULT_BASE_URL


def _coerce_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
