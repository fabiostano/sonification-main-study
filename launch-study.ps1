$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:MAPPING_DEMO_AUDIO = '1'
if (-not $env:MAPPING_DEMO_MANIFEST -and (Test-Path 'stimuli-resonant-demo.json')) {
    $env:MAPPING_DEMO_MANIFEST = 'stimuli-resonant-demo.json'
}
& "$PSScriptRoot/.venv/Scripts/python.exe" -c 'from otree.main import execute_from_command_line; execute_from_command_line()' devserver_inner 8001
