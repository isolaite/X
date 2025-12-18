# PostgreSQL Setup Guide

The database setup failed because PostgreSQL is not running. Here's how to fix it:

## Check if PostgreSQL is Installed

Run these commands in PowerShell:

```powershell
# Check for PostgreSQL service
Get-Service | Where-Object { $_.Name -like "*postgres*" -or $_.DisplayName -like "*PostgreSQL*" }

# Check if PostgreSQL is installed
Test-Path "C:\Program Files\PostgreSQL"
Get-ChildItem "C:\Program Files" -Filter "*PostgreSQL*" -Directory

# Check if psql command exists
Get-Command psql -ErrorAction SilentlyContinue
```

## Option 1: Start PostgreSQL Service (If Installed)

If PostgreSQL is installed but not running:

```powershell
# Find the service name (usually "postgresql-x64-XX" where XX is version)
$pgService = Get-Service | Where-Object { $_.Name -like "*postgres*" } | Select-Object -First 1

if ($pgService) {
    Write-Host "Found PostgreSQL service: $($pgService.Name)"
    
    # Start the service
    Start-Service -Name $pgService.Name
    
    # Verify it's running
    Get-Service -Name $pgService.Name
} else {
    Write-Host "PostgreSQL service not found. You may need to install PostgreSQL."
}
```

## Option 2: Install PostgreSQL (If Not Installed)

### Using winget (Recommended)

```powershell
# Install PostgreSQL
winget install PostgreSQL.PostgreSQL

# After installation, you'll need to:
# 1. Set a password for the 'postgres' user during installation
# 2. Note the port (usually 5432)
# 3. Start the service
```

### Manual Installation

1. Download from: https://www.postgresql.org/download/windows/
2. Run the installer
3. During setup:
   - Set password for `postgres` user (remember this!)
   - Port: 5432 (default)
   - Locale: Default
4. Complete installation

### After Installation

1. **Find the service name:**
   ```powershell
   Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" }
   ```

2. **Start the service:**
   ```powershell
   Start-Service -Name "postgresql-x64-XX"  # Replace XX with version
   ```

3. **Verify it's running:**
   ```powershell
   Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" }
   ```

## Update .env File

After PostgreSQL is running, update your `.env` file with the correct password:

```env
DB_PASS=your_postgres_password_here
```

**Important:** Use the password you set during PostgreSQL installation (for the `postgres` user).

## Test Connection

Test if PostgreSQL is accessible:

```powershell
# Try connecting (will prompt for password)
psql -U postgres -h localhost -p 5432

# Or test with Python
python -c "import psycopg2; conn = psycopg2.connect(dbname='postgres', user='postgres', password='YOUR_PASSWORD', host='localhost', port=5432); print('✓ Connected successfully'); conn.close()"
```

## Run Database Setup Again

Once PostgreSQL is running:

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
python scripts/quick_setup.py
```

## Common Issues

### "Connection refused"
- PostgreSQL service is not running
- Solution: Start the PostgreSQL service

### "Password authentication failed"
- Wrong password in `.env` file
- Solution: Update `DB_PASS` in `.env` with correct password

### "Database does not exist"
- This is normal! The setup script will create it
- Just run `python scripts/quick_setup.py` again

### "Permission denied"
- User doesn't have CREATE DATABASE permission
- Solution: Use the `postgres` superuser or grant permissions

## Quick Start Commands

```powershell
# 1. Check if PostgreSQL is installed
Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" }

# 2. If found, start it
$pgService = Get-Service | Where-Object { $_.Name -like "*postgres*" } | Select-Object -First 1
Start-Service -Name $pgService.Name

# 3. Update .env with your PostgreSQL password
# Edit backend\.env and set DB_PASS=your_password

# 4. Run setup
cd "C:\Lenovo X1\Programming\manipulai\backend"
python scripts/quick_setup.py
```

