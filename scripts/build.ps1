$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

python -m PyInstaller .\CodeWhale.spec --noconfirm --clean

Write-Host "Built dist\CodeWhale\CodeWhale.exe"
