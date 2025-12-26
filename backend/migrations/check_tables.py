#!/usr/bin/env python3
"""Check for presence of specific tables in the database."""
from backend.env import load_env, get_db_password
import os
import psycopg2

# Load environment variables
load_env()

pwd = get_db_password()
if not pwd:
    print('DB_PASSWORD or DB_PASS not set')
    raise SystemExit(1)

cfg = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', '5432')),
    'dbname': os.getenv('DB_NAME', 'manipulai'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': pwd,
}

with psycopg2.connect(**cfg) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('trade_control.accounts'), to_regclass('trade_control.scheduled_actions')")
        accounts, scheduled = cur.fetchone()
        print('trade_control.accounts =>', accounts)
        print('trade_control.scheduled_actions =>', scheduled)
