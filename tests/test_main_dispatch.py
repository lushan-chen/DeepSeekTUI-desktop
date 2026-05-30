import sys

import main


def test_cli_subcommand_after_global_option(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py", "--provider", "nvidia-nim", "models"])

    assert main._has_cli_subcommand()


def test_gui_without_args(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py"])

    assert not main._has_cli_subcommand()
