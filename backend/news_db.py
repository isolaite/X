"""
News Database Storage
Stores and retrieves news articles with user-specific AI summaries.
Optimized for 100,000+ users with caching per trading pair combination.
"""
import logging
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from backend.db_pool import get_db_connection
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)

def store_news_article(article_url: str, title: str, source: str, published_at: str,
                       snippet: str, image_url: str, full_text: str, trading_pairs: List[str],
                       user_id: Optional[int] = None, is_personal: bool = False) -> Optional[int]:
    """
    Store a news article in the database. Returns article_id if successful.
    Full articles are SHARED across all users (stored in news_articles.full_text).
    Only AI summaries are user-specific (stored in user_news_cache).
    
    If user_id is provided and is_personal is True, the article is stored as personal
    (only visible to that user, with priority over shared articles).
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Insert or update article
                # Full text is shared across all users - preserve existing full_text if new one is empty
                # If user_id is provided and is_personal is True, store as personal article
                cur.execute("""
                    INSERT INTO trade_control.news_articles 
                    (article_url, title, source, published_at, snippet, image_url, full_text, trading_pairs, user_id, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (article_url) 
                    DO UPDATE SET 
                        title = EXCLUDED.title,
                        snippet = EXCLUDED.snippet,
                        full_text = CASE 
                            WHEN EXCLUDED.full_text IS NOT NULL AND LENGTH(EXCLUDED.full_text) > 0 
                            THEN EXCLUDED.full_text 
                            ELSE trade_control.news_articles.full_text 
                        END,
                        user_id = COALESCE(EXCLUDED.user_id, trade_control.news_articles.user_id),
                        updated_at = CURRENT_TIMESTAMP
                    RETURNING id
                """, (article_url, title, source, published_at, snippet, image_url, full_text, trading_pairs, user_id if is_personal else None))
                
                result = cur.fetchone()
                return result[0] if result else None
    except Exception as e:
        logger.error(f"Error storing news article: {e}")
        return None


def store_user_news_summary(user_id: int, article_id: int, ai_summary: str, trading_pairs: List[str]) -> bool:
    """
    Store user-specific AI summary for a news article.
    Each user gets their own summary based on their trading pairs.
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO trade_control.user_news_cache 
                    (user_id, article_id, ai_summary, trading_pairs, created_at)
                    VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (user_id, article_id)
                    DO UPDATE SET 
                        ai_summary = EXCLUDED.ai_summary,
                        trading_pairs = EXCLUDED.trading_pairs,
                        created_at = CURRENT_TIMESTAMP
                """, (user_id, article_id, ai_summary, trading_pairs))
                return True
    except Exception as e:
        logger.error(f"Error storing user news summary: {e}")
        return False


def get_user_news(user_id: int, trading_pairs: List[str], limit: int = 12) -> List[Dict]:
    """
    Get news articles for a user based on their trading pairs.
    Returns cached articles with user-specific AI summaries.
    Full articles are shared across all users (stored in news_articles.full_text).
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Get articles that match user's trading pairs, with user's AI summaries
                # Full text is shared (from news_articles table)
                # Log the query parameters
                logger.debug(f"Querying news for user {user_id} with pairs: {trading_pairs}, limit: {limit}")
                
                cur.execute("""
                    SELECT 
                        a.id,
                        a.article_url as url,
                        a.title,
                        a.source,
                        a.published_at,
                        a.snippet,
                        a.image_url as image,
                        COALESCE(unc.ai_summary, '') as ai_summary,
                        a.full_text,
                        a.trading_pairs
                    FROM trade_control.news_articles a
                    LEFT JOIN trade_control.user_news_cache unc 
                        ON a.id = unc.article_id AND unc.user_id = %s
                    WHERE a.trading_pairs && %s::text[]  -- Overlap with user's pairs
                    ORDER BY a.published_at DESC, a.created_at DESC
                    LIMIT %s
                """, (user_id, trading_pairs, limit))
                
                articles = cur.fetchall()
                logger.debug(f"Found {len(articles)} articles in database for user {user_id}")
                
                # Convert to list of dicts
                result = [dict(article) for article in articles]
                logger.debug(f"Converted to {len(result)} article dicts")
                return result
    except Exception as e:
        logger.error(f"Error getting user news: {e}")
        return []


def get_cached_news_for_pairs(trading_pairs: List[str], limit: int = 12) -> List[Dict]:
    """
    Get cached news articles for a trading pair combination.
    Used for sharing news between users with same pairs.
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT 
                        id,
                        article_url as url,
                        title,
                        source,
                        published_at,
                        snippet,
                        image_url as image,
                        full_text,
                        trading_pairs
                    FROM trade_control.news_articles
                    WHERE trading_pairs && %s::text[]
                    ORDER BY published_at DESC, created_at DESC
                    LIMIT %s
                """, (trading_pairs, limit))
                
                articles = cur.fetchall()
                return [dict(article) for article in articles]
    except Exception as e:
        logger.error(f"Error getting cached news: {e}")
        return []


def log_news_fetch(user_id: Optional[int], trading_pairs: List[str], 
                   articles_fetched: int, ai_summaries_generated: int, 
                   success: bool = True, error_message: Optional[str] = None):
    """
    Log news fetch operation for analytics and rate limiting.
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO trade_control.news_fetch_log
                    (user_id, trading_pairs, articles_fetched, ai_summaries_generated, success, error_message)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (user_id, trading_pairs, articles_fetched, ai_summaries_generated, success, error_message))
    except Exception as e:
        logger.error(f"Error logging news fetch: {e}")


def check_rate_limit(user_id: int, max_fetches_per_hour: int = 10) -> bool:
    """
    Check if user has exceeded rate limit for news fetching.
    Returns True if within limit, False if exceeded.
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT COUNT(*) as fetch_count
                    FROM trade_control.news_fetch_log
                    WHERE user_id = %s 
                    AND fetch_time > NOW() - INTERVAL '1 hour'
                    AND success = TRUE
                """, (user_id,))
                
                result = cur.fetchone()
                fetch_count = result[0] if result else 0
                return fetch_count < max_fetches_per_hour
    except Exception as e:
        logger.error(f"Error checking rate limit: {e}")
        return True  # Allow on error

