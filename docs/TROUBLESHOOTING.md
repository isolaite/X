# Troubleshooting Guide

## npm Issues

### npm command not recognized

**Problem:** Node.js was installed but `npm` command is still not recognized.

**Solution 1: Restart Terminal (Easiest)**
1. Close your current PowerShell/terminal window
2. Open a new PowerShell/terminal window
3. Navigate to frontend folder and verify:
   ```powershell
   cd "C:\Lenovo X1\Programming\manipulai\frontend"
   npm --version
   ```

**Solution 2: Refresh PATH in Current Session**
```powershell
$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
npm --version
```

**Solution 3: Use Full Path**
```powershell
& "C:\Program Files\nodejs\npm.cmd" install
```

### PowerShell Execution Policy Error

**Problem:** PowerShell blocks `npm.ps1` because scripts are disabled.

**Solution 1: Use .cmd Version (Quick Fix)**
```powershell
& "C:\Program Files\nodejs\npm.cmd" install
& "C:\Program Files\nodejs\npm.cmd" run dev
```

**Solution 2: Change Execution Policy (Permanent Fix)**
```powershell
# For Current User Only (Recommended - Safest)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# For Current Session Only
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process
```

**Solution 3: Use Command Prompt Instead**
Open Command Prompt (cmd.exe) instead of PowerShell:
```cmd
cd "C:\Lenovo X1\Programming\manipulai\frontend"
npm install
npm run dev
```

## Python Issues

### Python 3.13 Incompatibility

**Problem:** Python 3.13 is incompatible with `twisted` and `ctrader-open-api` libraries.

**Solution:** Downgrade to Python 3.11 (see [INSTALL_PYTHON.md](INSTALL_PYTHON.md))

### Virtual Environment Issues

**Problem:** Virtual environment activation fails.

**Solution:**
```powershell
# Set execution policy
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Then activate
.\backend\venv\Scripts\activate
```

## Backend Issues

### Backend won't start

**Check port availability:**
```powershell
netstat -ano | findstr :8080
netstat -ano | findstr :8081
```

**Kill process using port:**
```powershell
# Find PID from netstat output, then:
taskkill /PID <PID> /F
```

**Verify dependencies:**
```powershell
cd backend
pip install -r requirements.txt
```

### Database connection errors

**Check PostgreSQL is running:**
```powershell
Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" }
```

**Start PostgreSQL:**
```powershell
Start-Service postgresql-x64-<version>
```

## Frontend Issues

### Port 5173 already in use

**Kill process:**
```powershell
netstat -ano | findstr :5173
taskkill /PID <PID> /F
```

**Or change port in `vite.config.js`:**
```javascript
server: {
  port: 5174,  // Change to different port
}
```

### Cannot connect to backend

1. **Check backend is running:**
   - Open http://localhost:8080/health in browser
   - Should return `{"status":"ok"}`

2. **Check API URL:**
   - Verify `VITE_API_URL=http://localhost:8080` in `frontend/.env.development`

3. **Check CORS:**
   - Backend should allow requests from `http://localhost:5173`

## Bot Issues

### Bot won't connect to broker

1. **Verify credentials in `.env`:**
   - Check `CTRADER_ACCOUNT_ID`, `CTRADER_PASSWORD`, `CTRADER_SERVER`
   - Or `MT5_LOGIN`, `MT5_PASSWORD`, `MT5_SERVER` for MT5

2. **Check broker adapter:**
   - Verify `BROKER_TYPE=ctrader` or `BROKER_TYPE=mt5` in `.env`
   - See [CTRADER_SETUP.md](CTRADER_SETUP.md) for cTrader setup

### No accounts showing in UI

1. **Ensure bot is running:**
   ```bash
   python strategy_runner.py --logic accounts/YOUR_ACCOUNT/YOUR_ACCOUNT --env .env --symbol XAUUSD
   ```

2. **Check bot registered with backend:**
   - Check backend logs for registration messages
   - Verify `STRATEGY_ID` in `.env` matches account

3. **Check backend API:**
   ```powershell
   curl http://localhost:8080/accounts
   ```

## General Issues

### PATH not updating

**Refresh PATH:**
```powershell
$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
```

### Services won't start

**Use XADXAI.ps1:**
```powershell
.\XADXAI.ps1
```

This script automatically:
- Checks and starts PostgreSQL
- Creates database if needed
- Starts all services in separate windows

**Stop all services:**
```powershell
.\stopXADXAI.ps1
```

## Still Having Issues?

1. Check logs in backend terminal
2. Check browser console (F12) for frontend errors
3. Verify all prerequisites installed (Python 3.11+, Node.js 16+)
4. See [INSTALL_PYTHON.md](INSTALL_PYTHON.md) and [INSTALL_NODEJS.md](INSTALL_NODEJS.md)

