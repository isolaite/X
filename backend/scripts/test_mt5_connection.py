"""
Test MT5 Connection Script
Run this to diagnose MT5 connection issues.

Usage:
    # Activate virtual environment first
    .\venv\Scripts\Activate.ps1  # PowerShell
    # or
    venv\Scripts\activate  # CMD
    
    # Then run the script
    python backend/scripts/test_mt5_connection.py --source both --account-id admin
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import logging

# Add project root to path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

# Load .env file from backend directory first, then project root
BACKEND_DIR = Path(__file__).resolve().parents[1]
env_loaded = False
if (BACKEND_DIR / ".env").exists():
    load_dotenv(BACKEND_DIR / ".env", override=True)  # Try backend/.env first
    env_loaded = True
if (ROOT / ".env").exists():
    load_dotenv(ROOT / ".env", override=False)  # Then try root .env
    env_loaded = True

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Check if we're in a virtual environment
in_venv = hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix)
if not in_venv:
    logger.warning("⚠ Not running in a virtual environment. You may need to activate it first:")
    logger.warning("   PowerShell: .\\venv\\Scripts\\Activate.ps1")
    logger.warning("   CMD: venv\\Scripts\\activate")
    logger.warning("")

if not env_loaded:
    logger.warning("⚠ No .env file found. Looking for:")
    logger.warning(f"   {BACKEND_DIR / '.env'}")
    logger.warning(f"   {ROOT / '.env'}")
    logger.warning("")

def test_mt5_from_env():
    """Test MT5 connection using environment variables."""
    try:
        import MetaTrader5 as mt5
    except ImportError:
        logger.error("MetaTrader5 package not installed.")
        logger.error("")
        logger.error("To install:")
        logger.error("  1. Activate your virtual environment:")
        logger.error("     PowerShell: .\\venv\\Scripts\\Activate.ps1")
        logger.error("     CMD: venv\\Scripts\\activate")
        logger.error("  2. Install: pip install MetaTrader5")
        logger.error("")
        return False
    
    # Get credentials from environment
    login = os.getenv("MT5_LOGIN", "")
    password = os.getenv("MT5_PASSWORD", "")
    server = os.getenv("MT5_SERVER", "ICMarkets-Demo")
    path = os.getenv("MT5_PATH", None)
    
    if not login:
        logger.error("MT5_LOGIN not set in .env file")
        return False
    
    if not password:
        logger.error("MT5_PASSWORD not set in .env file")
        return False
    
    try:
        login_int = int(login)
    except ValueError:
        logger.error(f"MT5_LOGIN '{login}' is not a valid integer")
        return False
    
    logger.info(f"Testing MT5 connection:")
    logger.info(f"  Login: {login_int}")
    logger.info(f"  Server: {server}")
    logger.info(f"  Path: {path or 'auto-detect'}")
    
    # Test initialization
    init_kwargs = {}
    if path:
        init_kwargs['path'] = path
    
    logger.info("Step 1: Initializing MT5...")
    if not mt5.initialize(**init_kwargs):
        error = mt5.last_error()
        logger.error(f"Initialize() failed!")
        logger.error(f"  Error code: {error}")
        logger.error(f"  Common causes:")
        logger.error(f"    1. MT5 terminal not installed")
        logger.error(f"    2. Path incorrect: {path or 'auto-detect failed'}")
        logger.error(f"    3. MT5 terminal already running")
        return False
    
    logger.info("✓ MT5 initialized successfully")
    
    # Check if already logged in
    account_info = mt5.account_info()
    if account_info:
        logger.info(f"✓ MT5 terminal is already logged in:")
        logger.info(f"  Account: {account_info.login}")
        logger.info(f"  Server: {account_info.server}")
        logger.info(f"  Balance: {account_info.balance}")
        if account_info.login != login_int:
            logger.warning(f"  WARNING: Logged in account ({account_info.login}) differs from expected ({login_int})")
        mt5.shutdown()
        return True
    
    # Try to login
    logger.info("Step 2: Logging in with credentials...")
    init_kwargs = {
        'login': login_int,
        'password': password,
        'server': server
    }
    if path:
        init_kwargs['path'] = path
    
    mt5.shutdown()  # Close previous initialization
    
    if not mt5.initialize(**init_kwargs):
        error = mt5.last_error()
        logger.error(f"Login failed!")
        logger.error(f"  Error code: {error}")
        logger.error(f"  Common causes:")
        logger.error(f"    1. Wrong login/password")
        logger.error(f"    2. Wrong server name (check exact name in MT5 terminal)")
        logger.error(f"    3. Account not authorized for API access")
        return False
    
    account_info = mt5.account_info()
    if account_info:
        logger.info(f"✓ Successfully logged in:")
        logger.info(f"  Account: {account_info.login}")
        logger.info(f"  Server: {account_info.server}")
        logger.info(f"  Balance: {account_info.balance}")
        mt5.shutdown()
        return True
    else:
        logger.error("Login succeeded but account_info() returned None")
        mt5.shutdown()
        return False


def test_mt5_availability():
    """Test if MT5 Python library and terminal are available."""
    try:
        import MetaTrader5 as mt5
    except ImportError:
        logger.error("MetaTrader5 package not installed.")
        logger.error("")
        logger.error("To install:")
        logger.error("  1. Activate your virtual environment:")
        logger.error("     PowerShell: .\\venv\\Scripts\\Activate.ps1")
        logger.error("     CMD: venv\\Scripts\\activate")
        logger.error("  2. Install: pip install MetaTrader5")
        logger.error("")
        return False

    logger.info("Testing MT5 Python library...")

    # Test basic initialization
    if not mt5.initialize():
        error = mt5.last_error()
        logger.error(f"MT5 initialize() failed: {error}")
        logger.error("")
        logger.error("This means:")
        logger.error("  1. MT5 terminal is not installed")
        logger.error("  2. MT5 terminal is not running")
        logger.error("  3. Wrong path to MT5 terminal")
        logger.error("")
        logger.error("Please ensure MT5 is installed and running.")
        return False

    logger.info("✓ MT5 Python library works")
    logger.info("✓ MT5 terminal found and initialized")

    # Check if logged in
    account_info = mt5.account_info()
    if account_info:
        logger.info(f"✓ MT5 is logged in: Account {account_info.login} | Server: {account_info.server}")
    else:
        logger.warning("⚠ MT5 terminal is running but not logged in")
        logger.warning("   Please log in to your MT5 account in the desktop terminal")

    mt5.shutdown()
    return True


def test_mt5_from_database(account_id: str = "admin"):
    """Test MT5 connection using credentials from database."""
    from backend.db_pool import get_db_connection, USE_POOL
    from psycopg2.extras import RealDictCursor

    if not USE_POOL:
        logger.error("Database pool not available (USE_POOL=False)")
        logger.error("")
        logger.error("To fix:")
        logger.error("  1. Make sure you have a .env file in the backend directory")
        logger.error("  2. Add DB_PASSWORD=your_postgres_password to the .env file")
        logger.error("")
        logger.error("Example .env file location:")
        logger.error(f"  {BACKEND_DIR / '.env'}")
        logger.error("")
        logger.error("Example .env content:")
        logger.error("  DB_PASSWORD=your_postgres_password")
        logger.error("  DB_HOST=localhost")
        logger.error("  DB_PORT=5432")
        logger.error("  DB_NAME=manipulai")
        logger.error("  DB_USER=postgres")
        logger.error("")
        return False
    
    try:
        import MetaTrader5 as mt5
    except ImportError:
        logger.error("MetaTrader5 package not installed. Install with: pip install MetaTrader5")
        return False
    
    logger.info(f"Testing MT5 connection for account '{account_id}' from database...")
    
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # First, try to find the account by id (including "admin")
                cur.execute("""
                    SELECT id, broker_type, mt5_login, mt5_password, mt5_server, mt5_path
                    FROM trade_control.accounts 
                    WHERE id = %s AND broker_type = 'mt5'
                """, (account_id,))
                acc_data = cur.fetchone()
                
                # If account_id is "admin" and no account found with id='admin', try to get first MT5 account
                if not acc_data and account_id == "admin":
                    logger.info(f"No account found with id='admin', trying first MT5 account in database")
                    cur.execute("""
                        SELECT id, broker_type, mt5_login, mt5_password, mt5_server, mt5_path
                        FROM trade_control.accounts 
                        WHERE broker_type = 'mt5'
                        ORDER BY created_at DESC 
                        LIMIT 1
                    """)
                    acc_data = cur.fetchone()
                
                if not acc_data:
                    logger.error(f"No MT5 account found in database for '{account_id}'")
                    logger.info("Available accounts:")
                    cur.execute("""
                        SELECT id, broker_type, mt5_login, mt5_server
                        FROM trade_control.accounts
                        ORDER BY created_at DESC
                    """)
                    for acc in cur.fetchall():
                        logger.info(f"  - {acc['id']}: {acc['broker_type']} (MT5 login: {acc.get('mt5_login', 'N/A')})")
                    return False
                
                logger.info(f"Found account in database:")
                logger.info(f"  Account ID: {acc_data['id']}")
                logger.info(f"  MT5 Login: {acc_data['mt5_login']}")
                logger.info(f"  MT5 Server: {acc_data['mt5_server'] or 'ICMarkets-Demo'}")
                logger.info(f"  MT5 Path: {acc_data['mt5_path'] or 'auto-detect'}")
                
                if not acc_data['mt5_login']:
                    logger.error("MT5 login is NULL in database")
                    return False
                
                if not acc_data['mt5_password']:
                    logger.error("MT5 password is NULL in database")
                    return False
                
                try:
                    login_int = int(acc_data['mt5_login'])
                except ValueError:
                    logger.error(f"MT5 login '{acc_data['mt5_login']}' is not a valid integer")
                    return False
                
                # Test connection
                init_kwargs = {
                    'login': login_int,
                    'password': acc_data['mt5_password'],
                    'server': acc_data['mt5_server'] or 'ICMarkets-Demo'
                }
                if acc_data['mt5_path']:
                    init_kwargs['path'] = acc_data['mt5_path']
                
                logger.info("Initializing MT5...")
                if not mt5.initialize(**init_kwargs):
                    error = mt5.last_error()
                    logger.error(f"MT5 initialization failed!")
                    logger.error(f"  Error code: {error}")
                    logger.error(f"  Login: {login_int}")
                    logger.error(f"  Server: {init_kwargs['server']}")
                    logger.error(f"  Path: {init_kwargs.get('path', 'auto-detect')}")
                    return False
                
                account_info = mt5.account_info()
                if account_info:
                    logger.info(f"✓ Successfully connected!")
                    logger.info(f"  Account: {account_info.login}")
                    logger.info(f"  Server: {account_info.server}")
                    logger.info(f"  Balance: {account_info.balance}")
                    mt5.shutdown()
                    return True
                else:
                    logger.error("Initialization succeeded but account_info() returned None")
                    mt5.shutdown()
                    return False
                    
    except Exception as e:
        logger.error(f"Error accessing database: {e}", exc_info=True)
        return False


def main(argv=None) -> bool:
    import argparse

    parser = argparse.ArgumentParser(
        description="Test MT5 connection",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Test from both sources (recommended)
  python backend/scripts/test_mt5_connection.py --source both --account-id admin
  
  # Test only from .env file
  python backend/scripts/test_mt5_connection.py --source env
  
  # Test only from database
  python backend/scripts/test_mt5_connection.py --source db --account-id admin

Note: Make sure to activate your virtual environment first:
  PowerShell: .\\venv\\Scripts\\Activate.ps1
  CMD: venv\\Scripts\\activate
        """
    )
    parser.add_argument("--source", choices=["env", "db", "both"], default="both",
                        help="Source of credentials: env (from .env), db (from database), or both")
    parser.add_argument("--account-id", default="admin",
                        help="Account ID to test (for database source)")
    
    args = parser.parse_args(argv)
    
    logger.info("=" * 60)
    logger.info("MT5 Connection Diagnostic Tool")
    logger.info("=" * 60)
    logger.info("")
    
    success = False
    tests_run = 0
    
    # First, test basic MT5 availability
    logger.info("=" * 60)
    logger.info("Test 0: MT5 Availability Check")
    logger.info("=" * 60)
    mt5_available = test_mt5_availability()
    logger.info("")

    if not mt5_available:
        logger.error("MT5 is not available. Cannot test connections.")
        return False

    if args.source in ["env", "both"]:
        logger.info("=" * 60)
        logger.info("Test 1: MT5 connection from .env file")
        logger.info("=" * 60)
        result = test_mt5_from_env()
        success = success or result
        tests_run += 1
        logger.info("")

    if args.source in ["db", "both"]:
        logger.info("=" * 60)
        logger.info(f"Test 2: MT5 connection from database (account: {args.account_id})")
        logger.info("=" * 60)
        result = test_mt5_from_database(args.account_id)
        success = success or result
        tests_run += 1
        logger.info("")
    
    # Summary
    logger.info("=" * 60)
    if success:
        logger.info("✓ At least one connection test succeeded!")
        logger.info("")
        logger.info("If you're still seeing errors in the backend, check:")
        logger.info("  1. The backend logs for more detailed error messages")
        logger.info("  2. That the backend is using the same .env file")
        logger.info("  3. That MT5 terminal is running (if required)")
    else:
        logger.error("✗ All connection tests failed!")
        logger.error("")
        logger.error("Next steps:")
        logger.error("  1. Make sure MetaTrader5 is installed: pip install MetaTrader5")
        logger.error("  2. Set DB_PASSWORD in backend/.env file")
        logger.error("  3. Verify MT5 credentials are correct")
        logger.error("  4. Check that MT5 terminal is installed and accessible")
    logger.info("=" * 60)
    
    return success


if __name__ == "__main__":
    sys.exit(0 if main() else 1)

