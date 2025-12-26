#!/usr/bin/env python3
"""Detect unapplied SQL migrations by parsing migration files and
checking current database schema for the features they add.

Usage: python backend/scripts/detect_pending_migrations.py
"""
from pathlib import Path
import re
import sys
from backend.env import load_env, get_db_config
import psycopg2

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / 'migrations'

# Basic patterns
CREATE_TABLE_RE = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w\.\"]+)", re.I)
ALTER_ADD_COLUMN_RE = re.compile(r"ALTER\s+TABLE\s+([\w\.\"]+)\s+ADD\s+COLUMN\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w\"]+)", re.I)
CREATE_INDEX_RE = re.compile(r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w\"]+)\s+ON\s+([\w\.\"]+)", re.I)

load_env()
cfg = get_db_config(direct_postgres=False)

conn = psycopg2.connect(dbname=cfg.get('database') or cfg.get('dbname'), user=cfg['user'], password=cfg['password'], host=cfg['host'], port=cfg['port'])
conn.autocommit = True
cur = conn.cursor()

pending = []

for sql_file in sorted(MIGRATIONS_DIR.glob('add_*.sql')):
    text = sql_file.read_text(encoding='utf-8')
    checks = []

    # Find CREATE TABLE and check existence
    for m in CREATE_TABLE_RE.finditer(text):
        tbl = m.group(1).strip('"')
        if '.' in tbl:
            schema, table = tbl.split('.', 1)
        else:
            schema, table = 'public', tbl
        cur.execute("SELECT 1 FROM information_schema.tables WHERE table_schema=%s AND table_name=%s", (schema, table))
        exists = cur.fetchone() is not None
        checks.append((f'CREATE TABLE {schema}.{table}', exists))

    # Find ADD COLUMN and check columns
    for m in ALTER_ADD_COLUMN_RE.finditer(text):
        tbl = m.group(1).strip('"')
        col = m.group(2).strip('"')
        if '.' in tbl:
            schema, table = tbl.split('.', 1)
        else:
            schema, table = 'public', tbl
        cur.execute("SELECT 1 FROM information_schema.columns WHERE table_schema=%s AND table_name=%s AND column_name=%s", (schema, table, col))
        exists = cur.fetchone() is not None
        checks.append((f'ALTER TABLE {schema}.{table} ADD COLUMN {col}', exists))

    # Find indexes
    for m in CREATE_INDEX_RE.finditer(text):
        idx = m.group(1).strip('"')
        # Check pg_indexes
        cur.execute("SELECT 1 FROM pg_indexes WHERE indexname=%s", (idx,))
        exists = cur.fetchone() is not None
        checks.append((f'CREATE INDEX {idx}', exists))

    # If any of the checks report missing (exists False), consider migration pending
    missing = [c for c in checks if not c[1]]
    if missing:
        pending.append((sql_file.name, missing))

cur.close()
conn.close()

if not pending:
    print('No pending "add_" migrations detected. (All checked features present)')
    sys.exit(0)

print('Pending migrations:')
for fname, misses in pending:
    print(f'- {fname}')
    for desc, present in misses:
        print(f"    - {desc}: {'PRESENT' if present else 'MISSING'}")

sys.exit(0)