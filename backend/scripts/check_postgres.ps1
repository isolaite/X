# Check and Start PostgreSQL Service

Write-Host "=== PostgreSQL Service Check ===" -ForegroundColor Cyan
Write-Host ""

# Find PostgreSQL services
$pgServices = Get-Service | Where-Object { 
    $_.DisplayName -like "*PostgreSQL*" -or 
    $_.Name -like "*postgres*" 
}

if ($pgServices) {
    Write-Host "Found PostgreSQL service(s):" -ForegroundColor Green
    $pgServices | ForEach-Object {
        $status = if ($_.Status -eq 'Running') { 
            "✓ Running" -ForegroundColor Green 
        } else { 
            "✗ $($_.Status)" -ForegroundColor Red 
        }
        Write-Host "  - $($_.Name) ($($_.DisplayName)): $($_.Status)" -ForegroundColor $(if ($_.Status -eq 'Running') { 'Green' } else { 'Yellow' })
    }
    
    Write-Host ""
    
    # Check if any are running
    $running = $pgServices | Where-Object { $_.Status -eq 'Running' }
    
    if ($running) {
        Write-Host "✓ PostgreSQL is running!" -ForegroundColor Green
        Write-Host ""
        Write-Host "You can now run: python quick_setup.py" -ForegroundColor Cyan
    } else {
        Write-Host "PostgreSQL is installed but not running." -ForegroundColor Yellow
        Write-Host ""
        
        $firstService = $pgServices | Select-Object -First 1
        $start = Read-Host "Start PostgreSQL service '$($firstService.Name)'? (y/N)"
        
        if ($start -eq 'y') {
            try {
                Write-Host "Starting PostgreSQL service..." -ForegroundColor Yellow
                Start-Service -Name $firstService.Name
                Write-Host "✓ PostgreSQL service started!" -ForegroundColor Green
                Write-Host ""
                Write-Host "You can now run: python quick_setup.py" -ForegroundColor Cyan
            } catch {
                Write-Host "✗ Failed to start service: $_" -ForegroundColor Red
                Write-Host ""
                Write-Host "Try running PowerShell as Administrator" -ForegroundColor Yellow
            }
        }
    }
} else {
    Write-Host "✗ PostgreSQL is not installed or service not found." -ForegroundColor Red
    Write-Host ""
    Write-Host "Install PostgreSQL:" -ForegroundColor Yellow
    Write-Host "  1. Using winget: winget install PostgreSQL.PostgreSQL" -ForegroundColor Cyan
    Write-Host "  2. Or download from: https://www.postgresql.org/download/windows/" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "After installation, run this script again." -ForegroundColor Yellow
}

Write-Host ""

