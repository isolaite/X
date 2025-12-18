# Database Setup Guide for Manipulai

## Overview

Manipulai uses a **single PostgreSQL database** with **two schemas** for proper separation:

1. **`trade_control` schema**: UI state, user preferences, account management
2. **`bot` schema**: Trading logic, decisions, performance metrics

This approach provides:
- ✅ Clear separation of concerns
- ✅ Single database connection (easier management)
- ✅ Ability to share data when needed (via account_id foreign keys)
- ✅ Better transaction support across schemas
- ✅ Easier backups (one database)

## Prerequisites

1. **PostgreSQL** installed and running
2. **Python** with `psycopg2-binary` installed
3. **Environment variables** configured (see `.env.example`)

## Setup Steps

### 1. Configure Environment Variables

Create a `.env` file in the `backend` folder:

```bash
# Database Configuration
DB_NAME=manipulai
DB_USER=postgres
DB_PASS=your_password_here
DB_HOST=localhost
DB_PORT=5432
```

### 2. Run the Setup Script

From the `backend` folder:

```bash
python scripts/setup_database.py
```

Or specify a custom schema file:

```bash
python scripts/setup_database.py --schema migrations/schema.sql
```

### 3. Verify Setup

Connect to PostgreSQL and verify:

```sql
-- List schemas
\dn

-- Check trade_control tables
\dt trade_control.*

-- Check bot tables
\dt bot.*

-- Verify account was created
SELECT * FROM trade_control.accounts;
```

## Schema Structure

### Trade Control Schema

**Tables:**
- `accounts` - Broker account information and credentials
- `ui_state` - UI preferences and view state
- `user_messages` - User-created messages/notes
- `bot_messages` - Bot-generated messages for UI
- `api_sessions` - API authentication sessions

**Purpose:** Manages everything related to the web UI and account management.

### Bot Schema

**Tables:**
- `trades` - All trade records (open/close)
- `bot_config` - Bot configuration and control settings
- `bot_decision_log` - Trading decisions made by bot
- `bot_performance_log` - Performance summaries
- `signals` - Trading signals from modules
- `logs` - System logs

**Purpose:** Stores all trading logic, decisions, and performance data.

## Database Connection

### From Backend (Python)

```python
import psycopg2
from dotenv import load_dotenv
import os

load_dotenv()

conn = psycopg2.connect(
    dbname=os.getenv("DB_NAME", "manipulai"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASS"),
    host=os.getenv("DB_HOST", "localhost"),
    port=os.getenv("DB_PORT", "5432")
)

# Access trade_control schema
cur.execute("SELECT * FROM trade_control.accounts")

# Access bot schema
cur.execute("SELECT * FROM bot.trades")
```

### From SQL

```sql
-- Set search path to trade_control
SET search_path TO trade_control, public;
SELECT * FROM accounts;

-- Set search path to bot
SET search_path TO bot, public;
SELECT * FROM trades;
```

## Migration from PRINCESS_LIVE

If you're migrating from PRINCESS_LIVE:

1. **Bot data** (`bot` schema) can be migrated from `princess_fleet` database
2. **Account data** should be recreated in `trade_control.accounts`
3. **UI state** will be fresh (no migration needed)

## Troubleshooting

### Database Already Exists

If the database already exists, the script will skip creation. To recreate:

```sql
-- WARNING: This deletes all data!
DROP DATABASE manipulai;
```

Then run `setup_database.py` again.

### Permission Errors

Ensure your PostgreSQL user has CREATE DATABASE privileges:

```sql
-- As postgres superuser
ALTER USER your_user CREATEDB;
```

### Schema Not Found

If you get "schema does not exist" errors:

1. Verify the schema was created: `\dn` in psql
2. Check the search path: `SHOW search_path;`
3. Use fully qualified names: `trade_control.accounts`

## Next Steps

After setup:

1. Update `.env` with your database credentials
2. Start the backend: `python -m uvicorn app:app --host 0.0.0.0 --port 8081`
3. The backend will automatically connect to the database
4. Create accounts via the UI or API

## Backup & Restore

### Backup

```bash
pg_dump -U postgres manipulai > manipulai_backup.sql
```

### Restore

```bash
psql -U postgres manipulai < manipulai_backup.sql
```

### Schema-Specific Backup

```bash
# Trade control only
pg_dump -U postgres -n trade_control manipulai > trade_control_backup.sql

# Bot only
pg_dump -U postgres -n bot manipulai > bot_backup.sql
```

