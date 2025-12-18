# Database Configuration (Optional)

Manipulai can run **with or without** a PostgreSQL database. Database features are optional and the app will start successfully even if PostgreSQL is not configured.

## Running Without Database

If you don't need database features, you can simply **not set** `DB_PASSWORD` in your `.env` file. The app will:
- ✅ Start successfully
- ✅ Allow account connections (stored in memory)
- ✅ Support trading operations
- ⚠️ Account data won't persist after restart
- ⚠️ Some advanced features won't be available

## Running With Database (Recommended)

For production use and persistent account storage, configure PostgreSQL:

### 1. Install PostgreSQL

See [docs/INSTALL_POSTGRES.md](INSTALL_POSTGRES.md) for installation instructions.

### 2. Create Database

```bash
# Connect to PostgreSQL
psql -U postgres

# Create database
CREATE DATABASE manipulai;

# Exit
\q
```

### 3. Configure Environment

Add to your `.env` file in the project root:

```bash
# Database Configuration
DB_NAME=manipulai
DB_USER=postgres
DB_PASS=your_postgres_password
DB_HOST=localhost
DB_PORT=5432
```

**Note:** The app accepts both `DB_PASSWORD` and `DB_PASS` environment variables.

### 4. Run Database Migrations

```bash
cd backend
python scripts/setup_database.py
```

### 5. Restart Backend

The app will automatically connect to the database on startup.

## Features Requiring Database

These features require database configuration:

- ✅ **Persistent Account Storage** - Accounts saved across restarts
- ✅ **User Authentication** - Multi-user support
- ✅ **Account History** - Trade history and performance tracking
- ✅ **User Preferences** - Saved chart configurations, quotes, etc.
- ✅ **News Storage** - Saved trading news articles

## Features Available Without Database

These features work without database:

- ✅ **Account Connection** - Connect cTrader/MT5 accounts
- ✅ **Trading Operations** - Start/stop/pause trading
- ✅ **Real-time Data** - Price updates, account info
- ✅ **Bot Control** - All trading bot controls
- ⚠️ **Account Data** - Lost on restart (stored in memory only)

## Troubleshooting

### "no password supplied" Error

**Solution:** Either:
1. Set `DB_PASSWORD` in `.env` if you want database features
2. Or remove/comment out `DB_PASSWORD` to run without database

### Database Connection Fails

The app will log a warning and continue running without database:
```
Database connection failed (app will continue without database)
Some features requiring database will be unavailable.
```

This is **normal** if you're not using database features.

### Account Data Lost After Restart

**Cause:** Database not configured, accounts stored in memory only.

**Solution:** Configure PostgreSQL and set `DB_PASSWORD` in `.env`.

## Quick Start Without Database

1. **Don't set DB_PASSWORD** in `.env`
2. Start backend: `python -m uvicorn app:app --host 0.0.0.0 --port 8081`
3. App will start successfully
4. Connect accounts and start trading
5. Note: Accounts will be lost on restart

## Quick Start With Database

1. Install PostgreSQL
2. Create database: `CREATE DATABASE manipulai;`
3. Set in `.env`: `DB_PASS=your_password`
4. Run migrations: `python backend/scripts/setup_database.py`
5. Start backend: `python -m uvicorn app:app --host 0.0.0.0 --port 8081`
6. Accounts will persist across restarts

