$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PATH = "$PSScriptRoot/.venv/Scripts;$env:PATH"
& "$PSScriptRoot/.venv/Scripts/otree.exe" devserver 8001
