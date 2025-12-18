"""
Verify database authentication is working.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from db_auth import verify_password, get_user_info

def main():
    print("=== Verifying Database Authentication ===")
    print("")
    
    # Test default credentials
    username = "admin"
    password = "changeme"
    
    print(f"Testing credentials:")
    print(f"  Username: {username}")
    print(f"  Password: {password}")
    print("")
    
    # Check if user exists
    user_info = get_user_info(username)
    if user_info:
        print(f"[OK] User '{username}' exists in database")
        print(f"  - ID: {user_info['id']}")
        print(f"  - Admin: {user_info['is_admin']}")
        print(f"  - Active: {user_info['is_active']}")
        print("")
    else:
        print(f"[ERROR] User '{username}' not found in database")
        print("Run: python create_default_user.py")
        return False
    
    # Test password verification
    print("Testing password verification...")
    if verify_password(username, password):
        print("[OK] Password verification successful!")
        print("")
        print("Authentication is working correctly.")
        print("")
        print("You can now login with:")
        print(f"  Username: {username}")
        print(f"  Password: {password}")
        return True
    else:
        print("[ERROR] Password verification failed")
        print("The password hash in the database may be incorrect.")
        print("Run: python create_default_user.py and update the password")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

