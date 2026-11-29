#requires -Version 5.1
<#
.SYNOPSIS
  Start TrailMind fully offline (no pip/network) and open the hosted UI in your browser.
#>
param(
  [int]$Port = 8006
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
& (Join-Path $root 'run.ps1') -Offline -Open -Port $Port
