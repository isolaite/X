#!/usr/bin/env python3
"""Build an idempotent combined migration SQL file from individual add_*.sql files.

- Ensures ALTER TABLE ADD COLUMN statements become conditional (IF NOT EXISTS) blocks
- Converts CREATE INDEX to CREATE INDEX IF NOT EXISTS
- Preserves other SQL and comments
"""
from pathlib import Path
import re
from datetime import datetime

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / 'migrations'
OUT_FILE = MIGRATIONS_DIR / 'combined_all_features.sql'

# Prefer logical order for user-related migrations first
PREFERRED_ORDER = [
    'add_users_table.sql',
    'add_user_features.sql',
    'add_user_messages_viewed_at.sql',
    'add_user_default_mt5_path.sql',
    'add_user_preferences.sql',
    'add_user_quotes.sql',
    'add_personal_articles.sql',
    'add_news_storage.sql',
    'add_alerts_system.sql',
    'add_scheduled_actions_persistence.sql',
    'fix_scheduled_actions_constraint.sql',
    'add_pending_sl_tp_table.sql',
    'add_ctrader_oauth_fields.sql',
    'add_cleared_trades.sql'
]

ALTER_ADD_COL_RE = re.compile(r"ALTER\s+TABLE\s+([\w\.\"]+)\s+ADD\s+COLUMN\s+(IF\s+NOT\s+EXISTS\s+)?([\w\"]+)\s*(.*?);", re.I | re.S)
CREATE_INDEX_RE = re.compile(r"CREATE\s+(UNIQUE\s+)?INDEX\s+(IF\s+NOT\s+EXISTS\s+)?([\w\"]+)\s+ON\s+([\w\.\"]+)(.*?);", re.I | re.S)
CREATE_TABLE_RE = re.compile(r"CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?([\w\.\"]+)\s*\(", re.I)

files = sorted([p.name for p in MIGRATIONS_DIR.glob('add_*.sql')])
# Insert preferred ones first if present
ordered = [f for f in PREFERRED_ORDER if (MIGRATIONS_DIR / f).exists()]
remaining = [f for f in files if f not in ordered]
ordered.extend(sorted(remaining))

parts = []
parts.append('-- Combined migration: all add_* features (idempotent)\n')
parts.append('-- Generated: %s\n\n' % datetime.utcnow().isoformat())

for fname in ordered:
    path = MIGRATIONS_DIR / fname
    txt = path.read_text(encoding='utf-8')
    parts.append('-- ===== File: %s =====\n' % fname)

    # Convert ALTER TABLE ... ADD COLUMN statements to DO blocks when not IF NOT EXISTS
    def alter_repl(m):
        tbl = m.group(1).strip('"')
        col = m.group(3).strip('"')
        rest = m.group(4).strip()
        if '.' in tbl:
            schema, table = tbl.split('.', 1)
        else:
            schema, table = 'public', tbl
        # Build a DO $$ BEGIN ... END $$ block
        block = f"DO $$\nBEGIN\n  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = '{schema}' AND table_name = '{table}' AND column_name = '{col}') THEN\n    ALTER TABLE {tbl} ADD COLUMN {col} {rest};\n  END IF;\nEND $$;\n"
        return block

    txt = ALTER_ADD_COL_RE.sub(alter_repl, txt)

    # Ensure CREATE INDEX includes IF NOT EXISTS
    def idx_repl(m):
        unique = (m.group(1) or '')
        exists = m.group(2)
        idxname = m.group(3)
        on = m.group(4)
        rest = m.group(5) or ''
        return f"CREATE {unique}INDEX IF NOT EXISTS {idxname} ON {on}{rest};"

    txt = CREATE_INDEX_RE.sub(idx_repl, txt)

    # Leave CREATE TABLE as-is (many files already use IF NOT EXISTS)
    parts.append(txt)
    parts.append('\n')

OUT_FILE.write_text('\n'.join(parts), encoding='utf-8')
print('Wrote combined migration to:', OUT_FILE)
print('Files included (in order):')
for f in ordered:
    print(' -', f)
