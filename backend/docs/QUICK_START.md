# Quick Start Guide - Manipulai Backend

## ✅ Setup Complete!

The backend is now set up with:
- ✅ Database authentication
- ✅ Essential packages installed (FastAPI, Uvicorn, etc.)
- ✅ Default admin user created

## Start the Backend

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
python -m uvicorn app:app --host 0.0.0.0 --port 8081
```

The backend will be available at: **http://localhost:8081**

## Verify It's Running

Open in browser: http://localhost:8081/health

Should return: `{"status": "ok"}`

## Login Credentials

- **Username:** `admin`
- **Password:** `changeme`

## Frontend Connection

Make sure your frontend is configured to connect to:
- **API URL:** `http://localhost:8081`

Check `frontend/src/api.js` - it should have:
```javascript
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081";
```

## Troubleshooting

### Backend won't start
- Check if port 8080 is in use: `netstat -ano | findstr :8081`
- Use different port: `python -m uvicorn app:app --host 0.0.0.0 --port 8081`

### "Failed to fetch" in frontend
- Backend is not running - start it with command above
- Check CORS settings in `app.py`
- Verify API URL in frontend

### Authentication fails
- Verify user exists: `python verify_auth.py`
- Check database connection in `.env`
- Default credentials: `admin` / `changeme`

## Next Steps

1. ✅ Backend is running
2. ✅ Frontend should connect to http://localhost:8081
3. ✅ Login with: `admin` / `changeme`
4. ✅ Change password after first login

