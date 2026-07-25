# AgentIntel — Safe Shutdown Script
# Stops: FastAPI backend, Next.js frontend, Actian VectorAI DB services

Write-Host ""
Write-Host "=== AgentIntel Shutdown ===" -ForegroundColor Cyan

# ── 1. Stop FastAPI backend (uvicorn / Python) ────────────────────────────────
Write-Host ""
Write-Host "[1/3] Stopping FastAPI backend..." -ForegroundColor Yellow
$uvicorn = Get-Process -Name python -ErrorAction SilentlyContinue
if ($uvicorn) {
    $uvicorn | Stop-Process -Force -Confirm:$false
    Write-Host "      FastAPI backend stopped." -ForegroundColor Green
} else {
    Write-Host "      FastAPI backend was not running." -ForegroundColor Gray
}

# ── 2. Stop Next.js frontend (node) ──────────────────────────────────────────
Write-Host ""
Write-Host "[2/3] Stopping Next.js frontend..." -ForegroundColor Yellow
# Find node processes holding port 3000 or 7000
$ports = @(3000, 7000)
foreach ($port in $ports) {
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        $processId = $conn.OwningProcess
        $proc = Get-Process -Id $processId -ErrorAction SilentlyContinue
        if ($proc) {
            Stop-Process -Id $processId -Force -Confirm:$false
            Write-Host "      Stopped $($proc.Name) (PID $processId) on port $port." -ForegroundColor Green
        }
    }
}
# Also stop any remaining node processes running next-server
$node = Get-Process -Name node -ErrorAction SilentlyContinue | Where-Object {
    (Get-NetTCPConnection -OwningProcess $_.Id -ErrorAction SilentlyContinue) -ne $null
}
if ($node) {
    $node | Stop-Process -Force -Confirm:$false
    Write-Host "      Node/Next.js processes stopped." -ForegroundColor Green
} else {
    Write-Host "      No Node/Next.js processes found." -ForegroundColor Gray
}

# ── 3. Stop Actian VectorAI DB services ──────────────────────────────────────
Write-Host ""
Write-Host "[3/3] Stopping Actian VectorAI DB services..." -ForegroundColor Yellow

$actianServices = @("ActianVectorAIDB", "ActianVectorAIDBDashboard")
foreach ($svc in $actianServices) {
    $s = Get-Service -Name $svc -ErrorAction SilentlyContinue
    if ($s) {
        if ($s.Status -eq "Running") {
            Stop-Service -Name $svc -Force -Confirm:$false
            Write-Host "      Stopped: $($s.DisplayName)" -ForegroundColor Green
        } else {
            Write-Host "      Already stopped: $($s.DisplayName)" -ForegroundColor Gray
        }
    } else {
        Write-Host "      Service not found: $svc" -ForegroundColor Gray
    }
}

# ── Summary ───────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "=== Shutdown complete ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "To restart:" -ForegroundColor White
Write-Host "  Backend:  cd backend && .\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload" -ForegroundColor Gray
Write-Host "  Frontend: cd frontend && npm run dev" -ForegroundColor Gray
Write-Host "  Actian:   Start-Service ActianVectorAIDB, ActianVectorAIDBDashboard" -ForegroundColor Gray
Write-Host ""
