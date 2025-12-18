# Creating .env File

Since `.env` files are in `.gitignore`, you need to create it manually.

## Quick Setup

Run this PowerShell command from the `backend` folder:

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"

@"
# Manipulai Environment Configuration

# API Authentication
MANIPULAI_USER=admin
MANIPULAI_PASS=changeme

# Database Configuration
DB_NAME=manipulai
DB_USER=postgres
DB_PASS=postgres
DB_HOST=localhost
DB_PORT=5432

# Broker Configuration
BROKER_TYPE=ctrader

# cTrader Demo Account
CTRADER_ACCOUNT_ID=9726908
CTRADER_PASSWORD=5XJ!SIez81DsYh
CTRADER_SERVER=cTrader demo

# Strategy Configuration
STRATEGY_ID=manipulai-local
SYMBOL=XAUUSD

# Backend API
MANIPULAI_API_ENABLE=1
MANIPULAI_API_HOST=0.0.0.0
MANIPULAI_API_PORT=8081

# Email Service (Optional - for user registration)
EMAIL_ENABLED=false
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM=your_email@gmail.com
SMTP_FROM_NAME=XADXAI
SMTP_USE_TLS=true
VERIFICATION_URL=http://localhost:5173/verify-email
"@ | Out-File -FilePath ".env" -Encoding utf8
```

## Important: Update Database Password

**Before running the setup script**, update `DB_PASS` in `.env` with your actual PostgreSQL password!

## Then Run Database Setup

```powershell
python scripts/setup_database.py
```

