# PowerShell script to create .env and run database setup

Write-Host "=== Manipulai Database Setup ===" -ForegroundColor Cyan
Write-Host ""

# Check if .env exists
if (Test-Path ".env") {
    Write-Host "✓ .env file already exists" -ForegroundColor Green
    $overwrite = Read-Host "Overwrite? (y/N)"
    if ($overwrite -ne "y") {
        Write-Host "Skipping .env creation" -ForegroundColor Yellow
    } else {
        Write-Host "Creating .env file..." -ForegroundColor Yellow
        $createEnv = $true
    }
} else {
    Write-Host "Creating .env file..." -ForegroundColor Yellow
    $createEnv = $true
}

# Create .env file
if ($createEnv) {
    $envContent = @"
# Manipulai Environment Configuration

# API Authentication
MANIPULAI_USER=admin
MANIPULAI_PASS=changeme

# Database Configuration
DB_NAME=manipulai
DB_USER=postgres
DB_PASS=postgres
DB_HOST=localhost
DB_PORT=5432

# Broker Configuration
BROKER_TYPE=ctrader

# cTrader Demo Account
CTRADER_ACCOUNT_ID=9726908
CTRADER_PASSWORD=5XJ!SIez81DsYh
CTRADER_SERVER=cTrader demo

# Strategy Configuration
STRATEGY_ID=manipulai-local
SYMBOL=XAUUSD

# Backend API
MANIPULAI_API_ENABLE=1
MANIPULAI_API_HOST=0.0.0.0
MANIPULAI_API_PORT=8080
"@
    $envContent | Out-File -FilePath ".env" -Encoding utf8
    Write-Host "✓ .env file created" -ForegroundColor Green
    Write-Host ""
    Write-Host "⚠ IMPORTANT: Update DB_PASS in .env with your PostgreSQL password!" -ForegroundColor Yellow
    Write-Host ""
    $continue = Read-Host "Continue with database setup? (y/N)"
    if ($continue -ne "y") {
        Write-Host "Setup cancelled. Please update .env and run again." -ForegroundColor Yellow
        exit
    }
}

# Check Python
Write-Host ""
Write-Host "Checking Python..." -ForegroundColor Cyan
try {
    $pythonVersion = python --version 2>&1
    Write-Host "✓ $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "✗ Python not found!" -ForegroundColor Red
    exit 1
}

# Check dependencies
Write-Host ""
Write-Host "Checking dependencies..." -ForegroundColor Cyan
try {
    python -c "import psycopg2; print('✓ psycopg2 installed')" 2>&1 | Write-Host
    python -c "import dotenv; print('✓ python-dotenv installed')" 2>&1 | Write-Host
} catch {
    Write-Host "✗ Missing dependencies. Install with: pip install psycopg2-binary python-dotenv" -ForegroundColor Red
    exit 1
}

# Run database setup
Write-Host ""
Write-Host "Running database setup..." -ForegroundColor Cyan
Write-Host ""
python setup_database.py

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "=== Setup Complete! ===" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "=== Setup Failed ===" -ForegroundColor Red
    Write-Host "Check the error messages above." -ForegroundColor Yellow
}

