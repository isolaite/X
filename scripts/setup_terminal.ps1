# Setup Terminal History and Autocomplete
# Run this script: .\setup_terminal.ps1

Write-Host "Setting up PowerShell profile..." -ForegroundColor Green

# Check if profile exists, create if not
if (!(Test-Path $PROFILE)) {
    New-Item -Path $PROFILE -ItemType File -Force
    Write-Host "Created PowerShell profile at: $PROFILE" -ForegroundColor Yellow
}

# Install PSReadLine for better history
Write-Host "Installing PSReadLine..." -ForegroundColor Green
Install-Module -Name PSReadLine -Force -Scope CurrentUser -AllowClobber

# Add configuration to profile
$profileContent = @"

# PSReadLine - Better command history and autocomplete
Import-Module PSReadLine -ErrorAction SilentlyContinue
# Only set options if PSReadLine supports them
if (Get-Command Set-PSReadLineOption -ErrorAction SilentlyContinue) {
    try {
        Set-PSReadLineOption -PredictionSource History -ErrorAction SilentlyContinue
        Set-PSReadLineOption -PredictionViewStyle ListView -ErrorAction SilentlyContinue
        Set-PSReadLineOption -EditMode Emacs -ErrorAction SilentlyContinue
    } catch {
        # Older PSReadLine versions don't support these options
    }
}

# Quick Navigation Aliases
function Go-Manipulai { cd "C:\Lenovo X1\Programming\manipulai" }
Set-Alias -Name cdm Go-Manipulai

function Go-Backend { cd "C:\Lenovo X1\Programming\manipulai\backend" }
Set-Alias -Name cdb Go-Backend

function Go-Frontend { cd "C:\Lenovo X1\Programming\manipulai\frontend" }
Set-Alias -Name cdf Go-Frontend

# Quick Start Functions
function Start-Backend {
    cd "C:\Lenovo X1\Programming\manipulai\backend"
    python -m uvicorn app:app --host 0.0.0.0 --port 8080
}
Set-Alias -Name start-backend Start-Backend

function Start-Frontend {
    cd "C:\Lenovo X1\Programming\manipulai\frontend"
    npm run dev
}
Set-Alias -Name start-frontend Start-Frontend

Write-Host "Terminal shortcuts loaded! Use 'cdm', 'cdb', 'cdf', 'start-backend', 'start-frontend'" -ForegroundColor Cyan
"@

# Append to profile (check if already exists)
$existingContent = Get-Content $PROFILE -ErrorAction SilentlyContinue
if ($existingContent -notmatch "PSReadLine") {
    Add-Content -Path $PROFILE -Value $profileContent
    Write-Host "Added configuration to profile!" -ForegroundColor Green
} else {
    Write-Host "Profile already configured. Skipping..." -ForegroundColor Yellow
}

# Reload profile (only if it exists and can be loaded)
Write-Host "Reloading profile..." -ForegroundColor Green
if (Test-Path $PROFILE) {
    try {
        . $PROFILE -ErrorAction SilentlyContinue
    } catch {
        Write-Host "Profile loaded with some warnings (this is normal)" -ForegroundColor Yellow
    }
} else {
    Write-Host "Profile will be loaded on next PowerShell session" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Setup complete! Your terminal now has:" -ForegroundColor Green
Write-Host "  - Command history (use up/down arrows)" -ForegroundColor Cyan
Write-Host "  - Tab autocomplete" -ForegroundColor Cyan
Write-Host "  - Quick aliases: cdm, cdb, cdf" -ForegroundColor Cyan
Write-Host "  - Start commands: start-backend, start-frontend" -ForegroundColor Cyan
Write-Host ""
Write-Host "Try typing 'cdm' and press Tab!" -ForegroundColor Yellow

