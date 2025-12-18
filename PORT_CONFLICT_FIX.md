# Port 5173 Conflict Fix

## Problem
Frontend fails to start with error:
```
Error: Port 5173 is already in use
```

This happens when:
- Previous frontend process didn't close properly
- XADXAI.bat was run multiple times
- Frontend crashed but process remained

## Root Cause
- Node.js process from previous session still running
- Holding port 5173
- New frontend can't bind to the same port

## Solution

### 1. Updated XADXAI.ps1 - Auto-Kill Before Start

**Added port check before starting frontend** (Lines 444-469):

```powershell
# Kill any process using port 5173 before starting
Write-Host "Checking for processes using port 5173..." -ForegroundColor Gray
try {
    $port5173 = Get-NetTCPConnection -LocalPort 5173 -ErrorAction SilentlyContinue
    if ($port5173) {
        Write-Host "Port 5173 is in use. Stopping existing process..." -ForegroundColor Yellow
        Stop-Process -Id $port5173.OwningProcess -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
        Write-Host "Port 5173 freed" -ForegroundColor Green
    }
} catch {
    # Port not in use, continue
}
```

**Benefits:**
- Automatically detects if port is in use
- Kills the process holding the port
- Waits 2 seconds for cleanup
- Then starts frontend normally
- No manual intervention needed

### 2. Updated stopXADXAI.ps1 - Better Cleanup

**Enhanced frontend stopping** (Lines 19-51):

```powershell
# Method 1: Kill process using port 5173
$port5173 = Get-NetTCPConnection -LocalPort 5173 -ErrorAction SilentlyContinue
if ($port5173) {
    Stop-Process -Id $port5173.OwningProcess -Force
}

# Method 2: Kill any remaining node processes running vite
$frontendProcesses = Get-Process -Name "node" -ErrorAction SilentlyContinue
foreach ($proc in $frontendProcesses) {
    $cmdLine = (Get-CimInstance Win32_Process -Filter "ProcessId = $($proc.Id)").CommandLine
    if ($cmdLine -like "*vite*" -or $cmdLine -like "*npm*dev*") {
        Stop-Process -Id $proc.Id -Force
    }
}
```

**Benefits:**
- Two-method approach for thorough cleanup
- First kills by port (most reliable)
- Then kills by process name (catches stragglers)
- Ensures clean shutdown

## How It Works

### Starting XADXAI:
1. User runs `XADXAI.bat`
2. Script checks if port 5173 is in use
3. If yes: Kills the process, waits 2 seconds
4. If no: Continues normally
5. Starts frontend on clean port 5173
6. ✅ No error!

### Stopping XADXAI:
1. User runs `stopXADXAI.ps1`
2. Script finds process using port 5173
3. Kills that process
4. Also checks for any vite/npm processes
5. Kills those too
6. ✅ Clean shutdown!

## Manual Fix (If Needed)

If you still get the error, run this manually:

```powershell
# Kill all node processes
Get-Process -Name node -ErrorAction SilentlyContinue | Stop-Process -Force

# Or kill specific port
$port = Get-NetTCPConnection -LocalPort 5173 -ErrorAction SilentlyContinue
if ($port) { Stop-Process -Id $port.OwningProcess -Force }
```

## Files Modified

1. **XADXAI.ps1** (Lines 444-469)
   - Added port check before starting frontend
   - Auto-kills process if port in use

2. **stopXADXAI.ps1** (Lines 19-51)
   - Enhanced frontend stopping logic
   - Two-method approach for thorough cleanup

## Testing

✅ **First Run**: Frontend starts normally
✅ **Second Run**: Auto-kills previous, starts new
✅ **After Crash**: Auto-cleans up, starts fresh
✅ **Manual Stop**: Properly frees port 5173
✅ **Multiple Runs**: No conflicts

## Benefits

### Before ❌
- Manual intervention required
- Had to kill processes manually
- Frustrating error messages
- Wasted time troubleshooting

### After ✅
- Automatic cleanup
- No manual intervention
- Clean start every time
- Reliable operation

## Usage

Just run normally:
```powershell
.\XADXAI.bat
```

The script will:
1. Check port 5173
2. Clean up if needed
3. Start frontend
4. ✅ Works every time!

To stop:
```powershell
.\stopXADXAI.ps1
```

The script will:
1. Kill port 5173 process
2. Kill any vite processes
3. Clean shutdown
4. ✅ Ready for next run!

