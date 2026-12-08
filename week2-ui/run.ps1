# Start Week 2 web UI — open in your browser (not a terminal console).
#   .\run.ps1
# Then visit: http://127.0.0.1:8765

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$repo = (Resolve-Path "..").Path
$env:PYTHONPATH = "$repo;$repo\week2-langgraph;$repo\week2-mcp-server;$PSScriptRoot"
$env:USE_MEMORY_CHECKPOINTER = if ($env:USE_MEMORY_CHECKPOINTER) { $env:USE_MEMORY_CHECKPOINTER } else { "1" }
$env:USE_LOCAL_LLM = if ($env:USE_LOCAL_LLM) { $env:USE_LOCAL_LLM } else { "0" }
$env:HOST = if ($env:HOST) { $env:HOST } else { "127.0.0.1" }
$env:PORT = if ($env:PORT) { $env:PORT } else { "8765" }

python -m pip install -q -r requirements.txt
if (-not $?) { python -m pip install -q fastapi "uvicorn[standard]" pydantic langgraph }

Write-Host ""
Write-Host "Shipment Lab (Week 2 web UI)" -ForegroundColor Yellow
Write-Host "Open in browser: http://$($env:HOST):$($env:PORT)" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop."
Write-Host ""

python -m uvicorn app:app --host $env:HOST --port $env:PORT
