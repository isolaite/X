# Database Authentication Setup

## ✅ What Was Done

1. **Added `users` table** to `trade_control` schema
2. **Updated backend** (`app.py`) to authenticate against database
3. **Created authentication module** (`db_auth.py`) with bcrypt password hashing
4. **Created default admin user** in database

## Default Credentials

- **Username:** `admin`
- **Password:** `changeme`

⚠️ **IMPORTANT:** Change the default password after first login!

## How It Works

1. Frontend sends login request with username/password
2. Backend `authenticate()` function checks credentials against `trade_control.users` table
3. Passwords are stored as bcrypt hashes (secure)
4. Falls back to environment variables if database is unavailable (backward compatibility)

## Files Created/Updated

- `backend/db_auth.py` - Database authentication functions
- `backend/app.py` - Updated to use database authentication
- `backend/migrations/add_users_table.sql` - Migration script
- `backend/scripts/create_default_user.py` - Script to create/update users
- `backend/verify_auth.py` - Verify authentication is working
- `backend/requirements.txt` - Added `bcrypt==4.1.2`

## Verify Authentication

Run:
```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
python verify_auth.py
```

## Change Password

To change the admin password:

```powershell
python scripts/create_default_user.py
# When prompted, enter 'y' to update password
```

Or use the database directly:
```sql
-- Generate new bcrypt hash (use Python)
python -c "import bcrypt; print(bcrypt.hashpw('newpassword'.encode(), bcrypt.gensalt()).decode())"

-- Update in database
UPDATE trade_control.users 
SET password_hash = 'NEW_HASH_HERE' 
WHERE username = 'admin';
```

## Troubleshooting

### "Login failed: Failed to fetch"
- Backend server is not running
- Backend is not accessible on port 8080
- CORS issues (check backend CORS settings)

### "Invalid credentials"
- Username/password incorrect
- User doesn't exist in database
- Password hash is incorrect

### "Database error during authentication"
- PostgreSQL is not running
- Database connection failed
- `users` table doesn't exist (run migration)

## Next Steps

1. ✅ Database authentication is set up
2. ✅ Default user created
3. Start backend: `python -m uvicorn app:app --host 0.0.0.0 --port 8081`
4. Try logging in with: `admin` / `changeme`
5. Change password after first login

