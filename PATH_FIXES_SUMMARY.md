# Path Configuration Fixes

## Problem
The XADXAI.bat and XADXAI.ps1 scripts had hardcoded paths pointing to the old location:
- `C:\Lenovo X1\Programming\manipulai`

This caused the scripts to fail when running from the Desktop location:
- `C:\Users\henry\OneDrive\Desktop\XADXAI`

## Files Modified

### 1. XADXAI.ps1
**Line 14**: Changed fallback path from hardcoded to dynamic
```powershell
# OLD:
$scriptPath = "C:\Lenovo X1\Programming\manipulai\scripts"

# NEW:
$scriptPath = "$env:USERPROFILE\OneDrive\Desktop\XADXAI"
```

**Lines 430-441**: Changed frontend path detection from hardcoded list to dynamic
```powershell
# OLD:
$possiblePaths = @(
    "C:\Lenovo X1\Programming\manipulai\frontend",
    "C:\Lenovo X1\Programming\PRINCESS_LIVE\trade_control\frontend",
    "C:\Lenovo X1\Programming\PRINCESS_LIVE\frontend"
)

# NEW:
$frontendPath = Join-Path $backendPath "frontend"
if (-not (Test-Path $frontendPath)) {
    $parentPath = Split-Path -Parent $backendPath
    $frontendPath = Join-Path $parentPath "frontend"
}
```

### 2. stopXADXAI.ps1
**Lines 27-31**: Removed hardcoded frontend paths
```powershell
# OLD:
$possibleFrontendPaths = @(
    "C:\Lenovo X1\Programming\manipulai\frontend",
    ...
)

# NEW:
# Removed - now uses process filtering instead
```

## How It Works Now

1. **XADXAI.bat** uses `%~dp0` to get its own directory
2. **XADXAI.ps1** uses `$MyInvocation.MyCommand.Path` to detect where it's running from
3. Frontend path is calculated relative to backend path: `Join-Path $backendPath "frontend"`
4. All paths are now **dynamic and portable** - works from any location

## Testing

Run from Desktop location:
```powershell
cd "C:\Users\henry\OneDrive\Desktop\XADXAI"
.\XADXAI.bat
```

Expected output:
- ✅ Script path: C:\Users\henry\OneDrive\Desktop\XADXAI
- ✅ Backend path: C:\Users\henry\OneDrive\Desktop\XADXAI
- ✅ Frontend path: C:\Users\henry\OneDrive\Desktop\XADXAI\frontend
- ✅ All services start from correct location

## Benefits

1. **Portable**: Can move XADXAI folder anywhere
2. **No hardcoded paths**: Works on any machine
3. **Single source of truth**: Desktop location is the active codebase
4. **Clean**: Old manipulai folder can be deleted if desired

