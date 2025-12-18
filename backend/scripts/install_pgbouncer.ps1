# PgBouncer Installation Script for Windows
# This script will help you install pgbouncer on Windows

Write-Host "PgBouncer Installation Script" -ForegroundColor Green
Write-Host "==============================" -ForegroundColor Green
Write-Host ""

# Check if pgbouncer is already installed
$pgbouncerPath = Get-Command pgbouncer -ErrorAction SilentlyContinue
if ($pgbouncerPath) {
    Write-Host "PgBouncer is already installed at: $($pgbouncerPath.Source)" -ForegroundColor Green
    exit 0
}

Write-Host "PgBouncer is not installed. Installation options:" -ForegroundColor Yellow
Write-Host ""
Write-Host "Option 1: Install via Chocolatey (Recommended)" -ForegroundColor Cyan
Write-Host "  Run: choco install pgbouncer" -ForegroundColor White
Write-Host ""
Write-Host "Option 2: Download Windows Binary" -ForegroundColor Cyan
Write-Host "  1. Visit: https://www.pgbouncer.org/downloads/" -ForegroundColor White
Write-Host "  2. Download the Windows binary" -ForegroundColor White
Write-Host "  3. Extract to a folder" -ForegroundColor White
Write-Host "  4. Add the folder to your PATH environment variable" -ForegroundColor White
Write-Host ""
Write-Host "Option 3: Build from Source" -ForegroundColor Cyan
Write-Host "  See: https://www.pgbouncer.org/install.html" -ForegroundColor White
Write-Host ""

# Check if chocolatey is available
$chocoPath = Get-Command choco -ErrorAction SilentlyContinue
if ($chocoPath) {
    Write-Host "Chocolatey is available. Would you like to install pgbouncer now? (Y/N)" -ForegroundColor Yellow
    $response = Read-Host
    if ($response -eq "Y" -or $response -eq "y") {
        Write-Host "Installing pgbouncer via Chocolatey..." -ForegroundColor Green
        choco install pgbouncer -y
        if ($LASTEXITCODE -eq 0) {
            Write-Host "PgBouncer installed successfully!" -ForegroundColor Green
        } else {
            Write-Host "Installation failed. Please try manual installation." -ForegroundColor Red
        }
    }
} else {
    Write-Host "Chocolatey is not installed." -ForegroundColor Yellow
    Write-Host "To install Chocolatey, visit: https://chocolatey.org/install" -ForegroundColor White
}

Write-Host ""
Write-Host "After installation, verify with: pgbouncer -V" -ForegroundColor Cyan
