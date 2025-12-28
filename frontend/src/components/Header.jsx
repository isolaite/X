import React, { useState, useEffect, useRef } from 'react'
import { api } from '../api'
import ConnectAccount from './ConnectAccount'
import Accounts from './Accounts'

function Header({ currentAccount, accounts, onAccountChange, activeTab, onTabChange, accountInfo, onRefresh, onLogout, isRefreshing }) {
  const [showAccountDropdown, setShowAccountDropdown] = useState(false)
  const [showConnectAccount, setShowConnectAccount] = useState(false)
  const [showAccountsPage, setShowAccountsPage] = useState(false)
  const [accountsInfo, setAccountsInfo] = useState({}) // Store account info for all accounts
  const [currentAccountInfo, setCurrentAccountInfo] = useState(null) // Store current account info from API
  const [isSmallScreen, setIsSmallScreen] = useState(window.innerWidth <= 1400)
  const [isFullscreenChart, setIsFullscreenChart] = useState(false)
  const [deletingAccount, setDeletingAccount] = useState(null)
  const [aiMessage, setAiMessage] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const dropdownRef = useRef(null)
  const dropdownRefAbsolute = useRef(null)

  // Detect screen size changes
  useEffect(() => {
    const handleResize = () => {
      setIsSmallScreen(window.innerWidth <= 1400)
    }
    
    window.addEventListener('resize', handleResize)
    handleResize() // Check on mount
    
    return () => window.removeEventListener('resize', handleResize)
  }, [])

  // Detect fullscreen chart (but don't change header position - keep it consistent)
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

  // Load current account info for dropdown display
  useEffect(() => {
    const loadCurrentAccountInfo = async () => {
      try {
        const info = await api.getCurrentAccount()
        setCurrentAccountInfo(info)
      } catch (error) {
        console.error('Failed to load current account info:', error)
        // Fallback to currentAccount if API fails
        setCurrentAccountInfo(null)
      }
    }
    
    if (currentAccount) {
      loadCurrentAccountInfo()
      // Refresh periodically
      const interval = setInterval(loadCurrentAccountInfo, 60000) // Every minute
      return () => clearInterval(interval)
    }
  }, [currentAccount])
  
  // Load account info for all accounts to show trading status
  useEffect(() => {
    const loadAllAccountsInfo = async () => {
      const infoMap = {}
      for (const account of accounts) {
        try {
          const info = await api.getAccount(account.id)
          infoMap[account.id] = info
        } catch (error) {
          console.error(`Failed to load info for account ${account.id}:`, error)
        }
      }
      setAccountsInfo(infoMap)
    }
    
    if (accounts.length > 0) {
      loadAllAccountsInfo()
      // Refresh account info periodically - reduced to 30 seconds to reduce connection spam
      const interval = setInterval(loadAllAccountsInfo, 30000)
      return () => clearInterval(interval)
    }
  }, [accounts])
  
  // Note: Header position is now consistent - it doesn't move based on fullscreen state
  // The fullscreen-chart class is only used for z-index adjustments, not position changes

  // AI typing animation effect
  useEffect(() => {
    if (!currentAccount) {
      setAiMessage('')
      setIsTyping(false)
      return
    }

    let typingIntervalId = null
    let cycleTimeoutId = null
    let initialTimeoutId = null
    let isMounted = true
    let isTypingMessage = false // Flag to prevent multiple messages typing at once

    const mockAiMessages = [
      "Hello! Welcome to XADXAI. I'm here to help you with your trading.",
      "Market conditions look stable. No immediate risks detected.",
      "Your account balance is healthy. Ready to trade when you are!",
      "XAUUSD is showing bullish momentum. Consider monitoring closely.",
      "All systems operational. Your trading bot is ready.",
      "Remember to set stop losses for risk management.",
    ]

    const typeMessage = (message, callback) => {
      if (!isMounted || isTypingMessage) return // Prevent if already typing

      isTypingMessage = true

      // Clear any existing interval first
      if (typingIntervalId) {
        clearInterval(typingIntervalId)
        typingIntervalId = null
      }

      setIsTyping(true)
      setAiMessage('')
      let currentIndex = 0

      typingIntervalId = setInterval(() => {
        if (!isMounted) {
          if (typingIntervalId) {
            clearInterval(typingIntervalId)
            typingIntervalId = null
          }
          isTypingMessage = false
          return
        }

        if (currentIndex < message.length) {
          setAiMessage(message.substring(0, currentIndex + 1))
          currentIndex++
        } else {
          if (typingIntervalId) {
            clearInterval(typingIntervalId)
            typingIntervalId = null
          }
          isTypingMessage = false
          if (isMounted) {
            setIsTyping(false)
            if (callback) callback()
          }
        }
      }, 80) // Typing speed - 80ms per character
    }

    // Show first message after a short delay
    initialTimeoutId = setTimeout(() => {
      if (!isMounted) return
      typeMessage(mockAiMessages[0], () => {
        if (!isMounted) return

        // After first message completes, cycle through messages
        let messageIndex = 1
        const cycleMessages = () => {
          if (!isMounted) return

          // Clear any existing cycle timeout
          if (cycleTimeoutId) {
            clearTimeout(cycleTimeoutId)
            cycleTimeoutId = null
          }

          cycleTimeoutId = setTimeout(() => {
            if (!isMounted) return

            if (messageIndex < mockAiMessages.length) {
              typeMessage(mockAiMessages[messageIndex], () => {
                if (!isMounted) return
                messageIndex = (messageIndex + 1) % mockAiMessages.length
                cycleMessages()
              })
            } else {
              messageIndex = 0
              cycleMessages()
            }
          }, 5000) // Wait 5 seconds before showing next message
        }
        cycleMessages()
      })
    }, 1000) // Initial 1 second delay

    return () => {
      isMounted = false
      isTypingMessage = false
      if (typingIntervalId) {
        clearInterval(typingIntervalId)
        typingIntervalId = null
      }
      if (cycleTimeoutId) {
        clearTimeout(cycleTimeoutId)
        cycleTimeoutId = null
      }
      if (initialTimeoutId) {
        clearTimeout(initialTimeoutId)
        initialTimeoutId = null
      }
    }
  }, [currentAccount])

  const handleStart = async () => {
    if (!currentAccount) return
    try {
      await api.start(currentAccount.id)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Failed to start bot:', error)
    }
  }

  const handleStop = async () => {
    if (!currentAccount) return
    try {
      await api.stop(currentAccount.id)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Failed to stop bot:', error)
    }
  }

  const handlePause = async () => {
    if (!currentAccount) return
    try {
      await api.pause(currentAccount.id)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Failed to pause bot:', error)
    }
  }

  const [showStartConfirmation, setShowStartConfirmation] = useState(false)

  const handleLogoClick = () => {
    if (!currentAccount) return
    if (isTrading && !isPaused) {
      // If already trading, do nothing (or maybe show pause button)
      return
    }
    // Show confirmation dialog when bot is not running
    setShowStartConfirmation(true)
  }

  const handleStartConfirmation = async () => {
    if (!currentAccount) return
    try {
      await api.start(currentAccount.id)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Failed to start bot:', error)
    } finally {
      setShowStartConfirmation(false)
    }
  }

  const handleCancelConfirmation = () => {
    setShowStartConfirmation(false)
  }

  const handleDeleteAccount = async (accountId, e) => {
    e.preventDefault()
    e.stopPropagation()
    
    if (!confirm(`Are you sure you want to disconnect and remove account "${accountId}"? This action cannot be undone.`)) {
      return
    }
    
    setDeletingAccount(accountId)
    try {
      await api.deleteAccount(accountId)
      setShowAccountDropdown(false)
      if (onRefresh) {
        onRefresh()
      }
      // If we deleted the current account, switch to first available or null
      if (currentAccount && currentAccount.id === accountId) {
        const remainingAccounts = accounts.filter(acc => acc.id !== accountId)
        if (remainingAccounts.length > 0 && onAccountChange) {
          onAccountChange(remainingAccounts[0])
        } else if (onAccountChange) {
          onAccountChange(null)
        }
      }
      alert(`Account ${accountId} has been disconnected and removed.`)
    } catch (error) {
      alert(`Failed to delete account: ${error.message || error}`)
    } finally {
      setDeletingAccount(null)
    }
  }

  const isTrading = accountInfo?.trading_enabled
  const isPaused = accountInfo?.manual_pause

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event) => {
      const isInsideDropdown = 
        (dropdownRef.current && dropdownRef.current.contains(event.target)) ||
        (dropdownRefAbsolute.current && dropdownRefAbsolute.current.contains(event.target))
      
      if (!isInsideDropdown) {
        setShowAccountDropdown(false)
      }
    }

    if (showAccountDropdown) {
      document.addEventListener('mousedown', handleClickOutside)
      return () => {
        document.removeEventListener('mousedown', handleClickOutside)
      }
    }
  }, [showAccountDropdown])

  const handleSwitchAccount = () => {
    const currentIndex = accounts.findIndex(a => a.id === currentAccount?.id)
    const nextIndex = (currentIndex + 1) % accounts.length
    if (accounts[nextIndex]) {
      onAccountChange(accounts[nextIndex])
    }
  }

  const handleSelectAccount = (account) => {
    onAccountChange(account)
    setShowAccountDropdown(false)
  }

  return (
    <div className={`header-wrapper ${isSmallScreen ? 'small-screen' : ''}`}>
      {/* Logo positioned outside header on small screens */}
      <div className={`header-logo-absolute ${isSmallScreen ? 'visible' : ''} ${isFullscreenChart && isSmallScreen ? 'fullscreen-chart' : ''} ${activeTab === 'Charts' && isSmallScreen ? 'charts-page' : ''}`}>
        <div 
          className="logo-control-wrapper"
          style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
        >
          <div 
            className="logo-clickable"
            onClick={handleLogoClick}
            style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}
          >
            <div className={`brand-dot ${isTrading && !isPaused ? 'trading-active' : ''}`} />
            <h1>XADXAI</h1>
          </div>
          {isTrading && !isPaused && (
            <button
              className="logo-pause-btn"
              onClick={handlePause}
              title="Pause trading"
            >
              ⏸
            </button>
          )}
        </div>
      </div>
      
      {/* Account controls positioned outside header on small screens */}
      <div className={`header-account-absolute ${isSmallScreen ? 'visible' : ''} ${isFullscreenChart && isSmallScreen ? 'fullscreen-chart' : ''} ${activeTab === 'Charts' && isSmallScreen ? 'charts-page' : ''}`}>
        {/* Navigation tabs on small screens */}
        {isSmallScreen && (
          <div className="header-nav-tabs-absolute">
            <button 
              className={`nav-tab-small ${activeTab === 'Home' ? 'active' : ''}`}
              onClick={() => onTabChange('Home')}
            >
              Home
            </button>
            <button 
              className={`nav-tab-small ${activeTab === 'Quotes' ? 'active' : ''}`}
              onClick={() => onTabChange('Quotes')}
            >
              Quotes
            </button>
            <button 
              className={`nav-tab-small ${activeTab === 'Charts' ? 'active' : ''}`}
              onClick={() => onTabChange('Charts')}
            >
              Charts
            </button>
            <button 
              className={`nav-tab-small ${activeTab === 'Trade' ? 'active' : ''}`}
              onClick={() => onTabChange('Trade')}
            >
              Trade
            </button>
            <button 
              className={`nav-tab-small ${activeTab === 'History' ? 'active' : ''}`}
              onClick={() => onTabChange('History')}
            >
              History
            </button>
          </div>
        )}
        <div className="account-info">
          <div className="account-switch-container" ref={dropdownRefAbsolute}>
            <button 
              className="pill ghost account-switch-btn"
              onClick={() => setShowAccountsPage(true)}
              title="View Accounts"
            >
              {currentAccountInfo?.account_name || (currentAccount ? (currentAccount.name || currentAccount.id) : 'No Account')}
            </button>
            <button 
              className="pill ghost account-dropdown-btn"
              onClick={() => setShowAccountDropdown(!showAccountDropdown)}
            >
              <i className="fa-solid fa-chevron-down"></i>
            </button>
            {showAccountDropdown && (
              <div className="account-dropdown">
                {accounts && accounts.length > 0 ? (
                  <>
                    {accounts.map((account) => {
                      const accInfo = accountsInfo[account.id] || {}
                      const isTrading = accInfo.trading_enabled
                      const isPaused = accInfo.manual_pause
                      let statusText = 'OFF'
                      let statusColor = '#6b7280'
                      if (isTrading && !isPaused) {
                        statusText = 'ON'
                        statusColor = '#059669'
                      } else if (isPaused) {
                        statusText = 'PAUSED'
                        statusColor = '#f59e0b'
                      }
                      
                      return (
                        <div
                          key={account.id}
                          className={`account-dropdown-item ${currentAccount?.id === account.id ? 'active' : ''}`}
                          onClick={() => handleSelectAccount(account)}
                          style={{ position: 'relative' }}
                        >
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', width: '100%' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%' }}>
                              <span>{account.name || account.id}</span>
                              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                <span style={{ 
                                  fontSize: '10px', 
                                  backgroundColor: account.broker_type === 'ctrader' ? '#10b981' : '#3b82f6',
                                  color: 'white',
                                  padding: '2px 6px',
                                  borderRadius: '4px',
                                  fontWeight: '500'
                                }}>
                                  {account.broker_type === 'ctrader' ? 'cTrader' : 'MT5'}
                                </span>
                                <span style={{ 
                                  fontSize: '11px', 
                                  color: statusColor,
                                  fontWeight: '600'
                                }}>
                                  {statusText}
                                </span>
                                {currentAccount?.id === account.id && (
                                  <i className="fa-solid fa-check"></i>
                                )}
                                <button
                                  onClick={(e) => handleDeleteAccount(account.id, e)}
                                  disabled={deletingAccount === account.id}
                                  style={{
                                    background: 'transparent',
                                    border: 'none',
                                    color: '#ef4444',
                                    cursor: deletingAccount === account.id ? 'not-allowed' : 'pointer',
                                    padding: '4px 6px',
                                    fontSize: '14px',
                                    opacity: deletingAccount === account.id ? 0.5 : 1,
                                    display: 'flex',
                                    alignItems: 'center',
                                    borderRadius: '4px',
                                    marginLeft: '4px'
                                  }}
                                  title="Disconnect and remove this account"
                                  onMouseEnter={(e) => {
                                    e.currentTarget.style.background = 'rgba(239, 68, 68, 0.1)'
                                  }}
                                  onMouseLeave={(e) => {
                                    e.currentTarget.style.background = 'transparent'
                                  }}
                                >
                                  {deletingAccount === account.id ? '...' : '×'}
                                </button>
                              </div>
                            </div>
                            {account.broker_type === 'mt5' && (
                              <div style={{ fontSize: '10px', color: '#9ca3af', fontStyle: 'italic' }}>
                                Requires MT5 desktop app
                              </div>
                            )}
                          </div>
                        </div>
                      )
                    })}
                    <div className="account-dropdown-divider"></div>
                    <div
                      className="account-dropdown-item"
                      onClick={() => {
                        setShowConnectAccount(true)
                        setShowAccountDropdown(false)
                      }}
                      style={{ color: '#3b82f6', fontWeight: '600' }}
                    >
                      <i className="fa-solid fa-plus" style={{ marginRight: '8px' }}></i>
                      Connect Account
                    </div>
                  </>
                ) : (
                  <div
                    className="account-dropdown-item"
                    onClick={() => {
                      setShowConnectAccount(true)
                      setShowAccountDropdown(false)
                    }}
                    style={{ color: '#3b82f6', fontWeight: '600' }}
                  >
                    <i className="fa-solid fa-plus" style={{ marginRight: '8px' }}></i>
                    Connect Account
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
        <button 
          className={`pill ghost ${activeTab === 'Settings' ? 'active' : ''}`}
          onClick={() => onTabChange('Settings')}
        >
          Settings
        </button>
        <button className="pill ghost" onClick={onRefresh}>Refresh</button>
        <button className="pill danger" onClick={onLogout}>Logout</button>
      </div>
      
      <header className={`topbar ${isSmallScreen ? 'small-screen' : ''}`}>
        <div className="topbar-left">
          {!isSmallScreen && (
            <div
              className="logo-control-wrapper"
              style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
            >
              <div
                className="logo-clickable"
                onClick={handleLogoClick}
                style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}
              >
                <div className={`brand-dot ${isTrading && !isPaused ? 'trading-active' : ''}`} />
                <h1>XADXAI</h1>
              </div>
              {isTrading && !isPaused && (
                <button
                  className="logo-pause-btn"
                  onClick={handlePause}
                  title="Pause trading"
                >
                  ⏸
                </button>
              )}
              {/* AI Message positioned to the right of the logo */}
              {currentAccount && (
                <div className="ai-message-header">
                  <div className="ai-message">
                    {aiMessage}
                    {isTyping && <span className="ai-cursor">|</span>}
                  </div>
                </div>
              )}
            </div>
          )}
          <div className="nav-tabs">
            <button 
              className={`nav-tab ${activeTab === 'Home' ? 'active' : ''}`}
              onClick={() => onTabChange('Home')}
            >
              Home
            </button>
            <button 
              className={`nav-tab ${activeTab === 'Quotes' ? 'active' : ''}`}
              onClick={() => onTabChange('Quotes')}
            >
              Quotes
            </button>
            <button 
              className={`nav-tab ${activeTab === 'Charts' ? 'active' : ''}`}
              onClick={() => onTabChange('Charts')}
            >
              Charts
            </button>
            <button 
              className={`nav-tab ${activeTab === 'Trade' ? 'active' : ''}`}
              onClick={() => onTabChange('Trade')}
            >
              Trade
            </button>
            <button 
              className={`nav-tab ${activeTab === 'History' ? 'active' : ''}`}
              onClick={() => onTabChange('History')}
            >
              History
            </button>
          </div>
        </div>
        
        <div className="topbar-center">
        </div>
        
        <div className="topbar-right">
          {!isSmallScreen && (
            <>
        <div className="account-info">
          <div className="account-switch-container" ref={dropdownRefAbsolute}>
            <button 
              className="pill ghost account-switch-btn"
              onClick={() => setShowAccountsPage(true)}
              title="View Accounts"
            >
              {currentAccountInfo?.account_name || (currentAccount ? (currentAccount.name || currentAccount.id) : 'No Account')}
            </button>
                  <button 
                    className="pill ghost account-dropdown-btn"
                    onClick={() => setShowAccountDropdown(!showAccountDropdown)}
                  >
                    <i className="fa-solid fa-chevron-down"></i>
                  </button>
                  {showAccountDropdown && (
                    <div className="account-dropdown">
                      {accounts && accounts.length > 0 ? (
                        <>
                          {accounts.map((account) => {
                            const accInfo = accountsInfo[account.id] || {}
                            const isTrading = accInfo.trading_enabled
                            const isPaused = accInfo.manual_pause
                            let statusText = 'OFF'
                            let statusColor = '#6b7280'
                            if (isTrading && !isPaused) {
                              statusText = 'ON'
                              statusColor = '#059669'
                            } else if (isPaused) {
                              statusText = 'PAUSED'
                              statusColor = '#f59e0b'
                            }
                            
                            return (
                              <div
                                key={account.id}
                                className={`account-dropdown-item ${currentAccount?.id === account.id ? 'active' : ''}`}
                                onClick={() => handleSelectAccount(account)}
                                style={{ position: 'relative' }}
                              >
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%' }}>
                                  <span>{account.name || `PRINCESS_${account.id}`}</span>
                                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                    <span style={{ 
                                      fontSize: '11px', 
                                      color: statusColor,
                                      fontWeight: '600'
                                    }}>
                                      {statusText}
                                    </span>
                                    {currentAccount?.id === account.id && (
                                      <i className="fa-solid fa-check"></i>
                                    )}
                                    <button
                                      onClick={(e) => handleDeleteAccount(account.id, e)}
                                      disabled={deletingAccount === account.id}
                                      style={{
                                        background: 'transparent',
                                        border: 'none',
                                        color: '#ef4444',
                                        cursor: deletingAccount === account.id ? 'not-allowed' : 'pointer',
                                        padding: '4px 6px',
                                        fontSize: '14px',
                                        opacity: deletingAccount === account.id ? 0.5 : 1,
                                        display: 'flex',
                                        alignItems: 'center',
                                        borderRadius: '4px',
                                        marginLeft: '4px'
                                      }}
                                      title="Disconnect and remove this account"
                                      onMouseEnter={(e) => {
                                        e.currentTarget.style.background = 'rgba(239, 68, 68, 0.1)'
                                      }}
                                      onMouseLeave={(e) => {
                                        e.currentTarget.style.background = 'transparent'
                                      }}
                                    >
                                      {deletingAccount === account.id ? '...' : '×'}
                                    </button>
                                  </div>
                                </div>
                              </div>
                            )
                          })}
                          <div className="account-dropdown-divider"></div>
                          <div
                            className="account-dropdown-item"
                            onClick={() => {
                              setShowConnectAccount(true)
                              setShowAccountDropdown(false)
                            }}
                            style={{ color: '#3b82f6', fontWeight: '600' }}
                          >
                            <i className="fa-solid fa-plus" style={{ marginRight: '8px' }}></i>
                            Connect Account
                          </div>
                        </>
                      ) : (
                        <div
                          className="account-dropdown-item"
                          onClick={() => {
                            setShowConnectAccount(true)
                            setShowAccountDropdown(false)
                          }}
                          style={{ color: '#3b82f6', fontWeight: '600' }}
                        >
                          <i className="fa-solid fa-plus" style={{ marginRight: '8px' }}></i>
                          Connect Account
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
              <button 
                className={`pill ghost ${activeTab === 'Settings' ? 'active' : ''}`}
                onClick={() => onTabChange('Settings')}
              >
                Settings
              </button>
              <button className={`pill ghost ${isRefreshing ? 'refreshing' : ''}`} onClick={onRefresh} disabled={isRefreshing}>
                {isRefreshing ? 'Refreshing...' : 'Refresh'}
              </button>
              <button className="pill danger" onClick={onLogout}>Logout</button>
            </>
          )}
        </div>
      </header>
      
      {/* Connect Account Modal */}
      {showConnectAccount && (
        <div 
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(0, 0, 0, 0.5)',
            zIndex: 10004,
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            padding: '20px'
          }}
          onClick={() => setShowConnectAccount(false)}
        >
          <div onClick={(e) => e.stopPropagation()}>
            <ConnectAccount
              onConnected={() => {
                setShowConnectAccount(false)
                if (onRefresh) onRefresh()
              }}
              onCancel={() => setShowConnectAccount(false)}
            />
          </div>
        </div>
      )}
      
      {/* Accounts Page Modal */}
      {showAccountsPage && (
        <div 
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(0, 0, 0, 0.5)',
            zIndex: 10004,
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            padding: '20px'
          }}
          onClick={() => setShowAccountsPage(false)}
        >
          <div 
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'white',
              borderRadius: '8px',
              padding: '24px',
              maxWidth: '800px',
              width: '100%',
              maxHeight: '90vh',
              overflow: 'auto',
              boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04)'
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
              <h2 style={{ margin: 0, fontSize: '24px', fontWeight: '600' }}>Connected Accounts</h2>
              <button
                onClick={() => setShowAccountsPage(false)}
                style={{
                  background: 'transparent',
                  border: 'none',
                  fontSize: '24px',
                  cursor: 'pointer',
                  color: '#6b7280',
                  padding: '4px 8px'
                }}
              >
                ×
              </button>
            </div>
            <Accounts
              accounts={accounts}
              current={currentAccount}
              onSelect={(acc) => {
                if (onAccountChange) {
                  onAccountChange(acc)
                }
                setShowAccountsPage(false)
              }}
              onRefresh={() => {
                if (onRefresh) {
                  onRefresh()
                }
              }}
              loading={isRefreshing}
            />
          </div>
        </div>
      )}

      {/* Start Bot Confirmation Modal */}
      {showStartConfirmation && (
        <div
          className="start-confirmation-modal-overlay"
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(0, 0, 0, 0.5)',
            zIndex: 10005,
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            padding: '20px'
          }}
          onClick={handleCancelConfirmation}
        >
          <div
            className="start-confirmation-modal"
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'white',
              borderRadius: '8px',
              padding: '24px',
              maxWidth: '400px',
              width: '100%',
              boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04)'
            }}
          >
            <div style={{ marginBottom: '16px' }}>
              <h3 style={{ margin: '0 0 8px 0', fontSize: '18px', fontWeight: '600', color: 'var(--text-color)' }}>
                Start Trading Bot?
              </h3>
              <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '14px' }}>
                Are you sure you want to start the trading bot? This will begin automated trading on your account.
              </p>
            </div>
            <div style={{ display: 'flex', gap: '8px', justifyContent: 'flex-end' }}>
              <button
                className="pill ghost"
                onClick={handleCancelConfirmation}
                style={{
                  padding: '8px 16px',
                  fontSize: '14px',
                  fontWeight: '500'
                }}
              >
                Cancel
              </button>
              <button
                className="pill btn btn-primary"
                onClick={handleStartConfirmation}
                style={{
                  padding: '8px 16px',
                  fontSize: '14px',
                  fontWeight: '500'
                }}
              >
                Yes, Start Bot
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default Header
