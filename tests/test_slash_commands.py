from deepseek_tui.slash_commands import parse_slash_command


def test_parse_slash_command_with_args():
    parsed = parse_slash_command('/open "src/app.py"')

    assert parsed is not None
    assert parsed.name == "open"
    assert parsed.args == '"src/app.py"'
    assert parsed.tokens == ['"src/app.py"']


def test_parse_unknown_command_name():
    parsed = parse_slash_command("/unknown value")

    assert parsed is not None
    assert parsed.name == "unknown"
    assert parsed.args == "value"


def test_non_slash_returns_none():
    assert parse_slash_command("hello") is None
