from pathlib import Path

from deepseek_tui import config as config_module


def test_load_config_prefers_terminal_config(monkeypatch, tmp_path):
    local_root = tmp_path / "appdata"
    terminal_config = tmp_path / ".deepseek" / "config.toml"
    terminal_settings = local_root / "deepseek" / "settings.toml"
    desktop_config = local_root / "DeepSeekTUI" / "settings.json"

    terminal_config.parent.mkdir(parents=True)
    terminal_config.write_text(
        'api_key = "terminal-key"\n'
        'provider = "deepseek"\n'
        'default_text_model = "deepseek-v4-pro"\n'
        '[providers.deepseek]\n'
        'api_key = "provider-key"\n',
        encoding="utf-8",
    )
    terminal_settings.parent.mkdir(parents=True)
    terminal_settings.write_text('locale = "zh-Hans"\ntheme = "system"\nsidebar_width_percent = 31\n', encoding="utf-8")
    desktop_config.parent.mkdir(parents=True)
    desktop_config.write_text('{"api_key": "desktop-key", "model": "deepseek-v4-flash"}', encoding="utf-8")

    monkeypatch.setenv("APPDATA", str(local_root))
    monkeypatch.setattr(config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_module, "TERMINAL_UI_SETTINGS_PATH", terminal_settings)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    loaded = config_module.load_config()

    assert loaded.api_key == "provider-key"
    assert loaded.model == "deepseek-v4-pro"
    assert loaded.base_url == config_module.DEFAULT_BASE_URL
    assert loaded.config_source == f"terminal:{terminal_config}"
    assert loaded.sidebar_width_percent == 31


def test_env_api_key_source_wins(monkeypatch, tmp_path):
    local_root = tmp_path / "appdata"
    terminal_config = tmp_path / ".deepseek" / "config.toml"
    terminal_config.parent.mkdir(parents=True)
    terminal_config.write_text('api_key = "terminal-key"\n', encoding="utf-8")

    monkeypatch.setenv("APPDATA", str(local_root))
    monkeypatch.setenv("DEEPSEEK_API_KEY", "env-key")
    monkeypatch.setattr(config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_module, "TERMINAL_UI_SETTINGS_PATH", Path("missing"))

    loaded = config_module.load_config()

    assert loaded.effective_api_key == "env-key"
    assert loaded.effective_config_source == "env:DEEPSEEK_API_KEY"
