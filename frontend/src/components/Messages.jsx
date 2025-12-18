import React, { useState, useEffect } from 'react'
import { api } from '../api'

function Messages({ accountId, trades = [], onCloseTrade, onRefresh }) {
  const [botMessages, setBotMessages] = useState([])
  const [userMessages, setUserMessages] = useState([])
  const [activeTab, setActiveTab] = useState(null) // null, 'bot', 'user', 'trades', or 'closedTrades'
  const [isFullscreenChart, setIsFullscreenChart] = useState(false)

  const [closedTrades, setClosedTrades] = useState([])
  
  // Load closed trades and messages when accountId changes
  useEffect(() => {
    if (accountId) {
      loadClosedTrades()
      loadBotMessages()
      loadUserMessages()
      
      // Poll for new messages every 5 seconds
      const interval = setInterval(() => {
        loadBotMessages()
        loadUserMessages()
        loadClosedTrades()
      }, 5000)
      
      return () => clearInterval(interval)
    }
  }, [accountId])
  
  const loadBotMessages = async () => {
    if (!accountId) return
    try {
      const data = await api.getBotMessages(accountId, 100)
      const messages = (data?.messages || []).map(msg => {
        const timestamp = msg.timestamp ? new Date(msg.timestamp).toLocaleString() : ''
        const level = msg.level || 'INFO'
        const type = msg.type || 'info'
        return `${timestamp} [${level}] ${msg.text}`
      })
      setBotMessages(messages)
    } catch (error) {
      console.error('Failed to load bot messages:', error)
      setBotMessages([])
    }
  }
  
  const loadUserMessages = async () => {
    if (!accountId) return
    try {
      const data = await api.getUserMessages(accountId, 100)
      const messages = (data?.messages || []).map(msg => {
        const timestamp = msg.timestamp ? new Date(msg.timestamp).toLocaleString() : ''
        const type = msg.type || 'note'
        return `${timestamp} [${type.toUpperCase()}] ${msg.text}`
      })
      setUserMessages(messages)
    } catch (error) {
      console.error('Failed to load user messages:', error)
      setUserMessages([])
    }
  }
  
  const loadClosedTrades = async () => {
    if (!accountId) return
    try {
      const historyData = await api.getTradeHistory(accountId, 7) // Last 7 days for closed trades
      setClosedTrades(historyData?.trades || [])
    } catch (error) {
      console.error('Failed to load closed trades:', error)
      setClosedTrades([]) // Empty array on error - no mock data
    }
  }

  // Use real trades from props - no mock data
  const displayOpenTrades = trades || [];
  const displayClosedTrades = closedTrades;

  const clearClosedTrades = () => {
    setClosedTrades([])
  }

  // Detect fullscreen chart
  useEffect(() => {
    const checkFullscreen = () => {
      const fullscreenChart = document.querySelector('.chart-wrapper.fullscreen')
      setIsFullscreenChart(!!fullscreenChart)
    }
    
    checkFullscreen()
    
    const observer = new MutationObserver(checkFullscreen)
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['class']
    })
    
    window.addEventListener('resize', checkFullscreen)
    
    return () => {
      observer.disconnect()
      window.removeEventListener('resize', checkFullscreen)
    }
  }, [])

  // Adjust chart position when popup opens/closes to prevent covering
  useEffect(() => {
    const adjustChartForPopup = () => {
      const fullscreenChart = document.querySelector('.chart-wrapper.fullscreen')
      if (!fullscreenChart) return

      const header = document.querySelector('.topbar')
      const headerHeight = header ? header.offsetHeight : 0
      const popupHeight = (activeTab && activeTab !== 'trades' && activeTab !== 'closedTrades') ? 350 : ((activeTab === 'trades' || activeTab === 'closedTrades') ? 400 : 0) // Popup height when open
      const tabsHeight = 40 // Height of message tabs at bottom
      
      if (activeTab && isFullscreenChart) {
        // Move chart up to make room for popup
        fullscreenChart.style.height = `calc(100vh - ${headerHeight}px - ${popupHeight}px - ${tabsHeight}px)`
        fullscreenChart.style.marginBottom = `${popupHeight + tabsHeight}px`
      } else if (isFullscreenChart) {
        // Restore chart to full height when popup is closed
        fullscreenChart.style.height = `calc(100vh - ${headerHeight}px - ${tabsHeight}px)`
        fullscreenChart.style.marginBottom = `${tabsHeight}px`
      }
    }

    // Use a small delay to ensure DOM is updated
    const timeoutId = setTimeout(adjustChartForPopup, 10)
    
    return () => clearTimeout(timeoutId)
  }, [activeTab, isFullscreenChart])

  const clearBotMessages = () => {
    setBotMessages([])
  }

  const clearUserMessages = () => {
    setUserMessages([])
  }

  const handleTabClick = (tab) => {
    if (activeTab === tab) {
      setActiveTab(null) // Close if clicking the same tab that's already open
    } else {
      setActiveTab(tab) // Switch to the selected tab (keep popup open)
    }
  }

  return (
    <>
      {/* Message tabs at bottom */}
      <div className="messages-tabs" onClick={(e) => e.stopPropagation()}>
        <button 
          className={`message-tab ${activeTab === 'bot' ? 'active' : ''}`}
          onClick={(e) => {
            e.stopPropagation()
            handleTabClick('bot')
          }}
        >
          Bot Messages
        </button>
        <button 
          className={`message-tab ${activeTab === 'user' ? 'active' : ''}`}
          onClick={(e) => {
            e.stopPropagation()
            handleTabClick('user')
          }}
        >
          User Messages
        </button>
        <button 
          className={`message-tab ${activeTab === 'trades' ? 'active' : ''}`}
          onClick={(e) => {
            e.stopPropagation()
            handleTabClick('trades')
          }}
        >
          Open Trades
        </button>
        <button 
          className={`message-tab ${activeTab === 'closedTrades' ? 'active' : ''}`}
          onClick={(e) => {
            e.stopPropagation()
            handleTabClick('closedTrades')
          }}
        >
          Closed Trades
        </button>
      </div>

      {/* Popup modal for messages */}
      {activeTab && (
        <div className="messages-popup-overlay" onClick={() => setActiveTab(null)}>
          <div className="messages-popup" onClick={(e) => e.stopPropagation()} style={{ maxHeight: '70vh' }}>
            <div className="messages-popup-header">
              <div className="messages-popup-title">
                {activeTab === 'bot' ? 'Bot Messages' : activeTab === 'user' ? 'User Messages' : activeTab === 'trades' ? 'Open Trades' : 'Closed Trades'}
              </div>
              <div className="messages-popup-actions">
                {activeTab === 'closedTrades' && displayClosedTrades.length > 0 && (
                  <button 
                    className="btn btn-secondary" 
                    onClick={(e) => {
                      e.stopPropagation()
                      clearClosedTrades()
                    }}
                    style={{ fontSize: '11px', padding: '4px 8px', marginRight: '8px' }}
                    title="Clear closed trades"
                  >
                    Clear
                  </button>
                )}
                {activeTab !== 'trades' && activeTab !== 'closedTrades' && (
                  <button 
                    className="btn btn-secondary" 
                    onClick={activeTab === 'bot' ? clearBotMessages : clearUserMessages}
                    style={{ fontSize: '11px', padding: '4px 8px' }}
                  >
                    Clear
                  </button>
                )}
                <button 
                  className="btn btn-secondary" 
                  onClick={(e) => {
                    e.stopPropagation()
                    setActiveTab(null)
                  }}
                  style={{ fontSize: '11px', padding: '4px 8px' }}
                >
                  <i className="fa-solid fa-times"></i>
                </button>
              </div>
            </div>
            <div className="messages-popup-content" key={activeTab}>
              {activeTab === 'trades' ? (
                displayOpenTrades.length === 0 ? (
                  <div style={{ color: 'var(--text-secondary)', fontSize: '12px', padding: '8px' }}>No open trades</div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
                    {displayOpenTrades.map((trade) => (
                      <div 
                        key={trade.ticket} 
                        style={{ 
                          padding: '4px 8px', 
                          background: 'var(--bg-secondary)', 
                          borderRadius: '4px',
                          border: '1px solid var(--border-color)',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          minHeight: '32px'
                        }}
                      >
                        <div style={{ flex: 1, display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                          <span style={{ 
                            fontWeight: '600', 
                            color: trade.direction === 'BUY' ? '#10b981' : '#ef4444',
                            fontSize: '11px',
                            minWidth: '35px'
                          }}>
                            {trade.direction}
                          </span>
                          <span style={{ color: 'var(--text-color)', fontSize: '11px', minWidth: '60px' }}>
                            {trade.symbol || 'N/A'}
                          </span>
                          <span style={{ color: 'var(--text-secondary)', fontSize: '10px', minWidth: '50px' }}>
                            #{trade.ticket}
                          </span>
                          {trade.description && (
                            <span style={{ fontSize: '10px', color: 'var(--text-secondary)', fontStyle: 'italic', maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                              {trade.description}
                            </span>
                          )}
                          <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '70px' }}>
                            O: {trade.price_open?.toFixed(2) || 'N/A'}
                          </span>
                          <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '70px' }}>
                            C: {trade.price_current?.toFixed(2) || 'N/A'}
                          </span>
                          <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '50px' }}>
                            V: {trade.volume || 'N/A'}
                          </span>
                          <span style={{ 
                            color: (trade.profit || 0) >= 0 ? '#10b981' : '#ef4444',
                            fontSize: '11px',
                            fontWeight: '600',
                            minWidth: '70px'
                          }}>
                            ${(trade.profit || 0).toFixed(2)}
                          </span>
                        </div>
                        {onCloseTrade && (
                          <button
                            className="btn btn-secondary"
                            onClick={async (e) => {
                              e.stopPropagation()
                              try {
                                if (trade.direction === 'BUY') {
                                  await onCloseTrade('closeBuys')
                                } else {
                                  await onCloseTrade('closeSells')
                                }
                                if (onRefresh) onRefresh()
                              } catch (error) {
                                console.error('Error closing trade:', error)
                              }
                            }}
                            style={{ 
                              padding: '2px 6px', 
                              fontSize: '10px',
                              minWidth: 'auto',
                              marginLeft: '8px',
                              height: '24px',
                              lineHeight: '1'
                            }}
                            title="Close Position"
                          >
                            <i className="fa-solid fa-times"></i>
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )
              ) : activeTab === 'closedTrades' ? (
                displayClosedTrades.length === 0 ? (
                  <div style={{ color: 'var(--text-secondary)', fontSize: '12px', padding: '8px' }}>No closed trades</div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
                    {displayClosedTrades.map((trade) => (
                      <div 
                        key={trade.ticket} 
                        style={{ 
                          padding: '4px 8px', 
                          background: 'var(--bg-secondary)', 
                          borderRadius: '4px',
                          border: '1px solid var(--border-color)',
                          minHeight: '32px'
                        }}
                      >
                        <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                          <span style={{ 
                            fontWeight: '600', 
                            color: trade.direction === 'BUY' ? '#10b981' : '#ef4444',
                            fontSize: '11px',
                            minWidth: '35px'
                          }}>
                            {trade.direction}
                          </span>
                          <span style={{ color: 'var(--text-color)', fontSize: '11px', minWidth: '60px' }}>
                            {trade.symbol || 'N/A'}
                          </span>
                          <span style={{ color: 'var(--text-secondary)', fontSize: '10px', minWidth: '50px' }}>
                            #{trade.ticket}
                          </span>
                          {trade.description && (
                            <span style={{ fontSize: '10px', color: 'var(--text-secondary)', fontStyle: 'italic', maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                              {trade.description}
                            </span>
                          )}
                          <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '70px' }}>
                            O: {trade.price_open?.toFixed(2) || 'N/A'}
                          </span>
                          <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '70px' }}>
                            Cl: {trade.price_close?.toFixed(2) || 'N/A'}
                          </span>
                          <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '50px' }}>
                            V: {trade.volume || 'N/A'}
                          </span>
                          <span style={{ 
                            color: (trade.profit || 0) >= 0 ? '#10b981' : '#ef4444',
                            fontSize: '11px',
                            fontWeight: '600',
                            minWidth: '70px'
                          }}>
                            ${(trade.profit || 0).toFixed(2)}
                          </span>
                          {trade.closeTime && (
                            <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '120px' }}>
                              {trade.closeTime}
                            </span>
                          )}
                          {trade.duration && (
                            <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '60px' }}>
                              {trade.duration}
                            </span>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )
              ) : (activeTab === 'bot' ? botMessages : userMessages).length === 0 ? (
                <div style={{ color: 'var(--text-secondary)', fontSize: '12px', padding: '8px' }}>No messages</div>
              ) : (
                (activeTab === 'bot' ? botMessages : userMessages).map((msg, idx) => (
                  <div key={idx} className="message-item">{msg}</div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Legacy messages div for compatibility (hidden) */}
      <div className="messages" style={{ display: 'none' }}></div>
    </>
  )
}

export default Messages
