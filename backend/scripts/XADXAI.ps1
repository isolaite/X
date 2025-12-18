# Start All Services Script
# Starts PostgreSQL, PgBouncer, Backend, and Frontend

Write-Host "=== Starting XADXAI Application ===" -ForegroundColor Cyan

# Get script directory
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendPath = Split-Path -Parent $scriptPath

# 1. Check PostgreSQL and Database
Write-Host ""
Write-Host "[1/4] Checking PostgreSQL and Database..." -ForegroundColor Yellow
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

# Check if database exists using Python
Write-Host "Checking if database exists..." -ForegroundColor Gray
$setupScript = Join-Path $scriptPath "setup_database.py"
$venvPython = Join-Path $backendPath "venv\Scripts\python.exe"
$pythonCmd = if (Test-Path $venvPython) { $venvPython } else { "python" }

if (Test-Path $setupScript) {
    # Use Python to check and create database
    $checkScript = @"
import os
import sys
from pathlib import Path
sys.path.insert(0, r'$backendPath')
os.chdir(r'$backendPath')
from dotenv import load_dotenv
load_dotenv()
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

db_name = os.getenv('DB_NAME', 'manipulai')
db_user = os.getenv('DB_USER', 'postgres')
db_password = os.getenv('DB_PASS') or os.getenv('DB_PASSWORD', '')
db_host = os.getenv('DB_HOST', 'localhost')
db_port = int(os.getenv('DB_PORT', '5432'))

if not db_password:
    print('DB_PASS not set, skipping database check')
    sys.exit(0)

try:
    conn = psycopg2.connect(
        dbname='postgres',
        user=db_user,
        password=db_password,
        host=db_host,
        port=db_port
    )
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
    exists = cur.fetchone()
    cur.close()
    conn.close()
    
    if exists:
        print(f'Database {db_name} exists')
        sys.exit(0)
    else:
        print(f'Database {db_name} does not exist')
        sys.exit(1)
except Exception as e:
    print(f'Error checking database: {e}')
    sys.exit(1)
"@
    
    $checkResult = & $pythonCmd -c $checkScript 2>&1
    if ($LASTEXITCODE -ne 0 -or $checkResult -notmatch "exists") {
        Write-Host "Database does not exist. Creating it..." -ForegroundColor Yellow
        & $pythonCmd $setupScript 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Write-Host "Database created successfully" -ForegroundColor Green
        } else {
            Write-Host "Database creation failed. Please run: python scripts/setup_database.py" -ForegroundColor Red
        }
    } else {
        Write-Host $checkResult -ForegroundColor Green
    }
} else {
    Write-Host "Database setup script not found. Skipping database check." -ForegroundColor Yellow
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

# Get port from .env or use default 8081
$envFile = Join-Path $backendPath ".env"
$backendPort = 8081  # Default port
if (Test-Path $envFile) {
    $envContent = Get-Content $envFile -Raw
    if ($envContent -match "MANIPULAI_API_PORT=(\d+)") {
        $backendPort = [int]$matches[1]
    }
}

# Check if port is already in use
$portInUse = Get-NetTCPConnection -LocalPort $backendPort -ErrorAction SilentlyContinue
if ($portInUse) {
    Write-Host "Port $backendPort is already in use!" -ForegroundColor Red
    $processId = $portInUse.OwningProcess
    $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
    if ($process) {
        Write-Host "Process using port $backendPort : $($process.ProcessName) (PID: $processId)" -ForegroundColor Yellow
        Write-Host "Stopping the process..." -ForegroundColor Yellow
        Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
        Write-Host "Port $backendPort should now be available" -ForegroundColor Green
    } else {
        Write-Host "Could not identify process. Trying to use port $backendPort anyway..." -ForegroundColor Yellow
    }
}

Write-Host "Backend will be available at: http://localhost:$backendPort" -ForegroundColor Cyan
Write-Host "Opening backend in new window..." -ForegroundColor Gray

# Check for virtual environment
$venvPath = Join-Path $backendPath "venv"
$venvPython = Join-Path $venvPath "Scripts\python.exe"
if (Test-Path $venvPython) {
    Write-Host "Using virtual environment: $venvPath" -ForegroundColor Gray
    $backendCommand = "cd '$backendPath'; Write-Host 'Starting Backend Server...' -ForegroundColor Green; & '$venvPython' -m uvicorn app:app --host 0.0.0.0 --port $backendPort --reload"
} else {
    Write-Host "Virtual environment not found. Using system Python." -ForegroundColor Yellow
    Write-Host "If you get 'No module named uvicorn', activate venv first or install: pip install uvicorn" -ForegroundColor Yellow
    $backendCommand = "cd '$backendPath'; Write-Host 'Starting Backend Server...' -ForegroundColor Green; python -m uvicorn app:app --host 0.0.0.0 --port $backendPort --reload"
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
Write-Host "Backend: http://localhost:$backendPort" -ForegroundColor White
Write-Host "Frontend: http://localhost:5173" -ForegroundColor White
Write-Host ""
Write-Host "Press Ctrl+C in each window to stop services" -ForegroundColor Yellow
$stopScriptPath = Join-Path $scriptPath "stopXADXAI.ps1"
Write-Host "Or run the stop script:" -ForegroundColor Gray
Write-Host $stopScriptPath -ForegroundColor Gray
