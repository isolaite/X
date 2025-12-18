import React, { useState, useEffect, useRef } from 'react'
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
import { initNewsManager, cleanupNewsManager } from './services/newsManager'

function App() {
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
  const addChartRef = useRef(null)
  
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
        return quotes
      } catch (error) {
        console.error('Error loading user quotes:', error)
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

  useEffect(() => {
    if (!authed || !currentAccount) return
    loadAccountInfo()
    loadTrades()
    // Poll every 15 seconds instead of 2 seconds to reduce connection spam
    const interval = setInterval(() => {
      loadAccountInfo()
      loadTrades()
    }, 15000)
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

  const loadTrades = async () => {
    if (!currentAccount) return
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
    return <Login onLogin={handleLogin} error={error} />
  }

  return (
    <div className="app">
      {currentAccount && (
        <AIMessageTop accountId={currentAccount.id} activeTab={activeTab} />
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

      {activeTab === 'Charts' && currentAccount && (
        <ChartsView 
          accountId={currentAccount.id} 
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

      {activeTab === 'Charts' && !currentAccount && (
        <div className="card">
          <div className="muted" style={{ padding: '40px', textAlign: 'center' }}>
            Please select an account from above to view charts.
          </div>
        </div>
      )}

      <Messages 
        accountId={currentAccount?.id} 
        trades={trades}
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
