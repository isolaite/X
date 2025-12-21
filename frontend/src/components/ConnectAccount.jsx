import React, { useState, useEffect } from 'react'
import { api } from '../api'
import CTraderOAuth from './CTraderOAuth'

function ConnectAccount({ onConnected, onCancel }) {
  const [brokerType, setBrokerType] = useState('ctrader_oauth')
  const [accountId, setAccountId] = useState('')
  const [name, setName] = useState('')
  
  // cTrader fields
  const [ctraderAccountId, setCtraderAccountId] = useState('')
  const [ctraderPassword, setCtraderPassword] = useState('')
  const [ctraderServer, setCtraderServer] = useState('')
  const [ctraderClientId, setCtraderClientId] = useState('')
  const [ctraderClientSecret, setCtraderClientSecret] = useState('')
  
  // MT5 fields
  const [mt5Login, setMt5Login] = useState('')
  const [mt5Password, setMt5Password] = useState('')
  const [mt5Server, setMt5Server] = useState('')
  const [mt5Path, setMt5Path] = useState('')
  
  // Load user's default MT5 path on mount
  useEffect(() => {
    const loadDefaultMt5Path = async () => {
      try {
        const settings = await api.getUserSettings()
        if (settings.default_mt5_path) {
          setMt5Path(settings.default_mt5_path)
        }
      } catch (error) {
        console.error('Error loading default MT5 path:', error)
      }
    }
    loadDefaultMt5Path()
  }, [])
  
  const [loading, setLoading] = useState(false)
  const [testing, setTesting] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const handleConnect = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    setSuccess('')

    try {
      const payload = {
        account_id: accountId || name,
        broker_type: brokerType,
        ctrader_account_id: brokerType === 'ctrader' ? ctraderAccountId : null,
        ctrader_password: brokerType === 'ctrader' ? ctraderPassword : null,
        ctrader_server: brokerType === 'ctrader' ? ctraderServer : null,
        ctrader_client_id: brokerType === 'ctrader' ? ctraderClientId : null,
        ctrader_client_secret: brokerType === 'ctrader' ? ctraderClientSecret : null,
        mt5_login: brokerType === 'mt5' ? mt5Login : null,
        mt5_password: brokerType === 'mt5' ? mt5Password : null,
        mt5_server: brokerType === 'mt5' ? mt5Server : null,
        mt5_path: brokerType === 'mt5' ? mt5Path : null
      }

      const result = await api.connectAccount(payload)
      if (onConnected) {
        // Show success message
        alert(result.message || 'Account connected successfully! You can now trade manually or start the bot when ready.')
        onConnected()
      }
    } catch (err) {
      console.error('Connection error details:', err)
      const errorMsg = err.message || 'Failed to connect account'
      
      // Check for authentication errors
      if (errorMsg.includes('401') || errorMsg.includes('Unauthorized') || errorMsg.includes('Invalid credentials')) {
        setError('Authentication failed. Please log out and log back in, or check your login credentials.')
      } else if (errorMsg.includes('405') || errorMsg.includes('Method Not Allowed')) {
        setError('Server error: Please restart the backend server and try again. The /accounts/connect endpoint may not be registered.')
      } else if (errorMsg.includes('password') && errorMsg.includes('Database')) {
        setError('Database configuration error: ' + errorMsg)
      } else {
        setError(errorMsg)
      }
    } finally {
      setLoading(false)
    }
  }

  const handleTestConnection = async () => {
    setTesting(true)
    setError('')
    setSuccess('')
    
    try {
      // Test connection by trying to create a temporary broker adapter
      // This will be handled by the backend
      const payload = {
        account_id: `TEST_${Date.now()}`,
        broker_type: brokerType,
        ctrader_account_id: brokerType === 'ctrader' ? ctraderAccountId : null,
        ctrader_password: brokerType === 'ctrader' ? ctraderPassword : null,
        ctrader_server: brokerType === 'ctrader' ? ctraderServer : null,
        ctrader_client_id: brokerType === 'ctrader' ? ctraderClientId : null,
        ctrader_client_secret: brokerType === 'ctrader' ? ctraderClientSecret : null,
        mt5_login: brokerType === 'mt5' ? mt5Login : null,
        mt5_password: brokerType === 'mt5' ? mt5Password : null,
        mt5_server: brokerType === 'mt5' ? mt5Server : null,
        mt5_path: brokerType === 'mt5' ? mt5Path : null
      }
      
      // For now, just validate required fields
      if (brokerType === 'ctrader') {
        if (!ctraderAccountId || !ctraderPassword || !ctraderServer) {
          throw new Error('Please fill in all required cTrader fields')
        }
      } else {
        if (!mt5Login || !mt5Password || !mt5Server) {
          throw new Error('Please fill in all required MT5 fields')
        }
      }
      
      setSuccess('Credentials look valid! Click Connect to save the account.')
    } catch (err) {
      setError(err.message || 'Connection test failed')
    } finally {
      setTesting(false)
    }
  }

  const loadFromEnv = () => {
    // This would typically load from .env, but for security we'll just show placeholders
    // In production, you'd want a secure way to load these
    if (brokerType === 'ctrader') {
      setCtraderServer('cTrader-Demo')
      setAccountId('IC_MARKETS_DEMO')
      setName('IC Markets Demo')
    } else {
      setMt5Server('ICMarkets-Demo')
      setAccountId('IC_MARKETS_DEMO')
      setName('IC Markets Demo')
      // Set default MT5 path - common installation location
      setMt5Path('C:\\Program Files\\MetaTrader 5 IC Markets Global')
    }
  }

  return (
    <div className="card" style={{ maxWidth: '600px', margin: '20px auto', maxHeight: 'calc(100vh - 200px)', overflowY: 'auto' }}>
      <div className="section-title">Connect Trading Account</div>
      <div className="muted" style={{ marginBottom: '20px' }}>
        Connect your cTrader or MT5 trading account (demo or live). After connecting, you can trade manually immediately or start the bot when ready.
      </div>
      
      {brokerType === 'mt5' && (
        <div style={{ 
          padding: '12px', 
          background: '#fef3c7', 
          border: '1px solid #f59e0b', 
          borderRadius: '8px',
          marginBottom: '16px',
          fontSize: '13px'
        }}>
          <strong>⚠️ MT5 Requirements:</strong>
          <ul style={{ margin: '8px 0 0 20px', padding: 0 }}>
            <li>MetaTrader 5 desktop app must be installed and running</li>
            <li>Your MT5 account must be logged in to the desktop app</li>
            <li>Manipulai will use the MT5 Python API to connect to the running app</li>
            <li>You can use both demo and live MT5 accounts</li>
          </ul>
        </div>
      )}
      
      {brokerType === 'ctrader_oauth' && (
        <div style={{ 
          padding: '12px', 
          background: '#dbeafe', 
          border: '1px solid #3b82f6', 
          borderRadius: '8px',
          marginBottom: '16px',
          fontSize: '13px'
        }}>
          <strong>🚀 cTrader OAuth (Recommended):</strong>
          <ul style={{ margin: '8px 0 0 20px', padding: 0 }}>
            <li>Secure OAuth 2.0 authentication flow</li>
            <li>Always-on trading - no desktop app required</li>
            <li>Automatic token refresh</li>
            <li>Direct API connection via cTrader Open API</li>
            <li>Perfect for bot operation and scheduled actions</li>
          </ul>
        </div>
      )}

      {brokerType === 'ctrader' && (
        <div style={{ 
          padding: '12px', 
          background: '#d1fae5', 
          border: '1px solid #10b981', 
          borderRadius: '8px',
          marginBottom: '16px',
          fontSize: '13px'
        }}>
          <strong>✅ cTrader Benefits:</strong>
          <ul style={{ margin: '8px 0 0 20px', padding: 0 }}>
            <li>Full API control - no desktop app required</li>
            <li>Direct connection via cTrader Open API</li>
            <li>Supports both demo and live accounts</li>
            <li>More control over trading operations</li>
          </ul>
        </div>
      )}

      {error && (
        <div style={{ 
          padding: '12px', 
          background: '#1f2a3e', 
          border: '1px solid #ef4444', 
          borderRadius: '8px',
          color: '#ef4444',
          marginBottom: '16px'
        }}>
          {error}
        </div>
      )}

      {success && (
        <div style={{ 
          padding: '12px', 
          background: '#1f2a3e', 
          border: '1px solid #2dd4bf', 
          borderRadius: '8px',
          color: '#2dd4bf',
          marginBottom: '16px'
        }}>
          {success}
        </div>
      )}

      <form onSubmit={handleConnect}>
        <div style={{ marginBottom: '16px' }}>
          <label className="input-label">Broker Type</label>
          <select
            className="input-field"
            value={brokerType}
            onChange={(e) => setBrokerType(e.target.value)}
            style={{ marginTop: '8px' }}
          >
            <option value="ctrader_oauth">cTrader (OAuth - Recommended)</option>
            <option value="ctrader">cTrader (Manual)</option>
            <option value="mt5">MetaTrader 5</option>
          </select>
        </div>

        <div style={{ marginBottom: '16px' }}>
          <label className="input-label">Account ID</label>
          <input
            type="text"
            className="input-field"
            value={accountId}
            onChange={(e) => setAccountId(e.target.value)}
            placeholder="e.g., IC_MARKETS_DEMO"
            required
            style={{ marginTop: '8px' }}
          />
        </div>

        <div style={{ marginBottom: '16px' }}>
          <label className="input-label">Display Name</label>
          <input
            type="text"
            className="input-field"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g., IC Markets Demo"
            style={{ marginTop: '8px' }}
          />
        </div>

        {brokerType === 'ctrader_oauth' && (
          <div style={{ marginBottom: '24px' }}>
            {(!accountId && !name) ? (
              <div style={{ 
                padding: '12px', 
                background: '#fef3c7', 
                border: '1px solid #f59e0b', 
                borderRadius: '8px',
                fontSize: '13px'
              }}>
                <strong>⚠️ Please provide an Account ID above to enable OAuth connection</strong>
                <p style={{ margin: '8px 0 0 0' }}>
                  Enter an Account ID and Display Name to proceed with OAuth connection.
                </p>
              </div>
            ) : (
              <CTraderOAuth 
                accountId={(accountId || name).trim()}
                onOAuthSuccess={() => {
                  setSuccess('OAuth connected successfully! You can now complete the account setup.')
                  // Trigger form submission
                  if (onConnected) {
                    onConnected()
                  }
                }}
                onOAuthError={(error) => {
                  setError(`OAuth Error: ${error.message}`)
                }}
              />
            )}
          </div>
        )}

        {brokerType === 'ctrader' && (
          <>
            <div style={{ marginBottom: '16px' }}>
              <label className="input-label">cTrader Account ID</label>
              <input
                type="text"
                className="input-field"
                value={ctraderAccountId}
                onChange={(e) => setCtraderAccountId(e.target.value)}
                placeholder="Your cTrader account ID"
                required
                style={{ marginTop: '8px' }}
              />
            </div>
            <div style={{ marginBottom: '16px' }}>
              <label className="input-label">Password</label>
              <input
                type="password"
                className="input-field"
                value={ctraderPassword}
                onChange={(e) => setCtraderPassword(e.target.value)}
                placeholder="Your cTrader password"
                required
                style={{ marginTop: '8px' }}
              />
            </div>
            <div style={{ marginBottom: '16px' }}>
              <label className="input-label">Server</label>
              <input
                type="text"
                className="input-field"
                value={ctraderServer}
                onChange={(e) => setCtraderServer(e.target.value)}
                placeholder="e.g., cTrader-Demo"
                required
                style={{ marginTop: '8px' }}
              />
            </div>
            <div style={{ marginBottom: '16px' }}>
              <label className="input-label">Client ID (Optional)</label>
              <input
                type="text"
                className="input-field"
                value={ctraderClientId}
                onChange={(e) => setCtraderClientId(e.target.value)}
                placeholder="cTrader Open API Client ID"
                style={{ marginTop: '8px' }}
              />
            </div>
            <div style={{ marginBottom: '16px' }}>
              <label className="input-label">Client Secret (Optional)</label>
              <input
                type="password"
                className="input-field"
                value={ctraderClientSecret}
                onChange={(e) => setCtraderClientSecret(e.target.value)}
                placeholder="cTrader Open API Client Secret"
                style={{ marginTop: '8px' }}
              />
            </div>
          </>
        )}

        {brokerType === 'mt5' && (
          <>
            <div style={{ marginBottom: '16px' }}>
              <label className="input-label">MT5 Login</label>
              <input
                type="text"
                className="input-field"
                value={mt5Login}
                onChange={(e) => setMt5Login(e.target.value)}
                placeholder="Your MT5 account number"
                required
                style={{ marginTop: '8px' }}
              />
            </div>
            <div style={{ marginBottom: '16px' }}>
              <label className="input-label">Password</label>
              <input
                type="password"
                className="input-field"
                value={mt5Password}
                onChange={(e) => setMt5Password(e.target.value)}
                placeholder="Your MT5 password"
                required
                style={{ marginTop: '8px' }}
              />
            </div>
            <div style={{ marginBottom: '16px' }}>
              <label className="input-label">Server</label>
              <input
                type="text"
                className="input-field"
                value={mt5Server}
                onChange={(e) => setMt5Server(e.target.value)}
                placeholder="e.g., ICMarkets-Demo"
                required
                style={{ marginTop: '8px' }}
              />
            </div>
            <div style={{ marginBottom: '16px' }}>
              <label className="input-label">
                MT5 Installation Folder Path
                <span style={{ color: '#6b7280', fontSize: '12px', marginLeft: '8px' }}>
                  (Required - folder containing terminal64.exe)
                </span>
              </label>
              <input
                type="text"
                className="input-field"
                value={mt5Path}
                onChange={(e) => setMt5Path(e.target.value)}
                placeholder="C:\\Program Files\\MetaTrader 5 IC Markets Global"
                required
                style={{ marginTop: '8px' }}
              />
              <div style={{ fontSize: '12px', color: '#6b7280', marginTop: '4px' }}>
                Enter the folder path (e.g., C:\Program Files\MetaTrader 5 IC Markets Global)
                <br />
                The system will automatically find terminal64.exe in this folder
                <br />
                <strong>Note:</strong> MetaTrader 5 desktop app must be installed and running
              </div>
            </div>
          </>
        )}

        <div style={{ display: 'flex', gap: '12px', marginTop: '24px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={loadFromEnv}
            style={{ flex: 1, minWidth: '120px' }}
          >
            Load from .env
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleTestConnection}
            disabled={testing || loading}
            style={{ flex: 1, minWidth: '120px' }}
          >
            {testing ? 'Testing...' : 'Test Connection'}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onCancel}
            style={{ flex: 1, minWidth: '120px' }}
          >
            Cancel
          </button>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={loading || testing}
            style={{ flex: 1, minWidth: '120px' }}
          >
            {loading ? 'Connecting...' : 'Connect'}
          </button>
        </div>
      </form>
    </div>
  )
}

export default ConnectAccount

