# Start All Services Script
# Starts PostgreSQL, PgBouncer, Backend, and Frontend

# Set error action preference
$ErrorActionPreference = "Continue"

# Get script directory - handle both double-click and command-line execution
if ($MyInvocation.MyCommand.Path) {
    $scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
} elseif ($PSCommandPath) {
    $scriptPath = Split-Path -Parent $PSCommandPath
} else {
    # Default to C:\XADXAI-1 if all else fails
    $scriptPath = "C:\XADXAI-1"
}

# Determine backend path: if script is in a 'scripts' subdirectory, backend is parent
# Otherwise, backend is the same as script directory
$scriptsDir = Join-Path $scriptPath "scripts"
if ((Split-Path -Leaf $scriptPath) -eq "scripts") {
    # Script is in scripts subdirectory, backend is parent
    $backendPath = Split-Path -Parent $scriptPath
    $scriptsPath = $scriptPath  # Scripts directory is where script is
} elseif (Test-Path $scriptsDir) {
    # Script is in backend root, but scripts subdirectory exists
    $backendPath = $scriptPath
    $scriptsPath = $scriptsDir  # Scripts directory is subdirectory
} else {
    # Script is directly in backend directory, no scripts subdirectory
    $backendPath = $scriptPath
    $scriptsPath = $scriptPath  # Use same directory for scripts
}

# Ensure we're in the right directory
if (-not (Test-Path $backendPath)) {
    Write-Host "Error: Could not find backend path: $backendPath" -ForegroundColor Red
    Write-Host "Press any key to exit..."
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    exit 1
}

Write-Host "=== Starting XADXAI Application ===" -ForegroundColor Cyan
Write-Host "Script path: $scriptPath" -ForegroundColor Gray
Write-Host "Backend path: $backendPath" -ForegroundColor Gray

try {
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
$setupScript = Join-Path $scriptsPath "setup_database.py"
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
$pgbouncerScript = Join-Path $scriptsPath "start_pgbouncer.ps1"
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

# Check for virtual environment
# venv should be in backend directory
$venvPath = Join-Path $PSScriptRoot "venv" # Assuming venv is in the project root
$venvPython = Join-Path $venvPath "Scripts\python.exe"
$requirementsFile = Join-Path $PSScriptRoot "requirements.txt"

# Ensure virtual environment exists

# Install/upgrade requirements
if (Test-Path $requirementsFile) {
    Write-Host "Installing/upgrading requirements..." -ForegroundColor Yellow
    Write-Host "This may take a few minutes on first run..." -ForegroundColor Gray
    
    # Upgrade pip first
    & $venvPython -m pip install --upgrade pip --quiet
    if ($LASTEXITCODE -ne 0) {
        Write-Host "WARNING: Failed to upgrade pip, continuing anyway..." -ForegroundColor Yellow
    }
    
    # Install requirements
    & $venvPython -m pip install -r $requirementsFile
    if ($LASTEXITCODE -ne 0) {
        Write-Host "WARNING: Some requirements may have failed to install" -ForegroundColor Yellow
        Write-Host "The server will attempt to start anyway..." -ForegroundColor Gray
    } else {
        Write-Host "Requirements installed successfully" -ForegroundColor Green
    }
} else {
    Write-Host "WARNING: requirements.txt not found at: $requirementsFile" -ForegroundColor Yellow
    Write-Host "Attempting to start server anyway..." -ForegroundColor Gray
}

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

# Verify backend path and check for app module
Write-Host "Verifying backend path: $backendPath" -ForegroundColor Gray
if (-not (Test-Path $backendPath)) {
    Write-Host "ERROR: Backend path does not exist: $backendPath" -ForegroundColor Red
    throw "Backend path not found"
}

# List Python files in backend directory for debugging
Write-Host "Scanning for Python files in backend directory..." -ForegroundColor Gray
$pythonFiles = Get-ChildItem -Path $backendPath -Filter "*.py" -File | Select-Object -First 10
if ($pythonFiles) {
    Write-Host "Found Python files:" -ForegroundColor Gray
    foreach ($file in $pythonFiles) {
        Write-Host "  - $($file.Name)" -ForegroundColor Gray
    }
} else {
    Write-Host "No Python files found in root directory" -ForegroundColor Yellow
}

# Check subdirectories for app
$subDirs = Get-ChildItem -Path $backendPath -Directory | Where-Object { $_.Name -match "^(app|src|backend)$" }
if ($subDirs) {
    Write-Host "Found potential app directories:" -ForegroundColor Gray
    foreach ($dir in $subDirs) {
        Write-Host "  - $($dir.Name)" -ForegroundColor Gray
    }
}

# Check if app.py exists or if app is a directory
$appPy = Join-Path $backendPath "app.py"
$appDir = Join-Path $backendPath "app"
$mainPy = Join-Path $backendPath "main.py"
$srcAppDir = Join-Path $backendPath "src\app"
$backendAppDir = Join-Path $backendPath "backend\app"

# Determine the correct app module
$appModule = "app:app"  # Default
$uvicornWorkingDir = $backendPath  # Default working directory
if (Test-Path $appPy) {
    Write-Host "Found app.py in backend directory" -ForegroundColor Green
    $appModule = "app:app"
} elseif (Test-Path $mainPy) {
    Write-Host "Found main.py, using main:app" -ForegroundColor Green
    $appModule = "main:app"
} elseif (Test-Path $appDir) {
    $appInit = Join-Path $appDir "__init__.py"
    $appMain = Join-Path $appDir "main.py"
    if (Test-Path $appInit -or Test-Path $appMain) {
        Write-Host "Found app directory with Python files" -ForegroundColor Green
        $appModule = "app:app"
    } else {
        Write-Host "Found app directory but no Python files - checking for main.py" -ForegroundColor Yellow
        $appMainPy = Join-Path $appDir "main.py"
        if (Test-Path $appMainPy) {
            $appModule = "app.main:app"
        }
    }
} elseif (Test-Path $srcAppDir) {
    Write-Host "Found src/app directory" -ForegroundColor Green
    $appModule = "app:app"
    $uvicornWorkingDir = Join-Path $backendPath "src"
} elseif (Test-Path $backendAppDir) {
    Write-Host "Found backend/app directory" -ForegroundColor Green
    $appModule = "app:app"
    $uvicornWorkingDir = Join-Path $backendPath "backend"
} else {
    Write-Host "WARNING: Could not find app.py, app directory, or main.py in $backendPath" -ForegroundColor Yellow
    Write-Host "Attempting to find app using Python..." -ForegroundColor Gray
    
    # Try to find app using Python
    $findAppScript = @"
import os
import sys
from pathlib import Path

backend_path = r'$backendPath'
os.chdir(backend_path)
sys.path.insert(0, backend_path)

# Search for FastAPI app in Python files
found_modules = []
for py_file in Path(backend_path).rglob('*.py'):
    try:
        content = py_file.read_text(encoding='utf-8', errors='ignore')
        if 'FastAPI' in content and ('app = ' in content or 'app=' in content or 'app=' in content.replace(' ', '')):
            rel_path = py_file.relative_to(backend_path)
            if str(rel_path) == 'app.py':
                print('FOUND:app:app')
                sys.exit(0)
            elif str(rel_path) == 'main.py':
                print('FOUND:main:app')
                sys.exit(0)
            else:
                # Convert path to module
                module_parts = str(rel_path).replace('\\', '/').replace('.py', '').split('/')
                module_path = '.'.join(module_parts)
                print(f'FOUND:{module_path}:app')
                sys.exit(0)
    except Exception as e:
        pass

print('NOT_FOUND')
sys.exit(1)
"@
    
    # Use venv Python if available, otherwise system Python
    $findAppPython = if (Test-Path $venvPython) { $venvPython } else { "python" }
    $findResult = & $findAppPython -c $findAppScript 2>&1
    if ($findResult -match "FOUND:(.+)") {
        $appModule = $matches[1]
        Write-Host "Found app module: $appModule" -ForegroundColor Green
        
        # If module is in a subdirectory (e.g., backend.app:app), working dir must be root for imports
        # But we'll note where .env is located
        if ($appModule -match "^([^.]+)\.(.+):app$") {
            $subDir = $matches[1]
            $subDirPath = Join-Path $backendPath $subDir
            if (Test-Path $subDirPath) {
                # For subdirectory modules, working dir must be root for Python imports to work
                $uvicornWorkingDir = $backendPath
                $subDirEnv = Join-Path $subDirPath ".env"
                $rootEnv = Join-Path $backendPath ".env"
                if (Test-Path $subDirEnv) {
                    Write-Host "Note: .env found in $subDir subdirectory. App code should load it from there." -ForegroundColor Gray
                } elseif (Test-Path $rootEnv) {
                    Write-Host "Found .env in root directory" -ForegroundColor Gray
                } else {
                    Write-Host "WARNING: No .env found in root or $subDir subdirectory" -ForegroundColor Yellow
                }
            }
        }
    } else {
        Write-Host "Could not automatically detect app module" -ForegroundColor Red
        Write-Host "Search result: $findResult" -ForegroundColor Gray
        Write-Host "Please check your backend structure. Common patterns:" -ForegroundColor Yellow
        Write-Host "  - app.py with 'app = FastAPI()'" -ForegroundColor Gray
        Write-Host "  - main.py with 'app = FastAPI()'" -ForegroundColor Gray
        Write-Host "  - app/ directory with __init__.py or main.py" -ForegroundColor Gray
    }
}

# $uvicornWorkingDir is already set above, either to $backendPath or modified path

Write-Host "Using app module: $appModule" -ForegroundColor Cyan
Write-Host "Working directory: $uvicornWorkingDir" -ForegroundColor Cyan

# Check for .env file
$envFile = Join-Path $uvicornWorkingDir ".env"
$rootEnvFile = Join-Path $backendPath ".env"
if (Test-Path $envFile) {
    Write-Host "Found .env file in working directory" -ForegroundColor Green
} elseif (Test-Path $rootEnvFile) {
    Write-Host "Found .env file in root directory (not in working directory)" -ForegroundColor Yellow
    Write-Host "Note: App may need to load .env from: $rootEnvFile" -ForegroundColor Gray
} else {
    Write-Host "WARNING: No .env file found in $uvicornWorkingDir or $backendPath" -ForegroundColor Yellow
    Write-Host "Database connection may fail. Ensure .env file exists with DB_PASS set." -ForegroundColor Yellow
}


# Always use virtual environment Python (we created it above if it didn't exist)
if (Test-Path $venvPython) {
    Write-Host "Using virtual environment: $venvPath" -ForegroundColor Green
    $backendCommand = "Write-Host 'Starting Backend Server...' -ForegroundColor Green; Write-Host 'Working directory: $uvicornWorkingDir' -ForegroundColor Gray; Write-Host 'App module: $appModule' -ForegroundColor Gray; . '$venvPath\\Scripts\\activate.ps1' ; & '$venvPython' -m uvicorn $appModule --host 0.0.0.0 --port $backendPort --reload"
} else {
    Write-Host "ERROR: Virtual environment Python not found at: $venvPython" -ForegroundColor Red
    Write-Host "Please ensure the virtual environment was created successfully by running 'python -m venv venv' in the project root." -ForegroundColor Yellow
    Write-Host "Press any key to exit..."
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    exit 1
}

# Log backend output to a file for troubleshooting
$backendLog = Join-Path $backendPath "backend_server.log"
Write-Host "Logging backend output to: $backendLog" -ForegroundColor Gray

# Start backend and capture process object for monitoring
$backendProc = Start-Process powershell -ArgumentList "-NoExit", "-Command", "$backendCommand | Tee-Object -FilePath '$backendLog'" -WorkingDirectory $uvicornWorkingDir -PassThru
Start-Sleep -Seconds 3  # Give backend a moment to start writing to log

# Check if backend started successfully by scanning log for Uvicorn startup or errors
# Note: We continue to start frontend even if backend has issues, as they can run independently
if (Test-Path $backendLog) {
    Start-Sleep -Seconds 2  # Additional wait for log to populate
    $logContent = Get-Content $backendLog -Raw -ErrorAction SilentlyContinue
    if ($logContent) {
        if ($logContent -match "Uvicorn running on") {
            Write-Host "Backend started successfully on port $backendPort." -ForegroundColor Green
        } elseif ($logContent -match "Address already in use") {
            Write-Host "WARNING: Backend port $backendPort is already in use." -ForegroundColor Yellow
            Write-Host "Backend process may already be running. Continuing to start frontend..." -ForegroundColor Gray
        } elseif ($logContent -match "ModuleNotFoundError|ImportError") {
            Write-Host "WARNING: Backend may have import errors. Check $backendLog for details." -ForegroundColor Yellow
            Write-Host "Continuing to start frontend (backend and frontend can run independently)..." -ForegroundColor Gray
        } else {
            Write-Host "Backend is starting (check $backendLog for status)..." -ForegroundColor Gray
        }
    } else {
        Write-Host "Backend log is empty, backend may still be starting..." -ForegroundColor Gray
    }
} else {
    Write-Host "Backend log file not found yet, backend may still be starting..." -ForegroundColor Gray
}

# 4. Start Frontend
Write-Host ""
Write-Host "[4/4] Starting Frontend..." -ForegroundColor Yellow
# Frontend should be in the same directory as backend
$frontendPath = Join-Path $backendPath "frontend"

# If not found, try parent directory
if (-not (Test-Path $frontendPath)) {
    $parentPath = Split-Path -Parent $backendPath
    $frontendPath = Join-Path $parentPath "frontend"
}

# Verify frontend path exists
if (-not (Test-Path $frontendPath)) {
    $frontendPath = $null
}

if ($frontendPath) {
    Write-Host "Frontend found at: $frontendPath" -ForegroundColor Cyan

    # Kill any process using port 5173 before starting
    Write-Host "Checking for processes using port 5173..." -ForegroundColor Gray
    try {
        $port5173 = Get-NetTCPConnection -LocalPort 5173 -ErrorAction SilentlyContinue
        if ($port5173) {
            $processIds = $port5173 | Select-Object -ExpandProperty OwningProcess -Unique
            if ($processIds) {
                Write-Host "Port 5173 is in use. Stopping existing process(es): $($processIds -join ', ')" -ForegroundColor Yellow
                foreach ($pid in $processIds) {
                    Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
                }
                Start-Sleep -Seconds 3
                Write-Host "Port 5173 freed" -ForegroundColor Green
            }
        }
    } catch {
        # Port not in use, continue
    }

    Write-Host "Frontend will be available at: http://localhost:5173" -ForegroundColor Cyan
    Write-Host "Opening frontend in new window..." -ForegroundColor Gray
    
    # Verify npm is available
    try {
        $npmVersion = & npm --version 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "npm is available (version: $npmVersion)" -ForegroundColor Green
        } else {
            Write-Host "WARNING: npm command failed. Frontend may not start properly." -ForegroundColor Yellow
        }
    } catch {
        Write-Host "WARNING: Could not verify npm. Frontend may not start properly." -ForegroundColor Yellow
    }
    
    # Build frontend command with better error handling
    $frontendCommand = @"
`$ErrorActionPreference = 'Continue'
cd '$frontendPath'
Write-Host 'Starting Frontend...' -ForegroundColor Green
Write-Host 'Working directory: ' -NoNewline; Write-Host (Get-Location).Path -ForegroundColor Gray
if (Test-Path 'package.json') {
    Write-Host 'package.json found' -ForegroundColor Green
    Write-Host 'Running: npm run dev' -ForegroundColor Gray
    npm run dev
} else {
    Write-Host 'ERROR: package.json not found in frontend directory!' -ForegroundColor Red
    Write-Host 'Press any key to exit...'
    `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')
}
"@
    
    try {
        Start-Process powershell -ArgumentList "-NoExit", "-Command", $frontendCommand -ErrorAction Stop
        Write-Host "Frontend startup command executed" -ForegroundColor Green
    } catch {
        Write-Host "ERROR: Failed to start frontend: $_" -ForegroundColor Red
        Write-Host "You can start it manually by running: cd '$frontendPath'; npm run dev" -ForegroundColor Yellow
    }
} else {
    Write-Host "Frontend not found at: $frontendPath" -ForegroundColor Yellow
    Write-Host "Expected location: $(Join-Path $backendPath 'frontend')" -ForegroundColor Gray
    Write-Host "Please start frontend manually or check the path" -ForegroundColor Gray
}

Write-Host ""
Write-Host "=== All Services Started ===" -ForegroundColor Green
Write-Host "Backend: http://localhost:$backendPort" -ForegroundColor White
Write-Host "Frontend: http://localhost:5173" -ForegroundColor White
Write-Host ""
Write-Host "Press Ctrl+C in each window to stop services" -ForegroundColor Yellow
$stopScriptPath = Join-Path $backendPath "stopXADXAI.ps1"
if (Test-Path $stopScriptPath) {
    Write-Host "Or run the stop script:" -ForegroundColor Gray
    Write-Host $stopScriptPath -ForegroundColor Gray
}
Write-Host ""
Write-Host "Press any key to close this window (services will continue running)..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
} catch {
    Write-Host ""
    Write-Host "ERROR: An error occurred while starting services" -ForegroundColor Red
    Write-Host "Error details: $_" -ForegroundColor Red
    Write-Host ""
    Write-Host "Press any key to exit..." -ForegroundColor Yellow
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    exit 1
}
