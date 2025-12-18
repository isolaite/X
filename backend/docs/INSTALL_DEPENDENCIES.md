# Installing Backend Dependencies

## Essential Packages (Required for Backend)

These are the minimum packages needed to run the backend API:

```powershell
pip install fastapi uvicorn python-dotenv starlette websockets psycopg2-binary bcrypt
```

## Full Installation (Optional)

For full functionality including ML/AI features:

```powershell
pip install -r requirements.txt
```

**Note:** Some packages (like `pydantic-core`) may require Rust compiler. If installation fails:

1. **Option 1:** Install Rust from https://rustup.rs/
2. **Option 2:** Use pre-built wheels (pip will try automatically)
3. **Option 3:** Install essential packages only (above)

## Verify Installation

```powershell
python -c "import uvicorn, fastapi; print('Backend packages installed')"
```

## Start Backend

```powershell
cd "C:\Lenovo X1\Programming\manipulai\backend"
python -m uvicorn app:app --host 0.0.0.0 --port 8080
```

## Troubleshooting

### "No module named uvicorn"
- Run: `pip install uvicorn fastapi`

### "pydantic-core requires Rust"
- Install Rust: https://rustup.rs/
- Or use: `pip install pydantic` (will use pre-built wheel if available)

### "psycopg2 installation failed"
- Use: `pip install psycopg2-binary` (pre-built binary)

