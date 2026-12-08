# Run Week 3 promptfoo regression from this folder.
# Usage:
#   .\run_promptfoo.ps1              # offline regression
#   .\run_promptfoo.ps1 -Ollama      # live Llama via Ollama
#   .\run_promptfoo.ps1 -View        # open results UI after eval
#   .\run_promptfoo.ps1 -Redteam     # red-team (may prompt for email once)

param(
    [switch]$Ollama,
    [switch]$Redteam,
    [switch]$View
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$repoRoot = (Resolve-Path "..\..").Path
$env:USE_LOCAL_LLM = if ($Ollama) { "1" } else { "0" }
$env:PYTHONPATH = "$repoRoot;$repoRoot\week2-langgraph;$repoRoot\week3-evals"

$config = if ($Redteam) {
    "promptfooconfig.redteam.yaml"
} elseif ($Ollama) {
    "promptfooconfig.ollama.yaml"
} else {
    "promptfooconfig.yaml"
}

Write-Host "Config: $config"
Write-Host "PYTHONPATH: $env:PYTHONPATH"
Write-Host "USE_LOCAL_LLM: $env:USE_LOCAL_LLM"
Write-Host ""

if ($Redteam) {
    npx --yes promptfoo redteam run -c $config
} else {
    npx --yes promptfoo eval -c $config --no-cache
    if ($LASTEXITCODE -ne 0) {
        Write-Host "promptfoo eval failed (exit $LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

if ($View -and -not $Redteam) {
    npx --yes promptfoo view
}
