import React, { useState } from 'react'
import ConnectAccount from './ConnectAccount'
import { api } from '../api'

function Accounts({ accounts, current, onSelect, onRefresh, loading }) {
  const [showConnect, setShowConnect] = useState(false)
  const [deleting, setDeleting] = useState(null)
  
  const handleAccountClick = (acc) => {
    if (onSelect) {
      onSelect(acc)
    }
  }
  
  const handleDelete = async (accountId, e) => {
    e.preventDefault()
    e.stopPropagation()
    
    if (!confirm(`Are you sure you want to disconnect and remove account "${accountId}"? This action cannot be undone.`)) {
      return
    }
    
    setDeleting(accountId)
    try {
      await api.deleteAccount(accountId)
      if (onRefresh) {
        onRefresh()
      }
      alert(`Account ${accountId} has been disconnected and removed.`)
    } catch (error) {
      alert(`Failed to delete account: ${error.message || error}`)
    } finally {
      setDeleting(null)
    }
  }

  if (showConnect) {
    return (
      <ConnectAccount
        onConnected={() => {
          setShowConnect(false)
          if (onRefresh) onRefresh()
        }}
        onCancel={() => setShowConnect(false)}
      />
    )
  }

  return (
    <div className="card">
      <div className="flex space-between">
        <div>
          <div className="section-title">Accounts</div>
          <div className="muted">Select an account to control.</div>
        </div>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button 
            className="btn btn-primary" 
            onClick={() => setShowConnect(true)}
            style={{ padding: '8px 16px' }}
          >
            + Connect Account
          </button>
          <button 
            className="btn btn-secondary" 
            onClick={onRefresh} 
            disabled={loading}
            style={{ padding: '8px 16px' }}
          >
            {loading ? 'Loading...' : 'Refresh'}
          </button>
        </div>
      </div>
      <div className="row">
        {accounts.map((acc) => {
          const isSelected = current && current.id === acc.id
          return (
            <button
              key={acc.id}
              className={`btn secondary ${isSelected ? 'selected' : 'outline'}`}
              onClick={(e) => {
                e.preventDefault()
                e.stopPropagation()
                handleAccountClick(acc)
              }}
              style={{
                cursor: 'pointer',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'flex-start',
                gap: '8px',
                minWidth: '250px',
                padding: '12px 20px',
                fontSize: '14px',
                fontWeight: 600
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', width: '100%' }}>
                <span style={{ fontWeight: 600 }}>
                  {acc.name || `Account ${acc.id}`}
                </span>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span 
                    className="badge" 
                    style={{ 
                      backgroundColor: acc.broker_type === 'ctrader' ? '#10b981' : '#3b82f6',
                      color: 'white',
                      fontSize: '11px',
                      padding: '4px 8px',
                      borderRadius: '4px',
                      fontWeight: 500
                    }}
                  >
                    {acc.broker_type === 'ctrader' ? 'cTrader' : 'MT5'}
                  </span>
                  <button
                    onClick={(e) => handleDelete(acc.id, e)}
                    disabled={deleting === acc.id}
                    style={{
                      background: 'transparent',
                      border: 'none',
                      color: '#ef4444',
                      cursor: deleting === acc.id ? 'not-allowed' : 'pointer',
                      padding: '4px 8px',
                      fontSize: '12px',
                      opacity: deleting === acc.id ? 0.5 : 1,
                      display: 'flex',
                      alignItems: 'center',
                      gap: '4px'
                    }}
                    title="Disconnect and remove this account"
                  >
                    {deleting === acc.id ? '...' : '×'}
                  </button>
                </div>
              </div>
              <div style={{ display: 'flex', gap: '8px', width: '100%', fontSize: '12px' }}>
                <span 
                  className="badge" 
                  style={{ 
                    backgroundColor: acc.trading_enabled ? '#10b981' : '#6b7280',
                    color: 'white',
                    fontSize: '11px',
                    padding: '4px 8px',
                    borderRadius: '4px',
                    fontWeight: 500
                  }}
                >
                  {acc.trading_enabled ? "Trading ON" : "Trading OFF"}
                </span>
                {acc.broker_type === 'mt5' && (
                  <span 
                    className="badge" 
                    style={{ 
                      backgroundColor: '#f59e0b',
                      color: 'white',
                      fontSize: '11px',
                      padding: '4px 8px',
                      borderRadius: '4px',
                      fontWeight: 500
                    }}
                    title="MT5 requires MetaTrader 5 desktop app to be running"
                  >
                    Desktop App Required
                  </span>
                )}
              </div>
            </button>
          )
        })}
        {accounts.length === 0 && (
          <div className="muted" style={{ padding: '20px', textAlign: 'center', width: '100%' }}>
            No accounts found. Click "Connect Account" to add your trading accounts.
            <div style={{ marginTop: '12px', fontSize: '13px' }}>
              <strong>Supported brokers:</strong>
              <div style={{ marginTop: '8px', display: 'flex', gap: '16px', justifyContent: 'center' }}>
                <span>• <strong>cTrader</strong> - Full API control (demo & live)</span>
                <span>• <strong>MT5</strong> - Via desktop app (demo & live)</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export default Accounts

