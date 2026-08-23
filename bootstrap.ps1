# Thin wrapper around bootstrap.py, kept so existing muscle memory and docs
# still work on Windows. The real installer is Python, because the kit has to
# install on whatever machine the project lives on.
#
# Usage:  pwsh bootstrap.ps1 [-Destination <path>] [-Force] [-DryRun]
[CmdletBinding()]
param(
    [string]$Destination = ".",
    [switch]$Force,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$python = $null
foreach ($candidate in @("python", "python3", "py")) {
    if (Get-Command $candidate -ErrorAction SilentlyContinue) { $python = $candidate; break }
}
if (-not $python) {
    Write-Error "Python 3.9+ is required to install the dev-process-kit."
    exit 1
}

$arguments = @((Join-Path $PSScriptRoot "bootstrap.py"), $Destination)
if ($Force)  { $arguments += "--force" }
if ($DryRun) { $arguments += "--dry-run" }

& $python @arguments
exit $LASTEXITCODE
