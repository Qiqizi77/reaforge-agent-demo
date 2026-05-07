$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptDir

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
  $python = Get-Command py -ErrorAction SilentlyContinue
}

if (-not $python) {
  Write-Host "Python was not found. Install Python 3 or run the bridge with another local HTTP server." -ForegroundColor Red
  Read-Host "Press Enter to close"
  exit 1
}

Write-Host "Starting ReaForge live bridge on http://127.0.0.1:8765" -ForegroundColor Cyan
Write-Host "Then run reaforge_reaper_companion.lua inside REAPER." -ForegroundColor Yellow

if ($python.Name -eq "py.exe") {
  & $python.Source -3 "$scriptDir\reaforge_http_bridge.py"
} else {
  & $python.Source "$scriptDir\reaforge_http_bridge.py"
}
