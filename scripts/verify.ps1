<# Validates the plugin and runs its tests and those of the speech program, with the newest Claude Code found on this machine. #>
$root = Split-Path $PSScriptRoot
$claude = Get-ChildItem "$env:LOCALAPPDATA\Claude-Data\*\claude-code\*\*\claude.exe" -ErrorAction SilentlyContinue |
    Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1 -ExpandProperty FullName
if (-not $claude) { $claude = (Get-Command claude -ErrorAction Stop).Source }
& $claude plugin validate $root
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $claude plugin test $root
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& "$HOME\.claude-speech\venv\Scripts\python.exe" -m unittest discover "$root\tests"
exit $LASTEXITCODE
