# Code Whale Desktop

A Windows desktop app built with Python and PySide6. It presents a Codex-like terminal chat UI while running an internal JSONL command core as a child process, so the user can start it by double-clicking instead of opening a terminal.

## Features

- PySide6 desktop shell with terminal-style conversation output.
- Internal CLI core launched through `main.py --core`.
- Code Whale OpenAI-compatible API client.
- Model selector for `deepseek-v4-flash`, `deepseek-v4-pro`, and `deepseekcoderv3`.
- Automatically reads the terminal Code Whale config from `~/.code-whale/config.toml`.
- Settings dialog for optional desktop overrides, base URL, model, and command policy.
- Project explorer with folder selection, file tree, text editor, diff preview, and output tabs.
- Slash command menu for `/help`, `/open`, `/files`, `/search`, `/run`, `/edit`, `/diff`, `/apply`, `/clear`, and `/status`.
- Read-only command whitelist with approval required for other commands.
- File edits are previewed as a diff before they are applied.
- PyInstaller packaging support for a Windows executable.

## Run From Source

```powershell
python -m pip install -r requirements.txt
python main.py
```

If you already configured the terminal app with `code-whale login`, the desktop app uses the same `~/.code-whale/config.toml` API key and default model. You can also set `CODE_WHALE_API_KEY`; when present, it overrides all saved keys.

Desktop-only overrides are stored in:

```text
%APPDATA%\CodeWhale\settings.json
```

The terminal TUI appearance settings are read from `%APPDATA%\code-whale\settings.toml` when present. The desktop app does not modify terminal config files.

## Build Windows Exe

```powershell
python -m pip install -r requirements.txt
.\scripts\build.ps1
```

If PowerShell script execution is blocked on the machine, run:

```powershell
C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1
```

The generated executable is written under `dist\CodeWhale\CodeWhale.exe`.

## Command Policy

The app auto-runs simple read-only commands such as:

- `Get-ChildItem`
- `Get-Location`
- `Get-Content`
- `Select-String`
- `rg`
- `git status`
- `git diff`
- `python --version`
- `python -m pip show ...`

Commands that mutate files, install packages, download from the network, chain commands, use pipes, or redirect output require explicit approval in the right-side panel.

## Desktop Workbench

The desktop app is a native PySide6 workbench:

- Use **Open Folder** to select a project.
- Double-click a file in the project tree to open it.
- Edit text files in the **Editor** tab.
- Click **Preview Change** to create a pending diff.
- Review the **Diff** tab and use **Apply Diff** or **Discard** from the Activity panel.
- Type `/` in the composer to open the command menu.

The app reads terminal authentication config but does not display the terminal config path in the main project panel and does not write terminal config files.
