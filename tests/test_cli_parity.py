import json

import pytest

from code_whale import cli
from code_whale import config as config_module
from code_whale import config_provider


def _isolate(monkeypatch, tmp_path):
    terminal_config = tmp_path / ".Code Whale" / "config.toml"
    terminal_settings = tmp_path / "appdata" / "Code Whale" / "settings.toml"
    monkeypatch.setattr(config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_module, "TERMINAL_UI_SETTINGS_PATH", terminal_settings)
    monkeypatch.setattr(config_provider.config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_provider.config_module, "TERMINAL_UI_SETTINGS_PATH", terminal_settings)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.delenv("CODE_WHALE_API_KEY", raising=False)
    return terminal_config


def test_cli_help_includes_parity_commands(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.cli_main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out

    for command in ("doctor", "auth", "model", "models", "sandbox", "apply", "exec", "sessions"):
        assert command in out


def test_cli_auth_set_get_list_redacts_secret(monkeypatch, tmp_path, capsys):
    _isolate(monkeypatch, tmp_path)

    assert cli.cli_main(["auth", "set", "--api-key", "secret-value"]) == 0
    assert cli.cli_main(["auth", "get"]) == 0
    assert cli.cli_main(["config", "list"]) == 0
    out = capsys.readouterr().out

    assert "secret-value" not in out
    assert "Code Whale: set" in out
    assert "api_key = <set>" in out


def test_cli_model_and_sandbox_json(capsys):
    assert cli.cli_main(["--provider", "nvidia-nim", "model", "resolve", "Code Whale-v4-pro", "--json"]) == 0
    model_data = json.loads(capsys.readouterr().out)
    assert model_data["resolved"] == "Code Whale-ai/Code Whale-v4-pro"

    assert cli.cli_main(["--provider", "nvidia-nim", "models"]) == 0
    assert "Code Whale-ai/Code Whale-v4-pro" in capsys.readouterr().out

    assert cli.cli_main(["sandbox", "check", "Get-ChildItem", "--json"]) == 0
    sandbox_data = json.loads(capsys.readouterr().out)
    assert sandbox_data["safe"] is True


def test_cli_placeholder_returns_clear_code(capsys):
    assert cli.cli_main(["mcp"]) == 78
    err = capsys.readouterr().err
    assert "not implemented yet" in err
