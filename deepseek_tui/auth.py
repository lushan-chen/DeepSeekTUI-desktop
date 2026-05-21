from __future__ import annotations

import getpass
import sys

from deepseek_tui.config_provider import (
    KNOWN_PROVIDERS,
    clear_provider_api_key,
    provider_api_key,
    set_provider_api_key,
)


def read_api_key(api_key: str | None = None, stdin: bool = False) -> str:
    if api_key:
        return api_key.strip()
    if stdin:
        return sys.stdin.read().strip()
    return getpass.getpass("API key: ").strip()


def set_key(provider: str, api_key: str) -> None:
    set_provider_api_key(provider, api_key)


def clear_key(provider: str) -> bool:
    return clear_provider_api_key(provider)


def key_state(provider: str) -> tuple[bool, str]:
    key, source = provider_api_key(provider)
    return bool(key), source


def list_key_states() -> list[tuple[str, bool, str]]:
    return [(provider, *key_state(provider)) for provider in KNOWN_PROVIDERS]
