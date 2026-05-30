from pathlib import Path

from code_whale import config as config_module


def test_load_config_prefers_terminal_config(monkeypatch, tmp_path):
    local_root = tmp_path / "appdata"
    terminal_config = tmp_path / ".Code Whale" / "config.toml"
    terminal_settings = local_root / "Code Whale" / "settings.toml"
    desktop_config = local_root / "Code WhaleTUI" / "settings.json"

    terminal_config.parent.mkdir(parents=True)
    terminal_config.write_text(
        'api_key = "terminal-key"\n'
        'provider = "Code Whale"\n'
        'default_text_model = "Code Whale-v4-pro"\n'
        '[providers.Code Whale]\n'
        'api_key = "provider-key"\n',
        encoding="utf-8",
    )
    terminal_settings.parent.mkdir(parents=True)
    terminal_settings.write_text('locale = "zh-Hans"\ntheme = "system"\nsidebar_width_percent = 31\n', encoding="utf-8")
    desktop_config.parent.mkdir(parents=True)
    desktop_config.write_text('{"api_key": "desktop-key", "model": "Code Whale-v4-flash"}', encoding="utf-8")

    monkeypatch.setenv("APPDATA", str(local_root))
    monkeypatch.setattr(config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_module, "TERMINAL_UI_SETTINGS_PATH", terminal_settings)
    monkeypatch.delenv("CODE_WHALE_API_KEY", raising=False)

    loaded = config_module.load_config()

    assert loaded.api_key == "provider-key"
    assert loaded.model == "Code Whale-v4-pro"
    assert loaded.base_url == config_module.DEFAULT_BASE_URL
    assert loaded.config_source == f"terminal:{terminal_config}"
    assert loaded.sidebar_width_percent == 31


def test_load_config_accepts_deepseekcoderv3(monkeypatch, tmp_path):
    local_root = tmp_path / "appdata"
    terminal_config = tmp_path / ".code-whale" / "config.toml"
    terminal_config.parent.mkdir(parents=True)
    terminal_config.write_text('default_text_model = "deepseekcoderv3"\n', encoding="utf-8")

    monkeypatch.setenv("APPDATA", str(local_root))
    monkeypatch.setattr(config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_module, "TERMINAL_UI_SETTINGS_PATH", Path("missing"))
    monkeypatch.delenv("CODE_WHALE_API_KEY", raising=False)

    loaded = config_module.load_config()

    assert loaded.model == "deepseekcoderv3"


def test_env_api_key_source_wins(monkeypatch, tmp_path):
    local_root = tmp_path / "appdata"
    terminal_config = tmp_path / ".Code Whale" / "config.toml"
    terminal_config.parent.mkdir(parents=True)
    terminal_config.write_text('api_key = "terminal-key"\n', encoding="utf-8")

    monkeypatch.setenv("APPDATA", str(local_root))
    monkeypatch.setenv("CODE_WHALE_API_KEY", "env-key")
    monkeypatch.setattr(config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_module, "TERMINAL_UI_SETTINGS_PATH", Path("missing"))

    loaded = config_module.load_config()

    assert loaded.effective_api_key == "env-key"
    assert loaded.effective_config_source == "env:CODE_WHALE_API_KEY"
