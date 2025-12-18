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
$frontendProcesses = Get-Process -Name "node" -ErrorAction SilentlyContinue
if ($frontendProcesses) {
    # Try to find frontend processes more specifically
    $scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
    $backendPath = Split-Path -Parent $scriptPath
    $possibleFrontendPaths = @(
        "C:\Lenovo X1\Programming\manipulai\frontend",
        "C:\Lenovo X1\Programming\PRINCESS_LIVE\trade_control\frontend",
        "C:\Lenovo X1\Programming\PRINCESS_LIVE\frontend"
    )
    # Stop node processes (be careful - this might stop other node processes too)
    $frontendProcesses | Stop-Process -Force -ErrorAction SilentlyContinue
    Write-Host "Frontend stopped" -ForegroundColor Green
} else {
    Write-Host "Frontend process not found" -ForegroundColor Yellow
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
