# PostgreSQL Installation Helper

Write-Host "=== PostgreSQL Installation Helper ===" -ForegroundColor Cyan
Write-Host ""

# Check if already installed
$pgInstalled = Get-Service | Where-Object { $_.DisplayName -like "*PostgreSQL*" }
$pgPath = Test-Path "C:\Program Files\PostgreSQL"

if ($pgInstalled -or $pgPath) {
    Write-Host "✓ PostgreSQL appears to be installed!" -ForegroundColor Green
    Write-Host ""
    
    if ($pgInstalled) {
        Write-Host "Services found:" -ForegroundColor Yellow
        $pgInstalled | ForEach-Object {
            Write-Host "  - $($_.Name): $($_.Status)" -ForegroundColor $(if ($_.Status -eq 'Running') { 'Green' } else { 'Yellow' })
        }
        
        $stopped = $pgInstalled | Where-Object { $_.Status -ne 'Running' }
        if ($stopped) {
            Write-Host ""
            Write-Host "Some services are not running. Starting..." -ForegroundColor Yellow
            $stopped | ForEach-Object {
                try {
                    Start-Service -Name $_.Name
                    Write-Host "  ✓ Started $($_.Name)" -ForegroundColor Green
                } catch {
                    Write-Host "  ✗ Failed to start $($_.Name): $_" -ForegroundColor Red
                    Write-Host "    Try running PowerShell as Administrator" -ForegroundColor Yellow
                }
            }
        }
    }
    
    Write-Host ""
    Write-Host "If PostgreSQL is running, update .env with your password and run:" -ForegroundColor Cyan
    Write-Host "  python quick_setup.py" -ForegroundColor White
    exit 0
}

Write-Host "PostgreSQL is not installed." -ForegroundColor Yellow
Write-Host ""

# Check for alternative installers
$hasChoco = Get-Command choco -ErrorAction SilentlyContinue
$hasDocker = Get-Command docker -ErrorAction SilentlyContinue

Write-Host "Installation Options:" -ForegroundColor Cyan
Write-Host ""

if ($hasChoco) {
    Write-Host "1. [RECOMMENDED] Install via Chocolatey:" -ForegroundColor Green
    Write-Host "   choco install postgresql" -ForegroundColor White
    Write-Host ""
}

Write-Host "2. [EASIEST] Download Official Installer:" -ForegroundColor Green
Write-Host "   https://www.postgresql.org/download/windows/" -ForegroundColor White
Write-Host ""
Write-Host "   Steps:" -ForegroundColor Yellow
Write-Host "   - Click 'Download the installer'" -ForegroundColor White
Write-Host "   - Download PostgreSQL 16.x for Windows x86-64" -ForegroundColor White
Write-Host "   - Run installer and set a password for 'postgres' user" -ForegroundColor White
Write-Host "   - Remember the password!" -ForegroundColor Yellow
Write-Host ""

if ($hasDocker) {
    Write-Host "3. Use Docker (if you have Docker Desktop):" -ForegroundColor Green
    Write-Host "   docker run --name manipulai-postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=manipulai -p 5432:5432 -d postgres:16" -ForegroundColor White
    Write-Host ""
}

Write-Host "After installation:" -ForegroundColor Cyan
Write-Host "1. Update backend\.env: DB_PASS=your_password" -ForegroundColor White
Write-Host "2. Run: python quick_setup.py" -ForegroundColor White
Write-Host ""

# Offer to open download page
$openBrowser = Read-Host "Open PostgreSQL download page in browser? (y/N)"
if ($openBrowser -eq 'y') {
    Start-Process "https://www.postgresql.org/download/windows/"
    Write-Host ""
    Write-Host "✓ Opened download page in browser" -ForegroundColor Green
    Write-Host ""
    Write-Host "After downloading and installing, run this script again to verify." -ForegroundColor Yellow
}

