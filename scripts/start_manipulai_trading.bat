@echo off
REM Batch script to start Manipulai Trading Bot
REM Usage: start_manipulai_trading.bat [ACCOUNT_NAME] [SYMBOL] [ENV_FILE]

REM Set default values
set ACCOUNT_NAME=%~1
set SYMBOL=%~2
set ENV_FILE=%~3

REM If no arguments provided, use defaults
if "%ACCOUNT_NAME%"=="" set ACCOUNT_NAME=TEMPLATE_ACCOUNT
if "%SYMBOL%"=="" set SYMBOL=XAUUSD
if "%ENV_FILE%"=="" set ENV_FILE=.env

REM Change to project root directory
cd /d "%~dp0"

REM Display configuration
echo ========================================
echo Manipulai Trading Bot Startup
echo ========================================
echo Account: %ACCOUNT_NAME%
echo Symbol: %SYMBOL%
echo Environment File: %ENV_FILE%
echo ========================================
echo.

REM Check if .env file exists
if not exist "%ENV_FILE%" (
    echo ERROR: Environment file "%ENV_FILE%" not found!
    echo Please create a .env file in the project root.
    echo See QUICK_START.md for configuration details.
    pause
    exit /b 1
)

REM Check if account file exists
set ACCOUNT_PATH=accounts\%ACCOUNT_NAME%\%ACCOUNT_NAME%.py
if not exist "%ACCOUNT_PATH%" (
    echo WARNING: Account file "%ACCOUNT_PATH%" not found!
    echo Available accounts:
    dir /b /ad accounts 2>nul
    echo.
    echo Please create an account file or use an existing one.
    pause
    exit /b 1
)

REM Activate virtual environment if it exists
if exist "backend\venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call backend\venv\Scripts\activate.bat
) else (
    echo WARNING: Virtual environment not found at backend\venv
    echo Continuing with system Python...
    echo.
)

REM Run the trading bot
echo Starting Manipulai Trading Bot...
echo.
python strategy_runner.py --logic accounts\%ACCOUNT_NAME%\%ACCOUNT_NAME% --env %ENV_FILE% --symbol %SYMBOL%

REM If script exits, pause to see any error messages
if errorlevel 1 (
    echo.
    echo ERROR: Trading bot exited with error code %errorlevel%
    pause
)

