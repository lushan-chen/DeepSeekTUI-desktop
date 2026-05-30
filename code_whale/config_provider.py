from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

from code_whale import config as config_module


KNOWN_PROVIDERS = (
    "code-whale",
    "nvidia-nim",
    "openai",
    "atlascloud",
    "openrouter",
    "novita",
    "fireworks",
    "sglang",
    "vllm",
    "ollama",
)


def terminal_config_path() -> Path:
    return config_module.TERMINAL_CONFIG_PATH


def terminal_config_dir() -> Path:
    return terminal_config_path().parent


def load_terminal_config() -> dict[str, Any]:
    path = terminal_config_path()
    if not path.exists():
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_terminal_config(data: dict[str, Any]) -> None:
    path = terminal_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_to_toml(data), encoding="utf-8")


def get_config_value(key: str, default: Any = None) -> Any:
    data = load_terminal_config()
    current: Any = data
    for part in key.split("."):
        if not isinstance(current, dict) or part not in current:
            return default
        current = current[part]
    return current


def set_config_value(key: str, value: Any) -> None:
    data = load_terminal_config()
    current = data
    parts = key.split(".")
    for part in parts[:-1]:
        child = current.get(part)
        if not isinstance(child, dict):
            child = {}
            current[part] = child
        current = child
    current[parts[-1]] = value
    save_terminal_config(data)


def unset_config_value(key: str) -> bool:
    data = load_terminal_config()
    current: Any = data
    parts = key.split(".")
    for part in parts[:-1]:
        if not isinstance(current, dict) or part not in current:
            return False
        current = current[part]
    if not isinstance(current, dict) or parts[-1] not in current:
        return False
    del current[parts[-1]]
    save_terminal_config(data)
    return True


def flatten_config(data: dict[str, Any] | None = None, prefix: str = "") -> list[tuple[str, Any]]:
    data = load_terminal_config() if data is None else data
    rows: list[tuple[str, Any]] = []
    for key in sorted(data):
        value = data[key]
        full = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            rows.extend(flatten_config(value, full))
        else:
            rows.append((full, value))
    return rows


def redact_key(key: str, value: Any) -> Any:
    if "api_key" in key.lower() or key.lower().endswith("key"):
        return "<set>" if str(value).strip() else "<missing>"
    return value


def env_key_for_provider(provider: str) -> str:
    if provider == "nvidia-nim":
        return "NVIDIA_NIM_API_KEY"
    if provider == "openai":
        return "OPENAI_API_KEY"
    return "CODE_WHALE_API_KEY"


def provider_api_key(provider: str) -> tuple[str, str]:
    env_name = env_key_for_provider(provider)
    env_value = os.environ.get(env_name, "").strip()
    if env_value:
        return env_value, f"env:{env_name}"
    if provider == "nvidia-nim" and os.environ.get("NVIDIA_API_KEY", "").strip():
        return os.environ["NVIDIA_API_KEY"].strip(), "env:NVIDIA_API_KEY"
    if provider != "code-whale" and os.environ.get("CODE_WHALE_API_KEY", "").strip():
        return os.environ["CODE_WHALE_API_KEY"].strip(), "env:CODE_WHALE_API_KEY"

    data = load_terminal_config()
    providers = data.get("providers")
    if isinstance(providers, dict):
        provider_data = providers.get(provider)
        if isinstance(provider_data, dict) and str(provider_data.get("api_key", "")).strip():
            return str(provider_data["api_key"]).strip(), f"config:{terminal_config_path()}:providers.{provider}.api_key"

    if provider == str(data.get("provider", "code-whale")) and str(data.get("api_key", "")).strip():
        return str(data["api_key"]).strip(), f"config:{terminal_config_path()}:api_key"
    if provider == "code-whale" and str(data.get("api_key", "")).strip():
        return str(data["api_key"]).strip(), f"config:{terminal_config_path()}:api_key"
    return "", "not set"


def set_provider_api_key(provider: str, api_key: str) -> None:
    data = load_terminal_config()
    providers = data.setdefault("providers", {})
    if not isinstance(providers, dict):
        providers = {}
        data["providers"] = providers
    provider_data = providers.setdefault(provider, {})
    if not isinstance(provider_data, dict):
        provider_data = {}
        providers[provider] = provider_data
    provider_data["api_key"] = api_key
    data["provider"] = provider
    if provider == "code-whale":
        data["api_key"] = api_key
    save_terminal_config(data)


def clear_provider_api_key(provider: str) -> bool:
    data = load_terminal_config()
    changed = False
    providers = data.get("providers")
    if isinstance(providers, dict):
        provider_data = providers.get(provider)
        if isinstance(provider_data, dict) and "api_key" in provider_data:
            del provider_data["api_key"]
            changed = True
    if provider == "code-whale" and "api_key" in data:
        del data["api_key"]
        changed = True
    if changed:
        save_terminal_config(data)
    return changed


def _to_toml(data: dict[str, Any]) -> str:
    lines: list[str] = []
    nested: list[tuple[str, dict[str, Any]]] = []
    for key in sorted(data):
        value = data[key]
        if isinstance(value, dict):
            nested.append((key, value))
        else:
            lines.append(f"{key} = {_format_toml_value(value)}")
    for key, value in nested:
        _append_table(lines, key, value)
    return "\n".join(lines).rstrip() + "\n"


def _append_table(lines: list[str], prefix: str, data: dict[str, Any]) -> None:
    scalar_items = {key: value for key, value in data.items() if not isinstance(value, dict)}
    nested_items = {key: value for key, value in data.items() if isinstance(value, dict)}
    if scalar_items:
        if lines:
            lines.append("")
        lines.append(f"[{prefix}]")
        for key in sorted(scalar_items):
            lines.append(f"{key} = {_format_toml_value(scalar_items[key])}")
    for key in sorted(nested_items):
        _append_table(lines, f"{prefix}.{key}", nested_items[key])


def _format_toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return str(value)
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'
