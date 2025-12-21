"""
Database operations for scheduled actions persistence.
Ensures scheduled actions persist across server restarts and user logout/login.
"""
import json
import logging
from typing import List, Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

def save_scheduled_action(account_id: str, user_id: int, action_id: str, action_type: str, params: dict):
    """
    Save a scheduled action to the database.
    
    Args:
        account_id: Account identifier
        user_id: User ID who created the action
        action_id: Unique action identifier (UUID)
        action_type: Type of action (buy, sell, close_all, etc.)
        params: Action parameters as dictionary
    """
    from backend.db_pool import get_db_connection
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO trade_control.scheduled_actions 
                    (id, account_id, user_id, action_type, params, status, created_at)
                    VALUES (%s, %s, %s, %s, %s, 'pending', now())
                    ON CONFLICT (account_id, action_type, status)
                    DO UPDATE SET
                        id = EXCLUDED.id,
                        params = EXCLUDED.params,
                        created_at = now()
                """, (action_id, account_id, user_id, action_type, json.dumps(params)))
                conn.commit()
                logger.info(f"Saved scheduled action {action_id} ({action_type}) to database for account {account_id}")
    except Exception as e:
        logger.error(f"Failed to save scheduled action to database: {e}")


def load_scheduled_actions(account_id: Optional[str] = None) -> Dict[str, List[dict]]:
    """
    Load pending scheduled actions from database.
    
    Args:
        account_id: Optional account ID to filter by. If None, loads all accounts.
    
    Returns:
        Dictionary mapping account_id to list of action dictionaries
    """
    from backend.db_pool import get_db_connection
    from psycopg2.extras import RealDictCursor
    
    actions_by_account = {}
    
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if account_id:
                    cur.execute("""
                        SELECT id, account_id, action_type, params, created_at
                        FROM trade_control.scheduled_actions
                        WHERE account_id = %s AND status = 'pending'
                        ORDER BY created_at ASC
                    """, (account_id,))
                else:
                    cur.execute("""
                        SELECT id, account_id, action_type, params, created_at
                        FROM trade_control.scheduled_actions
                        WHERE status = 'pending'
                        ORDER BY account_id, created_at ASC
                    """)
                
                rows = cur.fetchall()
                
                for row in rows:
                    acc_id = row['account_id']
                    if acc_id not in actions_by_account:
                        actions_by_account[acc_id] = []
                    
                    action_data = {
                        'id': row['id'],
                        'type': row['action_type'],
                        'params': row['params'] if isinstance(row['params'], dict) else {},
                        'timestamp': None  # Will be set when executed
                    }
                    actions_by_account[acc_id].append(action_data)
                
                logger.info(f"Loaded {len(rows)} pending scheduled actions from database")
                
    except Exception as e:
        logger.error(f"Failed to load scheduled actions from database: {e}")
    
    return actions_by_account


def update_scheduled_action_params(action_id: str, new_params: dict) -> bool:
    """
    Update parameters of a scheduled action.
    
    Args:
        action_id: Action identifier
        new_params: New parameters to merge with existing
    
    Returns:
        True if updated successfully, False otherwise
    """
    from backend.db_pool import get_db_connection
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Get current params
                cur.execute("""
                    SELECT params FROM trade_control.scheduled_actions
                    WHERE id = %s AND status = 'pending'
                """, (action_id,))
                
                row = cur.fetchone()
                if not row:
                    logger.warning(f"Scheduled action {action_id} not found for update")
                    return False
                
                # Merge params
                current_params = row[0] if isinstance(row[0], dict) else {}
                current_params.update(new_params)
                
                # Update in database
                cur.execute("""
                    UPDATE trade_control.scheduled_actions
                    SET params = %s, updated_at = now()
                    WHERE id = %s AND status = 'pending'
                """, (json.dumps(current_params), action_id))
                
                conn.commit()
                logger.info(f"Updated scheduled action {action_id} with new params")
                return True
                
    except Exception as e:
        logger.error(f"Failed to update scheduled action: {e}")
        return False


def remove_scheduled_action(action_id: str):
    """
    Remove a scheduled action from database (mark as cancelled).

    Args:
        action_id: Action identifier
    """
    from backend.db_pool import get_db_connection

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE trade_control.scheduled_actions
                    SET status = 'cancelled', updated_at = now()
                    WHERE id = %s AND status = 'pending'
                """, (action_id,))
                conn.commit()
                logger.info(f"Removed scheduled action {action_id} from database")
    except Exception as e:
        logger.error(f"Failed to remove scheduled action from database: {e}")


def mark_action_executed(action_id: str, success: bool = True, error_message: Optional[str] = None):
    """
    Mark a scheduled action as executed or failed.

    Args:
        action_id: Action identifier
        success: Whether execution was successful
        error_message: Error message if execution failed
    """
    from backend.db_pool import get_db_connection

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                status = 'executed' if success else 'failed'
                cur.execute("""
                    UPDATE trade_control.scheduled_actions
                    SET status = %s, executed_at = now(), error_message = %s, updated_at = now()
                    WHERE id = %s AND status = 'pending'
                """, (status, error_message, action_id))
                conn.commit()
                logger.info(f"Marked scheduled action {action_id} as {status}")
    except Exception as e:
        logger.error(f"Failed to mark action as executed: {e}")


def get_user_id_for_account(account_id: str) -> Optional[int]:
    """
    Get the user_id associated with an account.

    Args:
        account_id: Account identifier

    Returns:
        User ID or None if not found
    """
    from backend.db_pool import get_db_connection

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT user_id FROM trade_control.accounts
                    WHERE id = %s
                """, (account_id,))
                row = cur.fetchone()
                return row[0] if row else None
    except Exception as e:
        logger.error(f"Failed to get user_id for account {account_id}: {e}")
        return None

