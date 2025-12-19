import React, { useState, useEffect, useRef } from 'react'
import Chart from './Chart'
import ChatInput from './ChatInput'
import TradeView from './TradeView'
import TradingNews from './TradingNews'
import AlwaysLiveChart from './AlwaysLiveChart'
import { api } from '../api'

const TRADING_PAIRS = [
  // Major Forex Pairs
  { category: 'Major Forex', pairs: ['EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF', 'AUDUSD', 'USDCAD', 'NZDUSD'] },
  // Minor Forex Pairs
  { category: 'Minor Forex', pairs: ['EURGBP', 'EURJPY', 'GBPJPY', 'AUDNZD', 'AUDCAD', 'CADCHF', 'EURAUD'] },
  // Exotic Forex Pairs
  { category: 'Exotic Forex', pairs: ['USDZAR', 'USDMXN', 'USDTRY', 'USDSEK', 'USDNOK', 'USDDKK'] },
  // Commodities
  { category: 'Commodities', pairs: ['XAUUSD', 'XAGUSD', 'XPDUSD', 'XPTUSD', 'OILUSD', 'NGASUSD'] },
  // Indices
  { category: 'Indices', pairs: ['US30', 'US500', 'NAS100', 'UK100', 'GER30', 'FRA40', 'JPN225'] },
  // Cryptocurrencies
  { category: 'Crypto', pairs: ['BTCUSD', 'ETHUSD', 'LTCUSD', 'XRPUSD', 'BCHUSD', 'ADAUSD'] },
]

function Home({ accountId, accountInfo, currentPrice, trades = [], symbol: propSymbol = 'XAUUSD', onRefresh, onNavigateToCharts }) {
  // Trade page symbol (separate from charts page)
  const [tradePageSymbol, setTradePageSymbol] = useState(propSymbol)
  const [settingsLoaded, setSettingsLoaded] = useState(false)
  // Trade page indicators (separate from charts page) - declared early to avoid reference errors
  const [tradePageIndicators, setTradePageIndicators] = useState([])
  // Trade page chart theme
  const [tradePageChartTheme, setTradePageChartTheme] = useState(() => {
    const saved = localStorage.getItem('tradePageChartTheme')
    return saved || 'dark'
  })
  
  // Load trade page settings from database on mount
  useEffect(() => {
    const loadSettings = async () => {
      try {
        const settings = await api.getTradePageSettings()
        if (settings && settings.symbol) {
          setTradePageSymbol(settings.symbol)
          setTradePageIndicators(settings.indicators || [])
        }
      } catch (error) {
        console.error('Error loading trade page settings from database:', error)
        // Fallback to localStorage
        const saved = localStorage.getItem('tradePageSymbol')
        if (saved) {
          setTradePageSymbol(saved)
        }
        const savedIndicators = localStorage.getItem('tradePageChartIndicators')
        if (savedIndicators) {
          try {
            setTradePageIndicators(JSON.parse(savedIndicators))
          } catch (e) {
            console.error('Error loading indicators from localStorage:', e)
          }
        }
      } finally {
        setSettingsLoaded(true)
      }
    }
    loadSettings()
  }, [])
  
  // Save trade page settings to database whenever they change (debounced)
  useEffect(() => {
    if (!settingsLoaded) return // Don't save on initial load
    
    const saveTimeout = setTimeout(async () => {
      try {
        await api.saveTradePageSettings(tradePageSymbol, tradePageIndicators)
        // Also save to localStorage as backup
        localStorage.setItem('tradePageSymbol', tradePageSymbol)
        localStorage.setItem('tradePageChartIndicators', JSON.stringify(tradePageIndicators))
      } catch (error) {
        console.error('Error saving trade page settings to database:', error)
        // Fallback to localStorage only
        localStorage.setItem('tradePageSymbol', tradePageSymbol)
        localStorage.setItem('tradePageChartIndicators', JSON.stringify(tradePageIndicators))
      }
    }, 1000) // Debounce by 1 second
    
    return () => clearTimeout(saveTimeout)
  }, [tradePageSymbol, tradePageIndicators, settingsLoaded])

  const [chatMessages, setChatMessages] = useState([])
  const [isProcessing, setIsProcessing] = useState(false)
  const [volume, setVolume] = useState(0.01)
  const [volumeInput, setVolumeInput] = useState('0.01')
  const [isVolumeEditing, setIsVolumeEditing] = useState(false)
  const [useStop, setUseStop] = useState(false)
  const [livePrice, setLivePrice] = useState(currentPrice || 4299.50)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [showIndicatorsModal, setShowIndicatorsModal] = useState(false)
  const [showSymbolSelector, setShowSymbolSelector] = useState(false)
  const [showLockedChartSelector, setShowLockedChartSelector] = useState(false)
  const [showOpenTrades, setShowOpenTrades] = useState(false)
  const [contextMenu, setContextMenu] = useState({ show: false, x: 0, y: 0 })
  const [fullscreenSymbol, setFullscreenSymbol] = useState(null) // Store symbol when going fullscreen
  const [userQuotes, setUserQuotes] = useState([]) // User's selected quotes
  const [symbolInput, setSymbolInput] = useState('') // Input for symbol search
  const [showSymbolDropdown, setShowSymbolDropdown] = useState(false)
  const chartAreaRef = useRef(null)
  const symbolSelectorRef = useRef(null)
  
  // Load user quotes for symbol selector
  useEffect(() => {
    const loadUserQuotes = async () => {
      try {
        const quotes = await api.getUserQuotes()
        setUserQuotes(quotes)
      } catch (error) {
        console.error('Error loading user quotes:', error)
        // Fallback to empty array
        setUserQuotes([])
      }
    }
    loadUserQuotes()
  }, [])

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (symbolSelectorRef.current && !symbolSelectorRef.current.contains(event.target)) {
        setShowSymbolDropdown(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
    }
  }, [])
  
  // On Home page, show news related to user's trading pairs
  if (!accountId) {
    return (
      <div className="home-view">
        <TradingNews />
      </div>
    )
  }
  
  // If accountId is provided, this is the Trade page - show full trading interface

  const handleChatSend = async (message) => {
    // Add user message
    const userMessage = { role: 'user', content: message, timestamp: Date.now() }
    setChatMessages(prev => [...prev, userMessage])
    setIsProcessing(true)

    try {
      // TODO: Connect to AI backend endpoint
      // For now, simulate AI response
      await new Promise(resolve => setTimeout(resolve, 500))
      
      // Simple command parsing (will be replaced with AI)
      const lowerMessage = message.toLowerCase()
      let response = ''
      
      if (lowerMessage.includes('start') || lowerMessage.includes('begin')) {
        await api.start(accountId)
        response = 'Bot started successfully.'
      } else if (lowerMessage.includes('stop')) {
        await api.stop(accountId)
        response = 'Bot stopped successfully.'
      } else if (lowerMessage.includes('pause')) {
        await api.pause(accountId)
        response = 'Bot paused successfully.'
      } else if (lowerMessage.includes('buy') || lowerMessage.includes('long')) {
        await api.buy(accountId)
        response = 'Buy order placed.'
      } else if (lowerMessage.includes('sell') || lowerMessage.includes('short')) {
        await api.sell(accountId)
        response = 'Sell order placed.'
      } else if (lowerMessage.includes('close all')) {
        await api.closeAll(accountId)
        response = 'All positions closed.'
      } else if (lowerMessage.includes('close buys')) {
        await api.closeBuys(accountId)
        response = 'All buy positions closed.'
      } else if (lowerMessage.includes('close sells')) {
        await api.closeSells(accountId)
        response = 'All sell positions closed.'
      } else {
        response = `I understand you want to "${message}". This feature will be connected to an AI assistant soon. For now, you can use commands like "start", "stop", "buy", "sell", "close all", etc.`
      }

      const aiMessage = { role: 'assistant', content: response, timestamp: Date.now() }
      setChatMessages(prev => [...prev, aiMessage])
    } catch (error) {
      const errorMessage = { role: 'assistant', content: `Error: ${error.message}`, timestamp: Date.now() }
      setChatMessages(prev => [...prev, errorMessage])
    } finally {
      setIsProcessing(false)
    }
  }

  const symbolInfo = {
    'XAUUSD': { name: 'E-Micro US Dollar', pair: 'USD.M6' },
    'EURUSD': { name: 'EUR/USD', pair: 'EURUSD' },
    'GBPUSD': { name: 'GBP/USD', pair: 'GBPUSD' }
  }

  const currentSymbolInfo = symbolInfo[tradePageSymbol] || { name: tradePageSymbol, pair: tradePageSymbol }

  const handleBuy = async () => {
    try {
      await api.buy(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Buy error:', error)
    }
  }

  const handleSell = async () => {
    try {
      await api.sell(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Sell error:', error)
    }
  }

  const handleCloseBuys = async () => {
    try {
      await api.closeBuys(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Close buys error:', error)
    }
  }

  const handleCloseSells = async () => {
    try {
      await api.closeSells(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Close sells error:', error)
    }
  }

  const handleCloseAll = async () => {
    try {
      await api.closeAll(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Close all error:', error)
    }
  }

  const handleUseStop = () => {
    setUseStop(!useStop)
    // TODO: Implement use stop functionality
  }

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

  const totalProfit = trades.reduce((sum, trade) => sum + (trade.profit || 0), 0)
  const [isPaused, setIsPaused] = useState(false)

  const handleVolumeUp = () => {
    const newVolume = volume + 0.01
    setVolume(newVolume)
    setVolumeInput(newVolume.toFixed(2))
  }

  const handleVolumeDown = () => {
    const newVolume = Math.max(0.01, volume - 0.01)
    setVolume(newVolume)
    setVolumeInput(newVolume.toFixed(2))
  }

  const handleVolumeFocus = (e) => {
    setIsVolumeEditing(true)
    setVolumeInput('') // Clear the input when clicked
  }

  const handleVolumeChange = (e) => {
    const inputValue = e.target.value
    setVolumeInput(inputValue) // Update input as user types
  }

  const handleVolumeKeyDown = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      e.target.blur() // Trigger blur which will validate and save
    }
  }

  const handleVolumeBlur = (e) => {
    setIsVolumeEditing(false)
    const inputValue = e.target.value.trim()
    
    if (inputValue === '') {
      // If empty, restore the previous volume
      setVolumeInput(volume.toFixed(2))
      return
    }
    
    const value = parseFloat(inputValue)
    if (isNaN(value) || value < 0.01) {
      // If invalid, restore the old volume
      setVolumeInput(volume.toFixed(2))
      if (isNaN(value) || value < 0.01) {
        setVolume(0.01)
        setVolumeInput('0.01')
      }
    } else {
      // If valid, save the new value
      setVolume(value)
      setVolumeInput(value.toFixed(2))
    }
  }

  const quickVolumeOptions = [0.01, 0.02, 0.05, 0.1, 0.2]
  
  const handleQuickVolume = (increment) => {
    const newVolume = volume + increment
    setVolume(newVolume)
    setVolumeInput(newVolume.toFixed(2))
    setIsVolumeEditing(false)
  }

  // New hedge/recovery handlers
  const [silentMode, setSilentMode] = useState(false)
  const [oppMode, setOppMode] = useState(false)

  const handleHedge = async () => {
    try {
      // TODO: Implement hedge functionality
      console.log('Hedge clicked')
    } catch (error) {
      console.error('Hedge error:', error)
    }
  }

  const handleHedgedPause = async () => {
    try {
      await api.hedgePause({ account_id: accountId })
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Hedged pause error:', error)
    }
  }

  const handleQuickRecovery = async () => {
    try {
      await api.quickRecovery(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Quick recovery error:', error)
    }
  }

  const handleUltimateHedge = async () => {
    try {
      // TODO: Implement ultimate hedge functionality
      console.log('Ultimate Hedge clicked')
    } catch (error) {
      console.error('Ultimate hedge error:', error)
    }
  }

  const handleAutoHedge = async () => {
    try {
      // TODO: Implement auto hedge functionality
      console.log('Auto Hedge clicked')
    } catch (error) {
      console.error('Auto hedge error:', error)
    }
  }

  const handleSilentToggle = async () => {
    try {
      await api.silentToggle(accountId)
      setSilentMode(!silentMode)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Silent toggle error:', error)
    }
  }

  const handleOppToggle = () => {
    setOppMode(!oppMode)
    // TODO: Implement opp mode functionality
  }

  const handlePauseToggle = async () => {
    if (isPaused) {
      await api.play(accountId)
    } else {
      await api.pause(accountId)
    }
    setIsPaused(!isPaused)
    if (onRefresh) onRefresh()
  }

  // Update live price when currentPrice prop changes
  useEffect(() => {
    if (currentPrice) {
      setLivePrice(currentPrice)
    }
  }, [currentPrice])

  // Calculate prices for display
  const sellPrice = sellTrades.length > 0 
    ? (sellTrades[0].price_current || sellTrades[0].price_open)?.toFixed(2) 
    : livePrice?.toFixed(2) || '0.00'
  const buyPrice = buyTrades.length > 0 
    ? (buyTrades[0].price_current || buyTrades[0].price_open)?.toFixed(2) 
    : livePrice?.toFixed(2) || '0.00'

  // Handle right-click on chart
  const handleChartContextMenu = (e) => {
    e.preventDefault()
    setContextMenu({ show: true, x: e.clientX, y: e.clientY })
  }

  // Close context menu when clicking outside
  useEffect(() => {
    const handleClickOutside = () => {
      setContextMenu({ show: false, x: 0, y: 0 })
    }
    if (contextMenu.show) {
      document.addEventListener('click', handleClickOutside)
      return () => document.removeEventListener('click', handleClickOutside)
    }
  }, [contextMenu.show])

  // Toggle fullscreen - navigate to Charts page
  const toggleFullscreen = () => {
    if (!isFullscreen) {
      // Going fullscreen - store current symbol and navigate to Charts page
      setFullscreenSymbol(tradePageSymbol)
      
      // Store trade page chart data for Charts page
      const tradePageChartData = {
        symbol: tradePageSymbol,
        indicators: tradePageIndicators,
        fromTradePage: true
      }
      localStorage.setItem('tradePageChartData', JSON.stringify(tradePageChartData))
      
      // Navigate to Charts page
      if (onNavigateToCharts) {
        onNavigateToCharts('Charts')
      }
    } else {
      // Minimizing - handled by ChartsView when it detects the chart should return to Trade page
      setIsFullscreen(false)
    }
    setContextMenu({ show: false, x: 0, y: 0 })
  }

  // Toggle indicators modal
  const toggleIndicators = () => {
    setShowIndicatorsModal(!showIndicatorsModal)
    setContextMenu({ show: false, x: 0, y: 0 })
  }

  // Handle symbol change
  const handleSymbolChange = (newSymbol) => {
    setTradePageSymbol(newSymbol)
    setShowSymbolSelector(false)
    setContextMenu({ show: false, x: 0, y: 0 })
  }

  // Add/remove indicators
  const addIndicator = (indicatorId) => {
    if (!tradePageIndicators.includes(indicatorId)) {
      setTradePageIndicators([...tradePageIndicators, indicatorId])
    }
  }

  const removeIndicator = (indicatorId) => {
    setTradePageIndicators(tradePageIndicators.filter(id => id !== indicatorId))
  }

  // Get available indicators from Settings
  const selectedIndicators = JSON.parse(localStorage.getItem('selectedIndicators') || '[]')
  const availableIndicators = [
    { id: 'sma', name: 'Simple Moving Average (SMA)' },
    { id: 'ema', name: 'Exponential Moving Average (EMA)' },
    { id: 'rsi', name: 'Relative Strength Index (RSI)' },
    { id: 'macd', name: 'MACD' },
    { id: 'bollinger', name: 'Bollinger Bands' },
    { id: 'stochastic', name: 'Stochastic Oscillator' },
    { id: 'adx', name: 'Average Directional Index (ADX)' },
    { id: 'atr', name: 'Average True Range (ATR)' },
    { id: 'fibonacci', name: 'Fibonacci Retracement' },
    { id: 'support_resistance', name: 'Support/Resistance Lines' },
  ]

  const filteredAvailableIndicators = availableIndicators.filter(ind => 
    selectedIndicators.includes(ind.id) && !tradePageIndicators.includes(ind.id)
  )

  return (
    <div className="home-view trade-page">
      {/* Stats Bar - Show in both normal and fullscreen mode */}
      <div className={`stats-bar ${isFullscreen ? 'stats-bar-fullscreen' : ''}`}>
        <div className="stat-card">
          <span className="stat-label">BALANCE:</span>
          <span className="stat-value">$ {accountInfo?.balance?.toFixed(2) || '0.00'}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">EQUITY:</span>
          <span className="stat-value green">$ {(() => {
            // Calculate equity dynamically: balance + sum of all open trades' floating profit/loss
            const balance = accountInfo?.balance || 0
            const floatingProfit = trades.reduce((sum, trade) => {
              return sum + (parseFloat(trade.profit) || 0)
            }, 0)
            const calculatedEquity = balance + floatingProfit
            
            // Use calculated equity to ensure real-time updates with open trades
            // Fallback to accountInfo.equity if balance is not available
            return (calculatedEquity || accountInfo?.equity || 0).toFixed(2)
          })()}</span>
        </div>

        <div className="market-status">
          <span>BULLISH</span>
        </div>
        
        <div 
          className="trade-symbol-selector-container"
          ref={symbolSelectorRef}
          style={{ position: 'relative' }}
        >
          <div 
            className="trade-symbol-badge trade-symbol-selector"
            onClick={() => setShowSymbolDropdown(!showSymbolDropdown)}
            style={{ cursor: 'pointer', userSelect: 'none' }}
          >
            {tradePageSymbol}
            <i className="fa-solid fa-chevron-down" style={{ marginLeft: '8px', fontSize: '12px' }}></i>
          </div>
          
          {showSymbolDropdown && (
            <div 
              className="symbol-dropdown"
              style={{
                position: 'absolute',
                top: '100%',
                left: 0,
                marginTop: '4px',
                backgroundColor: '#1a1a1a',
                border: '1px solid #333',
                borderRadius: '6px',
                minWidth: '200px',
                maxHeight: '300px',
                overflowY: 'auto',
                zIndex: 1000,
                boxShadow: '0 4px 12px rgba(0,0,0,0.3)'
              }}
            >
              <div style={{ padding: '8px' }}>
                <input
                  type="text"
                  placeholder="Search or type symbol..."
                  value={symbolInput}
                  onChange={(e) => {
                    setSymbolInput(e.target.value.toUpperCase())
                    setShowSymbolDropdown(true)
                  }}
                  onFocus={() => setShowSymbolDropdown(true)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && symbolInput.length >= 3) {
                      setTradePageSymbol(symbolInput)
                      setSymbolInput('')
                      setShowSymbolDropdown(false)
                    } else if (e.key === 'Escape') {
                      setShowSymbolDropdown(false)
                    }
                  }}
                  style={{
                    width: '100%',
                    padding: '8px',
                    backgroundColor: '#2a2a2a',
                    border: '1px solid #444',
                    borderRadius: '4px',
                    color: '#fff',
                    fontSize: '14px'
                  }}
                />
              </div>
              <div style={{ maxHeight: '250px', overflowY: 'auto' }}>
                {/* Show "Use [typed symbol]" option if user typed something not in list */}
                {symbolInput && symbolInput.length >= 3 && !userQuotes.includes(symbolInput) && (
                  <div
                    onClick={() => {
                      setTradePageSymbol(symbolInput)
                      setSymbolInput('')
                      setShowSymbolDropdown(false)
                    }}
                    style={{
                      padding: '10px 16px',
                      cursor: 'pointer',
                      backgroundColor: '#2a4a7a',
                      color: '#fff',
                      borderBottom: '1px solid #2a2a2a',
                      fontWeight: '600'
                    }}
                    onMouseEnter={(e) => {
                      e.target.style.backgroundColor = '#3a5a9a'
                    }}
                    onMouseLeave={(e) => {
                      e.target.style.backgroundColor = '#2a4a7a'
                    }}
                  >
                    Use "{symbolInput}"
                  </div>
                )}
                
                {/* Show filtered quotes */}
                {userQuotes
                  .filter(symbol => 
                    symbolInput === '' || symbol.includes(symbolInput)
                  )
                  .map(symbol => (
                    <div
                      key={symbol}
                      onClick={() => {
                        setTradePageSymbol(symbol)
                        setSymbolInput('')
                        setShowSymbolDropdown(false)
                      }}
                      style={{
                        padding: '10px 16px',
                        cursor: 'pointer',
                        backgroundColor: symbol === tradePageSymbol ? '#2a4a7a' : 'transparent',
                        color: symbol === tradePageSymbol ? '#fff' : '#ccc',
                        borderBottom: '1px solid #2a2a2a'
                      }}
                      onMouseEnter={(e) => {
                        if (symbol !== tradePageSymbol) {
                          e.target.style.backgroundColor = '#2a2a2a'
                        }
                      }}
                      onMouseLeave={(e) => {
                        if (symbol !== tradePageSymbol) {
                          e.target.style.backgroundColor = 'transparent'
                        }
                      }}
                    >
                      {symbol}
                    </div>
                  ))}
                {userQuotes.length === 0 && !symbolInput && (
                  <div style={{ padding: '16px', color: '#999', textAlign: 'center' }}>
                    No quotes selected. Go to Quotes page to add trading pairs.
                  </div>
                )}
                {userQuotes.length > 0 && symbolInput && userQuotes.filter(s => 
                  s.includes(symbolInput)
                ).length === 0 && symbolInput.length < 3 && (
                  <div style={{ padding: '16px', color: '#999', textAlign: 'center' }}>
                    Type at least 3 characters to use a custom symbol
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
        
        <button 
          className="btn btn-primary"
          onClick={() => setShowOpenTrades(!showOpenTrades)}
          style={{ marginLeft: 'auto' }}
        >
          {showOpenTrades ? 'Close Trades' : 'Open Trades'}
        </button>
      </div>

      {/* Main Workspace */}
      <div className="workspace">
        <div 
          className={`chart-area ${isFullscreen ? 'fullscreen' : ''}`}
          ref={chartAreaRef}
          onContextMenu={handleChartContextMenu}
          style={isFullscreen ? {
            position: 'fixed',
            top: 0,
            left: 0,
            width: '100vw',
            height: '100vh',
            zIndex: 10000
          } : {}}
        >
          <AlwaysLiveChart
            connectedAccountId={accountId}
            symbol={tradePageSymbol}
            currentPrice={livePrice}
            onPriceUpdate={setLivePrice}
            fullscreen={isFullscreen}
            theme={tradePageChartTheme}
            onThemeChange={(newTheme) => {
              setTradePageChartTheme(newTheme)
              localStorage.setItem('tradePageChartTheme', newTheme)
            }}
          />
          
          {/* Chart Overlay Controls */}
          <div className="chart-overlay-controls">
            <span className="chart-symbol-overlay">{tradePageSymbol}</span>
            <div className="chart-overlay-buttons">
              <button
                className="chart-btn-overlay"
                onClick={(e) => {
                  e.stopPropagation()
                  toggleIndicators()
                }}
                title="Manage Indicators"
              >
                <i className="fa-solid fa-chart-line"></i>
              </button>
              <button
                className="chart-btn-overlay"
                onClick={(e) => {
                  e.stopPropagation()
                  toggleFullscreen()
                }}
                title={isFullscreen ? "Minimize" : "Maximize"}
              >
                <i className={`fa-solid ${isFullscreen ? 'fa-compress' : 'fa-expand'}`}></i>
              </button>
            </div>
          </div>
        </div>

        <div className="sidebar">
          {/* BUY Trades - Above Price Box */}
          {buyTrades.length === 0 ? (
            <div className="no-trades-msg">No BUY trades</div>
          ) : (
            <div className="card-stack buy-trades-stack" style={{ maxHeight: '200px', overflowY: 'auto' }}>
              {buyTrades.map((trade) => (
                <div key={trade.ticket} className="trade-card">
                  <div className="trade-left">
                    <span className="trade-type">BUY</span>
                    <span className="trade-value">{trade.price_current?.toFixed(2) || trade.price_open?.toFixed(2) || '--'}</span>
                  </div>
                  <span className={`trade-profit ${(trade.profit || 0) >= 0 ? 'positive' : 'negative'}`}>
                    {(trade.profit || 0).toFixed(2)}
                  </span>
                  <button
                    className="trade-close-btn"
                    onClick={async (e) => {
                      e.stopPropagation()
                      e.preventDefault()
                      
                      const ticket = trade.ticket
                      
                      // Optimistically remove from UI immediately for instant feedback
                      // The WebSocket or refresh will update with accurate data
                      
                      try {
                        // Call API to close position - this should be instant
                        await api.closePosition(accountId, ticket)
                        
                        // Immediately refresh trades (force refresh, don't skip even if WS connected)
                        if (onRefresh) {
                          onRefresh()
                        }
                        
                        // Trigger immediate refresh of closed trades section with full trade data
                        console.log(`Dispatching tradeClosed event for ticket ${ticket}, accountId ${accountId}`)
                        window.dispatchEvent(new CustomEvent('tradeClosed', { 
                          detail: { 
                            ticket, 
                            accountId,
                            trade: trade // Pass full trade object for immediate display
                          } 
                        }))
                      } catch (error) {
                        console.error('Error closing trade:', error)
                        // Refresh anyway to get accurate state
                        if (onRefresh) {
                          onRefresh()
                        }
                      }
                    }}
                    title="Close Position"
                  >
                    <i className="fa-solid fa-times"></i>
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Price Box - Current Live Price */}
          <div className="price-box">{livePrice.toFixed(2)}</div>

          {/* SELL Trades - Below Price Box */}
          {sellTrades.length === 0 ? (
            <div className="no-trades-msg">No SELL trades</div>
          ) : (
            <div className="card-stack sell-trades-stack" style={{ maxHeight: '200px', overflowY: 'auto' }}>
              {sellTrades.map((trade) => (
                <div key={trade.ticket} className="trade-card">
                  <div className="trade-left">
                    <span className="trade-type">SELL</span>
                    <span className="trade-value">{trade.price_current?.toFixed(2) || trade.price_open?.toFixed(2) || '--'}</span>
                  </div>
                  <span className={`trade-profit ${(trade.profit || 0) >= 0 ? 'positive' : 'negative'}`}>
                    {(trade.profit || 0).toFixed(2)}
                  </span>
                  <button
                    className="trade-close-btn"
                    onClick={async (e) => {
                      e.stopPropagation()
                      e.preventDefault()
                      
                      const ticket = trade.ticket
                      
                      // Optimistically remove from UI immediately for instant feedback
                      // The WebSocket or refresh will update with accurate data
                      
                      try {
                        // Call API to close position - this should be instant
                        await api.closePosition(accountId, ticket)
                        
                        // Immediately refresh trades (force refresh, don't skip even if WS connected)
                        if (onRefresh) {
                          onRefresh()
                        }
                        
                        // Trigger immediate refresh of closed trades section with full trade data
                        console.log(`Dispatching tradeClosed event for ticket ${ticket}, accountId ${accountId}`)
                        window.dispatchEvent(new CustomEvent('tradeClosed', { 
                          detail: { 
                            ticket, 
                            accountId,
                            trade: trade // Pass full trade object for immediate display
                          } 
                        }))
                      } catch (error) {
                        console.error('Error closing trade:', error)
                        // Refresh anyway to get accurate state
                        if (onRefresh) {
                          onRefresh()
                        }
                      }
                    }}
                    title="Close Position"
                  >
                    <i className="fa-solid fa-times"></i>
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Top Action Buttons Row - Hedge/Recovery */}
          <div className="hedge-actions-grid">
            <div className="hedge-actions-left">
              <button className="hedge-btn btn-hedge" onClick={handleHedge}>
                Hedge
              </button>
              <button className="hedge-btn btn-quick-recovery" onClick={handleQuickRecovery}>
                Quick Recovery
              </button>
            </div>
            <div className="hedge-actions-middle">
              <button className="hedge-btn btn-hedged-pause" onClick={handleHedgedPause}>
                Hedged Pause
              </button>
              <button className="hedge-btn btn-ultimate-hedge" onClick={handleUltimateHedge}>
                Ultimate Hedge
              </button>
            </div>
            <div className="hedge-actions-right">
              <button className="hedge-btn btn-auto-hedge" onClick={handleAutoHedge}>
                Auto Hedge
              </button>
            </div>
            <div className="hedge-actions-center">
              <button className="action-btn btn-use-step" onClick={handleUseStop}>
                Use Step
              </button>
            </div>
          </div>

          {/* Middle Action Buttons Row - Close Buttons (Smaller) */}
          <div className="close-actions-row">
            <button className="action-btn btn-close-sells" onClick={handleCloseSells}>
              Close SELLS
            </button>
            <button className="action-btn btn-close-all" onClick={handleCloseAll}>
              Close ALL
            </button>
            <button className="action-btn btn-close-buys" onClick={handleCloseBuys}>
              Close BUYS
            </button>
          </div>

          {/* Main Trading Bar - Large BUY/SELL buttons */}
          <div className="trading-bar">
            <div className="trade-side-large trade-sell-large" onClick={handleSell}>
              <span style={{fontSize: '0.7rem', opacity: 0.8}}>SELL</span>
              <span>{sellPrice}</span>
            </div>
            <div className="stepper-center">
              <span className="step-arrow" onClick={handleVolumeUp}>^</span>
              <input
                type="number"
                className="step-val-input"
                value={isVolumeEditing ? volumeInput : volume.toFixed(2)}
                onChange={handleVolumeChange}
                onFocus={handleVolumeFocus}
                onBlur={handleVolumeBlur}
                onKeyDown={handleVolumeKeyDown}
                min="0.01"
                step="0.01"
              />
              <span className="step-arrow" onClick={handleVolumeDown}>v</span>
            </div>
            <div className="trade-side-large trade-buy-large" onClick={handleBuy}>
              <span style={{fontSize: '0.7rem', opacity: 0.8}}>BUY</span>
              <span>{buyPrice}</span>
            </div>
          </div>

          {/* Bottom Section - Mode Toggles and Quick Volume */}
          <div className="trading-bottom-section">
            {/* Mode Toggles */}
            <div className="mode-toggles">
              <button 
                className={`mode-toggle-btn ${silentMode ? 'active' : ''}`}
                onClick={handleSilentToggle}
              >
                Silent
              </button>
              <button 
                className={`mode-toggle-btn ${oppMode ? 'active' : ''}`}
                onClick={handleOppToggle}
              >
                Opp
              </button>
            </div>
            
            {/* Volume Quick Select */}
            <div className="volume-quick-select">
              {quickVolumeOptions.map((val) => (
                <button
                  key={val}
                  className="volume-quick-btn"
                  onClick={() => handleQuickVolume(val)}
                >
                  +{val}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Context Menu */}
      {contextMenu.show && (
        <div 
          className="chart-context-menu"
          style={{
            position: 'fixed',
            left: `${contextMenu.x}px`,
            top: `${contextMenu.y}px`,
            zIndex: 10001
          }}
          onClick={(e) => e.stopPropagation()}
        >
          <div 
            className="chart-context-menu-item"
            onClick={(e) => {
              e.stopPropagation()
              toggleIndicators()
            }}
          >
            <i className="fa-solid fa-chart-line"></i>
            <span>Manage Indicators</span>
          </div>
          <div 
            className="chart-context-menu-item"
            onClick={(e) => {
              e.stopPropagation()
              const newTheme = tradePageChartTheme === 'dark' ? 'light' : 'dark'
              setTradePageChartTheme(newTheme)
              localStorage.setItem('tradePageChartTheme', newTheme)
              setContextMenu({ show: false, x: 0, y: 0 })
            }}
          >
            <i className={`fa-solid ${tradePageChartTheme === 'dark' ? 'fa-sun' : 'fa-moon'}`}></i>
            <span>{tradePageChartTheme === 'dark' ? 'Light Mode' : 'Dark Mode'}</span>
          </div>
          <div 
            className="chart-context-menu-item"
            onClick={(e) => {
              e.stopPropagation()
              setShowSymbolSelector(true)
            }}
          >
            <i className="fa-solid fa-exchange-alt"></i>
            <span>Change Currency Pair</span>
          </div>
          <div 
            className="chart-context-menu-item"
            onClick={(e) => {
              e.stopPropagation()
              setShowLockedChartSelector(true)
              setContextMenu({ show: false, x: 0, y: 0 })
            }}
          >
            <i className="fa-solid fa-window-restore"></i>
            <span>Open Locked Chart</span>
          </div>
          <div 
            className="chart-context-menu-item"
            onClick={(e) => {
              e.stopPropagation()
              if (window.duplicateTradeController) {
                // Calculate position that doesn't overlap with existing locked trade controls
                const existingControllers = document.querySelectorAll('.floating-trade-controller.stuck')
                let newX = window.innerWidth - 350
                let newY = 100
                
                // Find a position that doesn't overlap
                if (existingControllers.length > 0) {
                  const controllerWidth = 300
                  const controllerHeight = 400
                  const spacing = 20
                  
                  // Try positions from right to left, top to bottom
                  let foundPosition = false
                  for (let xOffset = 0; xOffset < 500 && !foundPosition; xOffset += controllerWidth + spacing) {
                    for (let yOffset = 0; yOffset < window.innerHeight - 200 && !foundPosition; yOffset += controllerHeight + spacing) {
                      const testX = window.innerWidth - 350 - xOffset
                      const testY = 100 + yOffset
                      
                      // Check if this position overlaps with any existing controller
                      let overlaps = false
                      existingControllers.forEach(controller => {
                        const rect = controller.getBoundingClientRect()
                        if (testX < rect.right && testX + controllerWidth > rect.left &&
                            testY < rect.bottom && testY + controllerHeight > rect.top) {
                          overlaps = true
                        }
                      })
                      
                      if (!overlaps) {
                        newX = testX
                        newY = testY
                        foundPosition = true
                      }
                    }
                  }
                }
                
                window.duplicateTradeController({
                  symbol: tradePageSymbol,
                  attachedChartId: null,
                  position: { x: newX, y: newY },
                  volume: 0.01,
                  isStuck: true
                })
              }
              setContextMenu({ show: false, x: 0, y: 0 })
            }}
          >
            <i className="fa-solid fa-lock"></i>
            <span>Add Lock Trade Control</span>
          </div>
        </div>
      )}

      {/* Indicators Modal */}
      {showIndicatorsModal && (
        <div 
          className="indicators-modal-overlay"
          onClick={() => setShowIndicatorsModal(false)}
        >
          <div 
            className="indicators-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="indicators-modal-header">
              <h3>Manage Indicators</h3>
              <button 
                className="indicators-modal-close"
                onClick={() => setShowIndicatorsModal(false)}
              >
                <i className="fa-solid fa-times"></i>
              </button>
            </div>
            <div className="indicators-modal-content">
              <div className="indicators-section">
                <h4>Available Indicators</h4>
                <p style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '12px' }}>
                  Select indicators from Settings to make them available here.
                </p>
                <div className="indicators-list">
                  {filteredAvailableIndicators.length === 0 ? (
                    <div className="indicators-empty">
                      {selectedIndicators.length === 0 
                        ? 'No indicators selected. Go to Settings to select indicators.'
                        : 'All selected indicators are already on this chart.'}
                    </div>
                  ) : (
                    filteredAvailableIndicators.map(indicator => (
                      <div
                        key={indicator.id}
                        className="indicator-item"
                        onClick={() => addIndicator(indicator.id)}
                      >
                        <span>{indicator.name}</span>
                      </div>
                    ))
                  )}
                </div>
              </div>
              
              <div className="indicators-section">
                <h4>Active Indicators on This Chart</h4>
                <div className="indicators-list">
                  {tradePageIndicators.length > 0 ? (
                    tradePageIndicators.map(indicatorId => {
                      const indicator = availableIndicators.find(ind => ind.id === indicatorId)
                      return indicator ? (
                        <div
                          key={indicatorId}
                          className="indicator-item active"
                          onClick={() => removeIndicator(indicatorId)}
                        >
                          <span>{indicator.name}</span>
                          <i className="fa-solid fa-times"></i>
                        </div>
                      ) : null
                    })
                  ) : (
                    <div className="indicators-empty">No indicators added to this chart</div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Symbol Selector Modal */}
      {showSymbolSelector && (
        <div 
          className="chart-selector-overlay"
          onClick={() => setShowSymbolSelector(false)}
        >
          <div 
            className="chart-selector-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="chart-selector-header">
              <h3>Select Currency Pair</h3>
              <button 
                className="chart-selector-close"
                onClick={() => setShowSymbolSelector(false)}
              >
                <i className="fa-solid fa-times"></i>
              </button>
            </div>
            <div className="chart-selector-list">
              {TRADING_PAIRS.map((category) => (
                <div key={category.category} style={{ marginBottom: '16px' }}>
                  <h4 style={{ fontSize: '14px', fontWeight: '600', marginBottom: '8px', color: 'var(--text-color)' }}>
                    {category.category}
                  </h4>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                    {category.pairs.map((pair) => (
                      <div
                        key={pair}
                        className="chart-selector-item"
                        onClick={() => handleSymbolChange(pair)}
                        style={{ cursor: 'pointer' }}
                      >
                        <span className="chart-selector-symbol">{pair}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Open Trades Modal */}
      {showOpenTrades && (
        <div 
          className="messages-popup-overlay"
          onClick={() => setShowOpenTrades(false)}
        >
          <div 
            className="messages-popup"
            onClick={(e) => e.stopPropagation()}
            style={{ maxHeight: '70vh' }}
          >
            <div className="messages-popup-header">
              <div className="messages-popup-title">Open Trades</div>
              <div className="messages-popup-actions">
                <button 
                  className="btn btn-secondary" 
                  onClick={() => setShowOpenTrades(false)}
                  style={{ fontSize: '11px', padding: '4px 8px' }}
                >
                  Close
                </button>
              </div>
            </div>
            <div className="messages-popup-content">
              {trades.length === 0 ? (
                <div style={{ color: 'var(--text-secondary)', fontSize: '12px', padding: '8px' }}>No open trades</div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
                  {trades.map((trade) => (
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
                      <button
                        className="btn btn-secondary"
                        onClick={async (e) => {
                          e.stopPropagation()
                          try {
                            if (trade.direction === 'BUY') {
                              await api.closeBuys(accountId)
                            } else {
                              await api.closeSells(accountId)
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
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default Home
