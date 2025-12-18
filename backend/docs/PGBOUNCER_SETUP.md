# PgBouncer Setup Guide for High-Scale Deployment

PgBouncer is a connection pooler for PostgreSQL that allows you to handle 100,000+ concurrent connections efficiently.

## Why Use PgBouncer?

1. **Connection Pooling**: Reduces the number of actual PostgreSQL connections by pooling client connections
2. **Scalability**: Allows thousands of client connections while using only a small number of database connections
3. **Performance**: Faster connection establishment and reduced overhead
4. **Resource Efficiency**: Prevents PostgreSQL from being overwhelmed by too many connections

## Installation

### Windows
If you have pgbouncer installed, you can use it directly. Otherwise:

1. Download from: https://www.pgbouncer.org/downloads/
2. Or use package manager like Chocolatey: `choco install pgbouncer`

### Linux
```bash
sudo apt-get install pgbouncer  # Debian/Ubuntu
sudo yum install pgbouncer       # CentOS/RHEL
```

## Configuration

### 1. Edit pgbouncer.ini

The `pgbouncer.ini` file in the backend directory is already configured. Adjust these settings based on your needs:

- `max_client_conn`: Maximum client connections (default: 10000)
- `default_pool_size`: Default pool size per user/database (default: 25)
- `max_pool_size`: Maximum pool size per user/database (default: 100)
- `max_db_connections`: Maximum total database connections (default: 200)

### 2. Create Authentication File

Create `users.txt` in the same directory as `pgbouncer.ini`:

```bash
# Format: "username" "password_hash"
# Generate hash using: echo -n "passwordusername" | md5sum
"postgres" "md5hash_here"
"your_app_user" "md5hash_here"
```

To generate MD5 hash:
```bash
# Linux/Mac
echo -n "passwordusername" | md5sum

# Windows PowerShell
$text = "passwordusername"
$md5 = [System.Security.Cryptography.MD5]::Create()
$hash = $md5.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($text))
$hashString = [System.BitConverter]::ToString($hash).Replace("-", "").ToLower()
Write-Host "md5$hashString"
```

### 3. Update Environment Variables

Add to your `.env` file:

```env
# Use pgbouncer instead of direct PostgreSQL connection
PGBOUNCER_PORT=6432
DB_HOST=localhost
DB_PORT=6432  # pgbouncer port, not PostgreSQL port
DB_NAME=manipulai
DB_USER=postgres
DB_PASSWORD=your_password
```

## Starting PgBouncer

### Windows
```powershell
cd C:\Lenovo X1\Programming\manipulai\backend
.\scripts\start_pgbouncer.ps1
# Or manually:
pgbouncer -d pgbouncer.ini
```

### Linux
```bash
sudo systemctl start pgbouncer
# Or manually:
pgbouncer -d pgbouncer.ini
```

## Verifying Connection

Test the connection through pgbouncer:

```python
import psycopg2
conn = psycopg2.connect(
    host="localhost",
    port=6432,  # pgbouncer port
    database="manipulai",
    user="postgres",
    password="your_password"
)
print("Connected through pgbouncer!")
conn.close()
```

## Admin Console

Connect to pgbouncer admin console:

```bash
psql -h localhost -p 6432 -U postgres pgbouncer
```

Useful commands:
- `SHOW POOLS;` - Show connection pools
- `SHOW STATS;` - Show statistics
- `SHOW CLIENTS;` - Show connected clients
- `RELOAD;` - Reload configuration
- `PAUSE;` - Pause pgbouncer
- `RESUME;` - Resume pgbouncer

## Scaling for 100,000+ Accounts

### Recommended Settings

For 100,000+ accounts, adjust `pgbouncer.ini`:

```ini
max_client_conn = 100000
default_pool_size = 20
max_pool_size = 50
max_db_connections = 500
```

### PostgreSQL Settings

Also optimize PostgreSQL (`postgresql.conf`):

```conf
max_connections = 500
shared_buffers = 4GB
effective_cache_size = 12GB
maintenance_work_mem = 1GB
checkpoint_completion_target = 0.9
wal_buffers = 16MB
default_statistics_target = 100
random_page_cost = 1.1
effective_io_concurrency = 200
work_mem = 4MB
min_wal_size = 1GB
max_wal_size = 4GB
```

### Database Indexing

Ensure proper indexes for fast lookups:

```sql
-- Index on accounts table
CREATE INDEX IF NOT EXISTS idx_accounts_id ON trade_control.accounts(id);
CREATE INDEX IF NOT EXISTS idx_accounts_created_at ON trade_control.accounts(created_at);

-- Index on trades table (if you have one)
CREATE INDEX IF NOT EXISTS idx_trades_account_id ON trade_control.trades(account_id);
CREATE INDEX IF NOT EXISTS idx_trades_created_at ON trade_control.trades(created_at);
```

## Monitoring

Monitor pgbouncer performance:

1. **Connection Pool Usage**: `SHOW POOLS;`
2. **Active Connections**: `SHOW CLIENTS;`
3. **Server Connections**: `SHOW SERVERS;`
4. **Statistics**: `SHOW STATS;`

## Troubleshooting

### Connection Refused
- Check pgbouncer is running: `pgbouncer -V`
- Check port 6432 is not blocked by firewall
- Verify `listen_addr` and `listen_port` in config

### Authentication Failed
- Verify `auth_file` path is correct
- Check password hash in `users.txt`
- Ensure PostgreSQL user exists

### Too Many Connections
- Increase `max_client_conn` in pgbouncer.ini
- Increase `max_connections` in PostgreSQL
- Consider using multiple pgbouncer instances with load balancing

## Production Deployment

For production with 100,000+ accounts:

1. **Multiple PgBouncer Instances**: Run multiple pgbouncer instances behind a load balancer
2. **Read Replicas**: Use PostgreSQL read replicas for read-heavy operations
3. **Connection Pooling**: The application already uses psycopg2 connection pooling
4. **Caching**: Implement Redis/Memcached for frequently accessed data
5. **Database Sharding**: Consider sharding by account ID for very large scale

## Integration with Application

The application automatically detects pgbouncer if `PGBOUNCER_PORT` is set in environment variables. The connection pool manager (`db_pool.py`) will use pgbouncer when configured.

