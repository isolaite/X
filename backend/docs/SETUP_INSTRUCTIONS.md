# Database Setup Instructions

I've created the necessary files for database setup. Here's what to do:

## Files Created

1. ✅ `scripts/setup_database.py` - Main database setup script
2. ✅ `migrations/schema.sql` - Database schema definition
3. ✅ `scripts/quick_setup.py` - Automated setup script (creates .env + runs setup)
4. ✅ `run_setup.ps1` - PowerShell setup script
5. ✅ `DATABASE_SETUP.md` - Detailed documentation

## Quick Setup (Recommended)

### Option 1: Automated Python Script

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
python scripts/quick_setup.py
```

This will:
- Create `.env` file (if it doesn't exist)
- Check dependencies
- Create database
- Run schema migration

### Option 2: Manual Setup

#### Step 1: Create .env File

Create a file named `.env` in the `backend` folder with this content:

```env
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
MANIPULAI_API_PORT=8081
```

**⚠️ IMPORTANT:** Update `DB_PASS=postgres` with your actual PostgreSQL password!

#### Step 2: Install Dependencies

```powershell
pip install psycopg2-binary python-dotenv
```

#### Step 3: Run Database Setup

```powershell
python scripts/setup_database.py
```

## What Gets Created

The setup script creates:

1. **Database:** `manipulai`
2. **Schemas:**
   - `trade_control` - UI state, accounts, user preferences
   - `bot` - Trading logic, decisions, performance
3. **Tables:**
   - `trade_control.accounts` - Broker accounts
   - `trade_control.ui_state` - UI preferences
   - `trade_control.user_messages` - User messages
   - `trade_control.bot_messages` - Bot messages
   - `bot.trades` - Trade records
   - `bot.bot_config` - Bot configuration
   - `bot.bot_decision_log` - Decision logs
   - And more...

## Verify Setup

After running the setup, verify it worked:

```powershell
# Connect to PostgreSQL
psql -U postgres -d manipulai

# List schemas
\dn

# Check trade_control tables
\dt trade_control.*

# Check bot tables
\dt bot.*

# Check demo account was created
SELECT * FROM trade_control.accounts;
```

## Troubleshooting

### "DB_PASS environment variable is required"
- Make sure `.env` file exists in `backend` folder
- Check that `DB_PASS` is set in `.env`
- Verify the password is correct

### "Failed to create database"
- Check PostgreSQL is running
- Verify user has CREATE DATABASE permission
- Check connection credentials

### "Schema file not found"
- Make sure `migrations/schema.sql` exists
- Run from `backend` folder

### "psycopg2 not found"
```powershell
pip install psycopg2-binary
```

## Next Steps

After successful setup:

1. ✅ Database is ready
2. Start backend: `python -m uvicorn app:app --host 0.0.0.0 --port 8081`
3. Start frontend: `npm run dev` (in frontend folder)
4. Access UI at: http://localhost:5173

