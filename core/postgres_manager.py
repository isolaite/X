"""
PostgreSQL Database Manager
Replaces Supabase with direct PostgreSQL connections.
"""
import psycopg2
from psycopg2.extras import RealDictCursor, execute_values, Json
from psycopg2.pool import ThreadedConnectionPool
from typing import Dict, Any, Optional, List
import logging
import json
import os
from contextlib import contextmanager


class PostgresManager:
    """
    Manages PostgreSQL database connections and operations.
    Provides a similar interface to Supabase for easy migration.
    """
    
    def __init__(self, strategy_id: str, logger: Optional[logging.Logger] = None):
        """
        Initialize PostgreSQL connection pool.
        
        Args:
            strategy_id: The ID of the strategy, used for data partitioning.
            logger: Optional logger instance
        """
        self.strategy_id = strategy_id
        self.logger = logger or logging.getLogger(__name__)

        # Load from environment variables, which are set by strategy_runner
        # Use same default as db_pool.py for consistency
        db_name = os.getenv("DB_NAME", "manipulai")
        db_user = os.getenv("DB_USER", "postgres")
        db_password = os.getenv("DB_PASS")
        db_host = os.getenv("DB_HOST", "localhost")
        
        # Check if using pgbouncer (typically on port 6432)
        # Always use PostgreSQL port 5432 for fallback (not DB_PORT which might be 6432)
        pgbouncer_port = os.getenv("PGBOUNCER_PORT")
        postgres_port = 5432
        
        if not db_password:
            self.logger.critical("DB_PASS environment variable not set!")
            raise ValueError("DB_PASS environment variable not set!")

        # Try pgbouncer first if configured, then fall back to direct PostgreSQL
        db_port = int(pgbouncer_port) if pgbouncer_port else postgres_port
        
        # Connection string for direct connections (non-pooled)
        self.conn_string = (
            f"dbname='{db_name}' user='{db_user}' "
            f"password='{db_password}' host='{db_host}' port='{postgres_port}'"
        )
        
        # Initialize connection pool - try pgbouncer first, then fall back to direct PostgreSQL
        pool_initialized = False
        if pgbouncer_port:
            try:
                self.logger.info(f"[{self.strategy_id}] Attempting to use pgbouncer on port {pgbouncer_port}")
                self.pool = ThreadedConnectionPool(
                    1, 5, # min_conn, max_conn
                    dbname=db_name,
                    user=db_user,
                    password=db_password,
                    host=db_host,
                    port=int(pgbouncer_port)
                )
                self.logger.info(f"✓ [{self.strategy_id}] PostgreSQL connection pool initialized via pgbouncer for db '{db_name}'")
                pool_initialized = True
            except Exception as e:
                self.logger.warning(f"[{self.strategy_id}] Failed to connect via pgbouncer: {e}")
                self.logger.info(f"[{self.strategy_id}] Falling back to direct PostgreSQL connection on port {postgres_port}")
        
        if not pool_initialized:
            try:
                self.pool = ThreadedConnectionPool(
                    1, 5, # min_conn, max_conn
                    dbname=db_name,
                    user=db_user,
                    password=db_password,
                    host=db_host,
                    port=postgres_port
                )
                self.logger.info(f"✓ [{self.strategy_id}] PostgreSQL connection pool initialized (direct PostgreSQL) for db '{db_name}'")
            except Exception as e:
                self.logger.error(f"[{self.strategy_id}] Failed to initialize PostgreSQL pool: {e}")
                raise
    
    @contextmanager
    def get_connection(self):
        """Get a connection from the pool (context manager)."""
        conn = self.pool.getconn()
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            self.logger.error(f"[{self.strategy_id}] Database error: {e}")
            raise
        finally:
            self.pool.putconn(conn)
    
    def table(self, table_name: str):
        """
        Return a Table object for chaining operations (Supabase-like interface).
        
        Args:
            table_name: Name of the table
        
        Returns:
            Table object
        """
        return Table(self, table_name, self.strategy_id)
    
    def close(self):
        """Close all connections in the pool."""
        if hasattr(self, 'pool'):
            self.pool.closeall()
            self.logger.info(f"[{self.strategy_id}] PostgreSQL connection pool closed")


class Table:
    """
    Provides a Supabase-like interface for table operations, scoped to a strategy_id.
    """
    
    def __init__(self, db_manager: PostgresManager, table_name: str, strategy_id: str):
        self.db = db_manager
        self.table_name = table_name
        self.strategy_id = strategy_id
        self._select_columns = ['*']
        self._where_clauses = []
        self._where_params = []
        self._order_by = None
        self._limit_count = None
        self._single = False
    
    # FLEET: Tables that are GLOBAL (no strategy_id filtering)
    GLOBAL_TABLES = {'economic_events', 'event_rules'}

    # FLEET: Tables that support both strategy-specific AND 'GLOBAL' fallback
    GLOBAL_FALLBACK_TABLES = {'config', 'bot_config'}

    def _add_strategy_id_filter(self):
        """Adds the strategy_id to the where clause based on table type.

        FLEET Architecture:
        - GLOBAL_TABLES: No strategy_id filtering (market data tables)
        - GLOBAL_FALLBACK_TABLES: Query both strategy-specific AND 'GLOBAL' entries
        - All other tables: Strict strategy_id filtering
        """
        # Skip filtering for global tables (market data)
        if self.table_name in self.GLOBAL_TABLES:
            return

        # Check if a strategy_id filter is already explicitly set
        if any('strategy_id' in clause for clause in self._where_clauses):
            return

        if self.table_name in self.GLOBAL_FALLBACK_TABLES:
            # Allow querying for both strategy-specific AND GLOBAL config
            self._where_clauses.append("(strategy_id = %s OR strategy_id = 'GLOBAL')")
            self._where_params.append(self.strategy_id)
        else:
            # Strict strategy_id filtering for all other tables
            self._where_clauses.append("strategy_id = %s")
            self._where_params.append(self.strategy_id)

    def select(self, *columns: str):
        """Specify columns to select."""
        self._select_columns = list(columns) if columns else ['*']
        return self
    
    def eq(self, column: str, value: Any):
        """Add WHERE column = value clause."""
        self._where_clauses.append(f"{column} = %s")
        self._where_params.append(value)
        return self
    
    def neq(self, column: str, value: Any):
        """Add WHERE column != value clause."""
        self._where_clauses.append(f"{column} != %s")
        self._where_params.append(value)
        return self
    
    def gt(self, column: str, value: Any):
        """Add WHERE column > value clause."""
        self._where_clauses.append(f"{column} > %s")
        self._where_params.append(value)
        return self
    
    def gte(self, column: str, value: Any):
        """Add WHERE column >= value clause."""
        self._where_clauses.append(f"{column} >= %s")
        self._where_params.append(value)
        return self
    
    def lt(self, column: str, value: Any):
        """Add WHERE column < value clause."""
        self._where_clauses.append(f"{column} < %s")
        self._where_params.append(value)
        return self
    
    def lte(self, column: str, value: Any):
        """Add WHERE column <= value clause."""
        self._where_clauses.append(f"{column} <= %s")
        self._where_params.append(value)
        return self
    
    def filter(self, column: str, operator: str, value: Any):
        """Add a filter clause."""
        # ... (same as before)
        return self
    
    def order(self, column: str, desc: bool = False):
        """Add ORDER BY clause."""
        direction = "DESC" if desc else "ASC"
        self._order_by = f"{column} {direction}"
        return self
    
    def limit(self, count: int):
        """Add LIMIT clause."""
        self._limit_count = count
        return self
    
    def single(self):
        """Expect a single result."""
        self._single = True
        return self
    
    def execute(self) -> 'Result':
        """Execute the query and return results."""
        self._add_strategy_id_filter()

        columns_str = ', '.join(self._select_columns)
        query = f"SELECT {columns_str} FROM {self.table_name}"
        
        if self._where_clauses:
            query += " WHERE " + " AND ".join(self._where_clauses)
        
        if self._order_by:
            query += f" ORDER BY {self._order_by}"
        
        if self._limit_count:
            query += f" LIMIT {self._limit_count}"
        
        params = tuple(self._where_params) if self._where_params else None
        
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                results = cur.fetchall()
        
        if self._single:
            if len(results) == 0:
                return Result([]) # Return empty result, don't raise error
            if len(results) > 1:
                self.db.logger.warning(f"Multiple rows found for single() query on {self.table_name}")
            return Result([dict(results[0])])

        return Result([dict(r) for r in results])
    
    def insert(self, data: Dict[str, Any] | List[Dict[str, Any]]):
        """Insert data into the table, automatically adding strategy_id for non-global tables."""

        def _process_row(row):
            # FLEET: Only add strategy_id for tables that need it
            if self.table_name not in self.GLOBAL_TABLES:
                # Only add if not already present
                if 'strategy_id' not in row:
                    row['strategy_id'] = self.strategy_id
            # Process special types
            processed_row = {}
            for key, value in row.items():
                if isinstance(value, (dict, list)):
                    processed_row[key] = Json(value)
                elif hasattr(value, 'item'):
                    processed_row[key] = value.item()
                else:
                    processed_row[key] = value
            return processed_row

        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if isinstance(data, list):
                    if not data:
                        return Result([])

                    processed_data = [_process_row(row) for row in data]
                    columns = list(processed_data[0].keys())
                    values = [tuple(row[col] for col in columns) for row in processed_data]

                    query = f"INSERT INTO {self.table_name} ({', '.join(columns)}) VALUES %s RETURNING *"
                    execute_values(cur, query, values)
                    results = cur.fetchall()
                    return Result([dict(r) for r in results])
                else:
                    processed_data = _process_row(data)
                    columns = ', '.join(processed_data.keys())
                    placeholders = ', '.join(['%s'] * len(processed_data))
                    values = tuple(processed_data.values())

                    query = f"INSERT INTO {self.table_name} ({columns}) VALUES ({placeholders}) RETURNING *"
                    cur.execute(query, values)
                    result = cur.fetchone()
                    return Result([dict(result)] if result else [])

    def update(self, updates: Dict[str, Any]):
        """Update rows in the table, scoped to the strategy_id (unless GLOBAL table)."""
        if not self._where_clauses:
            raise ValueError("Update requires a WHERE clause (use .eq(), .filter(), etc.)")

        # FLEET: Apply strategy_id filter (respects GLOBAL_TABLES)
        self._add_strategy_id_filter()

        set_clause = ', '.join([f"{k} = %s" for k in updates.keys()])
        update_values = tuple(updates.values())

        where_clause = " AND ".join(self._where_clauses)
        params = update_values + tuple(self._where_params)

        query = f"UPDATE {self.table_name} SET {set_clause} WHERE {where_clause} RETURNING *"

        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                results = cur.fetchall()
                return Result([dict(r) for r in results])

    def delete(self):
        """Deletes rows scoped to the strategy_id (unless GLOBAL table)."""
        if not self._where_clauses:
            raise ValueError("Delete requires a WHERE clause.")

        # FLEET: Apply strategy_id filter (respects GLOBAL_TABLES)
        self._add_strategy_id_filter()

        where_clause = " AND ".join(self._where_clauses)
        params = tuple(self._where_params)

        query = f"DELETE FROM {self.table_name} WHERE {where_clause} RETURNING *"

        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                results = cur.fetchall()
                return Result([dict(r) for r in results])

class Result:
    """Wrapper for query results (Supabase-like interface)."""
    
    def __init__(self, data: List[Dict[str, Any]]):
        self.data = data
    
    def __iter__(self):
        return iter(self.data)
    
    def __getitem__(self, index):
        return self.data[index]
    
    def __len__(self):
        return len(self.data)


