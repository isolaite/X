import React, { useState, useEffect } from 'react'
import { api } from '../api'

// No mock data - all trades come from real broker API

function History({ accountId }) {
  const [trades, setTrades] = useState([])
  const [filteredTrades, setFilteredTrades] = useState([])
  const [loading, setLoading] = useState(false)
  const [timeFilter, setTimeFilter] = useState('24h') // '1h', '24h', '48h', '72h', 'custom'
  const [customStartDate, setCustomStartDate] = useState('')
  const [customEndDate, setCustomEndDate] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [orders, setOrders] = useState([])
  const [showOrders, setShowOrders] = useState(false)

  useEffect(() => {
    if (accountId) {
      loadTrades()
    }
  }, [accountId])

  useEffect(() => {
    filterTrades()
  }, [trades, orders, showOrders, timeFilter, customStartDate, customEndDate, searchTerm])
  
  const loadTrades = async () => {
    if (!accountId) return
    setLoading(true)
    try {
      // Fetch closed trades history from broker
      const historyData = await api.getTradeHistory(accountId, 90) // Last 90 days to get more history
      const closedTrades = historyData?.trades || []
      console.log('History: Fetched closed trades:', closedTrades.length, closedTrades)
      
      // Also fetch open trades to show in history
      const openTrades = await api.listTrades(accountId) || []
      console.log('History: Fetched open trades:', openTrades.length, openTrades)
      
      // Combine closed and open trades
      // Mark open trades so we can distinguish them
      const allTrades = [
        ...closedTrades.map(t => ({ 
          ...t, 
          status: 'CLOSED', 
          itemType: 'trade',
          close_time: t.close_time || t.closeTime,
          open_time: t.open_time || t.openTime
        })),
        ...openTrades.map(t => ({ 
          ...t, 
          status: 'OPEN', 
          itemType: 'trade',
          open_time: t.open_time || t.openTime
        }))
      ]
      
      console.log('History: Combined trades:', allTrades.length, allTrades)
      setTrades(allTrades)
      
      // Also load orders history
      try {
        const ordersData = await api.getOrdersHistory(accountId, 30)
        const orderItems = (ordersData?.orders || []).map(o => ({
          ...o,
          status: o.status || 'UNKNOWN',
          itemType: 'order',
          symbol: o.symbol || 'N/A',
          direction: o.type || 'UNKNOWN',
          ticket: o.ticket,
          volume: o.volume,
          price_open: o.price_open,
          time_setup: o.time_setup,
          time_done: o.time_done
        }))
        setOrders(orderItems)
      } catch (error) {
        console.error('Failed to load orders:', error)
        setOrders([])
      }
    } catch (error) {
      console.error('Failed to load trades:', error)
      // Show empty array - no mock data
      setTrades([])
    } finally {
      setLoading(false)
    }
  }

  const filterTrades = () => {
    // Combine trades and orders if showOrders is true
    const allItems = showOrders ? [...trades, ...orders] : trades
    let filtered = [...allItems]

    // Apply time filter
    const now = new Date()
    let startDate = null

    switch (timeFilter) {
      case '1h':
        startDate = new Date(now.getTime() - 60 * 60 * 1000)
        break
      case '24h':
        startDate = new Date(now.getTime() - 24 * 60 * 60 * 1000)
        break
      case '48h':
        startDate = new Date(now.getTime() - 48 * 60 * 60 * 1000)
        break
      case '72h':
        startDate = new Date(now.getTime() - 72 * 60 * 60 * 1000)
        break
      case 'custom':
        if (customStartDate) {
          startDate = new Date(customStartDate)
        }
        break
      default:
        startDate = null
    }

    if (startDate) {
      filtered = filtered.filter(item => {
        // For orders, use time_setup or time_done
        if (item.itemType === 'order') {
          const orderDate = item.time_done ? new Date(item.time_done) : (item.time_setup ? new Date(item.time_setup) : null)
          if (!orderDate) return false
          return orderDate >= startDate
        }
        // For trades, use close_time or open_time
        const tradeDate = item.close_time || item.closeTime ? new Date(item.close_time || item.closeTime) : (item.open_time ? new Date(item.open_time) : null)
        if (!tradeDate) return false
        return tradeDate >= startDate
      })
    }

    // Apply custom date range
    if (timeFilter === 'custom' && customStartDate && customEndDate) {
      const start = new Date(customStartDate)
      const end = new Date(customEndDate)
      end.setHours(23, 59, 59, 999) // Include entire end date
      
      filtered = filtered.filter(item => {
        // For orders, use time_setup or time_done
        if (item.itemType === 'order') {
          const orderDate = item.time_done ? new Date(item.time_done) : (item.time_setup ? new Date(item.time_setup) : null)
          if (!orderDate) return false
          return orderDate >= start && orderDate <= end
        }
        // For trades, use close_time or open_time
        const tradeDate = item.close_time || item.closeTime ? new Date(item.close_time || item.closeTime) : (item.open_time ? new Date(item.open_time) : null)
        if (!tradeDate) return false
        return tradeDate >= start && tradeDate <= end
      })
    }

    // Apply search filter
    if (searchTerm) {
      const searchLower = searchTerm.toLowerCase()
      filtered = filtered.filter(item => {
        const symbol = (item.symbol || item.instrument || '').toLowerCase()
        const ticket = String(item.ticket || '').toLowerCase()
        const direction = (item.direction || (item.type === 0 ? 'BUY' : 'SELL') || '').toLowerCase()
        const status = (item.status || '').toLowerCase()
        return symbol.includes(searchLower) || ticket.includes(searchLower) || direction.includes(searchLower) || status.includes(searchLower)
      })
    }

    // Sort by time (most recent first)
    filtered.sort((a, b) => {
      let dateA, dateB
      
      if (a.itemType === 'order') {
        dateA = a.time_done ? new Date(a.time_done) : (a.time_setup ? new Date(a.time_setup) : new Date(0))
      } else {
        dateA = (a.close_time || a.closeTime) ? new Date(a.close_time || a.closeTime) : (a.open_time ? new Date(a.open_time) : new Date(0))
      }
      
      if (b.itemType === 'order') {
        dateB = b.time_done ? new Date(b.time_done) : (b.time_setup ? new Date(b.time_setup) : new Date(0))
      } else {
        dateB = (b.close_time || b.closeTime) ? new Date(b.close_time || b.closeTime) : (b.open_time ? new Date(b.open_time) : new Date(0))
      }
      
      return dateB - dateA
    })

    setFilteredTrades(filtered)
  }

  const formatDate = (dateString) => {
    if (!dateString) return 'N/A'
    const date = new Date(dateString)
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    })
  }

  const formatPrice = (price) => {
    if (price === null || price === undefined) return 'N/A'
    return parseFloat(price).toFixed(2)
  }

  const formatProfit = (profit) => {
    if (profit === null || profit === undefined) return 'N/A'
    const value = parseFloat(profit)
    return value >= 0 ? `+${value.toFixed(2)}` : value.toFixed(2)
  }

  const getDirection = (trade) => {
    if (trade.direction) return trade.direction
    if (trade.type === 0) return 'BUY'
    if (trade.type === 1) return 'SELL'
    return 'UNKNOWN'
  }

  const timeFilterOptions = [
    { value: '1h', label: 'Last Hour' },
    { value: '24h', label: 'Last Day' },
    { value: '48h', label: 'Last 2 Days' },
    { value: '72h', label: 'Last 3 Days' },
    { value: 'custom', label: 'Custom Range' },
    { value: 'all', label: 'All Time' }
  ]

  const allHistoryItems = showOrders 
    ? [...trades, ...orders]
    : trades

  return (
    <div className="history-page">
      <div className="history-header">
        <h2>Trade History</h2>
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center', marginBottom: '16px' }}>
          <button
            className={`history-filter-btn ${!showOrders ? 'active' : ''}`}
            onClick={() => setShowOrders(false)}
          >
            Trades Only
          </button>
          <button
            className={`history-filter-btn ${showOrders ? 'active' : ''}`}
            onClick={() => setShowOrders(true)}
          >
            Trades & Orders
          </button>
        </div>
        <div className="history-controls">
          <div className="history-time-filters">
            {timeFilterOptions.map(option => (
              <button
                key={option.value}
                className={`history-filter-btn ${timeFilter === option.value ? 'active' : ''}`}
                onClick={() => setTimeFilter(option.value)}
              >
                {option.label}
              </button>
            ))}
          </div>
          
          {timeFilter === 'custom' && (
            <div className="history-custom-dates">
              <input
                type="date"
                value={customStartDate}
                onChange={(e) => setCustomStartDate(e.target.value)}
                className="history-date-input"
                placeholder="Start Date"
              />
              <span className="history-date-separator">to</span>
              <input
                type="date"
                value={customEndDate}
                onChange={(e) => setCustomEndDate(e.target.value)}
                className="history-date-input"
                placeholder="End Date"
              />
            </div>
          )}

          <div className="history-search">
            <input
              type="text"
              placeholder="Search by symbol, ticket, or direction..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="history-search-input"
            />
          </div>
        </div>
      </div>

      <div className="history-content">
        {loading ? (
          <div className="history-loading">Loading history...</div>
        ) : filteredTrades.length === 0 ? (
          <div className="history-no-results">
            <p>No {showOrders ? 'items' : 'trades'} found for the selected time period.</p>
          </div>
        ) : (
          <div className="history-trades-list">
            {filteredTrades.map((trade) => {
              // Handle orders differently
              if (trade.itemType === 'order') {
                const isPending = trade.status === 'PENDING'
                const isCanceled = trade.status === 'CANCELED'
                const isFilled = trade.status === 'FILLED'
                
                return (
                  <div key={`order-${trade.ticket}`} className="history-trade-item" style={{
                    borderLeft: `3px solid ${isPending ? '#f59e0b' : isCanceled ? '#ef4444' : isFilled ? '#10b981' : '#6b7280'}`
                  }}>
                    <div className="history-trade-main">
                      <div className="history-trade-left">
                        <div className="history-trade-symbol">{trade.symbol || 'N/A'}</div>
                        <div className={`history-trade-direction ${trade.direction?.toLowerCase() || 'unknown'}`}>
                          {trade.direction || 'ORDER'}
                        </div>
                        <div className="history-trade-ticket">Order: {trade.ticket || 'N/A'}</div>
                        <div style={{ fontSize: '9px', color: 'var(--text-secondary)', marginTop: '2px' }}>
                          {isPending && 'Pending Order'}
                          {isCanceled && 'Cancelled Order'}
                          {isFilled && 'Filled Order'}
                        </div>
                      </div>
                      
                      <div className="history-trade-center">
                        <div className="history-trade-price-row">
                          <span className="history-trade-label">Price:</span>
                          <span className="history-trade-value">{formatPrice(trade.price_open)}</span>
                        </div>
                        <div className="history-trade-price-row">
                          <span className="history-trade-label">Volume:</span>
                          <span className="history-trade-value">{formatPrice(trade.volume)}</span>
                        </div>
                        {trade.price_stoplimit && (
                          <div className="history-trade-price-row">
                            <span className="history-trade-label">Stop/Limit:</span>
                            <span className="history-trade-value">{formatPrice(trade.price_stoplimit)}</span>
                          </div>
                        )}
                      </div>
                      
                      <div className="history-trade-right">
                        <div className="history-trade-time">
                          {trade.time_setup ? formatDate(trade.time_setup) : 'N/A'}
                        </div>
                        {trade.time_done && trade.time_done !== trade.time_setup && (
                          <div className="history-trade-time" style={{ fontSize: '10px', marginTop: '4px' }}>
                            Done: {formatDate(trade.time_done)}
                          </div>
                        )}
                        <div className={`history-trade-status ${trade.status?.toLowerCase() || 'unknown'}`}>
                          {trade.status || 'UNKNOWN'}
                        </div>
                      </div>
                    </div>
                  </div>
                )
              }
              
              // Regular trade display
              const direction = getDirection(trade)
              const profit = trade.profit || trade.profit_loss || 0
              const isProfit = profit >= 0
              const isAborted = trade.status === 'ABORTED'
              
              return (
                <div key={trade.ticket || trade.id} className="history-trade-item">
                  <div className="history-trade-main">
                    <div className="history-trade-left">
                      <div className="history-trade-symbol">{trade.symbol || trade.instrument || 'N/A'}</div>
                      <div className={`history-trade-direction ${direction.toLowerCase()}`}>
                        {direction}
                      </div>
                      <div className="history-trade-ticket">Ticket: {trade.ticket || 'N/A'}</div>
                      {trade.description && (
                        <div className="history-trade-description" style={{ 
                          fontSize: '9px', 
                          color: 'var(--text-secondary)', 
                          fontStyle: 'italic',
                          marginTop: '1px',
                          lineHeight: '1.2',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                          maxWidth: '200px'
                        }}>
                          {trade.description}
                        </div>
                      )}
                    </div>
                    
                    <div className="history-trade-center">
                      <div className="history-trade-price-row">
                        <span className="history-trade-label">Open:</span>
                        <span className="history-trade-value">{formatPrice(trade.price_open)}</span>
                      </div>
                      {!isAborted && (
                        <div className="history-trade-price-row">
                          <span className="history-trade-label">Close:</span>
                          <span className="history-trade-value">{formatPrice(trade.price_current || trade.price_close)}</span>
                        </div>
                      )}
                      <div className="history-trade-price-row">
                        <span className="history-trade-label">Volume:</span>
                        <span className="history-trade-value">{formatPrice(trade.volume || trade.lots)}</span>
                      </div>
                    </div>
                    
                    <div className="history-trade-right">
                      {!isAborted && (
                        <div className={`history-trade-profit ${isProfit ? 'positive' : 'negative'}`}>
                          {formatProfit(profit)}
                        </div>
                      )}
                      {isAborted && (
                        <div className="history-trade-profit" style={{ color: 'var(--text-secondary)' }}>
                          $0.00
                        </div>
                      )}
                      <div className="history-trade-time">
                        {(trade.close_time || trade.closeTime) ? formatDate(trade.close_time || trade.closeTime) : formatDate(trade.open_time)}
                      </div>
                      {isAborted && (
                        <div className="history-trade-status aborted">
                          {trade.orderType === 'MARKET' ? 'Market Aborted' : 'Aborted'}
                        </div>
                      )}
                      {!isAborted && (trade.close_time || trade.closeTime) && (
                        <div className="history-trade-status closed">Closed</div>
                      )}
                      {!isAborted && !trade.close_time && !trade.closeTime && (
                        <div className="history-trade-status open">Open</div>
                      )}
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}

export default History

