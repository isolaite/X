import React, { useState, useEffect, useRef } from 'react'
import { BrowserRouter as Router, Routes, Route, useNavigate } from 'react-router-dom'
import { api, setAuth } from './api'
import Login from './components/Login'
import Accounts from './components/Accounts'
import Header from './components/Header'
import Home from './components/Home'
import Settings from './components/Settings'
import BotControls from './components/BotControls'
import ConfigPanels from './components/ConfigPanels'
import TradeList from './components/TradeList'
import Chart from './components/Chart'
import ChartsView from './components/ChartsView'
import FloatingCharts from './components/FloatingCharts'
import FloatingTradeControllers from './components/FloatingTradeControllers'
import Quotes from './components/Quotes'
import History from './components/History'
import Messages from './components/Messages'
import TradingControls from './components/TradingControls'
import Alerts from './components/Alerts'
import AIMessageTop from './components/AIMessageTop'
import TradingNews from './components/TradingNews'
import PriceTicker from './components/PriceTicker'
import OAuthCallback from './components/OAuthCallback'
import { initNewsManager, cleanupNewsManager } from './services/newsManager'

// Main App component with routing
function App() {
  return (
    <Router>
      <Routes>
        <Route path="/ctrader-callback" element={<OAuthCallback />} />
        <Route path="/*" element={<MainApp />} />
      </Routes>
    </Router>
  )
}

// Main application component (original App logic)
function MainApp() {
  // Check for saved credentials immediately (before first render)
  const [authed, setAuthed] = useState(() => {
    const savedAuth = localStorage.getItem('auth_credentials')
    if (savedAuth) {
      try {
        const { username, password } = JSON.parse(savedAuth)
        if (username && password) {
          // Set auth immediately if credentials exist
          setAuth(username, password)
          return true // Will be verified in useEffect
        }
      } catch (e) {
        localStorage.removeItem('auth_credentials')
      }
    }
    return false
  })
  const [accounts, setAccounts] = useState([])
  const [currentAccount, setCurrentAccount] = useState(null)
  const [trades, setTrades] = useState([])
  const [accountInfo, setAccountInfo] = useState(null)
  const [alerts, setAlerts] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState('Trade')
  const [currentPrice, setCurrentPrice] = useState(null)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [isCheckingAuth, setIsCheckingAuth] = useState(() => {
    // If we have saved credentials, we're checking auth
    return !!localStorage.getItem('auth_credentials')
  })
  const [isLoggingIn, setIsLoggingIn] = useState(false)
  const [isInitialLoading, setIsInitialLoading] = useState(false)
  const [userQuotes, setUserQuotes] = useState([])
  const addChartRef = useRef(null)
  
  // Get ticker settings from localStorage - make it reactive
  const getTickerSettings = () => {
    const saved = localStorage.getItem('tickerSettings')
    if (saved) {
      try {
        return JSON.parse(saved)
      } catch (e) {
        return { enabled: false, paused: false, position: 'top', visiblePairs: [], orderedPairs: [], speed: 1, updateInterval: 5000 }
      }
    }
    return { enabled: false, paused: false, position: 'top', visiblePairs: [], orderedPairs: [], speed: 1, updateInterval: 5000 }
  }
  
  const [tickerSettings, setTickerSettings] = useState(getTickerSettings)
  
  // Listen for ticker settings changes
  useEffect(() => {
    const handleStorageChange = () => {
      setTickerSettings(getTickerSettings())
    }
    
    // Listen for storage events (when Settings page updates localStorage)
    window.addEventListener('storage', handleStorageChange)
    
    // Also poll for changes (since storage event only fires in other tabs)
    const interval = setInterval(() => {
      const current = getTickerSettings()
      if (JSON.stringify(current) !== JSON.stringify(tickerSettings)) {
        setTickerSettings(current)
      }
    }, 500)
    
    return () => {
      window.removeEventListener('storage', handleStorageChange)
      clearInterval(interval)
    }
  }, [tickerSettings])
  
  const handleLogin = async (user, pass) => {
    setIsLoggingIn(true)
    try {
      // First check if server is reachable (unauthenticated)
      await api.healthCheck()
      // Then set auth and verify with authenticated request
      setAuth(user, pass)
      await api.health()
      setAuthed(true)
      setError('')
      // Store credentials in localStorage for persistence
      localStorage.setItem('auth_credentials', JSON.stringify({ username: user, password: pass }))
      // Set initial loading to show loading screen while data loads
      setIsInitialLoading(true)
    } catch (e) {
      setError('Login failed: ' + e.message)
      // Remove invalid credentials
      localStorage.removeItem('auth_credentials')
    } finally {
      setIsLoggingIn(false)
    }
  }
  
  // Verify saved credentials on mount and auto-login
  useEffect(() => {
    if (isCheckingAuth) {
      const savedAuth = localStorage.getItem('auth_credentials')
      if (savedAuth) {
        try {
          const { username, password } = JSON.parse(savedAuth)
          if (username && password) {
            // Verify credentials with server
            handleLogin(username, password).finally(() => {
              setIsCheckingAuth(false)
            })
            return
          }
        } catch (e) {
          console.error('Error parsing saved auth:', e)
          localStorage.removeItem('auth_credentials')
        }
      }
      // No valid credentials found
      setAuthed(false)
      setIsCheckingAuth(false)
    }
  }, [isCheckingAuth]) // Only run when checking auth
  
  // Get current price from account info or trades
  useEffect(() => {
    if (accountInfo?.current_price) {
      setCurrentPrice(accountInfo.current_price)
    } else if (trades.length > 0) {
      const latestTrade = trades[0]
      setCurrentPrice(latestTrade.price_current || latestTrade.price_open)
    }
  }, [accountInfo, trades])

  // Initialize dark mode on mount
  useEffect(() => {
    const savedDarkMode = localStorage.getItem('darkMode')
    const isDark = savedDarkMode === 'true'
    document.documentElement.setAttribute('data-theme', isDark ? 'dark' : 'light')
  }, [])

  // Initialize news manager cleanup on unmount
  useEffect(() => {
    return () => {
      cleanupNewsManager()
    }
  }, [])

  // Load user data in priority order after authentication
  useEffect(() => {
    if (!authed) return
    
    // Show loading screen during initial data load
    setIsInitialLoading(true)
    
    // Priority 1: Load user quotes FIRST (needed for news personalization and charts)
    const loadUserQuotes = async () => {
      try {
        const quotes = await api.getUserQuotes()
        console.log('User quotes loaded:', quotes.length, 'pairs')
        setUserQuotes(quotes) // Store quotes in state
        return quotes
      } catch (error) {
        console.error('Error loading user quotes:', error)
        setUserQuotes([])
        return []
      }
    }
    
    // Priority 2: Initialize news manager (depends on quotes for personalization)
    // News should be one of the first things users see
    const initializeNews = async () => {
      try {
        await loadUserQuotes() // Ensure quotes are loaded first
        console.log('Initializing news manager...')
        initNewsManager() // This will fetch news using user's quotes from DB
      } catch (error) {
        console.error('Error initializing news:', error)
        // Still initialize news manager even if quotes fail (will use defaults)
        initNewsManager()
      }
    }
    
    // Priority 3: Load user preferences (charts, indicators, trade page settings)
    // These restore UI state but can load in parallel with news
    const loadUserPreferences = async () => {
      try {
        // Load in parallel - they don't depend on each other
        await Promise.all([
          api.getUserCharts().catch(() => []),
          api.getAllChartIndicators().catch(() => ({})),
          api.getTradePageSettings().catch(() => null),
          api.getUserFloatingCharts().catch(() => [])
        ])
        console.log('User preferences loaded')
      } catch (error) {
        console.error('Error loading user preferences:', error)
      }
    }
    
    // Execute in priority order and hide loading when done
    Promise.all([
      initializeNews(),
      loadUserPreferences(),
      loadAccounts()
    ]).then(() => {
      // Small delay to ensure smooth transition (only if loading took some time)
      setTimeout(() => {
        setIsInitialLoading(false)
      }, 300) // Brief delay for smooth transition
    }).catch(() => {
      setIsInitialLoading(false)
    })
  }, [authed])

  // Track if WebSocket is connected - if so, disable polling
  const wsConnectedRef = useRef(false)
  
  useEffect(() => {
    if (!authed || !currentAccount) return
    
    // Load immediately
    loadAccountInfo()
    loadTrades()
    
    // Only poll if WebSocket is not connected (fallback)
    const interval = setInterval(() => {
      // Skip polling if WebSocket is connected
      if (wsConnectedRef.current) {
        return
      }
      
      loadTrades(true) // Update trades more frequently (skip if WS connected)
      // Update account info less frequently (every 5 seconds) to reduce load
      if (Date.now() % 5000 < 1000) {
        loadAccountInfo()
      }
    }, 1000) // 1 second for trades
    
    return () => clearInterval(interval)
  }, [authed, currentAccount])

  const loadAccounts = async () => {
    try {
      setLoading(true)
      setIsRefreshing(true)
      // Add a brief visual flash
      document.body.classList.add('refreshing')
      setTimeout(() => {
        document.body.classList.remove('refreshing')
        setIsRefreshing(false)
      }, 300)
      
      const accs = await api.listAccounts()
      setAccounts(accs)
      if (accs.length > 0 && !currentAccount) {
        setCurrentAccount(accs[0])
      }
    } catch (error) {
      setError(error.message)
      console.error('Failed to load accounts:', error)
    } finally {
      setLoading(false)
    }
  }

  const loadAccountInfo = async () => {
    if (!currentAccount) return
    try {
      const acc = await api.getAccount(currentAccount.id)
      setAccountInfo(acc)
    } catch (error) {
      // Silently handle CORS/network errors when backend is not running
      if (error.message?.includes('Failed to fetch') || error.message?.includes('CORS')) {
        // Backend is not running - this is expected in development
        return
      }
      console.error('Failed to load account info:', error)
    }
  }

  const loadTrades = async (skipIfWsConnected = false) => {
    if (!currentAccount) return
    
    // Skip if WebSocket is connected and this is a regular poll (not a manual refresh)
    if (skipIfWsConnected && wsConnectedRef.current) {
      return
    }
    
    try {
      const tradesData = await api.listTrades(currentAccount.id)
      setTrades(tradesData)
      
      // Extract current price from trades or account
      if (tradesData.length > 0) {
        const latestTrade = tradesData[0]
        setCurrentPrice(latestTrade.price_current || latestTrade.price_open)
      }
    } catch (error) {
      // Silently handle CORS/network errors when backend is not running
      if (error.message?.includes('Failed to fetch') || error.message?.includes('CORS')) {
        // Backend is not running - this is expected in development
        return
      }
      console.error('Failed to load trades:', error)
    }
  }

  // WebSocket connection for real-time trade updates
  useEffect(() => {
    if (!authed || !currentAccount) return

    const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081"
    const wsUrl = API_URL.replace(/^http/, 'ws') + `/api/ws/${currentAccount.id}/trades`
    
    let ws = null
    let reconnectTimeout = null
    let isConnecting = false

    const connectWebSocket = () => {
      if (isConnecting) return
      isConnecting = true

      try {
        ws = new WebSocket(wsUrl)
        
        ws.onopen = () => {
          console.log('WebSocket trades connected - disabling polling')
          isConnecting = false
          wsConnectedRef.current = true // Mark WebSocket as connected
        }

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data)
            if (data.error) {
              console.error('WebSocket trades error:', data.error)
              // Fall back to polling if WebSocket fails
              return
            }
            if (data.trades) {
              setTrades(data.trades)
              // Extract current price from trades
              if (data.trades.length > 0) {
                const latestTrade = data.trades[0]
                setCurrentPrice(latestTrade.price_current || latestTrade.price_open)
              }
            }
          } catch (e) {
            console.error('Error parsing WebSocket trades message:', e)
          }
        }

        ws.onerror = (error) => {
          console.error('WebSocket trades error:', error)
          isConnecting = false
          wsConnectedRef.current = false // Mark as disconnected, enable polling
          // Fall back to polling
        }

        ws.onclose = () => {
          console.log('WebSocket trades disconnected, will reconnect...')
          isConnecting = false
          wsConnectedRef.current = false // Mark as disconnected, enable polling
          // Reconnect after 2 seconds
          reconnectTimeout = setTimeout(connectWebSocket, 2000)
        }
      } catch (error) {
        console.error('Failed to create WebSocket trades connection:', error)
        isConnecting = false
        wsConnectedRef.current = false // Mark as disconnected, enable polling
        // Fall back to polling
      }
    }

    connectWebSocket()

    return () => {
      if (reconnectTimeout) {
        clearTimeout(reconnectTimeout)
      }
      if (ws) {
        ws.close()
      }
    }
  }, [authed, currentAccount])

  const handleLogout = () => {
    setAuthed(false)
    setCurrentAccount(null)
    setAccounts([])
    setTrades([])
    setAccountInfo(null)
    setAlerts([])
    setAuth('', '')
    setError('')
    // Remove saved credentials on logout
    localStorage.removeItem('auth_credentials')
  }

  const pushAlert = (msg) => {
    setAlerts((a) => [{ ts: Date.now(), msg }, ...a].slice(0, 50))
  }

  const handleAction = async (fn, successMessage) => {
    try {
      setLoading(true)
      await fn()
      pushAlert(successMessage)
      if (currentAccount) {
        loadTrades()
        loadAccountInfo()
      }
    } catch (e) {
      pushAlert('Error: ' + e.message)
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  // Show loading screen during authentication check, login, or initial data load
  const showLoadingScreen = isCheckingAuth || isLoggingIn || (authed && isInitialLoading)
  
  if (showLoadingScreen) {
    return (
      <div style={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        height: '100vh',
        background: 'var(--bg-color)'
      }}>
        <div style={{ textAlign: 'center' }}>
          <div className="brand-dot" style={{ margin: '0 auto 20px' }} />
          <h1 style={{ marginBottom: '8px', color: 'var(--text-color)' }}>XADXAI</h1>
          <p style={{ color: 'var(--text-secondary)' }}>
            {isCheckingAuth || isLoggingIn ? 'Logging in...' : 'Loading...'}
          </p>
        </div>
      </div>
    )
  }
  
  if (!authed) {
    // Allow access to Settings page even without authentication for non-trading settings like dark mode
    if (activeTab === 'Settings') {
      return (
        <div className="app">
          <Header
            currentAccount={null}
            accounts={[]}
            onAccountChange={() => {}}
            activeTab={activeTab}
            onTabChange={setActiveTab}
            accountInfo={null}
            onRefresh={() => {}}
            isRefreshing={false}
            onLogout={() => {}}
          />
          <Settings
            accountId={null}
            accountInfo={null}
            userQuotes={[]}
            onBack={() => setActiveTab('Home')}
            onRefresh={() => {}}
          />
        </div>
      )
    }
    return <Login onLogin={handleLogin} error={error} />
  }

  return (
    <div className="app">
      {/* Price Ticker */}
      <PriceTicker 
        accountId={currentAccount?.id} 
        userQuotes={userQuotes}
        tickerSettings={tickerSettings}
      />
      
      {currentAccount && (
        <AIMessageTop accountId={currentAccount.id} activeTab={activeTab} tickerSettings={tickerSettings} />
      )}
      <Header 
        currentAccount={currentAccount}
        accounts={accounts}
        onAccountChange={(acc) => setCurrentAccount(typeof acc === 'string' ? accounts.find(a => a.id === acc) : acc)}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        accountInfo={accountInfo}
        onRefresh={loadAccounts}
        isRefreshing={isRefreshing}
        onLogout={handleLogout}
      />
      
      {/* Home page - show trading news */}
      {activeTab === 'Home' && (
        <div style={{ padding: '20px' }}>
          <TradingNews />
        </div>
      )}

      {activeTab === 'Settings' && (
        <Settings
          accountId={currentAccount?.id}
          accountInfo={accountInfo}
          userQuotes={userQuotes}
          onBack={() => setActiveTab('Trade')}
          onRefresh={() => {
            if (currentAccount) {
              loadAccountInfo()
              loadTrades()
            }
          }}
        />
      )}

      {activeTab === 'Trade' && currentAccount && (
        <Home
          accountId={currentAccount.id}
          accountInfo={accountInfo}
          currentPrice={currentPrice}
          trades={trades}
          symbol="XAUUSD"
          onRefresh={() => {
            loadTrades()
            loadAccountInfo()
          }}
          onNavigateToCharts={setActiveTab}
        />
      )}

      {activeTab === 'Trade' && !currentAccount && (
        <div className="card">
          <div className="muted" style={{ padding: '40px', textAlign: 'center' }}>
            Please select an account from above to view trading controls.
          </div>
        </div>
      )}

      {activeTab === 'Charts' && (
        <ChartsView
          accountId={currentAccount?.id}
          onAddChart={(callback) => { addChartRef.current = callback }}
          onNavigateToTrade={() => setActiveTab('Trade')}
          onNavigateToQuotes={(tab) => setActiveTab(tab)}
        />
      )}

      {activeTab === 'Quotes' && (
        <Quotes 
          onAddChart={(symbol) => {
            if (addChartRef.current) {
              addChartRef.current(symbol)
              setActiveTab('Charts') // Switch to Charts tab after adding
            }
          }}
        />
      )}

      {activeTab === 'History' && currentAccount && (
        <History accountId={currentAccount.id} />
      )}

      {activeTab === 'History' && !currentAccount && (
        <div className="card">
          <div className="muted" style={{ padding: '40px', textAlign: 'center' }}>
            Please select an account from above to view trade history.
          </div>
        </div>
      )}


      <Messages 
        accountId={currentAccount?.id} 
        trades={trades}
        accountInfo={accountInfo}
        symbol={currentAccount ? (localStorage.getItem('tradePageSymbol') || 'XAUUSD') : 'XAUUSD'}
        currentPrice={currentPrice}
        onCloseTrade={async (action) => {
          if (!currentAccount) return
          try {
            if (action === 'closeBuys') {
              await api.closeBuys(currentAccount.id)
            } else if (action === 'closeSells') {
              await api.closeSells(currentAccount.id)
            }
            loadTrades()
            loadAccountInfo()
          } catch (error) {
            console.error('Error closing trade:', error)
          }
        }}
        onRefresh={() => {
          if (currentAccount) {
            loadTrades()
            loadAccountInfo()
          }
        }}
      />
      <Alerts alerts={alerts} />
      {error && <div className="card" style={{ borderColor: "#ef4444" }}>{error}</div>}
      <FloatingCharts accountId={currentAccount?.id} activeTab={activeTab} />
      <FloatingTradeControllers
        accountId={currentAccount?.id}
        accountInfo={accountInfo}
        currentPrice={currentPrice}
        trades={trades}
        activeTab={activeTab}
        onRefresh={() => {
          loadTrades()
          loadAccountInfo()
        }}
      />
    </div>
  )
}

export default App
