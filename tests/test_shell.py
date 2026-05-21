from deepseek_tui.shell import classify_command


def test_read_only_commands_are_auto_safe():
    assert classify_command("Get-ChildItem").safe
    assert classify_command("git status --short").safe
    assert classify_command("python -m pip show PySide6").safe


def test_mutating_or_chained_commands_require_approval():
    assert not classify_command("Remove-Item file.txt").safe
    assert not classify_command("git reset --hard").safe
    assert not classify_command("Get-ChildItem | Select-Object Name").safe
    assert not classify_command("python -m pip install requests").safe
