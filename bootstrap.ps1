# Bootstrap a repo with the dev-process-kit (spec-driven development + guardrails).
# Usage:  pwsh bootstrap.ps1 [-Destination <path>] [-Force]
#   -Destination defaults to the current directory.
#   -Force overwrites existing kit files instead of skipping them.
[CmdletBinding()]
param(
    [string]$Destination = ".",
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$kit = $PSScriptRoot
$dest = (Resolve-Path $Destination).Path

function Copy-KitFile([string]$Relative, [string]$Target = $Relative) {
    $source = Join-Path $kit $Relative
    $target = Join-Path $dest $Target
    if (-not (Test-Path -LiteralPath $source)) { return }
    if ((Test-Path -LiteralPath $target) -and -not $Force) {
        Write-Host "SKIP  $Target (exists; use -Force to overwrite)"
        return
    }
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    Copy-Item -LiteralPath $source -Destination $target -Force
    Write-Host "COPY  $Target"
}

# Core: docs/dev, enforcement scripts, tests
Copy-KitFile "docs/dev/README.md"
Copy-KitFile "docs/dev/contracts.example.json" "docs/dev/contracts.example.json"
foreach ($dir in "workflows", "reviewers") {
    Get-ChildItem -LiteralPath (Join-Path $kit "docs/dev/$dir") -Filter *.md | ForEach-Object {
        Copy-KitFile "docs/dev/$dir/$($_.Name)"
    }
}
Copy-KitFile "docs/dev/specs/_TEMPLATE.md"
Copy-KitFile "docs/dev/plans/_TEMPLATE.md"
foreach ($empty in "docs/dev/specs/archive", "docs/dev/plans/archive", "docs/dev/adr") {
    $path = Join-Path $dest $empty
    if (-not (Test-Path -LiteralPath $path)) {
        New-Item -ItemType Directory -Force -Path $path | Out-Null
        Write-Host "MKDIR $empty"
    }
}

foreach ($script in "check_sdd_docs.py", "sdd_contract_hook.py", "sdd_tripwire.py") {
    Copy-KitFile "scripts/$script"
}
New-Item -ItemType Directory -Force -Path (Join-Path $dest "tests") | Out-Null
Get-ChildItem -LiteralPath (Join-Path $kit "tests") -Filter test_*.py | ForEach-Object {
    Copy-KitFile "tests/$($_.Name)"
}

# Harness wiring
Copy-KitFile "template/AGENTS.md" "AGENTS.md"
Copy-KitFile "template/CLAUDE.md" "CLAUDE.md"
Copy-KitFile "template/.claude/settings.json" ".claude/settings.json"
Copy-KitFile "template/.pre-commit-config.yaml" ".pre-commit-config.yaml"
Copy-KitFile "template/.github/workflows/sdd.yml" ".github/workflows/sdd.yml"

Write-Host ""
Write-Host "Bootstrap complete. Finish setup:"
Write-Host "  1. Fill the {{PLACEHOLDER}} sections in AGENTS.md (repo map, commands, boundaries)."
Write-Host "     Adapt verify.md workflow commands to this stack."
Write-Host "  2. Add expensive-to-reverse surfaces to scripts/sdd_tripwire.py GUARDED list."
Write-Host "  3. First contract? Copy docs/dev/contracts.example.json -> docs/dev/contracts.json and edit it."
Write-Host "  4. Verify: python scripts/check_sdd_docs.py validate ; python -m pytest tests -q"
if (Get-Command pre-commit -ErrorAction SilentlyContinue) {
    Write-Host "  5. pre-commit install"
}
