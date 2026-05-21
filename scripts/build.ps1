$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

python -m PyInstaller .\DeepSeekTUI.spec --noconfirm --clean

Write-Host "Built dist\DeepSeekTUI\DeepSeekTUI.exe"
