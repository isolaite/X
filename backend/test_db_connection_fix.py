#!/usr/bin/env python3
"""
Test to verify the database connection fix for OAuth manager.
This tests that the OAuth manager properly handles database context managers.
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

def test_db_connection_context_manager():
    """Test that database connections are handled as context managers."""
    
    try:
        print("Testing database connection context manager handling...")
        
        from backend.db_pool import get_db_connection
        from core.ctrader_oauth_manager import CTraderOAuthManager
        
        # Create OAuth manager
        oauth_manager = CTraderOAuthManager()
        print("OAuth manager created successfully")
        
        # Test that get_db_connection returns a context manager
        conn_generator = get_db_connection()
        print(f"get_db_connection returns: {type(conn_generator)}")
        
        # Check if it's a context manager (should have __enter__ and __exit__)
        if hasattr(conn_generator, '__enter__') and hasattr(conn_generator, '__exit__'):
            print("PASS: get_db_connection returns a proper context manager")
        else:
            print("FAIL: get_db_connection does not return a context manager")
            return False
        
        # Test OAuth manager methods don't try to call .close() on context managers
        test_account_id = "test_account_12345"
        
        try:
            # This should work without the '_GeneratorContextManager' object has no attribute 'close' error
            # It will fail with database error (expected), but not with the connection close error
            result = asyncio.run(oauth_manager.get_tokens_from_database(test_account_id))
            print(f"get_tokens_from_database returned: {result}")
            
            if result is None:
                print("PASS: get_tokens_from_database handled database correctly (returned None for non-existent account)")
            else:
                print(f"UNEXPECTED: get_tokens_from_database returned data: {result}")
                
        except AttributeError as e:
            if "'_GeneratorContextManager' object has no attribute 'close'" in str(e):
                print("FAIL: OAuth manager still trying to call .close() on context manager")
                return False
            else:
                print(f"UNEXPECTED AttributeError: {e}")
                return False
        except Exception as e:
            # Database errors are expected (no DB configured or account doesn't exist)
            if "database" in str(e).lower() or "connection" in str(e).lower():
                print(f"EXPECTED: Database error (database not configured): {e}")
            else:
                print(f"UNEXPECTED error: {e}")
                return False
        
        print("SUCCESS: Database connection handling is correct!")
        return True
        
    except Exception as e:
        print(f"ERROR testing database connection: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main test function."""
    print("=" * 60)
    print("OAuth Database Connection Fix Test")
    print("=" * 60)
    
    success = test_db_connection_context_manager()
    
    print()
    print("=" * 60)
    
    if success:
        print("SUCCESS: Database connection fix is working!")
        print("The '_GeneratorContextManager' object has no attribute 'close' error should be resolved.")
    else:
        print("FAILURE: Database connection issue still exists!")
    
    return success

if __name__ == "__main__":
    main()