# Start All Services Script
# Starts PostgreSQL, PgBouncer, Backend, and Frontend

Write-Host "=== Starting XADXAI Application ===" -ForegroundColor Cyan

# Get script directory
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendPath = Split-Path -Parent $scriptPath

# 1. Check PostgreSQL
Write-Host ""
Write-Host "[1/4] Checking PostgreSQL..." -ForegroundColor Yellow
# Find the main PostgreSQL server service (not scheduling agent or other services)
$pgServices = Get-Service | Where-Object { 
    $_.DisplayName -like "*PostgreSQL*" -and 
    $_.DisplayName -notlike "*Scheduling Agent*" -and
    $_.DisplayName -notlike "*pgagent*"
} | Sort-Object DisplayName
$pgService = $pgServices | Select-Object -First 1

if ($pgService) {
    if ($pgService.Status -ne 'Running') {
        Write-Host "Starting PostgreSQL service: $($pgService.DisplayName)" -ForegroundColor Yellow
        try {
            Start-Service $pgService.Name -ErrorAction Stop
            Start-Sleep -Seconds 3
            Write-Host "PostgreSQL is running" -ForegroundColor Green
        } catch {
            Write-Host "Could not start PostgreSQL service: $_" -ForegroundColor Yellow
            Write-Host "Please start it manually or check if it's already running" -ForegroundColor Gray
        }
    } else {
        Write-Host "PostgreSQL is running" -ForegroundColor Green
    }
} else {
    Write-Host "PostgreSQL service not found. Please ensure PostgreSQL is installed and running." -ForegroundColor Yellow
    Write-Host "You can verify with: Get-Service | Where-Object { `$_.DisplayName -like '*PostgreSQL*' }" -ForegroundColor Gray
}

# 2. Start PgBouncer
Write-Host ""
Write-Host "[2/4] Starting PgBouncer..." -ForegroundColor Yellow
$pgbouncerScript = Join-Path $scriptPath "start_pgbouncer.ps1"
if (Test-Path $pgbouncerScript) {
    & $pgbouncerScript
    Start-Sleep -Seconds 2
} else {
    Write-Host "PgBouncer script not found. Skipping..." -ForegroundColor Yellow
    Write-Host "  You can start it manually: .\scripts\start_pgbouncer.ps1" -ForegroundColor Gray
}

# 3. Start Backend
Write-Host ""
Write-Host "[3/4] Starting Backend Server..." -ForegroundColor Yellow
Write-Host "Backend will be available at: http://localhost:8080" -ForegroundColor Cyan
Write-Host "Opening backend in new window..." -ForegroundColor Gray

# Check for virtual environment
$venvPath = Join-Path $backendPath "venv"
$venvPython = Join-Path $venvPath "Scripts\python.exe"
if (Test-Path $venvPython) {
    Write-Host "Using virtual environment: $venvPath" -ForegroundColor Gray
    $backendCommand = "cd '$backendPath'; Write-Host 'Starting Backend Server...' -ForegroundColor Green; & '$venvPython' -m uvicorn app:app --host 0.0.0.0 --port 8080 --reload"
} else {
    Write-Host "Virtual environment not found. Using system Python." -ForegroundColor Yellow
    Write-Host "If you get 'No module named uvicorn', activate venv first or install: pip install uvicorn" -ForegroundColor Yellow
    $backendCommand = "cd '$backendPath'; Write-Host 'Starting Backend Server...' -ForegroundColor Green; python -m uvicorn app:app --host 0.0.0.0 --port 8080 --reload"
}
Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendCommand

# 4. Start Frontend
Write-Host ""
Write-Host "[4/4] Starting Frontend..." -ForegroundColor Yellow
# Try multiple possible frontend paths
$possiblePaths = @(
    "C:\Lenovo X1\Programming\manipulai\frontend",
    "C:\Lenovo X1\Programming\PRINCESS_LIVE\trade_control\frontend",
    "C:\Lenovo X1\Programming\PRINCESS_LIVE\frontend"
)
$frontendPath = $null
foreach ($path in $possiblePaths) {
    if (Test-Path $path) {
        $frontendPath = $path
        break
    }
}

if ($frontendPath) {
    Write-Host "Frontend found at: $frontendPath" -ForegroundColor Cyan
    Write-Host "Frontend will be available at: http://localhost:5173" -ForegroundColor Cyan
    Write-Host "Opening frontend in new window..." -ForegroundColor Gray
    $frontendCommand = "cd '$frontendPath'; Write-Host 'Starting Frontend...' -ForegroundColor Green; npm run dev"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $frontendCommand
} else {
    Write-Host "Frontend not found in any of these locations:" -ForegroundColor Yellow
    foreach ($path in $possiblePaths) {
        Write-Host "  - $path" -ForegroundColor Gray
    }
    Write-Host "Please start frontend manually" -ForegroundColor Gray
}

Write-Host ""
Write-Host "=== All Services Started ===" -ForegroundColor Green
Write-Host "Backend: http://localhost:8080" -ForegroundColor White
Write-Host "Frontend: http://localhost:5173" -ForegroundColor White
Write-Host ""
Write-Host "Press Ctrl+C in each window to stop services" -ForegroundColor Yellow
$stopScriptPath = Join-Path $scriptPath "stop_all.ps1"
Write-Host "Or run the stop script:" -ForegroundColor Gray
Write-Host $stopScriptPath -ForegroundColor Gray
