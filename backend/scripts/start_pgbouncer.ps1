# Start PgBouncer Script
# This script starts pgbouncer with the configured settings

$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendPath = Split-Path -Parent $scriptPath
$configFile = Join-Path $backendPath "pgbouncer.ini"

Write-Host "Starting PgBouncer..." -ForegroundColor Green
Write-Host "Config file: $configFile" -ForegroundColor Cyan

# Check if pgbouncer is installed
$pgbouncerPath = Get-Command pgbouncer -ErrorAction SilentlyContinue
if (-not $pgbouncerPath) {
    Write-Host "PgBouncer is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Please run: .\scripts\install_pgbouncer.ps1" -ForegroundColor Yellow
    exit 1
}

# Check if config file exists
if (-not (Test-Path $configFile)) {
    Write-Host "Config file not found: $configFile" -ForegroundColor Red
    exit 1
}

# Check if pgbouncer is already running
$existingProcess = Get-Process -Name "pgbouncer" -ErrorAction SilentlyContinue
if ($existingProcess) {
    Write-Host "PgBouncer is already running (PID: $($existingProcess.Id))" -ForegroundColor Yellow
    Write-Host "Stopping existing instance..." -ForegroundColor Yellow
    Stop-Process -Name "pgbouncer" -Force
    Start-Sleep -Seconds 2
}

# Start pgbouncer
Write-Host "Starting PgBouncer in daemon mode..." -ForegroundColor Green
Set-Location $backendPath
Start-Process -FilePath "pgbouncer" -ArgumentList "-d", $configFile -NoNewWindow

Start-Sleep -Seconds 2

# Check if it started successfully
$process = Get-Process -Name "pgbouncer" -ErrorAction SilentlyContinue
if ($process) {
    Write-Host "PgBouncer started successfully (PID: $($process.Id))" -ForegroundColor Green
    Write-Host "Listening on port 6432" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "To stop pgbouncer, run: Stop-Process -Name 'pgbouncer' -Force" -ForegroundColor Yellow
} else {
    Write-Host "Failed to start PgBouncer. Check pgbouncer.log for errors." -ForegroundColor Red
    $logFile = Join-Path $backendPath "pgbouncer.log"
    if (Test-Path $logFile) {
        Write-Host "Last 10 lines of log:" -ForegroundColor Yellow
        Get-Content $logFile -Tail 10
    }
}
