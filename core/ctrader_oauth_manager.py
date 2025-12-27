"""
cTrader OAuth Manager - Complete OAuth implementation with database integration.
Handles the complete OAuth 2.0 flow for cTrader Open API authentication.
"""
import logging
import os
import json
import requests
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, Tuple
import asyncio
import aiohttp
from urllib.parse import urlencode, urlparse, parse_qs

# Database integration
from backend.db_pool import get_db_connection


class CTraderOAuthManager:
    """
    Manages OAuth 2.0 flow for cTrader Open API.
    
    This class handles:
    - Generating OAuth authorization URLs
    - Exchanging authorization codes for tokens
    - Refreshing access tokens
    - Database storage and retrieval of tokens
    - Token validation and management
    """
    
    # cTrader OAuth endpoints (corrected)
    AUTHORIZATION_ENDPOINT = "https://id.ctrader.com/my/settings/openapi/grantingaccess/"
    TOKEN_ENDPOINT = "https://openapi.ctrader.com/apps/token"
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize OAuth manager."""
        self.logger = logger or logging.getLogger(__name__)
        
        # OAuth credentials
        # For authorization URL: use the full client ID with secret
        self.auth_client_id = os.getenv("CTRADER_CLIENT_ID") or "19545_2Yaa6scVOi9kgl94DejmeDBqNwlmCAennphWB3KBJZsjKXvGvQ"
        # For token exchange: use the full client ID with secret
        self.client_id = os.getenv("CTRADER_CLIENT_ID") or "19545_2Yaa6scVOi9kgl94DejmeDBqNwlmCAennphWB3KBJZsjKXvGvQ"
        self.client_secret = os.getenv("CTRADER_CLIENT_SECRET") or "aLL4cyhVhuV5zrlnOeVtSTpg0nh9WNYx780Zb7YuMfdAxUqD2F"
        
        # Default redirect URI (should be configured per application)
        self.redirect_uri = os.getenv("CTRADER_REDIRECT_URI", "http://localhost:3000/ctrader-callback")
        
        if not self.client_id or not self.client_secret:
            self.logger.error("cTrader OAuth credentials not found in environment variables")
            raise ValueError("CTRADER_CLIENT_ID and CTRADER_CLIENT_SECRET must be set")
        
        self.logger.info(f"Initialized OAuth manager with client_id: {self.client_id[:10]}...")
    
    def generate_authorization_url(
        self, 
        account_id: str, 
        redirect_uri: Optional[str] = None,
        scope: str = "trading",
        state: Optional[str] = None
    ) -> str:
        """
        Generate OAuth authorization URL for user to authorize the application.
        
        Args:
            account_id: cTrader account ID
            redirect_uri: Redirect URI (uses default if not provided)
            scope: OAuth scope (trading for full access, accounts for read-only)
            state: Optional state parameter
            
        Returns:
            Authorization URL
        """
        redirect_uri = redirect_uri or self.redirect_uri
        state = state or account_id
        
        params = {
            'client_id': self.auth_client_id,  # Use app ID for authorization URL
            'redirect_uri': redirect_uri,
            'scope': scope,
            'product': 'web',
            'state': state
        }
        
        query_string = urlencode(params)
        auth_url = f"{self.AUTHORIZATION_ENDPOINT}?{query_string}"
        
        self.logger.info(f"Generated authorization URL for account {account_id}")
        self.logger.debug(f"Authorization URL: {auth_url}")
        
        return auth_url
    
    async def exchange_code_for_tokens(
        self, 
        authorization_code: str, 
        account_id: str,
        redirect_uri: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Exchange authorization code for access and refresh tokens.
        
        Args:
            authorization_code: Authorization code from OAuth callback
            account_id: cTrader account ID
            redirect_uri: Redirect URI used in the authorization request
            
        Returns:
            Dictionary containing tokens and metadata
        """
        redirect_uri = redirect_uri or self.redirect_uri
        
        data = {
            'grant_type': 'authorization_code',
            'code': authorization_code,
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'redirect_uri': redirect_uri
        }
        
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json'
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.TOKEN_ENDPOINT,
                    data=data,
                    headers=headers,
                    timeout=30
                ) as response:
                    
                    # Check HTTP status first
                    if response.status != 200:
                        error_text = await response.text()
                        self.logger.error(f"[DEBUG] Token exchange HTTP {response.status} error response: {error_text}")
                        try:
                            error_data = await response.json()
                            error_code = error_data.get('errorCode') or error_data.get('error') or str(response.status)
                            error_description = error_data.get('description') or error_data.get('error_description') or error_data.get('message') or error_text or 'No description'
                        except:
                            error_code = str(response.status)
                            error_description = error_text or 'No description'
                        error_msg = f"Token exchange failed with HTTP {response.status}: {error_code} - {error_description}"
                        self.logger.error(error_msg)
                        raise Exception(error_msg)
                    
                    # Parse JSON response
                    try:
                        response_data = await response.json()
                    except Exception as json_error:
                        error_text = await response.text()
                        error_msg = f"Token exchange returned invalid JSON: {json_error}. Response: {error_text}"
                        self.logger.error(f"[DEBUG] Token exchange JSON parse error. Response text: {error_text}")
                        self.logger.error(error_msg)
                        raise Exception(error_msg)
                    
                    response_keys = list(response_data.keys())
                    self.logger.info(f"[DEBUG] Token exchange response status: {response.status}, keys: {response_keys}")
                    self.logger.info(f"[DEBUG] Token exchange full response (sanitized): {dict((k, '***' if 'token' in k.lower() else v) for k, v in response_data.items())}")
                    
                    # Check if response contains an error (even with HTTP 200, some APIs return errors in body)
                    if 'errorCode' in response_data or 'error' in response_data:
                        error_code = response_data.get('errorCode') or response_data.get('error')
                        error_description = response_data.get('description') or response_data.get('error_description') or response_data.get('message') or response_data.get('error_description') or 'No description'
                        error_msg = f"Token exchange failed with error: {error_code} - {error_description}"
                        self.logger.error(f"[DEBUG] Token exchange error response: {response_data}")
                        self.logger.error(error_msg)
                        raise Exception(error_msg)
                    
                    # Success response - process tokens
                    token_data = response_data
                    
                    # Log the raw response for debugging
                    self.logger.info(f"[DEBUG] Token exchange response keys: {response_keys}")
                    self.logger.info(f"[DEBUG] Token exchange response (sanitized): {dict((k, '***' if 'token' in k.lower() else v) for k, v in token_data.items())}")
                    
                    # Normalize token keys - handle both snake_case and camelCase
                    # Some OAuth APIs use camelCase (accessToken) instead of snake_case (access_token)
                    if 'accessToken' in token_data and 'access_token' not in token_data:
                        token_data['access_token'] = token_data.pop('accessToken')
                    if 'refreshToken' in token_data and 'refresh_token' not in token_data:
                        token_data['refresh_token'] = token_data.pop('refreshToken')
                    if 'tokenType' in token_data and 'token_type' not in token_data:
                        token_data['token_type'] = token_data.pop('tokenType')
                    if 'expiresIn' in token_data and 'expires_in' not in token_data:
                        token_data['expires_in'] = token_data.pop('expiresIn')
                    
                    # Verify we have the required tokens
                    access_token = token_data.get('access_token')
                    refresh_token = token_data.get('refresh_token')
                    
                    if not access_token:
                        error_msg = f"No access_token found in OAuth response. Available keys: {response_keys}. Response: {response_data}"
                        self.logger.error(error_msg)
                        raise Exception(error_msg)
                    if not refresh_token:
                        self.logger.warning(f"No refresh_token found in OAuth response. Available keys: {response_keys}")
                    
                    # Extract account information from token response
                    # cTrader OAuth response typically includes account info
                    account_id = token_data.get('account_id') or token_data.get('tradingAccountId') or token_data.get('accountNumber')
                    server = token_data.get('server') or token_data.get('tradingServer') or 'cTrader-Demo'
                    
                    # Add metadata
                    token_data.update({
                        'account_id': account_id,
                        'server': server,
                        'obtained_at': datetime.now().isoformat(),
                        'redirect_uri': redirect_uri
                    })
                    
                    self.logger.info(f"Successfully exchanged code for tokens for account {account_id} on server {server}")
                    self.logger.info(f"[DEBUG] Normalized token_data keys: {list(token_data.keys())}")
                    self.logger.info(f"[DEBUG] Has access_token: {bool(token_data.get('access_token'))}, Has refresh_token: {bool(token_data.get('refresh_token'))}")
                    return token_data
                        
        except Exception as e:
            error_msg = f"OAuth token exchange error: {e}"
            self.logger.error(error_msg)
            raise Exception(error_msg)
    
    async def refresh_access_token(
        self, 
        refresh_token: str,
        account_id: str
    ) -> Dict[str, Any]:
        """
        Refresh access token using refresh token.
        
        Args:
            refresh_token: Refresh token
            account_id: cTrader account ID
            
        Returns:
            Dictionary containing new tokens and metadata
        """
        data = {
            'grant_type': 'refresh_token',
            'refresh_token': refresh_token,
            'client_id': self.client_id,
            'client_secret': self.client_secret
        }
        
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json'
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.TOKEN_ENDPOINT,
                    data=data,
                    headers=headers,
                    timeout=30
                ) as response:
                    
                    if response.status == 200:
                        token_data = await response.json()
                        
                        # Add metadata
                        token_data.update({
                            'account_id': account_id,
                            'refreshed_at': datetime.now().isoformat()
                        })
                        
                        self.logger.info(f"Successfully refreshed access token for account {account_id}")
                        return token_data
                    else:
                        error_text = await response.text()
                        error_msg = f"Token refresh failed: {response.status} - {error_text}"
                        self.logger.error(error_msg)
                        raise Exception(error_msg)
                        
        except Exception as e:
            error_msg = f"Token refresh error: {e}"
            self.logger.error(error_msg)
            raise Exception(error_msg)
    
    async def store_tokens_in_database(
        self, 
        account_id: str, 
        token_data: Dict[str, Any],
        db_connection: Optional[Any] = None
    ) -> bool:
        """
        Store OAuth tokens in database.
        
        Args:
            account_id: cTrader account ID
            token_data: Token data from OAuth exchange/refresh
            db_connection: Optional database connection (creates new if not provided)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if db_connection is not None:
                # Use provided connection
                return await self._store_tokens_with_connection(db_connection, account_id, token_data)
            else:
                # Create new connection using context manager
                from backend.db_pool import get_db_connection
                with get_db_connection() as conn:
                    return await self._store_tokens_with_connection(conn, account_id, token_data)
                    
        except Exception as e:
            error_msg = f"Failed to store OAuth tokens for account {account_id}: {e}"
            self.logger.error(error_msg)
            return False
    
    async def _store_tokens_with_connection(self, conn, account_id: str, token_data: Dict[str, Any]) -> bool:
        """Store tokens with provided connection (helper method)."""
        with conn.cursor() as cur:
            # Calculate token expiration
            expires_in = token_data.get('expires_in', 3600)
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

            # Upsert account with OAuth data
            sql = """
            INSERT INTO trade_control.accounts (
                id, name, broker_type, ctrader_account_id, ctrader_server,
                ctrader_access_token, ctrader_refresh_token, ctrader_token_expires_at,
                ctrader_oauth_code, ctrader_oauth_redirect_uri, trading_enabled, manual_pause, updated_at
            ) VALUES (
                %s, %s, 'ctrader', %s, %s,
                %s, %s, %s,
                %s, %s, false, false, now()
            )
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                broker_type = EXCLUDED.broker_type,
                ctrader_account_id = COALESCE(EXCLUDED.ctrader_account_id, trade_control.accounts.ctrader_account_id),
                ctrader_server = COALESCE(EXCLUDED.ctrader_server, trade_control.accounts.ctrader_server),
                ctrader_access_token = EXCLUDED.ctrader_access_token,
                ctrader_refresh_token = EXCLUDED.ctrader_refresh_token,
                ctrader_token_expires_at = EXCLUDED.ctrader_token_expires_at,
                ctrader_oauth_code = EXCLUDED.ctrader_oauth_code,
                ctrader_oauth_redirect_uri = EXCLUDED.ctrader_oauth_redirect_uri,
                updated_at = now()
            """

            params = (
                account_id,
                f"cTrader {token_data.get('account_id', account_id)}",
                token_data.get('account_id', account_id),
                token_data.get('server', 'cTrader-Demo'),
                token_data.get('access_token'),
                token_data.get('refresh_token'),
                expires_at,
                token_data.get('oauth_code'),
                token_data.get('redirect_uri'),
            )

            self.logger.info(f"[DEBUG] Upsert SQL: {sql}")
            self.logger.info(f"[DEBUG] Upsert params: {params}")
            cur.execute(sql, params)
            conn.commit()

            # Immediately select the row to verify tokens
            cur.execute("""
                SELECT ctrader_access_token, ctrader_refresh_token, ctrader_token_expires_at
                FROM trade_control.accounts WHERE id = %s
            """, (account_id,))
            row = cur.fetchone()
            self.logger.info(f"[DEBUG] Post-upsert SELECT for {account_id}: {row}")

            self.logger.info(f"Successfully upserted OAuth tokens for account {account_id}")
            return True
    
    async def get_tokens_from_database(
        self, 
        account_id: str,
        db_connection: Optional[Any] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve OAuth tokens from database.
        
        Args:
            account_id: cTrader account ID
            db_connection: Optional database connection
            
        Returns:
            Dictionary containing tokens or None if not found
        """
        try:
            if db_connection is not None:
                # Use provided connection
                with db_connection.cursor() as cur:
                    return self._execute_token_query(cur, account_id)
            else:
                # Create new connection using context manager
                from backend.db_pool import get_db_connection
                with get_db_connection() as conn:
                    with conn.cursor() as cur:
                        return self._execute_token_query(cur, account_id)
                    
        except Exception as e:
            error_msg = f"Failed to retrieve OAuth tokens for account {account_id}: {e}"
            self.logger.error(error_msg)
            return None
    
    def _execute_token_query(self, cur, account_id: str) -> Optional[Dict[str, Any]]:
        """Execute the token query (helper method)."""
        sql = """
        SELECT 
            ctrader_access_token,
            ctrader_refresh_token,
            ctrader_token_expires_at,
            ctrader_oauth_code,
            ctrader_oauth_redirect_uri,
            ctrader_client_id,
            ctrader_client_secret
        FROM trade_control.accounts 
        WHERE id = %s
        """
        
        cur.execute(sql, (account_id,))
        row = cur.fetchone()
        
        if row:
            return {
                'access_token': row[0],
                'refresh_token': row[1],
                'token_expires_at': row[2],
                'oauth_code': row[3],
                'redirect_uri': row[4],
                'client_id': row[5],
                'client_secret': row[6]
            }
        else:
            self.logger.warning(f"No OAuth tokens found for account {account_id}")
            return None
    
    def is_token_expired(
        self, 
        token_expires_at: Optional[datetime],
        buffer_minutes: int = 5
    ) -> bool:
        """
        Check if access token is expired or will expire soon.
        
        Args:
            token_expires_at: Token expiration datetime
            buffer_minutes: Buffer time in minutes before actual expiration
            
        Returns:
            True if token is expired or will expire soon
        """
        if not token_expires_at:
            return True
        
        # Ensure both datetimes are timezone-aware for comparison
        buffer_time = timedelta(minutes=buffer_minutes)
        
        # Make token_expires_at timezone-aware if it's naive
        if token_expires_at.tzinfo is None:
            token_expires_at = token_expires_at.replace(tzinfo=timezone.utc)
        
        expiry_with_buffer = token_expires_at - buffer_time
        
        # Use timezone-aware datetime for comparison
        current_time = datetime.now(timezone.utc)
        return current_time >= expiry_with_buffer
    
    async def ensure_valid_access_token(
        self, 
        account_id: str,
        db_connection: Optional[Any] = None
    ) -> Optional[str]:
        """
        Ensure we have a valid access token, refreshing if necessary.
        
        Args:
            account_id: cTrader account ID
            db_connection: Optional database connection
            
        Returns:
            Valid access token or None if refresh fails
        """
        try:
            if db_connection is not None:
                # Use provided connection
                return await self._ensure_token_with_connection(db_connection, account_id)
            else:
                # Create new connection using context manager
                from backend.db_pool import get_db_connection
                with get_db_connection() as conn:
                    return await self._ensure_token_with_connection(conn, account_id)
                    
        except Exception as e:
            error_msg = f"Error ensuring valid access token for account {account_id}: {e}"
            self.logger.error(error_msg)
            return None
    
    async def _ensure_token_with_connection(self, conn, account_id: str) -> Optional[str]:
        """Ensure valid token with provided connection (helper method)."""
        # Get current tokens from database
        with conn.cursor() as cur:
            token_data = self._execute_token_query(cur, account_id)
        
        if not token_data or not token_data.get('access_token'):
            self.logger.warning(f"No access token found for account {account_id}")
            return None
        
        # Check if token is expired
        token_expires_at = token_data.get('token_expires_at')
        if token_expires_at and self.is_token_expired(token_expires_at):
            self.logger.info(f"Access token expired for account {account_id}, refreshing...")
            
            # Refresh token
            refresh_token = token_data.get('refresh_token')
            if not refresh_token:
                self.logger.error(f"No refresh token available for account {account_id}")
                return None
            
            try:
                new_token_data = await self.refresh_access_token(refresh_token, account_id)
                
                # Store new tokens in database
                new_token_data['oauth_code'] = token_data.get('oauth_code')
                new_token_data['redirect_uri'] = token_data.get('redirect_uri')
                
                if await self._store_tokens_with_connection(conn, account_id, new_token_data):
                    return new_token_data.get('access_token')
                else:
                    self.logger.error(f"Failed to store refreshed tokens for account {account_id}")
                    return None
                    
            except Exception as e:
                self.logger.error(f"Failed to refresh token for account {account_id}: {e}")
                return None
        else:
            # Token is still valid
            return token_data.get('access_token')
    
    def parse_authorization_response(self, callback_url: str) -> Dict[str, str]:
        """
        Parse OAuth callback URL to extract authorization code and state.
        
        Args:
            callback_url: Full callback URL with parameters
            
        Returns:
            Dictionary containing 'code', 'state', and 'error' (if any)
        """
        try:
            parsed_url = urlparse(callback_url)
            query_params = parse_qs(parsed_url.query)
            
            result = {
                'code': query_params.get('code', [None])[0],
                'state': query_params.get('state', [None])[0],
                'error': query_params.get('error', [None])[0],
                'error_description': query_params.get('error_description', [None])[0]
            }
            
            self.logger.info(f"Parsed authorization response: {result}")
            return result
            
        except Exception as e:
            error_msg = f"Failed to parse authorization response: {e}"
            self.logger.error(error_msg)
            return {
                'code': None,
                'state': None,
                'error': str(e),
                'error_description': 'Failed to parse callback URL'
            }
    
    async def complete_oauth_flow(
        self, 
        callback_url: str,
        db_connection: Optional[Any] = None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Complete the OAuth flow from callback URL to stored tokens.
        
        Args:
            callback_url: Full callback URL from cTrader
            db_connection: Optional database connection
            
        Returns:
            Tuple of (success, message, token_data)
        """
        try:
            # Parse callback URL
            parsed_response = self.parse_authorization_response(callback_url)
            
            if parsed_response.get('error'):
                return False, f"OAuth error: {parsed_response['error']} - {parsed_response.get('error_description', 'No description')}", None
            
            authorization_code = parsed_response.get('code')
            account_id = parsed_response.get('state')
            
            if not authorization_code or not account_id:
                return False, "Missing authorization code or account ID in callback", None
            
            # Extract redirect_uri from callback URL (base URL without query params)
            # This MUST match the redirect_uri used in the authorization URL
            parsed_callback_url = urlparse(callback_url)
            redirect_uri = f"{parsed_callback_url.scheme}://{parsed_callback_url.netloc}{parsed_callback_url.path}"
            
            self.logger.info(f"[DEBUG] Extracted redirect_uri from callback URL: {redirect_uri}")
            
            # Exchange code for tokens with the matching redirect_uri
            token_data = await self.exchange_code_for_tokens(authorization_code, account_id, redirect_uri)
            
            # Store tokens in database
            token_data['oauth_code'] = authorization_code
            
            # Ensure we have account info - use the state parameter (account_id) if not in response
            if not token_data.get('account_id'):
                token_data['account_id'] = account_id
            if not token_data.get('server'):
                token_data['server'] = 'cTrader-Demo'  # Default server
            
            if db_connection is not None:
                # Use provided connection
                success = await self._store_tokens_with_connection(db_connection, account_id, token_data)
            else:
                # Create new connection using context manager
                from backend.db_pool import get_db_connection
                with get_db_connection() as conn:
                    success = await self._store_tokens_with_connection(conn, account_id, token_data)
            
            if success:
                return True, f"Successfully completed OAuth flow for account {account_id}", token_data
            else:
                return False, "Failed to store OAuth tokens in database", None
                
        except Exception as e:
            error_msg = f"Failed to complete OAuth flow: {e}"
            self.logger.error(error_msg)
            return False, error_msg, None


# Convenience functions for synchronous usage
def get_oauth_manager(logger: Optional[logging.Logger] = None) -> CTraderOAuthManager:
    """Get OAuth manager instance."""
    return CTraderOAuthManager(logger)


async def handle_oauth_callback(callback_url: str, logger: Optional[logging.Logger] = None) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Handle OAuth callback synchronously."""
    manager = get_oauth_manager(logger)
    return await manager.complete_oauth_flow(callback_url)


if __name__ == "__main__":
    # Test OAuth manager
    import asyncio
    
    async def test_oauth():
        logger = logging.getLogger("test")
        logger.setLevel(logging.INFO)
        
        manager = CTraderOAuthManager(logger)
        
        # Test authorization URL generation
        auth_url = manager.generate_authorization_url("9726908")
        print(f"Authorization URL: {auth_url}")
        
        # Note: In real usage, user would visit the URL and authorize the app
        # Then the callback URL would be passed to complete_oauth_flow()
    
    asyncio.run(test_oauth())