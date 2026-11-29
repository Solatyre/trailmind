#requires -Version 5.1
<#
.SYNOPSIS
  Cache local Whisper models (base.en + small.en), start TrailMind on LAN (0.0.0.0:8006), and open the hosted UI.
#>
param(
  [int]$Port = 8006
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$run = Join-Path $root 'run.ps1'

& $run -FetchModel
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $run -Lan -Open -Port $Port
