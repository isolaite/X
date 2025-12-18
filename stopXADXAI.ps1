# Stop All Services Script
# Stops Backend, Frontend, and PgBouncer

Write-Host "=== Stopping XADXAI Application ===" -ForegroundColor Cyan

# Stop Backend (uvicorn)
Write-Host ""
Write-Host "[1/3] Stopping Backend Server..." -ForegroundColor Yellow
$backendProcesses = Get-Process -Name "python" -ErrorAction SilentlyContinue | Where-Object {
    $_.CommandLine -like "*uvicorn*" -or $_.Path -like "*uvicorn*"
}
if ($backendProcesses) {
    $backendProcesses | Stop-Process -Force
    Write-Host "Backend stopped" -ForegroundColor Green
} else {
    Write-Host "Backend process not found" -ForegroundColor Yellow
}

# Stop Frontend (node/npm)
Write-Host ""
Write-Host "[2/3] Stopping Frontend..." -ForegroundColor Yellow

# Method 1: Kill process using port 5173
try {
    $port5173 = Get-NetTCPConnection -LocalPort 5173 -ErrorAction SilentlyContinue
    if ($port5173) {
        Write-Host "Stopping process using port 5173 (PID: $($port5173.OwningProcess))..." -ForegroundColor Gray
        Stop-Process -Id $port5173.OwningProcess -Force -ErrorAction SilentlyContinue
        Write-Host "Frontend stopped (port 5173 freed)" -ForegroundColor Green
    } else {
        Write-Host "No process using port 5173" -ForegroundColor Yellow
    }
} catch {
    Write-Host "Could not check port 5173" -ForegroundColor Yellow
}

# Method 2: Kill any remaining node processes running vite
$frontendProcesses = Get-Process -Name "node" -ErrorAction SilentlyContinue
if ($frontendProcesses) {
    foreach ($proc in $frontendProcesses) {
        try {
            $cmdLine = (Get-CimInstance Win32_Process -Filter "ProcessId = $($proc.Id)").CommandLine
            if ($cmdLine -like "*vite*" -or $cmdLine -like "*npm*dev*") {
                Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
                Write-Host "Stopped additional frontend process (PID: $($proc.Id))" -ForegroundColor Green
            }
        } catch {
            # Ignore errors
        }
    }
}

# Stop PgBouncer
Write-Host ""
Write-Host "[3/3] Stopping PgBouncer..." -ForegroundColor Yellow
$pgbouncerProcesses = Get-Process -Name "pgbouncer" -ErrorAction SilentlyContinue
if ($pgbouncerProcesses) {
    $pgbouncerProcesses | Stop-Process -Force
    Write-Host "PgBouncer stopped" -ForegroundColor Green
} else {
    Write-Host "PgBouncer process not found" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "=== All Services Stopped ===" -ForegroundColor Green
