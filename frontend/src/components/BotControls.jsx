import React, { useState, useEffect } from 'react'
import { api } from '../api'

function BotControls({ accountId, accountInfo, onRefresh }) {
  const [marketSentiment, setMarketSentiment] = useState('BULLISH') // TODO: Get from API

  if (!accountInfo) {
    return (
      <div className="card">
        <div className="muted">Loading account info...</div>
      </div>
    )
  }

  return (
    <div className="card">
      <div className="account-summary">
        <div className="summary-box balance">
          <div className="summary-label">BALANCE</div>
          <div className="summary-value">${accountInfo.balance.toFixed(2)}</div>
        </div>
        <div className="summary-box equity">
          <div className="summary-label">EQUITY</div>
          <div className="summary-value">${accountInfo.equity.toFixed(2)}</div>
        </div>
      </div>

      <div className="market-sentiment" style={{ marginTop: '12px' }}>
        <div className={`sentiment-indicator ${marketSentiment.toLowerCase()}`}>
          {marketSentiment}
        </div>
      </div>

      <div className="hide-all-section" style={{ marginTop: '12px' }}>
        <button className="btn btn-secondary" style={{ width: '100%' }}>
          Hide All
        </button>
      </div>
    </div>
  )
}

export default BotControls
