from pathlib import Path

from deepseek_tui import config as config_module
from deepseek_tui import config_provider
from deepseek_tui.auth import clear_key, key_state, list_key_states, set_key
from deepseek_tui.model_registry import list_models, resolve_model
from deepseek_tui.session_store import create_session, fork_session, list_sessions, load_session


def _isolate_terminal_config(monkeypatch, tmp_path):
    terminal_config = tmp_path / ".deepseek" / "config.toml"
    monkeypatch.setattr(config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_provider.config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("NVIDIA_NIM_API_KEY", raising=False)
    return terminal_config


def test_auth_set_get_clear_does_not_expose_secret(monkeypatch, tmp_path):
    _isolate_terminal_config(monkeypatch, tmp_path)

    set_key("deepseek", "secret-value")
    configured, source = key_state("deepseek")

    assert configured
    assert "secret-value" not in source
    assert any(row[0] == "deepseek" and row[1] for row in list_key_states())

    assert clear_key("deepseek")
    assert not key_state("deepseek")[0]


def test_model_resolve_provider_alias():
    resolved = resolve_model("deepseek-v4-pro", "nvidia-nim")

    assert resolved.resolved == "deepseek-ai/deepseek-v4-pro"
    assert "deepseek-ai/deepseek-v4-pro" in list_models("nvidia-nim")


def test_session_create_load_fork(monkeypatch, tmp_path):
    _isolate_terminal_config(monkeypatch, tmp_path)

    created = create_session(str(tmp_path), "test session", [{"role": "user", "content": "hi"}])
    loaded = load_session(created.id[:8])
    forked = fork_session(created)

    assert loaded is not None
    assert loaded.id == created.id
    assert forked.id != created.id
    assert len(list_sessions()) == 2
