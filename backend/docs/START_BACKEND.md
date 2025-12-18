# Starting the Backend Server

## Quick Start

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
python -m uvicorn app:app --host 0.0.0.0 --port 8080
```

The backend will be available at: **http://localhost:8081**

## Verify It's Running

Open in browser: http://localhost:8081/health

Should return: `{"status": "ok"}`

## API Endpoints

- `GET /health` - Health check (no auth required)
- `GET /accounts` - List accounts (requires auth)
- `GET /accounts/{id}` - Get account details (requires auth)
- All other endpoints require Basic Auth with database credentials

## Default Credentials

- Username: `admin`
- Password: `changeme`

## Troubleshooting

### Port Already in Use

If port 8080 is already in use:

```powershell
# Use a different port
python -m uvicorn app:app --host 0.0.0.0 --port 8081
```

Then update frontend `.env`:
```
VITE_API_URL=http://localhost:8081
```

### Database Connection Error

Make sure:
1. PostgreSQL is running
2. `.env` file has correct `DB_PASS`
3. Database `manipulai` exists
4. `users` table exists (run migration if needed)

### Authentication Not Working

Run verification:
```powershell
python verify_auth.py
```

## Running in Background (Windows)

To run in background, use PowerShell job:

```powershell
Start-Job -ScriptBlock { 
    cd "C:\Lenovo X1\Programming\manipulai\backend"
    python -m uvicorn app:app --host 0.0.0.0 --port 8080
}
```

Or use a separate terminal window.

