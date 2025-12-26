#!/usr/bin/env python3
"""Execute one or more SQL files directly against the PostgreSQL database using psycopg2.
Usage: python run_sql.py file1.sql file2.sql ...
"""
from backend.env import load_env, get_db_password
import os
import sys
import psycopg2

# Load environment variables
load_env()

if len(sys.argv) < 2:
    print("Usage: python run_sql.py <sql_file1> [<sql_file2> ...]")
    sys.exit(1)

# Get DB config from env
pwd = get_db_password()
if not pwd:
    print('ERROR: DB_PASSWORD or DB_PASS environment variable is not set.')
    sys.exit(2)

config = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', '5432')),
    'dbname': os.getenv('DB_NAME', 'manipulai'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': pwd,
}

try:
    conn = psycopg2.connect(**config)
    conn.autocommit = False
    cur = conn.cursor()

    for sql_file in sys.argv[1:]:
        print(f"Executing: {sql_file}")
        with open(sql_file, 'r', encoding='utf-8') as f:
            sql = f.read()
        cur.execute(sql)
        conn.commit()
        print(f"✓ Executed: {sql_file}")

    cur.close()
    conn.close()
    print("All files executed successfully.")
    sys.exit(0)
except Exception as e:
    print(f"ERROR executing SQL files: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(3)
