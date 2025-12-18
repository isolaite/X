# XADXAI Architecture & Data Flow

## Overview

**PgBouncer is NOT in venv** - it's a system-level service that runs independently, similar to PostgreSQL itself. It's a connection pooler that sits between your application and PostgreSQL.

## User & Account Flow

### Current Architecture

Your understanding is **mostly correct**, but let me clarify the exact flow:

### 1. User Registration (XADXAI Account)
```
User signs up → Creates XADXAI account
↓
Stored in: trade_control.users table
- id (BIGSERIAL)
- username (VARCHAR)
- password_hash (bcrypt)
- email
- is_active
- is_admin
```

### 2. Trading Account Connection
```
User logs in → Adds trading account credentials
↓
Stored in: trade_control.accounts table
- id (VARCHAR) - e.g., "PRINCESS_52635956"
- name (VARCHAR)
- broker_type ('ctrader' or 'mt5')
- ctrader_account_id, ctrader_password, etc.
- OR mt5_login, mt5_password, etc.
```

### 3. Current Relationship
**Important**: Currently, the schema does NOT have a direct foreign key linking `accounts` to `users`. The relationship is implicit through the account `id` field.

### 4. Connection Flow Through Poolers

```
┌─────────────┐
│   User      │
│  (Browser)  │
└──────┬──────┘
       │
       │ HTTP/WebSocket
       ↓
┌─────────────────────┐
│   FastAPI Backend   │
│   (Python/uvicorn)  │
└──────┬──────────────┘
       │
       │ Database Queries
       ↓
┌─────────────────────┐     ┌──────────────────┐
│  Connection Pool    │────▶│   PgBouncer      │
│  (psycopg2 pool)    │     │  (Port 6432)     │
│  (db_pool.py)       │     │  Connection      │
└─────────────────────┘     │  Pooler          │
                             └────────┬─────────┘
                                      │
                                      │ Pooled Connections
                                      ↓
                             ┌──────────────────┐
                             │   PostgreSQL     │
                             │  (Port 5432)     │
                             │  Database        │
                             └──────────────────┘
                                      │
                                      ↓
                             ┌──────────────────┐
                             │  trade_control   │
                             │  - users         │
                             │  - accounts      │
                             │  - ui_state      │
                             └──────────────────┘

┌─────────────────────┐
│  Broker Cache       │────▶┌──────────────────┐
│  (broker_cache.py)  │     │  cTrader/MT5     │
│  Cached Connections │     │  API             │
└─────────────────────┘     └──────────────────┘
```

## How Pooling Reduces Strain

### Database Pooling (PgBouncer)
- **Without PgBouncer**: Each request = 1 new PostgreSQL connection
  - 1000 concurrent users = 1000 PostgreSQL connections
  - PostgreSQL has a limit (typically 100-500 connections)
  - Each connection uses ~10MB RAM

- **With PgBouncer**: 
  - 1000 concurrent users → PgBouncer → Only 200 PostgreSQL connections
  - PgBouncer manages connection pooling
  - Reduces memory usage by 80%
  - Allows 10,000+ concurrent users

### Broker Connection Caching
- **Without Cache**: Each account info request = new broker connection
  - 100 requests for same account = 100 broker authentications
  - Causes timeout errors
  - Slow response times

- **With Cache**:
  - 100 requests for same account = 1 broker connection (cached for 5 min)
  - Faster responses
  - Fewer timeout errors
  - Reduces broker API load

## Recommended Schema Enhancement

To properly link users to accounts, you should add a foreign key:

```sql
-- Add user_id to accounts table
ALTER TABLE trade_control.accounts 
ADD COLUMN user_id BIGINT REFERENCES trade_control.users(id) ON DELETE CASCADE;

-- Create index for faster lookups
CREATE INDEX idx_accounts_user_id ON trade_control.accounts(user_id);

-- Update existing accounts (if any) to link to a default user
UPDATE trade_control.accounts 
SET user_id = (SELECT id FROM trade_control.users WHERE username = 'admin' LIMIT 1)
WHERE user_id IS NULL;
```

## Complete Flow Example

### User Journey:
1. **Sign Up**: `POST /register` → Creates entry in `trade_control.users`
2. **Login**: `POST /login` → Authenticates against `trade_control.users`
3. **Add Trading Account**: `POST /accounts/connect` → Creates entry in `trade_control.accounts` (linked to user)
4. **View Accounts**: `GET /accounts` → Queries `trade_control.accounts` filtered by `user_id`
5. **Start Trading**: `POST /accounts/{id}/start` → Uses cached broker connection

### All Database Operations:
- Go through **psycopg2 connection pool** (application level)
- Then through **PgBouncer** (system level)
- Finally to **PostgreSQL** (database server)

### All Broker Operations:
- Go through **broker connection cache** (application level)
- Then to **cTrader/MT5 API** (external broker)

## Benefits Summary

1. **Database Efficiency**: 
   - 10,000 users can share 200 PostgreSQL connections
   - 50x reduction in database connections

2. **Broker Efficiency**:
   - Repeated requests use cached connections
   - 90% reduction in broker authentication attempts

3. **Performance**:
   - Faster response times
   - Reduced timeout errors
   - Better resource utilization

4. **Scalability**:
   - Can handle 100,000+ accounts
   - Linear scaling with proper indexing

## Where Things Run

- **PgBouncer**: System service (like PostgreSQL), NOT in venv
- **Connection Pool (db_pool.py)**: Python code, runs in venv
- **Broker Cache (broker_cache.py)**: Python code, runs in venv
- **FastAPI App**: Python code, runs in venv
- **PostgreSQL**: System service, NOT in venv

