"""
Database Connection Pool Manager
Uses psycopg2 connection pooling for efficient database access.
Supports pgbouncer for high-scale deployments.
"""
import os
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
import logging

logger = logging.getLogger("manipulai.db_pool")

# Global connection pool
_connection_pool = None
USE_POOL = False

def init_pool(minconn=2, maxconn=20):
    """
    Initialize the database connection pool.
    
    Args:
        minconn: Minimum number of connections in the pool
        maxconn: Maximum number of connections in the pool
    
    Raises:
        Exception: If connection fails and password is provided (required)
    """
    global _connection_pool, USE_POOL
    
    if _connection_pool is not None:
        logger.info("Connection pool already initialized")
        return
    
    db_password = os.getenv("DB_PASSWORD", "") or os.getenv("DB_PASS", "")
    if not db_password:
        logger.warning("DB_PASSWORD not set - database features will be unavailable")
        USE_POOL = False
        return
    
    db_config = {
        'host': os.getenv("DB_HOST", "localhost"),
        'port': int(os.getenv("DB_PORT", "5432")),
        'database': os.getenv("DB_NAME", "manipulai"),
        'user': os.getenv("DB_USER", "postgres"),
        'password': db_password,
    }
    
    # Check if using pgbouncer (typically on port 6432)
    pgbouncer_port = os.getenv("PGBOUNCER_PORT")
    # Always use PostgreSQL port 5432 for fallback (not DB_PORT which might be 6432)
    postgres_port = 5432
    
    if pgbouncer_port:
        db_config['port'] = int(pgbouncer_port)
        logger.info(f"Attempting to use pgbouncer on port {pgbouncer_port}")
    
    try:
        _connection_pool = pool.ThreadedConnectionPool(
            minconn=minconn,
            maxconn=maxconn,
            **db_config
        )
        USE_POOL = True
        logger.info(f"Database connection pool initialized: min={minconn}, max={maxconn}")
    except Exception as e:
        # If pgbouncer fails, try direct PostgreSQL connection
        if pgbouncer_port and db_config['port'] == int(pgbouncer_port):
            logger.warning(f"Failed to connect via pgbouncer: {e}")
            logger.info(f"Falling back to direct PostgreSQL connection on port {postgres_port}")
            db_config['port'] = postgres_port
            try:
                _connection_pool = pool.ThreadedConnectionPool(
                    minconn=minconn,
                    maxconn=maxconn,
                    **db_config
                )
                USE_POOL = True
                logger.info(f"Database connection pool initialized (direct PostgreSQL): min={minconn}, max={maxconn}")
            except Exception as e2:
                logger.error(f"Failed to initialize connection pool (direct connection): {e2}")
                USE_POOL = False
                raise
        else:
            logger.error(f"Failed to initialize connection pool: {e}")
            USE_POOL = False
            raise

@contextmanager
def get_db_connection():
    """
    Get a database connection from the pool.
    Automatically returns the connection to the pool when done.
    
    Usage:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM ...")
                result = cur.fetchone()
    
    Raises:
        RuntimeError: If database is not configured (DB_PASSWORD not set)
    """
    global _connection_pool, USE_POOL
    
    if not USE_POOL or _connection_pool is None:
        # Try to initialize if not already done
        init_pool()
        if not USE_POOL or _connection_pool is None:
            raise RuntimeError("Database not configured. Please set DB_PASSWORD in your .env file.")
    
    conn = None
    try:
        conn = _connection_pool.getconn()
        yield conn
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        logger.error(f"Database error: {e}")
        raise
    finally:
        if conn:
            _connection_pool.putconn(conn)

def close_pool():
    """Close all connections in the pool."""
    global _connection_pool
    if _connection_pool:
        _connection_pool.closeall()
        _connection_pool = None
        logger.info("Database connection pool closed")

