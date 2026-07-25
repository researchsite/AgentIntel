# AgentIntel — Start All Services
# Usage: .\start_all.ps1

Write-Host ""
Write-Host "=== AgentIntel Startup ===" -ForegroundColor Cyan

# ── 1. Actian VectorAI DB ─────────────────────────────────────────────────────
Write-Host ""
Write-Host "[1/3] Checking Actian VectorAI DB..." -ForegroundColor Yellow
$actianServices = @("ActianVectorAIDB", "ActianVectorAIDBDashboard")
foreach ($svc in $actianServices) {
    $s = Get-Service -Name $svc -ErrorAction SilentlyContinue
    if (-not $s) {
        Write-Host "      WARNING: Service '$svc' not found — skipping." -ForegroundColor Red
    } elseif ($s.Status -eq "Running") {
        Write-Host "      $($s.DisplayName) already running." -ForegroundColor Green
    } else {
        Write-Host "      Starting $($s.DisplayName)..." -ForegroundColor White
        Start-Service -Name $svc
        Start-Sleep -Seconds 2
        $s.Refresh()
        if ($s.Status -eq "Running") {
            Write-Host "      $($s.DisplayName) started." -ForegroundColor Green
        } else {
            Write-Host "      WARNING: $($s.DisplayName) failed to start." -ForegroundColor Red
        }
    }
}

# Wait for Actian REST API to be ready
Write-Host "      Waiting for Actian REST API (port 6573)..." -ForegroundColor Gray
$ready = $false
for ($i = 0; $i -lt 10; $i++) {
    try {
        $r = Invoke-RestMethod -Uri "http://127.0.0.1:6573/collections" -TimeoutSec 2 -ErrorAction Stop
        $ready = $true
        break
    } catch { Start-Sleep -Seconds 1 }
}
if ($ready) { Write-Host "      Actian REST API ready." -ForegroundColor Green }
else { Write-Host "      WARNING: Actian REST API not responding on port 6573." -ForegroundColor Red }

# ── 2. FastAPI backend ────────────────────────────────────────────────────────
Write-Host ""
Write-Host "[2/3] Starting FastAPI backend (port 8000)..." -ForegroundColor Yellow

# Kill any existing process on port 8000
$existing = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($existing) {
    $proc = Get-Process -Id $existing.OwningProcess -ErrorAction SilentlyContinue
    if ($proc) { Stop-Process -Id $proc.Id -Force; Start-Sleep -Seconds 1 }
}

$backendJob = Start-Job -ScriptBlock {
    Set-Location "c:\AI\AGentic\AgentIntel\backend"
    & ".\.venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload 2>&1
}

# Wait for backend to be ready
$backendReady = $false
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 1
    try {
        $h = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2 -ErrorAction Stop
        $backendReady = $true
        Write-Host "      Backend ready. Ollama=$($h.ollama) Band=$($h.band_connected) Guild=$($h.guild_connected) Actian=$($h.actian_connected)" -ForegroundColor Green
        break
    } catch {}
}
if (-not $backendReady) { Write-Host "      WARNING: Backend did not respond within 60s." -ForegroundColor Red }

# ── 3. Next.js frontend ───────────────────────────────────────────────────────
Write-Host ""
Write-Host "[3/3] Starting Next.js frontend..." -ForegroundColor Yellow

$frontendJob = Start-Job -ScriptBlock {
    Set-Location "c:\AI\AGentic\AgentIntel\frontend"
    npm run dev 2>&1
}

# Wait for frontend to be ready (try port 3000 and 7000)
$frontendPort = $null
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Seconds 1
    foreach ($port in @(3000, 7000)) {
        try {
            $null = Invoke-WebRequest -Uri "http://localhost:$port" -TimeoutSec 1 -ErrorAction Stop
            $frontendPort = $port
            break
        } catch {
            if ($_.Exception.Response) { $frontendPort = $port; break }
        }
    }
    if ($frontendPort) { break }
}

if ($frontendPort) {
    Write-Host "      Frontend ready at http://localhost:$frontendPort" -ForegroundColor Green
} else {
    Write-Host "      Frontend starting (may take a few more seconds — check http://localhost:3000)" -ForegroundColor Yellow
}

# ── Summary ───────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "=== All services started ===" -ForegroundColor Cyan
Write-Host ""
$displayFrontendPort = if ($frontendPort) { $frontendPort } else { 3000 }
Write-Host "  Frontend:  http://localhost:$displayFrontendPort" -ForegroundColor White
Write-Host "  Backend:   http://localhost:8000" -ForegroundColor White
Write-Host "  API docs:  http://localhost:8000/docs" -ForegroundColor White
Write-Host "  Health:    http://localhost:8000/health" -ForegroundColor White
Write-Host "  Actian DB: http://localhost:6575  (dashboard)" -ForegroundColor White
Write-Host ""
Write-Host "Background jobs: $($backendJob.Id) (backend), $($frontendJob.Id) (frontend)" -ForegroundColor Gray
Write-Host "To stop all:  .\shutdown.ps1" -ForegroundColor Gray
Write-Host ""

# Keep script alive so jobs stay running, or detach them
Write-Host "Press Ctrl+C to stop watching (services keep running in background)" -ForegroundColor Gray
try {
    while ($true) {
        Start-Sleep -Seconds 10
        $bState = (Get-Job -Id $backendJob.Id).State
        $fState = (Get-Job -Id $frontendJob.Id).State
        if ($bState -ne "Running" -or $fState -ne "Running") {
            Write-Host "  Backend: $bState  Frontend: $fState" -ForegroundColor Yellow
        }
    }
} finally {
    Write-Host "Watcher stopped. Services are still running in background jobs." -ForegroundColor Gray
}
