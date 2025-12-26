#!/usr/bin/env python3
from backend.env import load_env, get_db_password
import os
import psycopg2

# Load environment variables
load_env()

pwd = get_db_password()
if not pwd:
    print('DB_PASSWORD not set'); raise SystemExit(1)
cfg={'host':os.getenv('DB_HOST','localhost'),'port':int(os.getenv('DB_PORT','5432')),'dbname':os.getenv('DB_NAME','manipulai'),'user':os.getenv('DB_USER','postgres'),'password':pwd}
with psycopg2.connect(**cfg) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='trade_control' AND table_name='user_messages'")
        cols=[r[0] for r in cur.fetchall()]
        print('trade_control.user_messages columns:\n'+'\n'.join(cols))
        print('\nviewed_at present:', 'viewed_at' in cols)
