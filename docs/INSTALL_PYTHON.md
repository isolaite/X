# Installing Python 3.11 for Manipulai

## Why Python 3.11?

Python 3.13 is incompatible with `twisted` and `ctrader-open-api` libraries. These libraries rely on deprecated Python modules that were removed in Python 3.13. Python 3.11 is fully compatible with all required dependencies.

## Installation Methods

### Option 1: Windows Store (Easiest - Recommended)

1. Open Microsoft Store
2. Search for "Python 3.11"
3. Install "Python 3.11" from Python Software Foundation
4. Done!

### Option 2: Official Installer

1. Visit: https://www.python.org/downloads/release/python-31111/
2. Download "Windows installer (64-bit)" (~25 MB)
3. Run the installer
4. **IMPORTANT**: Check ✅ "Add Python 3.11 to PATH" during installation
5. Click "Install Now"

### Option 3: Using Winget

```powershell
winget install -e --id Python.Python.3.11
```

## Verify Installation

After installation, open a **NEW** PowerShell window and run:

```powershell
python3.11 --version
```

Should show: `Python 3.11.11` (or similar 3.11.x version)

## Setup Virtual Environment

### Step 1: Navigate to Backend Directory

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
```

### Step 2: Create Virtual Environment with Python 3.11

```powershell
# Remove old virtual environment if it exists
if (Test-Path venv) { Remove-Item -Recurse -Force venv }
if (Test-Path .venv) { Remove-Item -Recurse -Force .venv }

# Create new virtual environment with Python 3.11
python3.11 -m venv venv

# Activate the virtual environment
.\venv\Scripts\activate
```

### Step 3: Upgrade pip

```powershell
python -m pip install --upgrade pip
```

### Step 4: Install Dependencies

```powershell
# Install from requirements file
pip install -r requirements.txt
```

Or install manually:

```powershell
# Install core dependencies
pip install fastapi==0.110.0 uvicorn==0.23.2 python-dotenv==1.0.0 pydantic>=2.9.0 websockets==12.0

# Install database dependencies
pip install psycopg2-binary

# Install data processing dependencies
pip install pandas pandas-ta numpy scikit-learn joblib

# Install HTTP client
pip install httpx==0.27.0

# Install Twisted and cTrader dependencies (these will work on Python 3.11)
pip install twisted service_identity pyopenssl

# Install cTrader Open API
pip install ctrader-open-api

# Install authentication
pip install bcrypt==4.1.2
```

### Step 5: Verify Installation

```powershell
python --version
# Should show: Python 3.11.x

python -c "import twisted; print('Twisted:', twisted.__version__)"
python -c "from ctrader_open_api import Client; print('cTrader Open API: OK')"
```

## Troubleshooting

### If `python3.11` command not found:

- Use full path: `C:\Users\YourName\AppData\Local\Programs\Python\Python311\python.exe -m venv venv`
- Or install Python Launcher for Windows from Microsoft Store

### If virtual environment activation fails:

- Run: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`
- Then try activating again: `.\venv\Scripts\activate`

### If ctrader-open-api installation fails:

- Ensure Visual C++ Build Tools are installed (see [CTRADER_SETUP.md](CTRADER_SETUP.md))
- Try: `pip install --upgrade setuptools wheel`
- Then: `pip install ctrader-open-api`

## After Setup

Once Python 3.11 is set up and dependencies are installed, the cTrader connection should work immediately without the `NoneType` errors.

## Why Not Build from Source?

The Python source code requires:
- Visual Studio Build Tools (3+ GB download)
- Takes 30-60 minutes to compile
- Complex configuration
- Easy to make mistakes

The official installer takes 2 minutes and works perfectly!

