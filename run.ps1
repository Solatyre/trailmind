#requires -Version 5.1
<#
.SYNOPSIS
  Start TrailMind (FastAPI on 127.0.0.1:8006).
.PARAMETER Lan
  Bind 0.0.0.0 and print the LAN URL (used for phone handoff over Wi-Fi).
.PARAMETER NoServer
  Only create the venv and install requirements, then exit (CI smoke).
#>
param(
  [switch]$Lan,
  [switch]$NoServer,
  [int]$Port = 8006
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$venv = Join-Path $root '.venv'
$py = Join-Path $venv 'Scripts\python.exe'

if (-not (Test-Path $py)) {
  Write-Host 'Creating virtual environment (.venv)...'
  $sys = Get-Command python -ErrorAction SilentlyContinue
  if (-not $sys) { $sys = Get-Command py -ErrorAction SilentlyContinue }
  if (-not $sys) { throw 'Python 3.9+ was not found on PATH.' }
  & $sys.Source -m venv $venv
  if ($LASTEXITCODE -ne 0) { throw 'venv creation failed.' }
}

$req = Join-Path $root 'api\requirements.txt'
$stamp = Join-Path $venv '.requirements.stamp'
$needInstall = (-not (Test-Path $stamp)) -or ((Get-Item $req).LastWriteTime -gt (Get-Item $stamp).LastWriteTime)
if ($needInstall) {
  Write-Host 'Installing requirements (fastapi, uvicorn)...'
  & $py -m pip install --disable-pip-version-check -q -r $req
  if ($LASTEXITCODE -ne 0) { throw 'pip install failed.' }
  Set-Content -Path $stamp -Value (Get-Date -Format o)
}

if ($NoServer) {
  Write-Host 'Setup complete (-NoServer): venv ready, requirements installed.'
  exit 0
}

$bind = '127.0.0.1'
$env:TRAILMIND_PORT = "$Port"
Remove-Item Env:\TRAILMIND_LAN_IP -ErrorAction SilentlyContinue

if ($Lan) {
  $bind = '0.0.0.0'
  $ip = $null
  try {
    $ip = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
      Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' -and $_.PrefixOrigin -ne 'WellKnown' } |
      Sort-Object -Property InterfaceMetric |
      Select-Object -First 1 -ExpandProperty IPAddress
  } catch { $ip = $null }
  if (-not $ip) {
    $ip = [System.Net.Dns]::GetHostAddresses([System.Net.Dns]::GetHostName()) |
      Where-Object { $_.AddressFamily -eq 'InterNetwork' -and $_.ToString() -notlike '127.*' -and $_.ToString() -notlike '169.254.*' } |
      Select-Object -First 1 -ExpandProperty IPAddressToString
  }
  if (-not $ip) { $ip = '127.0.0.1'; Write-Warning 'Could not detect a LAN address; falling back to 127.0.0.1.' }
  $env:TRAILMIND_LAN_IP = $ip
  Write-Host "LAN URL: http://${ip}:${Port}/  (phones on the same Wi-Fi can open this)"
} else {
  Write-Host "TrailMind: http://127.0.0.1:${Port}/"
}

& $py -m uvicorn api.main:app --host $bind --port $Port
