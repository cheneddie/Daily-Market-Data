param([string]$DataDir = "$HOME\DMD-MarketData", [switch]$Offline, [int]$Port = 8765)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) {
  py -3.12 -m venv .venv
  if ($LASTEXITCODE -ne 0) { throw "Python 3.12 venv creation failed" }
}
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $python -c "import requests; from zoneinfo import ZoneInfo; ZoneInfo('Asia/Taipei')"
if ($LASTEXITCODE -ne 0) {
  & $python -m pip install -r requirements-local.txt
  if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed" }
}
& $python -m unittest discover -s tests -p test_local.py -v
if ($LASTEXITCODE -ne 0) { throw "Offline self-tests failed; aborting" }
$arguments = @("-m","dmd_local.app","start","--data",$DataDir,"--days","30","--port","$Port")
if ($Offline) { $arguments += "--offline" }
Write-Host "Open http://127.0.0.1:$Port ; Ctrl+C to stop."
& $python @arguments
