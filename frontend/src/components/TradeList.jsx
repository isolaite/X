import React from 'react'
import { api } from '../api'

function TradeList({ trades, accountId, onAction }) {
  // Map MT5/cTrader position types to direction strings
  // Sort by open time (most recent first)
  const sortedTrades = [...(trades || [])].sort((a, b) => {
    const timeA = a.open_time || a.openTime || 0
    const timeB = b.open_time || b.openTime || 0
    return new Date(timeB) - new Date(timeA) // Most recent first
  })
  
  const buyTrades = sortedTrades.filter(t => {
    const direction = t.type === 0 || t.direction === 'BUY' || t.type === 'BUY'
    return direction
  })
  const sellTrades = sortedTrades.filter(t => {
    const direction = t.type === 1 || t.direction === 'SELL' || t.type === 'SELL'
    return direction
  })

  const handleCloseSells = async () => {
    try {
      await api.closeSells(accountId)
      if (onAction) onAction()
    } catch (error) {
      console.error('Failed to close sells:', error)
    }
  }

  const handleCloseBuys = async () => {
    try {
      await api.closeBuys(accountId)
      if (onAction) onAction()
    } catch (error) {
      console.error('Failed to close buys:', error)
    }
  }

  const handleCloseAll = async () => {
    try {
      await api.closeAll(accountId)
      if (onAction) onAction()
    } catch (error) {
      console.error('Failed to close all:', error)
    }
  }

  const currentPrice = trades.length > 0 ? trades[0].price_current : 0

  return (
    <div className="card">
      <div className="section-title">Open Trades</div>
      
      {/* Buy Trades Section */}
      <div style={{ marginBottom: '16px' }}>
        <div className="trade-section-header">
          {buyTrades.length > 0 ? `${buyTrades.length} BUY trades` : 'No BUY trades'}
        </div>
        {buyTrades.length === 0 ? (
          <div className="empty-trades">
            No BUY trades
          </div>
        ) : (
          <div style={{ maxHeight: '200px', overflowY: 'auto' }}>
            {buyTrades.map(trade => (
              <TradeItem key={trade.ticket} trade={trade} />
            ))}
          </div>
        )}
      </div>

      {/* Current Price Display */}
      <div className="current-price-display">
        <div className="price-value-large">
          {currentPrice.toFixed(2)}
        </div>
      </div>

      {/* Sell Trades Section */}
      <div style={{ marginTop: '16px' }}>
        {sellTrades.length === 0 ? (
          <div className="empty-trades">
            No SELL trades
          </div>
        ) : (
          <div style={{ maxHeight: '200px', overflowY: 'auto' }}>
            {sellTrades.map(trade => (
              <TradeItem key={trade.ticket} trade={trade} />
            ))}
          </div>
        )}
      </div>

      {/* Action Buttons */}
      <div className="trade-actions-panel" style={{ marginTop: '16px' }}>
        <button className="action-btn close-sells" onClick={handleCloseSells}>
          Close Sells
        </button>
        <button className="action-btn use-step">
          Use Step
        </button>
        <button className="action-btn close-buys" onClick={handleCloseBuys}>
          Close Buys
        </button>
        <button className="action-btn close-all" onClick={handleCloseAll}>
          Close ALL
        </button>
      </div>
    </div>
  )
}

function TradeItem({ trade }) {
  const profitClass = trade.profit >= 0 ? 'positive' : 'negative'
  // Determine direction from type (0=BUY, 1=SELL) or direction field
  const direction = trade.type === 0 || trade.direction === 'BUY' || trade.type === 'BUY' ? 'BUY' : 'SELL'
  const directionClass = direction.toLowerCase()

  return (
    <div className={`trade-item ${directionClass}`}>
      <div className="trade-info">
        <div className={`trade-direction ${directionClass}`}>
          {direction}
        </div>
        <div className="trade-price">{trade.price_open.toFixed(2)}</div>
        <div className={`trade-profit ${profitClass}`}>
          {trade.profit >= 0 ? '+' : ''}{trade.profit.toFixed(2)}
        </div>
      </div>
    </div>
  )
}

export default TradeList
