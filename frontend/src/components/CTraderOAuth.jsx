import React, { useState, useEffect } from 'react';
import { api } from '../api';

const CTraderOAuth = ({ accountId, onOAuthSuccess, onOAuthError }) => {
  const [oauthStatus, setOauthStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  // Check OAuth status on component mount and when accountId changes
  useEffect(() => {
    if (accountId && typeof accountId === 'string' && accountId.trim()) {
      checkOAuthStatus();
    } else {
      setError('Please provide a valid account ID');
    }
  }, [accountId]);

  const checkOAuthStatus = async () => {
    try {
      setLoading(true);
      setError(null);
      
      if (!accountId || typeof accountId !== 'string' || !accountId.trim()) {
        throw new Error('Invalid account ID provided');
      }
      
      const status = await api.getOAuthStatus(accountId.trim());
      setOauthStatus(status);
    } catch (err) {
      console.error('Error checking OAuth status:', err);
      // Handle 404 errors gracefully - account might not exist yet
      if (err.message.includes('404') || err.message.includes('Not Found')) {
        setOauthStatus({ connected: false, account_id: accountId, error: null });
      } else {
        setError(`Failed to check OAuth status: ${err.message}`);
      }
    } finally {
      setLoading(false);
    }
  };

  const startOAuthFlow = async () => {
    try {
      setLoading(true);
      setError(null);
      setSuccess(null);

      if (!accountId || typeof accountId !== 'string' || !accountId.trim()) {
        throw new Error('Please provide a valid account ID first');
      }

      // Generate redirect URI
      const redirectUri = `${window.location.origin}/ctrader-callback`;
      
      // Get authorization URL
      const response = await api.getOAuthAuthorizationUrl(accountId.trim(), redirectUri);
      
      if (response.authorization_url) {
        // Store account ID in sessionStorage for callback
        sessionStorage.setItem('oauth_account_id', accountId.trim());
        sessionStorage.setItem('oauth_redirect_uri', redirectUri);
        
        // Redirect to cTrader OAuth
        window.location.href = response.authorization_url;
      } else {
        throw new Error('No authorization URL received');
      }
    } catch (err) {
      console.error('Error starting OAuth flow:', err);
      setError(`Failed to start OAuth: ${err.message}`);
      onOAuthError?.(err);
    } finally {
      setLoading(false);
    }
  };

  const refreshToken = async () => {
    try {
      setLoading(true);
      setError(null);
      setSuccess(null);

      if (!accountId || typeof accountId !== 'string' || !accountId.trim()) {
        throw new Error('Invalid account ID');
      }

      await api.refreshOAuthToken(accountId.trim());
      setSuccess('Token refreshed successfully');
      
      // Refresh status
      await checkOAuthStatus();
    } catch (err) {
      console.error('Error refreshing token:', err);
      setError(`Failed to refresh token: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const disconnectOAuth = async () => {
    if (!window.confirm('Are you sure you want to disconnect your cTrader OAuth connection? You will need to re-authorize to use cTrader features.')) {
      return;
    }

    try {
      setLoading(true);
      setError(null);
      setSuccess(null);

      if (!accountId || typeof accountId !== 'string' || !accountId.trim()) {
        throw new Error('Invalid account ID');
      }

      await api.disconnectOAuth(accountId.trim());
      setSuccess('OAuth disconnected successfully');
      
      // Refresh status
      await checkOAuthStatus();
      onOAuthSuccess?.();
    } catch (err) {
      console.error('Error disconnecting OAuth:', err);
      setError(`Failed to disconnect OAuth: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const formatTokenExpiry = (timestamp) => {
    if (!timestamp) return 'Unknown';
    try {
      return new Date(timestamp).toLocaleString();
    } catch {
      return 'Invalid date';
    }
  };

  if (!accountId) {
    return <div>Please select an account first</div>;
  }

  return (
    <div className="ctrader-oauth-container" style={{ padding: '20px', border: '1px solid #ddd', borderRadius: '8px', margin: '10px 0' }}>
      <h3>cTrader OAuth Connection</h3>
      
      {error && (
        <div style={{ 
          backgroundColor: '#f8d7da', 
          color: '#721c24', 
          padding: '10px', 
          borderRadius: '4px', 
          marginBottom: '15px' 
        }}>
          {error}
        </div>
      )}
      
      {success && (
        <div style={{ 
          backgroundColor: '#d4edda', 
          color: '#155724', 
          padding: '10px', 
          borderRadius: '4px', 
          marginBottom: '15px' 
        }}>
          {success}
        </div>
      )}

      {loading && (
        <div style={{ marginBottom: '15px' }}>
          <span>Loading...</span>
        </div>
      )}

      {oauthStatus && (
        <div style={{ marginBottom: '20px' }}>
          <h4>Current Status:</h4>
          <div style={{ backgroundColor: '#f8f9fa', padding: '15px', borderRadius: '4px' }}>
            <p><strong>Status:</strong> {oauthStatus.connected ? '✅ Connected' : '❌ Not Connected'}</p>
            <p><strong>Account ID:</strong> {oauthStatus.account_id || 'Not set'}</p>
            <p><strong>Token Expires:</strong> {formatTokenExpiry(oauthStatus.expires_at)}</p>
            {oauthStatus.last_refresh && (
              <p><strong>Last Refresh:</strong> {formatTokenExpiry(oauthStatus.last_refresh)}</p>
            )}
            {oauthStatus.error && (
              <p><strong>Error:</strong> <span style={{ color: 'red' }}>{oauthStatus.error}</span></p>
            )}
          </div>
        </div>
      )}

      <div className="oauth-actions">
        {!oauthStatus?.connected ? (
          <button 
            onClick={startOAuthFlow} 
            disabled={loading}
            style={{
              backgroundColor: '#007bff',
              color: 'white',
              border: 'none',
              padding: '10px 20px',
              borderRadius: '4px',
              cursor: loading ? 'not-allowed' : 'pointer',
              fontSize: '14px'
            }}
          >
            {loading ? 'Connecting...' : 'Connect cTrader Account'}
          </button>
        ) : (
          <div>
            <button 
              onClick={refreshToken} 
              disabled={loading}
              style={{
                backgroundColor: '#28a745',
                color: 'white',
                border: 'none',
                padding: '8px 16px',
                borderRadius: '4px',
                cursor: loading ? 'not-allowed' : 'pointer',
                fontSize: '14px',
                marginRight: '10px'
              }}
            >
              {loading ? 'Refreshing...' : 'Refresh Token'}
            </button>
            
            <button 
              onClick={disconnectOAuth} 
              disabled={loading}
              style={{
                backgroundColor: '#dc3545',
                color: 'white',
                border: 'none',
                padding: '8px 16px',
                borderRadius: '4px',
                cursor: loading ? 'not-allowed' : 'pointer',
                fontSize: '14px'
              }}
            >
              {loading ? 'Disconnecting...' : 'Disconnect'}
            </button>
          </div>
        )}
        
        <button 
          onClick={checkOAuthStatus} 
          disabled={loading}
          style={{
            backgroundColor: '#6c757d',
            color: 'white',
            border: 'none',
            padding: '8px 16px',
            borderRadius: '4px',
            cursor: loading ? 'not-allowed' : 'pointer',
            fontSize: '14px',
            marginLeft: '10px'
          }}
        >
          Refresh Status
        </button>
      </div>

      <div style={{ marginTop: '15px', fontSize: '12px', color: '#6c757d' }}>
        <p><strong>About cTrader OAuth:</strong></p>
        <ul style={{ marginLeft: '20px' }}>
          <li>Connect via OAuth for always-on trading without desktop app</li>
          <li>Tokens are automatically refreshed before expiration</li>
          <li>Your credentials are stored securely in the database</li>
          <li>You can disconnect at any time</li>
        </ul>
      </div>
    </div>
  );
};

export default CTraderOAuth;