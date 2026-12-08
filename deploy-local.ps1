# Keep Week 2 web UI + promptfoo view running as SEPARATE processes.
# They do not stop each other.
#
#   .\deploy-local.ps1
#
# URLs:
#   Week 2 UI:     http://127.0.0.1:8765
#   Promptfoo UI:  http://127.0.0.1:15500

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Repo

function Test-Port([int]$Port) {
    try {
        $c = New-Object System.Net.Sockets.TcpClient
        $c.Connect("127.0.0.1", $Port)
        $c.Close()
        return $true
    } catch {
        return $false
    }
}

$logs = Join-Path $Repo "logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null

# --- Week 2 UI (port 8765) ---
if (Test-Port 8765) {
    Write-Host "[ok] Week 2 UI already running on http://127.0.0.1:8765" -ForegroundColor Green
} else {
    Write-Host "[start] Week 2 UI on :8765 ..." -ForegroundColor Yellow
    $envBlock = @"
`$env:USE_LOCAL_LLM='0'
`$env:USE_MEMORY_CHECKPOINTER='1'
`$env:PYTHONPATH='$Repo;$Repo\week2-langgraph;$Repo\week2-mcp-server;$Repo\week2-ui'
Set-Location '$Repo\week2-ui'
python -m uvicorn app:app --host 127.0.0.1 --port 8765
"@
    $week2Script = Join-Path $logs "start-week2-ui.ps1"
    Set-Content -Path $week2Script -Value $envBlock -Encoding UTF8
    Start-Process -FilePath "powershell.exe" -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $week2Script
    ) -WindowStyle Minimized -RedirectStandardOutput (Join-Path $logs "week2-ui.out.log") -RedirectStandardError (Join-Path $logs "week2-ui.err.log")
    Start-Sleep -Seconds 3
    if (Test-Port 8765) {
        Write-Host "[ok] Week 2 UI → http://127.0.0.1:8765" -ForegroundColor Green
    } else {
        Write-Host "[warn] Week 2 UI did not open port yet — check logs\week2-ui.err.log" -ForegroundColor Red
    }
}

# --- Promptfoo view (port 15500) — separate from Week 2 ---
if (Test-Port 15500) {
    Write-Host "[ok] Promptfoo already running on http://127.0.0.1:15500" -ForegroundColor Green
} else {
    Write-Host "[start] Promptfoo view on :15500 ..." -ForegroundColor Yellow
    # Ensure latest offline eval exists so the UI has results to show
    Push-Location (Join-Path $Repo "week3-evals\promptfoo")
    $env:USE_LOCAL_LLM = "0"
    $env:PYTHONPATH = "$Repo;$Repo\week2-langgraph;$Repo\week3-evals"
    try {
        npx --yes promptfoo eval -c promptfooconfig.yaml --no-cache 2>&1 | Out-File (Join-Path $logs "promptfoo-eval.log")
    } catch {
        Write-Host "[warn] eval step had issues; still starting view UI" -ForegroundColor Yellow
    }

    $pfScript = Join-Path $logs "start-promptfoo.ps1"
    @"
Set-Location '$Repo\week3-evals\promptfoo'
`$env:USE_LOCAL_LLM='0'
`$env:PYTHONPATH='$Repo;$Repo\week2-langgraph;$Repo\week3-evals'
npx --yes promptfoo view -y --port 15500
"@ | Set-Content -Path $pfScript -Encoding UTF8

    Start-Process -FilePath "powershell.exe" -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $pfScript
    ) -WindowStyle Minimized -RedirectStandardOutput (Join-Path $logs "promptfoo.out.log") -RedirectStandardError (Join-Path $logs "promptfoo.err.log")
    Pop-Location
    Start-Sleep -Seconds 5
    if (Test-Port 15500) {
        Write-Host "[ok] Promptfoo → http://127.0.0.1:15500" -ForegroundColor Green
    } else {
        Write-Host "[warn] Promptfoo view not up yet — check logs\promptfoo.err.log" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "Both services are independent — stopping one will not stop the other." -ForegroundColor Cyan
Write-Host "  Week 2 UI:    http://127.0.0.1:8765"
Write-Host "  Promptfoo:    http://127.0.0.1:15500"
Write-Host ""
