#!/usr/bin/env python3
"""Check specific columns exist on trade_control.accounts"""
from backend.env import load_env, get_db_password
import os
import psycopg2

# Load environment variables
load_env()

def main():
    pwd = get_db_password()
    if not pwd:
        print('DB_PASSWORD not set')
        return 2
    cfg = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', '5432')),
        'dbname': os.getenv('DB_NAME', 'manipulai'),
        'user': os.getenv('DB_USER', 'postgres'),
        'password': pwd,
    }
    cols_to_check = [
        'ctrader_token_expires_at',
        'ctrader_oauth_code',
        'ctrader_oauth_redirect_uri',
        'viewed_at'
    ]
    with psycopg2.connect(**cfg) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='trade_control' AND table_name='accounts'")
            cols = {r[0] for r in cur.fetchall()}
            print('Columns present on trade_control.accounts:')
            for c in sorted(cols):
                print('  -', c)
            print('\nChecks:')
            for need in cols_to_check:
                print(f"  {need}: {'FOUND' if need in cols else 'MISSING'}")
    return 0

if __name__ == '__main__':
    raise SystemExit(main())