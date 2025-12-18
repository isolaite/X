import React from 'react'

function TradeView({ trades, currentPrice, onCloseBuys, onCloseSells, onCloseAll, onUseStop }) {
  // Separate buys and sells
  const buyTrades = trades.filter(t => t.direction === 'BUY')
    .sort((a, b) => (b.profit || 0) - (a.profit || 0)) // Highest profit first
  const sellTrades = trades.filter(t => t.direction === 'SELL')
    .sort((a, b) => (a.profit || 0) - (b.profit || 0)) // Highest loss first (most negative)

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
          buyTrades.map(trade => (
            <div key={trade.ticket} className="trade-item buy-trade">
              <div className="trade-direction">BUY</div>
              <div className="trade-price">{trade.price_current?.toFixed(2) || trade.price_open?.toFixed(2) || '--'}</div>
              <div className={`trade-profit ${(trade.profit || 0) >= 0 ? 'profit' : 'loss'}`}>
                {(trade.profit || 0).toFixed(2)}
              </div>
            </div>
          ))
        )}
      </div>

      {/* Sell Trades Section */}
      <div className="trades-section sells-section">
        <div className="section-title">SELL Trades</div>
        {sellTrades.length === 0 ? (
          <div className="no-trades">No SELL trades</div>
        ) : (
          sellTrades.map(trade => (
            <div key={trade.ticket} className="trade-item sell-trade">
              <div className="trade-direction">SELL</div>
              <div className="trade-price">{trade.price_current?.toFixed(2) || trade.price_open?.toFixed(2) || '--'}</div>
              <div className={`trade-profit ${(trade.profit || 0) >= 0 ? 'profit' : 'loss'}`}>
                {(trade.profit || 0).toFixed(2)}
              </div>
            </div>
          ))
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

