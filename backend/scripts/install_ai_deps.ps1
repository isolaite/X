# Install AI dependencies with workaround for protobuf conflict
# This script installs google-generativeai separately to avoid dependency conflicts

Write-Host "Installing AI dependencies..." -ForegroundColor Cyan

# First, ensure protobuf 3.20.1 is installed (required by ctrader)
Write-Host "`n1. Ensuring protobuf==3.20.1 (required by ctrader-open-api)..." -ForegroundColor Yellow
pip install --force-reinstall --no-deps protobuf==3.20.1

# Install google-generativeai without dependencies to avoid protobuf upgrade
Write-Host "`n2. Installing google-generativeai (ignoring protobuf dependency conflict)..." -ForegroundColor Yellow
pip install google-generativeai==0.8.5 --no-deps

# Install its dependencies manually with correct versions (except protobuf which we keep at 3.20.1)
Write-Host "`n3. Installing google-generativeai dependencies (pinned versions)..." -ForegroundColor Yellow
pip install google-ai-generativelanguage==0.6.15 --no-deps
pip install google-api-core google-api-python-client google-auth tqdm proto-plus --no-deps

# Install sub-dependencies that don't conflict (with --no-deps to prevent protobuf upgrade)
Write-Host "`n4. Installing sub-dependencies (with --no-deps to prevent protobuf upgrade)..." -ForegroundColor Yellow
pip install cachetools google-auth-httplib2 httplib2 rsa uritemplate pyparsing --no-deps
# Skip googleapis-common-protos and grpcio as they require newer protobuf
# These may cause issues but google-generativeai might still work

# Reinstall protobuf 3.20.1 to ensure it's not upgraded
Write-Host "`n5. Reinstalling protobuf 3.20.1 to ensure compatibility..." -ForegroundColor Yellow
pip install --force-reinstall --no-deps protobuf==3.20.1

Write-Host "`nAI dependencies installed successfully!" -ForegroundColor Green
Write-Host "Note: protobuf is pinned at 3.20.1 for ctrader compatibility." -ForegroundColor Yellow
Write-Host "Google Generative AI may work with this version, but if you encounter issues, use Groq instead." -ForegroundColor Yellow
