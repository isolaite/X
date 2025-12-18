# Scripts Directory

This directory contains utility scripts for setup, maintenance, and administration.

## Setup Scripts

### `setup_database.py`
Main database setup script. Creates database, schemas, tables, and initial data.

**Usage:**
```powershell
python scripts/setup_database.py
```

### `quick_setup.py`
Automated setup script that creates `.env` file and runs database setup.

**Usage:**
```powershell
python scripts/quick_setup.py
```

### `run_setup.ps1`
PowerShell script for automated setup on Windows.

**Usage:**
```powershell
.\scripts\run_setup.ps1
```

## Migration Scripts

### `run_migration.py`
Run database migrations from the `migrations/` directory.

**Usage:**
```powershell
python scripts/run_migration.py migrations/schema.sql
```

### `run_user_features_migration.py`
Run the multi-user features migration (email verification, 2FA, user-account linking).

**Usage:**
```powershell
python scripts/run_user_features_migration.py
```

## User Management

### `create_default_user.py`
Create or update default admin user.

**Usage:**
```powershell
python scripts/create_default_user.py
```

### `verify_auth.py`
Verify authentication setup and test user credentials.

**Usage:**
```powershell
python scripts/verify_auth.py
```

## PgBouncer Scripts

### `install_pgbouncer.ps1`
Installation helper for PgBouncer on Windows.

**Usage:**
```powershell
.\scripts\install_pgbouncer.ps1
```

### `start_pgbouncer.ps1`
Start PgBouncer service with configured settings.

**Usage:**
```powershell
.\scripts\start_pgbouncer.ps1
```

## Database Utilities

### `check_postgres.ps1`
Check PostgreSQL connection and status.

**Usage:**
```powershell
.\scripts\check_postgres.ps1
```

### `install_postgres_helper.ps1`
Helper script for PostgreSQL installation on Windows.

**Usage:**
```powershell
.\scripts\install_postgres_helper.ps1
```

## Notes

- All Python scripts should be run from the `backend/` directory
- PowerShell scripts can be run from anywhere
- Scripts automatically detect the backend directory structure
- Migration scripts connect directly to PostgreSQL (not through PgBouncer)

