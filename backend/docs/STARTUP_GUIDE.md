# Startup Guide - Running the Application

This guide explains how to start the XADXAI application with PostgreSQL, PgBouncer, and the FastAPI backend server.

## Prerequisites

1. ✅ PostgreSQL is installed and running
2. ✅ Database is set up (run `python scripts/setup_database.py` if not done)
3. ✅ `.env` file is configured (see [CREATE_ENV.md](CREATE_ENV.md))
4. ✅ PgBouncer is installed (optional but recommended)

## Quick Start - One Command (Recommended)

Simply run:
```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
.\scripts\XADXAI.ps1
```

This will start everything automatically:
- PostgreSQL (if not running)
- PgBouncer
- Backend server (using venv automatically)
- Frontend

To stop everything:
```powershell
.\scripts\stopXADXAI.ps1
```

## Manual Start (Without PgBouncer)

### 1. Start PostgreSQL
Ensure PostgreSQL is running:
```powershell
# Check if PostgreSQL service is running
Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" }

# If not running, start it:
Start-Service postgresql-x64-16  # Adjust service name if different
```

### 2. Start Backend Server
```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
python -m uvicorn app:app --host 0.0.0.0 --port 8081 --reload
```

The backend will be available at: **http://localhost:8081**

### 3. Start Frontend (in a separate terminal)
```powershell
cd "C:\Lenovo X1\Programming\PRINCESS_LIVE\frontend"
npm run dev
```

The frontend will be available at: **http://localhost:5173**

## Full Setup (With PgBouncer - Recommended for Production)

### Step 1: Verify PostgreSQL is Running

```powershell
# Check PostgreSQL service
Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" }

# Test connection
psql -U postgres -h localhost -p 5432 -d manipulai
```

### Step 2: Configure .env for PgBouncer

Edit `backend/.env` and ensure these settings:

```env
# Database Configuration (via PgBouncer)
DB_HOST=localhost
DB_PORT=6432          # PgBouncer port (not PostgreSQL port 5432)
DB_NAME=manipulai
DB_USER=postgres
DB_PASS=your_postgres_password

# PgBouncer Configuration
PGBOUNCER_PORT=6432

# Connection Pool Settings
DB_POOL_MIN=2
DB_POOL_MAX=20

# Broker Cache Settings
BROKER_CACHE_TTL=300
BROKER_CACHE_MAX=100
```

**Important:** When using PgBouncer, `DB_PORT` should be `6432` (PgBouncer port), not `5432` (PostgreSQL port).

### Step 3: Start PgBouncer

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
.\scripts\start_pgbouncer.ps1
```

This will:
- Check if PgBouncer is installed
- Verify the config file exists
- Stop any existing PgBouncer instance
- Start PgBouncer in daemon mode

**Verify PgBouncer is running:**
```powershell
# Check if process is running
Get-Process -Name "pgbouncer" -ErrorAction SilentlyContinue

# Test connection through PgBouncer
psql -h localhost -p 6432 -U postgres -d manipulai
```

### Step 4: Start Backend Server

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
python -m uvicorn app:app --host 0.0.0.0 --port 8081 --reload
```

The backend will:
- Connect to PostgreSQL through PgBouncer (port 6432)
- Use connection pooling for better performance
- Cache broker connections

**Verify backend is running:**
- Open browser: http://localhost:8081/health
- Should return: `{"status": "ok"}`

### Step 5: Start Frontend

```powershell
cd "C:\Lenovo X1\Programming\PRINCESS_LIVE\frontend"
npm run dev
```

The frontend will be available at: **http://localhost:5173**

## Startup Script (Already Created)

The startup script is already created:

```powershell
# Start All Services Script
Write-Host "=== Starting XADXAI Application ===" -ForegroundColor Cyan

# 1. Check PostgreSQL
Write-Host "`n[1/4] Checking PostgreSQL..." -ForegroundColor Yellow
$pgService = Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" } | Select-Object -First 1
if ($pgService -and $pgService.Status -ne 'Running') {
    Write-Host "Starting PostgreSQL..." -ForegroundColor Yellow
    Start-Service $pgService.Name
    Start-Sleep -Seconds 3
}
Write-Host "✓ PostgreSQL is running" -ForegroundColor Green

# 2. Start PgBouncer
Write-Host "`n[2/4] Starting PgBouncer..." -ForegroundColor Yellow
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
& "$scriptPath\scripts\start_pgbouncer.ps1"
Start-Sleep -Seconds 2

# 3. Start Backend
Write-Host "`n[3/4] Starting Backend Server..." -ForegroundColor Yellow
Write-Host "Backend will be available at: http://localhost:8081" -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$scriptPath'; python -m uvicorn app:app --host 0.0.0.0 --port 8081 --reload"

# 4. Start Frontend
Write-Host "`n[4/4] Starting Frontend..." -ForegroundColor Yellow
$frontendPath = "C:\Lenovo X1\Programming\PRINCESS_LIVE\frontend"
if (Test-Path $frontendPath) {
    Write-Host "Frontend will be available at: http://localhost:5173" -ForegroundColor Cyan
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$frontendPath'; npm run dev"
} else {
    Write-Host "⚠ Frontend path not found: $frontendPath" -ForegroundColor Yellow
}

Write-Host "`n=== All Services Started ===" -ForegroundColor Green
Write-Host "Backend: http://localhost:8081" -ForegroundColor White
Write-Host "Frontend: http://localhost:5173" -ForegroundColor White
Write-Host "`nPress Ctrl+C in each window to stop services" -ForegroundColor Yellow
```

**Usage:**
```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
.\scripts\XADXAI.ps1
```

## Stopping Services

### Stop Backend
Press `Ctrl+C` in the backend terminal, or:
```powershell
Get-Process -Name "python" | Where-Object { $_.Path -like "*uvicorn*" } | Stop-Process
```

### Stop PgBouncer
```powershell
Stop-Process -Name "pgbouncer" -Force
```

### Stop Frontend
Press `Ctrl+C` in the frontend terminal, or:
```powershell
Get-Process -Name "node" | Stop-Process
```

## Troubleshooting

### Backend won't start
1. Check if port 8080 is already in use:
   ```powershell
   netstat -ano | findstr :8081
   ```
2. Check `.env` file exists and has correct values
3. Verify database connection:
   ```powershell
   python -c "from backend.db_pool import init_pool; init_pool(); from backend.db_pool import get_db_connection; conn = get_db_connection(); print('Connected!'); conn.close()"
   ```

### PgBouncer won't start
1. Check if port 6432 is already in use:
   ```powershell
   netstat -ano | findstr :6432
   ```
2. Verify `pgbouncer.ini` exists in backend directory
3. Check `users.txt` exists and has correct MD5 hash
4. View PgBouncer logs:
   ```powershell
   Get-Content "C:\Lenovo X1\Programming\manipulai\backend\pgbouncer.log" -Tail 50
   ```

### Connection errors
1. **"Connection refused"** - PostgreSQL or PgBouncer not running
2. **"Authentication failed"** - Check `DB_PASS` in `.env` matches PostgreSQL password
3. **"Database does not exist"** - Run `python scripts/setup_database.py`
4. **"Port already in use"** - Another service is using the port, stop it first

### Verify Everything is Working

1. **Test PgBouncer:**
   ```powershell
   psql -h localhost -p 6432 -U postgres -d manipulai -c "SELECT 1;"
   ```

2. **Test Backend:**
   ```powershell
   curl http://localhost:8081/health
   # Or open in browser: http://localhost:8081/health
   ```

3. **Test Frontend:**
   - Open http://localhost:5173
   - Try logging in with `admin` / `changeme`

## Development vs Production

### Development (Simple)
- Skip PgBouncer
- Use `DB_PORT=5432` (direct PostgreSQL connection)
- Use `--reload` flag for auto-reload on code changes

### Production (Recommended)
- Use PgBouncer (`DB_PORT=6432`)
- Remove `--reload` flag
- Set `EMAIL_ENABLED=true` for email verification
- Use production SMTP service (SendGrid, AWS SES, etc.)

## Next Steps

- [Email Setup](EMAIL_SETUP.md) - Configure email service for user registration
- [Database Setup](DATABASE_SETUP.md) - Database configuration details
- [PgBouncer Setup](PGBOUNCER_SETUP.md) - Advanced PgBouncer configuration

