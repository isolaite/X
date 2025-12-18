# Installing PostgreSQL on Windows

PostgreSQL is not currently installed. Here are several ways to install it:

## Option 1: Download Official Installer (Recommended)

1. **Go to:** https://www.postgresql.org/download/windows/
2. **Click:** "Download the installer"
3. **Download:** PostgreSQL 16.x (or latest) for Windows x86-64
4. **Run the installer:**
   - Installation directory: `C:\Program Files\PostgreSQL\16` (default)
   - Data directory: `C:\Program Files\PostgreSQL\16\data` (default)
   - **Password:** Set a password for the `postgres` superuser (REMEMBER THIS!)
   - Port: `5432` (default)
   - Locale: Default
   - Complete the installation

5. **After installation:**
   - The PostgreSQL service should start automatically
   - Note the password you set for the `postgres` user

## Option 2: Using Chocolatey (If Installed)

```powershell
choco install postgresql
```

## Option 3: Using Scoop (If Installed)

```powershell
scoop install postgresql
```

## Option 4: Portable PostgreSQL

If you want a portable version without installation:

1. Download: https://www.enterprisedb.com/download-postgresql-binaries
2. Extract to a folder
3. Initialize and start manually

## After Installation

### 1. Verify Installation

```powershell
# Check if service exists
Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" }

# Check if psql command works
psql --version
```

### 2. Start PostgreSQL Service (if not running)

```powershell
# Find the service
$pgService = Get-Service | Where-Object { $_.Name -like "*postgres*" } | Select-Object -First 1

# Start it
Start-Service -Name $pgService.Name

# Verify it's running
Get-Service -Name $pgService.Name
```

### 3. Update .env File

Edit `backend\.env` and set:
```env
DB_PASS=your_postgres_password_here
```

Use the password you set during installation.

### 4. Test Connection

```powershell
# Test with psql (will prompt for password)
psql -U postgres -h localhost

# Or test with Python
python -c "import psycopg2; conn = psycopg2.connect(dbname='postgres', user='postgres', password='YOUR_PASSWORD', host='localhost', port=5432); print('✓ Connected!'); conn.close()"
```

### 5. Run Database Setup

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
python scripts/quick_setup.py
```

## Quick Install Script

If you have Chocolatey installed, you can use:

```powershell
# Install PostgreSQL
choco install postgresql --params '/Password:YourPassword123'

# Start service
Start-Service postgresql-x64-16
```

## Troubleshooting

### Service Won't Start

1. **Check if port 5432 is in use:**
   ```powershell
   netstat -ano | findstr :5432
   ```

2. **Run as Administrator:**
   ```powershell
   # Right-click PowerShell -> Run as Administrator
   Start-Service postgresql-x64-16
   ```

3. **Check Windows Event Viewer:**
   - Open Event Viewer
   - Look for PostgreSQL errors

### Can't Connect After Installation

1. **Verify service is running:**
   ```powershell
   Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" }
   ```

2. **Check firewall:**
   - Windows Firewall might be blocking PostgreSQL
   - Add exception for port 5432

3. **Verify password:**
   - Make sure `DB_PASS` in `.env` matches the password you set during installation

## Alternative: Use Docker (If You Have Docker)

If you prefer Docker:

```powershell
# Run PostgreSQL in Docker
docker run --name manipulai-postgres `
  -e POSTGRES_PASSWORD=postgres `
  -e POSTGRES_DB=manipulai `
  -p 5432:5432 `
  -d postgres:16

# Then update .env:
# DB_PASS=postgres
```

## Next Steps

Once PostgreSQL is installed and running:

1. ✅ Update `DB_PASS` in `backend\.env`
2. ✅ Run `python scripts/quick_setup.py`
3. ✅ Database will be created automatically

