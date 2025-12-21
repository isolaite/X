import React, { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { api } from '../api';

const OAuthCallback = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [status, setStatus] = useState('processing');
  const [message, setMessage] = useState('Processing authorization...');
  const [error, setError] = useState(null);

  useEffect(() => {
    handleOAuthCallback();
  }, []);

  const handleOAuthCallback = async () => {
    try {
      // Get parameters from URL
      const code = searchParams.get('code');
      const state = searchParams.get('state');
      const error = searchParams.get('error');
      const errorDescription = searchParams.get('error_description');

      // Check for OAuth errors
      if (error) {
        throw new Error(`OAuth Error: ${error} - ${errorDescription || 'No description provided'}`);
      }

      // Validate required parameters
      if (!code) {
        throw new Error('No authorization code received from cTrader');
      }

      if (!state) {
        throw new Error('No state parameter received from cTrader');
      }

      // Get stored data from sessionStorage
      const accountId = sessionStorage.getItem('oauth_account_id');
      const redirectUri = sessionStorage.getItem('oauth_redirect_uri');

      if (!accountId) {
        throw new Error('No account ID found in session. Please try the authorization process again.');
      }

      if (!redirectUri) {
        throw new Error('No redirect URI found in session. Please try the authorization process again.');
      }

      setMessage('Exchanging authorization code for access token...');

      // Exchange code for tokens
      const response = await api.handleOAuthCallback(accountId, code, state, redirectUri);

      if (response.ok) {
        setStatus('success');
        setMessage('Authorization successful! Redirecting...');
        
        // Clean up session storage
        sessionStorage.removeItem('oauth_account_id');
        sessionStorage.removeItem('oauth_redirect_uri');
        
        // Redirect to accounts page after a short delay
        setTimeout(() => {
          navigate('/');
        }, 2000);
      } else {
        throw new Error(response.message || response.detail || 'Failed to complete authorization');
      }

    } catch (err) {
      console.error('OAuth callback error:', err);
      setStatus('error');
      setError(err.message);
      setMessage('Authorization failed');
    }
  };

  const handleRetry = () => {
    // Clean up session storage
    sessionStorage.removeItem('oauth_account_id');
    sessionStorage.removeItem('oauth_redirect_uri');
    
    // Navigate back to home
    navigate('/');
  };

  return (
    <div style={{ 
      display: 'flex', 
      flexDirection: 'column', 
      alignItems: 'center', 
      justifyContent: 'center', 
      minHeight: '100vh', 
      padding: '20px',
      fontFamily: 'Arial, sans-serif'
    }}>
      <div style={{ 
        maxWidth: '500px', 
        width: '100%', 
        textAlign: 'center',
        padding: '30px',
        border: '1px solid #ddd',
        borderRadius: '8px',
        backgroundColor: '#f9f9f9'
      }}>
        <h1>cTrader OAuth Authorization</h1>
        
        {status === 'processing' && (
          <div>
            <div style={{ 
              width: '50px', 
              height: '50px', 
              border: '5px solid #f3f3f3',
              borderTop: '5px solid #007bff',
              borderRadius: '50%',
              animation: 'spin 1s linear infinite',
              margin: '20px auto'
            }}></div>
            <p>{message}</p>
          </div>
        )}
        
        {status === 'success' && (
          <div style={{ color: '#28a745' }}>
            <div style={{ 
              fontSize: '48px',
              margin: '20px 0'
            }}>✅</div>
            <p>{message}</p>
            <p>You will be redirected automatically...</p>
          </div>
        )}
        
        {status === 'error' && (
          <div style={{ color: '#dc3545' }}>
            <div style={{ 
              fontSize: '48px',
              margin: '20px 0'
            }}>❌</div>
            <h3>Authorization Failed</h3>
            <p>{message}</p>
            {error && (
              <div style={{ 
                backgroundColor: '#f8d7da',
                color: '#721c24',
                padding: '15px',
                borderRadius: '4px',
                margin: '20px 0',
                textAlign: 'left'
              }}>
                <strong>Error Details:</strong><br />
                {error}
              </div>
            )}
            <button 
              onClick={handleRetry}
              style={{
                backgroundColor: '#007bff',
                color: 'white',
                border: 'none',
                padding: '10px 20px',
                borderRadius: '4px',
                cursor: 'pointer',
                fontSize: '16px',
                marginTop: '20px'
              }}
            >
              Try Again
            </button>
          </div>
        )}

        <style>{`
          @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
          }
        `}</style>
      </div>
    </div>
  );
};

export default OAuthCallback;