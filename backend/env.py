"""Shared environment loader for project scripts.

Provides a small, consistent API for loading .env files and reading
common DB environment settings. Use this from standalone scripts so
they behave the same as the FastAPI app.
"""
from pathlib import Path
import os

BACKEND_DIR = Path(__file__).resolve().parent
ROOT = BACKEND_DIR.parent


def load_env(override: bool = False) -> bool:
    """Load environment variables from backend/.env then project root .env.

    Tries to import python-dotenv lazily so importing this module does not
    raise if python-dotenv is not installed. Returns True if any .env file
    existed (even if python-dotenv is not installed).
    """
    backend_env = (BACKEND_DIR / ".env").exists()
    root_env = (ROOT / ".env").exists()

    try:
        from dotenv import load_dotenv
    except Exception:
        # python-dotenv not installed; cannot populate env from files.
        # Keep behavior safe: return True if any .env file exists, but do not error.
        if backend_env or root_env:
            # Notify caller that files exist but were not loaded
            print("WARNING: python-dotenv not installed; .env files exist but were not loaded.")
            return True
        return False

    # load_dotenv returns True/False depending on whether it loaded file
    if backend_env:
        load_dotenv(BACKEND_DIR / ".env", override=override)
    if root_env:
        load_dotenv(ROOT / ".env", override=override)

    return backend_env or root_env


def get_db_password() -> str:
    """Return DB password from env (DB_PASSWORD or DB_PASS) or empty string."""
    return os.getenv("DB_PASSWORD") or os.getenv("DB_PASS") or ""


def get_db_config(direct_postgres: bool = False) -> dict:
    """Return a DB config dict suitable for psycopg2.connect.

    If direct_postgres is True and DB_PORT is 6432, this will prefer 5432
    (useful for migrations that must connect directly to Postgres).
    """
    port = int(os.getenv("DB_PORT", "5432"))
    if direct_postgres and port == 6432:
        port = 5432

    db_name = os.getenv("DB_NAME", "manipulai")
    cfg = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": port,
        # Provide both names so callers using either key work
        "database": db_name,
        "dbname": db_name,
        "user": os.getenv("DB_USER", "postgres"),
        "password": get_db_password(),
    }
    return cfg


def skip_account_auto_reconnect() -> bool:
    """Return True if auto-reconnect should be skipped.

    Reads the following environment variables (any truthy value):
    - SKIP_ACCOUNT_AUTO_RECONNECT
    - APP_TEST_MODE
    - CI

    Values considered truthy: '1', 'true', 'yes', 'on' (case-insensitive).
    """
    val = os.getenv("SKIP_ACCOUNT_AUTO_RECONNECT") or os.getenv("APP_TEST_MODE") or os.getenv("CI")
    if not val:
        return False
    return str(val).strip().lower() in ("1", "true", "yes", "on")
