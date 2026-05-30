from code_whale import config as config_module
from code_whale import config_provider
from code_whale.config import AppConfig
from code_whale.diagnostics import build_diagnostic_report
from code_whale.patch_apply import apply_patch_text


def test_doctor_report_is_local_and_redacted(monkeypatch, tmp_path):
    terminal_config = tmp_path / ".Code Whale" / "config.toml"
    terminal_config.parent.mkdir(parents=True)
    terminal_config.write_text('api_key = "secret-value"\n', encoding="utf-8")
    monkeypatch.setattr(config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.setattr(config_provider.config_module, "TERMINAL_CONFIG_PATH", terminal_config)
    monkeypatch.delenv("CODE_WHALE_API_KEY", raising=False)

    report = build_diagnostic_report(AppConfig(api_key="secret-value"), tmp_path)
    text = "\n".join(report.lines)

    assert "Code Whale Doctor" in text
    assert "secret-value" not in text


def test_apply_patch_check_uses_git_apply(tmp_path):
    target = tmp_path / "file.txt"
    target.write_text("before\n", encoding="utf-8")
    patch = (
        "diff --git a/file.txt b/file.txt\n"
        "index 1f5401f..a4c3ed0 100644\n"
        "--- a/file.txt\n"
        "+++ b/file.txt\n"
        "@@ -1 +1 @@\n"
        "-before\n"
        "+after\n"
    )

    result = apply_patch_text(patch, tmp_path, check_only=True)

    assert result.returncode == 0
    assert target.read_text(encoding="utf-8") == "before\n"
