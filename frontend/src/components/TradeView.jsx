import React from 'react'

function TradeView({ trades, currentPrice, onCloseBuys, onCloseSells, onCloseAll, onUseStop }) {
  // Separate buys and sells, sort by open time (most recent first)
  const buyTrades = trades.filter(t => t.direction === 'BUY')
    .sort((a, b) => {
      const timeA = a.open_time || a.openTime || 0
      const timeB = b.open_time || b.openTime || 0
      return new Date(timeB) - new Date(timeA) // Most recent first
    })
  const sellTrades = trades.filter(t => t.direction === 'SELL')
    .sort((a, b) => {
      const timeA = a.open_time || a.openTime || 0
      const timeB = b.open_time || b.openTime || 0
      return new Date(timeB) - new Date(timeA) // Most recent first
    })

  return (
    <div className="trade-view-sidebar-content">
      <div className="trade-view-header">
        <h3>Open Trades</h3>
      </div>
      
      {/* Buy Trades Section */}
      <div className="trades-section buys-section">
        <div className="section-title">BUY Trades</div>
        {buyTrades.length === 0 ? (
          <div className="no-trades">No BUY trades</div>
        ) : (
          <div style={{ maxHeight: '200px', overflowY: 'auto' }}>
            {buyTrades.map(trade => (
              <div key={trade.ticket} className="trade-item buy-trade">
                <div className="trade-direction">BUY</div>
                <div className="trade-price">{trade.price_current?.toFixed(2) || trade.price_open?.toFixed(2) || '--'}</div>
                <div className={`trade-profit ${(trade.profit || 0) >= 0 ? 'profit' : 'loss'}`}>
                  {(trade.profit || 0).toFixed(2)}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Sell Trades Section */}
      <div className="trades-section sells-section">
        <div className="section-title">SELL Trades</div>
        {sellTrades.length === 0 ? (
          <div className="no-trades">No SELL trades</div>
        ) : (
          <div style={{ maxHeight: '200px', overflowY: 'auto' }}>
            {sellTrades.map(trade => (
              <div key={trade.ticket} className="trade-item sell-trade">
                <div className="trade-direction">SELL</div>
                <div className="trade-price">{trade.price_current?.toFixed(2) || trade.price_open?.toFixed(2) || '--'}</div>
                <div className={`trade-profit ${(trade.profit || 0) >= 0 ? 'profit' : 'loss'}`}>
                  {(trade.profit || 0).toFixed(2)}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Control Buttons */}
      <div className="trade-controls">
        <button className="btn-close-sells" onClick={onCloseSells}>
          Close Sells
        </button>
        <button className="btn-use-stop" onClick={onUseStop}>
          Use Stop
        </button>
        <button className="btn-close-buys" onClick={onCloseBuys}>
          Close Buys
        </button>
        <button className="btn-close-all" onClick={onCloseAll}>
          Close ALL
        </button>
      </div>
    </div>
  )
}

export default TradeView

