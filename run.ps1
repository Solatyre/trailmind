#requires -Version 5.1
<#
.SYNOPSIS
  Start TrailMind (FastAPI on 127.0.0.1:8006).
.PARAMETER Lan
  Bind 0.0.0.0 and print the LAN URL (used for phone handoff over Wi-Fi).
.PARAMETER NoServer
  Only create the venv and install requirements, then exit (CI smoke).
.PARAMETER FetchModel
  Install api/requirements-stt.txt and download the Whisper model once (the only online step), then exit.
.PARAMETER Offline
  Skip all pip/network steps (requires an existing .venv).
.PARAMETER Open
  Open the hosted TrailMind URL in the default browser once /api/health responds.
#>
param(
  [switch]$Lan,
  [switch]$NoServer,
  [switch]$FetchModel,
  [switch]$Offline,
  [switch]$Open,
  [int]$Port = 8006
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

if ($Offline -and $FetchModel) {
  throw 'Cannot combine -Offline with -FetchModel.'
}

$venv = Join-Path $root '.venv'
$py = Join-Path $venv 'Scripts\python.exe'

if (-not (Test-Path $py)) {
  if ($Offline) {
    throw 'Offline mode requires an existing .venv. Run start-online.ps1 (or run.ps1 -NoServer) once while online first.'
  }
  Write-Host 'Creating virtual environment (.venv)...'
  $sys = Get-Command python -ErrorAction SilentlyContinue
  if (-not $sys) { $sys = Get-Command py -ErrorAction SilentlyContinue }
  if (-not $sys) { throw 'Python 3.9+ was not found on PATH.' }
  & $sys.Source -m venv $venv
  if ($LASTEXITCODE -ne 0) { throw 'venv creation failed.' }
}

if (-not $Offline) {
  $req = Join-Path $root 'api\requirements.txt'
  $stamp = Join-Path $venv '.requirements.stamp'
  $needInstall = (-not (Test-Path $stamp)) -or ((Get-Item $req).LastWriteTime -gt (Get-Item $stamp).LastWriteTime)
  if ($needInstall) {
    Write-Host 'Installing requirements (fastapi, uvicorn)...'
    & $py -m pip install --disable-pip-version-check -q -r $req
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed.' }
    Set-Content -Path $stamp -Value (Get-Date -Format o)
  }

  $reqStt = Join-Path $root 'api\requirements-stt.txt'
  $sttStamp = Join-Path $venv '.requirements-stt.stamp'
  if ($FetchModel) {
    Write-Host 'Installing optional STT requirements (faster-whisper)...'
    & $py -m pip install --disable-pip-version-check -q -r $reqStt
    if ($LASTEXITCODE -ne 0) { throw 'pip install of requirements-stt.txt failed.' }
    Set-Content -Path $sttStamp -Value (Get-Date -Format o)
    $model = if ($env:TRAILMIND_STT_MODEL) { $env:TRAILMIND_STT_MODEL } else { 'base.en' }
    $final = if ($env:TRAILMIND_STT_FINAL_MODEL) { $env:TRAILMIND_STT_FINAL_MODEL } else { 'small.en' }
    foreach ($m in @($model, $final) | Select-Object -Unique) {
      Write-Host "Downloading model $m (one-time online step)..."
      & $py -c "import sys; from faster_whisper.utils import download_model; print(download_model(sys.argv[1]))" $m
      if ($LASTEXITCODE -ne 0) { throw "Model download failed for $m." }
    }
    Write-Host 'Models cached (live + final). TrailMind will now run speech-to-text fully offline.'
    exit 0
  }

  # Optional on-device STT deps: best-effort, never downloads a model.
  if ((Test-Path $reqStt) -and ((-not (Test-Path $sttStamp)) -or ((Get-Item $reqStt).LastWriteTime -gt (Get-Item $sttStamp).LastWriteTime))) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
      & $py -c "import faster_whisper" 2>$null
      if ($LASTEXITCODE -eq 0) {
        Set-Content -Path $sttStamp -Value (Get-Date -Format o)
      } else {
        Write-Host 'Installing optional STT requirements (best-effort)...'
        & $py -m pip install --disable-pip-version-check --retries 1 --timeout 3 -q -r $reqStt 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) { Set-Content -Path $sttStamp -Value (Get-Date -Format o) }
        else { Write-Warning 'Optional STT install failed; continuing without speech-to-text.' }
      }
    } catch {
      Write-Warning 'Optional STT install failed; continuing without speech-to-text.'
    }
    $ErrorActionPreference = $prevEap
  }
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
  $hostedUrl = "http://${ip}:${Port}/"
  Write-Host "LAN URL: $hostedUrl  (phones on the same Wi-Fi can open this)"
} else {
  $hostedUrl = "http://127.0.0.1:${Port}/"
  Write-Host "TrailMind: $hostedUrl"
}

if ($Open) {
  $healthUrl = "http://127.0.0.1:${Port}/api/health"
  Start-Job -ScriptBlock {
    param($h, $u)
    for ($i = 0; $i -lt 60; $i++) {
      try {
        $r = Invoke-WebRequest -Uri $h -UseBasicParsing -TimeoutSec 1
        if ($r.StatusCode -eq 200) {
          Start-Process $u
          break
        }
      } catch {}
      Start-Sleep -Milliseconds 500
    }
  } -ArgumentList $healthUrl, $hostedUrl | Out-Null
}

& $py -m uvicorn api.main:app --host $bind --port $Port
