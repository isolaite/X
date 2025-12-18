"""
Create default admin user in database.
Run this after database setup to ensure admin user exists.
"""
import sys
from pathlib import Path
import os
from dotenv import load_dotenv

# Add backend to path
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

load_dotenv()

from db_auth import create_user, update_user_password, get_user_info

def main():
    username = "admin"
    password = "changeme"  # Default password - user should change this
    
    print("=== Creating Default Admin User ===")
    print(f"Username: {username}")
    print(f"Password: {password}")
    print("")
    
    # Check if user exists
    existing = get_user_info(username)
    if existing:
        print(f"[OK] User '{username}' already exists")
        update = input("Update password? (y/N): ").strip().lower()
        if update == 'y':
            new_password = input("Enter new password: ").strip()
            if new_password:
                if update_user_password(username, new_password):
                    print(f"[OK] Password updated for '{username}'")
                else:
                    print("[ERROR] Failed to update password")
            else:
                print("Password cannot be empty")
        else:
            print("Keeping existing password")
    else:
        # Create new user
        if create_user(username, password, is_admin=True):
            print(f"[OK] Created admin user '{username}'")
            print("")
            print("[WARNING] IMPORTANT: Change the default password after first login!")
        else:
            print("[ERROR] Failed to create user")
            print("This might be because:")
            print("  - Database is not accessible")
            print("  - Users table doesn't exist (run database setup first)")
            print("  - User already exists")
            sys.exit(1)
    
    print("")
    print("=== Done ===")
    print(f"You can now login with:")
    print(f"  Username: {username}")
    print(f"  Password: {password}")

if __name__ == "__main__":
    main()

