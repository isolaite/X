/**
 * Manual Trading Controls - UI for trading without bot logic
 */
import React, { useState } from 'react'
import { api } from '../api'

function ManualTradingControls({ 
  accountId, 
  accountInfo, 
  onRefresh,
  isAccountConnected = false,
  isBotRunning = false 
}) {
  const [volume, setVolume] = useState(0.01)
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')

  const handleManualAction = async (action) => {
    if (!accountId) return

    setLoading(true)
    setMessage('')

    try {
      let result
      switch (action) {
        case 'buy':
          result = await api.manualBuy(accountId, volume)
          break
        case 'sell':
          result = await api.manualSell(accountId, volume)
          break
        case 'close_all':
          result = await api.manualCloseAll(accountId)
          break
        case 'close_buys':
          result = await api.manualCloseBuys(accountId)
          break
        case 'close_sells':
          result = await api.manualCloseSells(accountId)
          break
        default:
          throw new Error(`Unknown action: ${action}`)
      }

      setMessage(result.message || 'Action completed successfully')
      if (onRefresh) onRefresh()
    } catch (error) {
      setMessage(`Error: ${error.message}`)
    } finally {
      setLoading(false)
    }
  }

  const handleVolumeChange = (e) => {
    const value = parseFloat(e.target.value)
    if (!isNaN(value) && value >= 0.01) {
      setVolume(value)
    }
  }

  return (
    <div className="card">
      <div className="section-title">Manual Trading Controls</div>
      
      {/* Status Indicators */}
      <div style={{ marginBottom: '16px', padding: '12px', background: '#1a1a1a', borderRadius: '8px' }}>
        <div style={{ display: 'flex', gap: '16px', alignItems: 'center' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{
              width: '8px',
              height: '8px',
              borderRadius: '50%',
              backgroundColor: isAccountConnected ? '#10b981' : '#6b7280'
            }}></span>
            <span style={{ fontSize: '12px', color: '#d1d5db' }}>
              Account: {isAccountConnected ? 'Connected' : 'Disconnected'}
            </span>
          </div>
          
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{
              width: '8px',
              height: '8px',
              borderRadius: '50%',
              backgroundColor: isBotRunning ? '#f59e0b' : '#6b7280'
            }}></span>
            <span style={{ fontSize: '12px', color: '#d1d5db' }}>
              Bot: {isBotRunning ? 'Running' : 'Stopped'}
            </span>
          </div>
        </div>
      </div>

      {/* Manual Trading Info */}
      <div style={{ 
        marginBottom: '16px', 
        padding: '12px', 
        background: isAccountConnected ? '#1f3a1f' : '#3a1f1f', 
        borderRadius: '8px',
        border: `1px solid ${isAccountConnected ? '#10b981' : '#ef4444'}`
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
          <i className={`fa-solid ${isAccountConnected ? 'fa-check-circle' : 'fa-exclamation-triangle'}`}></i>
          <span style={{ fontWeight: '600', fontSize: '14px' }}>
            {isAccountConnected ? 'Ready for Manual Trading' : 'Account Not Connected'}
          </span>
        </div>
        <p style={{ fontSize: '12px', margin: 0, opacity: 0.8 }}>
          {isAccountConnected 
            ? 'You can trade manually now. Bot trading is disabled until you click START.'
            : 'Connect your account first to enable manual trading.'
          }
        </p>
      </div>

      {message && (
        <div style={{
          marginBottom: '16px',
          padding: '12px',
          background: message.startsWith('Error') ? '#3a1f1f' : '#1f3a1f',
          borderRadius: '8px',
          border: `1px solid ${message.startsWith('Error') ? '#ef4444' : '#10b981'}`,
          color: message.startsWith('Error') ? '#ef4444' : '#10b981',
          fontSize: '14px'
        }}>
          {message}
        </div>
      )}

      {/* Volume Control */}
      <div style={{ marginBottom: '16px' }}>
        <label style={{ display: 'block', marginBottom: '8px', fontSize: '14px', fontWeight: '600' }}>
          Volume
        </label>
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
          <button
            onClick={() => setVolume(Math.max(0.01, volume - 0.01))}
            disabled={loading}
            style={{
              padding: '8px 12px',
              background: '#374151',
              border: 'none',
              borderRadius: '4px',
              color: 'white',
              cursor: 'pointer'
            }}
          >
            -
          </button>
          <input
            type="number"
            value={volume}
            onChange={handleVolumeChange}
            min="0.01"
            step="0.01"
            disabled={loading}
            style={{
              padding: '8px',
              background: '#1f2937',
              border: '1px solid #374151',
              borderRadius: '4px',
              color: 'white',
              width: '80px',
              textAlign: 'center'
            }}
          />
          <button
            onClick={() => setVolume(volume + 0.01)}
            disabled={loading}
            style={{
              padding: '8px 12px',
              background: '#374151',
              border: 'none',
              borderRadius: '4px',
              color: 'white',
              cursor: 'pointer'
            }}
          >
            +
          </button>
        </div>
      </div>

      {/* Trading Buttons */}
      <div style={{ display: 'flex', gap: '8px', marginBottom: '16px' }}>
        <button
          onClick={() => handleManualAction('buy')}
          disabled={!isAccountConnected || loading}
          className="btn btn-primary"
          style={{ 
            flex: 1,
            opacity: (!isAccountConnected || loading) ? 0.5 : 1
          }}
        >
          {loading ? 'Placing...' : 'BUY'}
        </button>
        <button
          onClick={() => handleManualAction('sell')}
          disabled={!isAccountConnected || loading}
          className="btn btn-secondary"
          style={{ 
            flex: 1,
            opacity: (!isAccountConnected || loading) ? 0.5 : 1
          }}
        >
          {loading ? 'Placing...' : 'SELL'}
        </button>
      </div>

      {/* Management Buttons */}
      <div style={{ display: 'flex', gap: '8px' }}>
        <button
          onClick={() => handleManualAction('close_buys')}
          disabled={!isAccountConnected || loading}
          className="btn btn-secondary"
          style={{ 
            flex: 1,
            fontSize: '12px',
            opacity: (!isAccountConnected || loading) ? 0.5 : 1
          }}
        >
          Close Buys
        </button>
        <button
          onClick={() => handleManualAction('close_all')}
          disabled={!isAccountConnected || loading}
          className="btn btn-secondary"
          style={{ 
            flex: 1,
            fontSize: '12px',
            opacity: (!isAccountConnected || loading) ? 0.5 : 1
          }}
        >
          Close All
        </button>
        <button
          onClick={() => handleManualAction('close_sells')}
          disabled={!isAccountConnected || loading}
          className="btn btn-secondary"
          style={{ 
            flex: 1,
            fontSize: '12px',
            opacity: (!isAccountConnected || loading) ? 0.5 : 1
          }}
        >
          Close Sells
        </button>
      </div>
    </div>
  )
}

export default ManualTradingControls