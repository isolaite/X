"""
Database-based authentication for Manipulai API.
Supports email verification and two-factor authentication (2FA).
"""
import psycopg2
from psycopg2.extras import RealDictCursor
import os
from dotenv import load_dotenv
import bcrypt
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Tuple
import logging

load_dotenv()

logger = logging.getLogger(__name__)

# Optional import for 2FA - make it graceful if not available
try:
    import pyotp
    PYOTP_AVAILABLE = True
except ImportError:
    PYOTP_AVAILABLE = False
    logger.warning("pyotp not available - 2FA features will be disabled")

# Try to use connection pool, fall back to direct connection
try:
    from backend.db_pool import get_db_connection as get_pooled_connection
    USE_POOL = True
except ImportError:
    USE_POOL = False


def get_db_connection():
    """Get database connection (uses pool if available)."""
    if USE_POOL:
        return get_pooled_connection()
    
    # Fall back to direct connection
    db_password = os.getenv("DB_PASSWORD") or os.getenv("DB_PASS", "")
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME", "manipulai"),
        user=os.getenv("DB_USER", "postgres"),
        password=db_password,
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432"))
    )


def verify_password(username: str, password: str) -> bool:
    """
    Verify user credentials against database.
    
    Args:
        username: Username to verify
        password: Plain text password to verify
        
    Returns:
        True if credentials are valid, False otherwise
    """
    try:
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        "SELECT id, username, password_hash, is_active FROM trade_control.users WHERE username = %s",
                        (username,)
                    )
                    user = cur.fetchone()
                    
                    if not user:
                        logger.warning(f"User not found: {username}")
                        return False
                    
                    if not user['is_active']:
                        logger.warning(f"User is inactive: {username}")
                        return False
                    
                    # Verify password using bcrypt
                    password_hash = user['password_hash']
                    if password_hash.startswith('$2b$') or password_hash.startswith('$2a$'):
                        # bcrypt hash
                        return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
                    else:
                        # Legacy plain text (for migration)
                        logger.warning(f"Plain text password detected for user: {username}. Please update to bcrypt.")
                        return password == password_hash
        else:
            conn = get_db_connection()
            try:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        "SELECT id, username, password_hash, is_active FROM trade_control.users WHERE username = %s",
                        (username,)
                    )
                    user = cur.fetchone()
                    
                    if not user:
                        logger.warning(f"User not found: {username}")
                        return False
                    
                    if not user['is_active']:
                        logger.warning(f"User is inactive: {username}")
                        return False
                    
                    # Verify password using bcrypt
                    password_hash = user['password_hash']
                    if password_hash.startswith('$2b$') or password_hash.startswith('$2a$'):
                        # bcrypt hash
                        return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
                    else:
                        # Legacy plain text (for migration)
                        logger.warning(f"Plain text password detected for user: {username}. Please update to bcrypt.")
                        return password == password_hash
            finally:
                conn.close()
                
    except psycopg2.OperationalError as e:
        # Database connection error - this is expected if DB is not configured
        # Let it fall through to env var authentication
        logger.debug(f"Database connection error (will fall back to env vars): {e}")
        return False
    except psycopg2.Error as e:
        logger.error(f"Database error during authentication: {e}")
        return False
    except Exception as e:
        logger.error(f"Error during authentication: {e}")
        return False


def get_user_info(username: str) -> Optional[dict]:
    """Get user information from database."""
    try:
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        """SELECT id, username, email, is_admin, is_active, 
                                  email_verified, two_factor_enabled, two_factor_secret
                           FROM trade_control.users WHERE username = %s""",
                        (username,)
                    )
                    user = cur.fetchone()
                    return dict(user) if user else None
        else:
            conn = get_db_connection()
            try:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        """SELECT id, username, email, is_admin, is_active, 
                                  email_verified, two_factor_enabled, two_factor_secret
                           FROM trade_control.users WHERE username = %s""",
                        (username,)
                    )
                    user = cur.fetchone()
                    return dict(user) if user else None
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Error getting user info: {e}")
        return None


def create_user(username: str, password: str, email: Optional[str] = None, is_admin: bool = False) -> Tuple[bool, Optional[str]]:
    """
    Create a new user in the database with email verification.
    
    Args:
        username: Username
        password: Plain text password (will be hashed)
        email: Email address (required for non-admin users)
        is_admin: Whether user is admin (admin users skip email verification)
        
    Returns:
        Tuple of (success: bool, verification_token: Optional[str])
        Returns token for email verification (None for admin users)
    """
    try:
        # Hash password
        password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # Generate email verification token (skip for admin)
        verification_token = None
        verification_expires = None
        email_verified = is_admin  # Admin accounts are auto-verified
        
        if not is_admin and email:
            verification_token = secrets.token_urlsafe(32)
            verification_expires = datetime.utcnow() + timedelta(days=7)  # 7 days to verify
        
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """INSERT INTO trade_control.users 
                           (username, password_hash, email, is_admin, is_active, 
                            email_verified, email_verification_token, email_verification_expires_at)
                           VALUES (%s, %s, %s, %s, true, %s, %s, %s)
                           ON CONFLICT (username) DO NOTHING""",
                        (username, password_hash, email, is_admin, email_verified, 
                         verification_token, verification_expires)
                    )
                    return (cur.rowcount > 0, verification_token)
        else:
            conn = get_db_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """INSERT INTO trade_control.users 
                           (username, password_hash, email, is_admin, is_active, 
                            email_verified, email_verification_token, email_verification_expires_at)
                           VALUES (%s, %s, %s, %s, true, %s, %s, %s)
                           ON CONFLICT (username) DO NOTHING""",
                        (username, password_hash, email, is_admin, email_verified, 
                         verification_token, verification_expires)
                    )
                    conn.commit()
                    return (cur.rowcount > 0, verification_token)
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Error creating user: {e}")
        return (False, None)


def update_user_password(username: str, new_password: str) -> bool:
    """Update user password."""
    try:
        password_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE trade_control.users SET password_hash = %s, updated_at = now() WHERE username = %s",
                        (password_hash, username)
                    )
                    return cur.rowcount > 0
        else:
            conn = get_db_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE trade_control.users SET password_hash = %s, updated_at = now() WHERE username = %s",
                        (password_hash, username)
                    )
                    conn.commit()
                    return cur.rowcount > 0
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Error updating password: {e}")
        return False


def verify_email_token(token: str) -> Tuple[bool, Optional[str]]:
    """
    Verify email verification token.
    
    Returns:
        Tuple of (success: bool, username: Optional[str])
    """
    try:
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        """SELECT username FROM trade_control.users 
                           WHERE email_verification_token = %s 
                           AND email_verification_expires_at > now()
                           AND email_verified = false""",
                        (token,)
                    )
                    user = cur.fetchone()
                    if user:
                        # Mark email as verified
                        cur.execute(
                            """UPDATE trade_control.users 
                               SET email_verified = true, 
                                   email_verification_token = NULL,
                                   email_verification_expires_at = NULL,
                                   updated_at = now()
                               WHERE username = %s""",
                            (user['username'],)
                        )
                        return (True, user['username'])
                    return (False, None)
        else:
            conn = get_db_connection()
            try:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        """SELECT username FROM trade_control.users 
                           WHERE email_verification_token = %s 
                           AND email_verification_expires_at > now()
                           AND email_verified = false""",
                        (token,)
                    )
                    user = cur.fetchone()
                    if user:
                        cur.execute(
                            """UPDATE trade_control.users 
                               SET email_verified = true, 
                                   email_verification_token = NULL,
                                   email_verification_expires_at = NULL,
                                   updated_at = now()
                               WHERE username = %s""",
                            (user['username'],)
                        )
                        conn.commit()
                        return (True, user['username'])
                    return (False, None)
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Error verifying email token: {e}")
        return (False, None)


def generate_2fa_secret(username: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Generate 2FA secret for a user.
    
    Returns:
        Tuple of (success: bool, secret: Optional[str], qr_code_url: Optional[str])
    """
    if not PYOTP_AVAILABLE:
        logger.error("pyotp not available - cannot generate 2FA secret")
        return (False, None, None)
    try:
        secret = pyotp.random_base32()
        totp = pyotp.TOTP(secret)
        provisioning_uri = totp.provisioning_uri(
            name=username,
            issuer_name="XADXAI"
        )
        
        # Store secret (but don't enable 2FA yet - user needs to verify first)
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE trade_control.users SET two_factor_secret = %s WHERE username = %s",
                        (secret, username)
                    )
                    return (True, secret, provisioning_uri)
        else:
            conn = get_db_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE trade_control.users SET two_factor_secret = %s WHERE username = %s",
                        (secret, username)
                    )
                    conn.commit()
                    return (True, secret, provisioning_uri)
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Error generating 2FA secret: {e}")
        return (False, None, None)


def verify_2fa_code(username: str, code: str) -> bool:
    """Verify 2FA code for a user."""
    if not PYOTP_AVAILABLE:
        logger.error("pyotp not available - cannot verify 2FA code")
        return False
    try:
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        "SELECT two_factor_secret FROM trade_control.users WHERE username = %s",
                        (username,)
                    )
                    user = cur.fetchone()
                    if not user or not user['two_factor_secret']:
                        return False
                    
                    totp = pyotp.TOTP(user['two_factor_secret'])
                    return totp.verify(code, valid_window=1)  # Allow 1 time step window
        else:
            conn = get_db_connection()
            try:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        "SELECT two_factor_secret FROM trade_control.users WHERE username = %s",
                        (username,)
                    )
                    user = cur.fetchone()
                    if not user or not user['two_factor_secret']:
                        return False
                    
                    totp = pyotp.TOTP(user['two_factor_secret'])
                    return totp.verify(code, valid_window=1)
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Error verifying 2FA code: {e}")
        return False


def enable_2fa(username: str) -> bool:
    """Enable 2FA for a user (after they've verified with a code)."""
    try:
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """UPDATE trade_control.users 
                           SET two_factor_enabled = true, updated_at = now()
                           WHERE username = %s AND two_factor_secret IS NOT NULL""",
                        (username,)
                    )
                    return cur.rowcount > 0
        else:
            conn = get_db_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """UPDATE trade_control.users 
                           SET two_factor_enabled = true, updated_at = now()
                           WHERE username = %s AND two_factor_secret IS NOT NULL""",
                        (username,)
                    )
                    conn.commit()
                    return cur.rowcount > 0
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Error enabling 2FA: {e}")
        return False


def disable_2fa(username: str) -> bool:
    """Disable 2FA for a user."""
    try:
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """UPDATE trade_control.users 
                           SET two_factor_enabled = false, 
                               two_factor_secret = NULL,
                               updated_at = now()
                           WHERE username = %s""",
                        (username,)
                    )
                    return cur.rowcount > 0
        else:
            conn = get_db_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """UPDATE trade_control.users 
                           SET two_factor_enabled = false, 
                               two_factor_secret = NULL,
                               updated_at = now()
                           WHERE username = %s""",
                        (username,)
                    )
                    conn.commit()
                    return cur.rowcount > 0
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Error disabling 2FA: {e}")
        return False


def get_user_id(username: str) -> Optional[int]:
    """Get user ID by username."""
    try:
        if USE_POOL:
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT id FROM trade_control.users WHERE username = %s", (username,))
                    result = cur.fetchone()
                    return result[0] if result else None
        else:
            conn = get_db_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT id FROM trade_control.users WHERE username = %s", (username,))
                    result = cur.fetchone()
                    return result[0] if result else None
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Error getting user ID: {e}")
        return None

