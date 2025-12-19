"""
User Preferences Database Operations
Stores and retrieves user preferences for charts, indicators, and trade page settings.
"""
import logging
from typing import List, Dict, Optional
from backend.db_pool import get_db_connection
from psycopg2.extras import RealDictCursor
import json

logger = logging.getLogger(__name__)

# ========== User Charts (ChartsView) ==========

def save_user_charts(user_id: int, charts: List[Dict]) -> bool:
    """Save user's charts configuration."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Delete existing charts for this user
                cur.execute("DELETE FROM user_prefs.user_charts WHERE user_id = %s", (user_id,))
                
                # Insert new charts
                for chart in charts:
                    cur.execute("""
                        INSERT INTO user_prefs.user_charts 
                        (user_id, symbol, position_x, position_y, width, height, is_fullscreen, is_locked)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        user_id,
                        chart.get('symbol'),
                        chart.get('positionX'),
                        chart.get('positionY'),
                        chart.get('width'),
                        chart.get('height'),
                        chart.get('isFullscreen', False),
                        chart.get('isLocked', False)
                    ))
                conn.commit()
                return True
    except Exception as e:
        logger.error(f"Error saving user charts: {e}")
        return False

def get_user_charts(user_id: int) -> List[Dict]:
    """Get user's charts configuration."""
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT symbol, position_x as "positionX", position_y as "positionY",
                           width, height, is_fullscreen as "isFullscreen", is_locked as "isLocked"
                    FROM user_prefs.user_charts
                    WHERE user_id = %s
                    ORDER BY created_at ASC
                """, (user_id,))
                charts = cur.fetchall()
                return [dict(chart) for chart in charts]
    except Exception as e:
        logger.error(f"Error getting user charts: {e}")
        return []

# ========== Chart Indicators ==========

def save_chart_indicators(user_id: int, chart_id: str, indicator_ids: List[str]) -> bool:
    """Save indicators for a specific chart."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Delete existing indicators for this chart
                cur.execute("""
                    DELETE FROM user_prefs.chart_indicators 
                    WHERE user_id = %s AND chart_id = %s
                """, (user_id, chart_id))
                
                # Insert new indicators
                for indicator_id in indicator_ids:
                    cur.execute("""
                        INSERT INTO user_prefs.chart_indicators (user_id, chart_id, indicator_id)
                        VALUES (%s, %s, %s)
                    """, (user_id, chart_id, indicator_id))
                conn.commit()
                return True
    except Exception as e:
        logger.error(f"Error saving chart indicators: {e}")
        return False

def get_chart_indicators(user_id: int, chart_id: str) -> List[str]:
    """Get indicators for a specific chart."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT indicator_id
                    FROM user_prefs.chart_indicators
                    WHERE user_id = %s AND chart_id = %s
                    ORDER BY created_at ASC
                """, (user_id, chart_id))
                results = cur.fetchall()
                return [row[0] for row in results]
    except Exception as e:
        logger.error(f"Error getting chart indicators: {e}")
        return []

def get_all_chart_indicators(user_id: int) -> Dict[str, List[str]]:
    """Get all chart indicators for a user (grouped by chart_id)."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT chart_id, indicator_id
                    FROM user_prefs.chart_indicators
                    WHERE user_id = %s
                    ORDER BY chart_id, created_at ASC
                """, (user_id,))
                results = cur.fetchall()
                
                # Group by chart_id
                indicators_by_chart = {}
                for row in results:
                    chart_id, indicator_id = row
                    if chart_id not in indicators_by_chart:
                        indicators_by_chart[chart_id] = []
                    indicators_by_chart[chart_id].append(indicator_id)
                
                return indicators_by_chart
    except Exception as e:
        logger.error(f"Error getting all chart indicators: {e}")
        return {}

# ========== Floating Charts ==========

def save_floating_charts(user_id: int, charts: List[Dict]) -> bool:
    """Save user's floating charts configuration."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Delete existing floating charts for this user
                cur.execute("DELETE FROM user_prefs.floating_charts WHERE user_id = %s", (user_id,))
                
                # Insert new floating charts
                for chart in charts:
                    cur.execute("""
                        INSERT INTO user_prefs.floating_charts 
                        (user_id, symbol, position_x, position_y, width, height, is_fullscreen, is_stuck)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        user_id,
                        chart.get('symbol'),
                        chart.get('positionX'),
                        chart.get('positionY'),
                        chart.get('width'),
                        chart.get('height'),
                        chart.get('isFullscreen', False),
                        chart.get('isStuck', True)
                    ))
                conn.commit()
                return True
    except Exception as e:
        logger.error(f"Error saving floating charts: {e}")
        return False

def get_floating_charts(user_id: int) -> List[Dict]:
    """Get user's floating charts configuration."""
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT symbol, position_x as "positionX", position_y as "positionY",
                           width, height, is_fullscreen as "isFullscreen", is_stuck as "isStuck"
                    FROM user_prefs.floating_charts
                    WHERE user_id = %s
                    ORDER BY created_at ASC
                """, (user_id,))
                charts = cur.fetchall()
                return [dict(chart) for chart in charts]
    except Exception as e:
        logger.error(f"Error getting floating charts: {e}")
        return []

# ========== Trade Page Settings ==========

def save_trade_page_settings(user_id: int, symbol: str, indicators: List[str]) -> bool:
    """Save trade page settings (symbol and indicators)."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO user_prefs.trade_page_settings (user_id, symbol, indicators, updated_at)
                    VALUES (%s, %s, %s::jsonb, CURRENT_TIMESTAMP)
                    ON CONFLICT (user_id) 
                    DO UPDATE SET 
                        symbol = EXCLUDED.symbol,
                        indicators = EXCLUDED.indicators,
                        updated_at = CURRENT_TIMESTAMP
                """, (user_id, symbol, json.dumps(indicators)))
                conn.commit()
                return True
    except Exception as e:
        logger.error(f"Error saving trade page settings: {e}")
        return False

# ========== Cleared Trades ==========

def save_cleared_trades(user_id: int, account_id: str, ticket_ids: List[int], trade_type: str) -> bool:
    """Save cleared/hidden trades for a user/account."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Insert cleared trades (using ON CONFLICT to avoid duplicates)
                for ticket_id in ticket_ids:
                    cur.execute("""
                        INSERT INTO user_prefs.cleared_trades 
                        (user_id, account_id, trade_ticket, trade_type)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (user_id, account_id, trade_ticket, trade_type) DO NOTHING
                    """, (user_id, account_id, ticket_id, trade_type))
                conn.commit()
                return True
    except Exception as e:
        logger.error(f"Error saving cleared trades: {e}")
        return False

def get_cleared_trades(user_id: int, account_id: str, trade_type: str) -> List[int]:
    """Get list of cleared/hidden trade ticket IDs for a user/account."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT trade_ticket
                    FROM user_prefs.cleared_trades
                    WHERE user_id = %s AND account_id = %s AND trade_type = %s
                """, (user_id, account_id, trade_type))
                results = cur.fetchall()
                return [row[0] for row in results]
    except Exception as e:
        logger.error(f"Error getting cleared trades: {e}")
        return []

def clear_cleared_trades(user_id: int, account_id: str, trade_type: str) -> bool:
    """Clear all cleared trades for a user/account (restore all trades)."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM user_prefs.cleared_trades
                    WHERE user_id = %s AND account_id = %s AND trade_type = %s
                """, (user_id, account_id, trade_type))
                conn.commit()
                return True
    except Exception as e:
        logger.error(f"Error clearing cleared trades: {e}")
        return False

def get_trade_page_settings(user_id: int) -> Dict:
    """Get trade page settings."""
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT symbol, indicators
                    FROM user_prefs.trade_page_settings
                    WHERE user_id = %s
                """, (user_id,))
                result = cur.fetchone()
                if result:
                    return {
                        'symbol': result['symbol'],
                        'indicators': json.loads(result['indicators']) if result['indicators'] else []
                    }
                return {'symbol': 'XAUUSD', 'indicators': []}
    except Exception as e:
        logger.error(f"Error getting trade page settings: {e}")
        return {'symbol': 'XAUUSD', 'indicators': []}

