"""
User settings persistence module.
Handles saving and loading user-specific settings that persist across sessions.
"""
import json
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


def save_user_setting(account_id: str, user_id: int, setting_key: str, setting_value: Any):
    """
    Save a user setting to the database.
    
    Args:
        account_id: Account identifier
        user_id: User ID
        setting_key: Setting key (e.g., 'silent_mode', 'opp_mode', 'use_step')
        setting_value: Setting value (will be JSON serialized)
    """
    from backend.db_pool import get_db_connection
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Use the helper function from migration
                cur.execute("""
                    SELECT trade_control.set_user_setting(%s, %s, %s, %s)
                """, (user_id, account_id, setting_key, json.dumps(setting_value)))
                conn.commit()
                logger.info(f"Saved user setting {setting_key}={setting_value} for account {account_id}")
    except Exception as e:
        logger.error(f"Failed to save user setting {setting_key}: {e}")


def get_user_setting(account_id: str, user_id: int, setting_key: str, default_value: Any = None) -> Any:
    """
    Get a user setting from the database.
    
    Args:
        account_id: Account identifier
        user_id: User ID
        setting_key: Setting key
        default_value: Default value if setting not found
    
    Returns:
        Setting value or default_value if not found
    """
    from backend.db_pool import get_db_connection
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Use the helper function from migration
                cur.execute("""
                    SELECT trade_control.get_user_setting(%s, %s, %s)
                """, (user_id, account_id, setting_key))
                row = cur.fetchone()
                
                if row and row[0] is not None:
                    # The function returns JSONB, which psycopg2 automatically converts to Python dict/list
                    return row[0]
                else:
                    return default_value
    except Exception as e:
        logger.error(f"Failed to get user setting {setting_key}: {e}")
        return default_value


def get_all_user_settings(account_id: str, user_id: int) -> Dict[str, Any]:
    """
    Get all user settings for an account.
    
    Args:
        account_id: Account identifier
        user_id: User ID
    
    Returns:
        Dictionary of setting_key -> setting_value
    """
    from backend.db_pool import get_db_connection
    from psycopg2.extras import RealDictCursor
    
    settings = {}
    
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT setting_key, setting_value
                    FROM trade_control.user_settings
                    WHERE user_id = %s AND account_id = %s
                    ORDER BY updated_at DESC
                """, (user_id, account_id))
                
                rows = cur.fetchall()
                
                for row in rows:
                    settings[row['setting_key']] = row['setting_value']
                
                logger.info(f"Loaded {len(settings)} user settings for account {account_id}")
                
    except Exception as e:
        logger.error(f"Failed to load user settings: {e}")
    
    return settings


def save_strategy_state(account_id: str, state_key: str, state_value: Any):
    """
    Save a strategy state to the database.
    
    Args:
        account_id: Account identifier
        state_key: State key (e.g., 'hedge_active', 'auto_hedge_active')
        state_value: State value (will be JSON serialized)
    """
    from backend.db_pool import get_db_connection
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Use the helper function from migration
                cur.execute("""
                    SELECT trade_control.set_strategy_state(%s, %s, %s)
                """, (account_id, state_key, json.dumps(state_value)))
                conn.commit()
                logger.info(f"Saved strategy state {state_key}={state_value} for account {account_id}")
    except Exception as e:
        logger.error(f"Failed to save strategy state {state_key}: {e}")


def get_strategy_state(account_id: str, state_key: str, default_value: Any = None) -> Any:
    """
    Get a strategy state from the database.
    
    Args:
        account_id: Account identifier
        state_key: State key
        default_value: Default value if state not found
    
    Returns:
        State value or default_value if not found
    """
    from backend.db_pool import get_db_connection
    
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Use the helper function from migration
                cur.execute("""
                    SELECT trade_control.get_strategy_state(%s, %s)
                """, (account_id, state_key))
                row = cur.fetchone()
                
                if row and row[0] is not None:
                    return row[0]
                else:
                    return default_value
    except Exception as e:
        logger.error(f"Failed to get strategy state {state_key}: {e}")
        return default_value

