from pathlib import Path

from code_whale import config as config_module
from code_whale import config_provider
from code_whale.auth import clear_key, key_state, list_key_states, set_key
from code_whale.model_registry import list_models, resolve_model
from code_whale.session_store import create_session, fork_session, list_sessions, load_session


def _isolate_terminal_config(monkeypatch, tmp_path):
    terminal_config = tmp_path / ".Code Whale" / "config.toml"
    monkeypatch.setattr(config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_provider.config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.delenv("CODE_WHALE_API_KEY", raising=False)
    monkeypatch.delenv("NVIDIA_NIM_API_KEY", raising=False)
    return terminal_config


def test_auth_set_get_clear_does_not_expose_secret(monkeypatch, tmp_path):
    _isolate_terminal_config(monkeypatch, tmp_path)

    set_key("Code Whale", "secret-value")
    configured, source = key_state("Code Whale")

    assert configured
    assert "secret-value" not in source
    assert any(row[0] == "Code Whale" and row[1] for row in list_key_states())

    assert clear_key("Code Whale")
    assert not key_state("Code Whale")[0]


def test_model_resolve_provider_alias():
    resolved = resolve_model("Code Whale-v4-pro", "nvidia-nim")

    assert resolved.resolved == "Code Whale-ai/Code Whale-v4-pro"
    assert "Code Whale-ai/Code Whale-v4-pro" in list_models("nvidia-nim")


def test_session_create_load_fork(monkeypatch, tmp_path):
    _isolate_terminal_config(monkeypatch, tmp_path)

    created = create_session(str(tmp_path), "test session", [{"role": "user", "content": "hi"}])
    loaded = load_session(created.id[:8])
    forked = fork_session(created)

    assert loaded is not None
    assert loaded.id == created.id
    assert forked.id != created.id
    assert len(list_sessions()) == 2
