import React, { useState, useEffect } from 'react'
import ConfigPanels from './ConfigPanels'

// Available indicators
const AVAILABLE_INDICATORS = [
  { id: 'sma', name: 'Simple Moving Average (SMA)', category: 'Trend' },
  { id: 'ema', name: 'Exponential Moving Average (EMA)', category: 'Trend' },
  { id: 'rsi', name: 'Relative Strength Index (RSI)', category: 'Momentum' },
  { id: 'macd', name: 'MACD', category: 'Momentum' },
  { id: 'bollinger', name: 'Bollinger Bands', category: 'Volatility' },
  { id: 'stochastic', name: 'Stochastic Oscillator', category: 'Momentum' },
  { id: 'adx', name: 'Average Directional Index (ADX)', category: 'Trend' },
  { id: 'atr', name: 'Average True Range (ATR)', category: 'Volatility' },
  { id: 'fibonacci', name: 'Fibonacci Retracement', category: 'Drawing' },
  { id: 'support_resistance', name: 'Support/Resistance Lines', category: 'Drawing' },
  { id: 'horizontal_dom', name: 'Horizontal DOM (Depth of Market)', category: 'Order Flow' },
]

function Settings({ accountId, accountInfo, onBack, onRefresh, userQuotes = [] }) {
  const [selectedIndicators, setSelectedIndicators] = useState(() => {
    const saved = localStorage.getItem('selectedIndicators')
    return saved ? JSON.parse(saved) : []
  })

  const [darkMode, setDarkMode] = useState(() => {
    const saved = localStorage.getItem('darkMode')
    return saved === 'true'
  })

  const [selectedCategory, setSelectedCategory] = useState(null)
  const [selectedSubcategory, setSelectedSubcategory] = useState(null)
  const [userGroqKey, setUserGroqKey] = useState(() => {
    return localStorage.getItem('userGroqKey') || ''
  })
  const [userGeminiKey, setUserGeminiKey] = useState(() => {
    return localStorage.getItem('userGeminiKey') || ''
  })

  // Price Ticker Settings
  const [tickerSettings, setTickerSettings] = useState(() => {
    const saved = localStorage.getItem('tickerSettings')
    if (saved) {
      try {
        return JSON.parse(saved)
      } catch (e) {
        return {
          enabled: false,
          paused: false,
          position: 'top', // 'top' or 'full'
          visiblePairs: userQuotes || [],
          orderedPairs: userQuotes || [],
          speed: 1,
          updateInterval: 5000
        }
      }
    }
    return {
      enabled: false,
      paused: false,
      position: 'top',
      visiblePairs: userQuotes || [],
      orderedPairs: userQuotes || [],
      speed: 1,
      updateInterval: 5000
    }
  })

  useEffect(() => {
    localStorage.setItem('selectedIndicators', JSON.stringify(selectedIndicators))
  }, [selectedIndicators])

  useEffect(() => {
    localStorage.setItem('darkMode', darkMode.toString())
    document.documentElement.setAttribute('data-theme', darkMode ? 'dark' : 'light')
  }, [darkMode])

  useEffect(() => {
    if (userGroqKey) {
      localStorage.setItem('userGroqKey', userGroqKey)
    } else {
      localStorage.removeItem('userGroqKey')
    }
  }, [userGroqKey])

  useEffect(() => {
    if (userGeminiKey) {
      localStorage.setItem('userGeminiKey', userGeminiKey)
    } else {
      localStorage.removeItem('userGeminiKey')
    }
  }, [userGeminiKey])

  useEffect(() => {
    localStorage.setItem('tickerSettings', JSON.stringify(tickerSettings))
  }, [tickerSettings])

  // Pop-up Settings
  const [popupSettings, setPopupSettings] = useState(() => {
    const saved = localStorage.getItem('popupSettings')
    return saved ? JSON.parse(saved) : {
      showMiniChartInFullscreen: true // Default: show mini chart with blur
    }
  })

  useEffect(() => {
    localStorage.setItem('popupSettings', JSON.stringify(popupSettings))
    // Dispatch event to notify other components
    window.dispatchEvent(new CustomEvent('popupSettingsChanged', { detail: popupSettings }))
  }, [popupSettings])

  // S/L and T/P Display Mode
  const [slTpDisplayMode, setSlTpDisplayMode] = useState(() => {
    const saved = localStorage.getItem('slTpDisplayMode')
    return saved || 'currency'
  })

  useEffect(() => {
    localStorage.setItem('slTpDisplayMode', slTpDisplayMode)
    // Dispatch event to notify other components to update their display
    window.dispatchEvent(new CustomEvent('slTpDisplayModeChanged', { detail: slTpDisplayMode }))
  }, [slTpDisplayMode])

  // Default TP/SL values for right-click

  // Update visible pairs when user quotes change
  useEffect(() => {
    if (userQuotes && userQuotes.length > 0) {
      setTickerSettings(prev => {
        const currentVisible = prev.visiblePairs || []
        const newVisible = userQuotes.filter(q => currentVisible.includes(q))
        return {
          ...prev,
          visiblePairs: newVisible.length > 0 ? newVisible : userQuotes,
          orderedPairs: prev.orderedPairs && prev.orderedPairs.length > 0 ? prev.orderedPairs : userQuotes
        }
      })
    }
  }, [userQuotes])

  const toggleIndicator = (indicatorId) => {
    setSelectedIndicators(prev => {
      if (prev.includes(indicatorId)) {
        return prev.filter(id => id !== indicatorId)
      } else {
        return [...prev, indicatorId]
      }
    })
  }

  // Allow appearance settings without account
  const hasAccount = !!accountId

  // Group indicators by category
  const indicatorsByCategory = AVAILABLE_INDICATORS.reduce((acc, indicator) => {
    if (!acc[indicator.category]) {
      acc[indicator.category] = []
    }
    acc[indicator.category].push(indicator)
    return acc
  }, {})

  return (
    <div className="settings-page">
      <div className="settings-header">
        <h2>Settings</h2>
      </div>
      <div className="settings-content">
        {/* Appearance Section */}
        <div className="settings-category">
          <div 
            className="settings-category-header"
            onClick={() => setSelectedCategory(selectedCategory === 'appearance' ? null : 'appearance')}
          >
            <span className="settings-category-title">Appearance</span>
            <i className={`fa-solid fa-chevron-${selectedCategory === 'appearance' ? 'down' : 'right'}`}></i>
          </div>
          {selectedCategory === 'appearance' && (
            <div className="settings-category-content">
              <div className="settings-item">
                <div className="settings-item-info">
                  <div className="settings-item-title">Dark Mode</div>
                  <div className="settings-item-description">Switch to dark theme</div>
                </div>
                <label className="settings-toggle">
                  <input
                    type="checkbox"
                    checked={darkMode}
                    onChange={(e) => setDarkMode(e.target.checked)}
                  />
                  <span className={`settings-toggle-slider ${darkMode ? 'active' : ''}`}></span>
                </label>
              </div>
            </div>
          )}
        </div>

        {/* Account-dependent settings - show message if no account */}
        {!hasAccount && (
          <div className="card" style={{ marginTop: '20px', padding: '20px', textAlign: 'center' }}>
            <div className="muted">
              Connect an account to access trading-related settings
            </div>
          </div>
        )}

        {/* AI API Configuration - Account independent */}
        <div className="settings-category">
          <div
            className="settings-category-header"
            onClick={() => setSelectedCategory(selectedCategory === 'ai' ? null : 'ai')}
          >
            <span className="settings-category-title">AI News Configuration</span>
            <i className={`fa-solid fa-chevron-${selectedCategory === 'ai' ? 'down' : 'right'}`}></i>
          </div>
          {selectedCategory === 'ai' && (
            <div className="settings-category-content">
              <p className="settings-description" style={{ marginBottom: '16px', fontSize: '12px', color: 'var(--text-color)' }}>
                Enter your AI API keys to enable real news fetching and AI-powered trading summaries. 
                The system uses Groq (Llama 3) as primary and Gemini as backup. 
                Operator keys are used as fallback if you don't provide your own.
              </p>
              <div className="settings-item" style={{ marginBottom: '16px' }}>
                <div className="settings-item-info">
                  <div className="settings-item-title">Groq API Key (Primary)</div>
                  <div className="settings-item-description">Get free key from <a href="https://console.groq.com" target="_blank" rel="noopener noreferrer" style={{ color: 'var(--accent-color)' }}>console.groq.com</a></div>
                </div>
                <input
                  type="password"
                  value={userGroqKey}
                  onChange={(e) => setUserGroqKey(e.target.value)}
                  placeholder="gsk_..."
                  className="settings-api-input"
                  style={{
                    padding: '8px 12px',
                    border: '1px solid var(--border-color)',
                    borderRadius: '4px',
                    background: 'var(--input-bg)',
                    color: 'var(--text-color)',
                    fontSize: '12px',
                    width: '100%',
                    maxWidth: '400px'
                  }}
                />
              </div>
              <div className="settings-item" style={{ marginBottom: '16px' }}>
                <div className="settings-item-info">
                  <div className="settings-item-title">Gemini API Key (Backup)</div>
                  <div className="settings-item-description">Get free key from <a href="https://aistudio.google.com" target="_blank" rel="noopener noreferrer" style={{ color: 'var(--accent-color)' }}>aistudio.google.com</a></div>
                </div>
                <input
                  type="password"
                  value={userGeminiKey}
                  onChange={(e) => setUserGeminiKey(e.target.value)}
                  placeholder="AIza..."
                  className="settings-api-input"
                  style={{
                    padding: '8px 12px',
                    border: '1px solid var(--border-color)',
                    borderRadius: '4px',
                    background: 'var(--input-bg)',
                    color: 'var(--text-color)',
                    fontSize: '12px',
                    width: '100%',
                    maxWidth: '400px'
                  }}
                />
              </div>
              {(userGroqKey || userGeminiKey) && (
                <div className="settings-selected-count" style={{ marginTop: '8px', background: '#d1fae5', color: '#065f46', padding: '8px', borderRadius: '4px' }}>
                  ✓ Your API keys configured. News will use your keys first, then operator keys as fallback.
                </div>
              )}
              {!userGroqKey && !userGeminiKey && (
                <div className="settings-selected-count" style={{ marginTop: '8px', background: '#fef3c7', color: '#92400e', padding: '8px', borderRadius: '4px' }}>
                  ℹ Using operator API keys as fallback. Add your own keys for priority access.
                </div>
              )}
            </div>
          )}
        </div>

        {/* Chart Indicators Section */}
        <div className="settings-category">
          <div 
            className="settings-category-header"
            onClick={() => setSelectedCategory(selectedCategory === 'indicators' ? null : 'indicators')}
          >
            <span className="settings-category-title">Chart Indicators</span>
            <i className={`fa-solid fa-chevron-${selectedCategory === 'indicators' ? 'down' : 'right'}`}></i>
          </div>
          {selectedCategory === 'indicators' && (
            <div className="settings-category-content">
              <p className="settings-description">
                Select indicators to add to your charts. Selected indicators will be available when you click the indicators button on any chart.
              </p>
              
              {Object.entries(indicatorsByCategory).map(([category, indicators]) => (
                <div key={category} className="settings-subcategory">
                  <div 
                    className="settings-subcategory-header"
                    onClick={() => setSelectedSubcategory(selectedSubcategory === category ? null : category)}
                  >
                    <span className="settings-subcategory-title">{category}</span>
                    <i className={`fa-solid fa-chevron-${selectedSubcategory === category ? 'down' : 'right'}`}></i>
                  </div>
                  {selectedSubcategory === category && (
                    <div className="settings-indicators-grid">
                      {indicators.map(indicator => (
                        <div
                          key={indicator.id}
                          className={`settings-indicator-item ${selectedIndicators.includes(indicator.id) ? 'selected' : ''}`}
                          onClick={() => toggleIndicator(indicator.id)}
                        >
                          <input
                            type="checkbox"
                            checked={selectedIndicators.includes(indicator.id)}
                            onChange={() => toggleIndicator(indicator.id)}
                            onClick={(e) => e.stopPropagation()}
                          />
                          <span className="settings-indicator-name">{indicator.name}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              
              {selectedIndicators.length > 0 && (
                <div className="settings-selected-count">
                  {selectedIndicators.length} indicator{selectedIndicators.length !== 1 ? 's' : ''} selected
                </div>
              )}
            </div>
          )}
        </div>

        {/* MT5 Configuration */}
        <div className="settings-category">
          <div 
            className="settings-category-header"
            onClick={() => setSelectedCategory(selectedCategory === 'mt5' ? null : 'mt5')}
          >
            <span className="settings-category-title">MT5 Configuration</span>
            <i className={`fa-solid fa-chevron-${selectedCategory === 'mt5' ? 'down' : 'right'}`}></i>
          </div>
          {selectedCategory === 'mt5' && (
            <MT5SettingsSection />
          )}
        </div>

        {/* Price Ticker Settings */}
        <div className="settings-category">
          <div 
            className="settings-category-header"
            onClick={() => setSelectedCategory(selectedCategory === 'ticker' ? null : 'ticker')}
          >
            <span className="settings-category-title">Price Ticker</span>
            <i className={`fa-solid fa-chevron-${selectedCategory === 'ticker' ? 'down' : 'right'}`}></i>
          </div>
          {selectedCategory === 'ticker' && (
            <div className="settings-category-content">
              <p className="settings-description" style={{ marginBottom: '16px', fontSize: '12px', color: 'var(--text-color)' }}>
                Configure the moving price banner that displays your selected trading pairs around the page edges.
              </p>
              
              <div className="settings-item">
                <div className="settings-item-info">
                  <div className="settings-item-title">Enable Price Ticker</div>
                  <div className="settings-item-description">Show moving price banner with your selected quotes</div>
                </div>
                <label className="settings-toggle">
                  <input
                    type="checkbox"
                    checked={tickerSettings.enabled}
                    onChange={(e) => setTickerSettings(prev => ({ ...prev, enabled: e.target.checked }))}
                  />
                  <span className={`settings-toggle-slider ${tickerSettings.enabled ? 'active' : ''}`}></span>
                </label>
              </div>

              {tickerSettings.enabled && (
                <>
                  <div className="settings-item">
                    <div className="settings-item-info">
                      <div className="settings-item-title">Pause Ticker</div>
                      <div className="settings-item-description">Temporarily stop the ticker from moving</div>
                    </div>
                    <label className="settings-toggle">
                      <input
                        type="checkbox"
                        checked={tickerSettings.paused}
                        onChange={(e) => setTickerSettings(prev => ({ ...prev, paused: e.target.checked }))}
                      />
                      <span className={`settings-toggle-slider ${tickerSettings.paused ? 'active' : ''}`}></span>
                    </label>
                  </div>

                  <div className="settings-item">
                    <div className="settings-item-info">
                      <div className="settings-item-title">Position</div>
                      <div className="settings-item-description">Show ticker at top only or all around page</div>
                    </div>
                    <select
                      value={tickerSettings.position}
                      onChange={(e) => setTickerSettings(prev => ({ ...prev, position: e.target.value }))}
                      style={{
                        padding: '6px 12px',
                        border: '1px solid var(--border-color)',
                        borderRadius: '4px',
                        background: 'var(--input-bg)',
                        color: 'var(--text-color)',
                        fontSize: '12px'
                      }}
                    >
                      <option value="top">Top Banner Only</option>
                      <option value="full">Full Perimeter</option>
                    </select>
                  </div>

                  {userQuotes && userQuotes.length > 0 && (
                    <div className="settings-item" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: '12px' }}>
                      <div className="settings-item-info" style={{ width: '100%' }}>
                        <div className="settings-item-title">Visible Pairs</div>
                        <div className="settings-item-description">Select which pairs to display in the ticker</div>
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', width: '100%' }}>
                        {userQuotes.map(pair => (
                          <label key={pair} style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                            <input
                              type="checkbox"
                              checked={tickerSettings.visiblePairs?.includes(pair) ?? true}
                              onChange={(e) => {
                                const current = tickerSettings.visiblePairs || []
                                if (e.target.checked) {
                                  setTickerSettings(prev => ({
                                    ...prev,
                                    visiblePairs: [...current, pair]
                                  }))
                                } else {
                                  setTickerSettings(prev => ({
                                    ...prev,
                                    visiblePairs: current.filter(p => p !== pair)
                                  }))
                                }
                              }}
                            />
                            <span>{pair}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>
          )}
        </div>

        {/* Pop-up Settings */}
        <div className="settings-category">
          <div 
            className="settings-category-header"
            onClick={() => setSelectedCategory(selectedCategory === 'popup' ? null : 'popup')}
          >
            <span className="settings-category-title">Pop-up Settings</span>
            <i className={`fa-solid fa-chevron-${selectedCategory === 'popup' ? 'down' : 'right'}`}></i>
          </div>
          {selectedCategory === 'popup' && (
            <div className="settings-category-content">
              <p className="settings-description" style={{ marginBottom: '16px', fontSize: '12px', color: 'var(--text-color)' }}>
                Configure how pop-ups (messages, trades) behave when opened.
              </p>
              
              <div className="settings-item">
                <div className="settings-item-info">
                  <div className="settings-item-title">Show Mini Chart & Trade Controls</div>
                  <div className="settings-item-description">
                    When enabled: Pop-ups blur the screen and show a mini chart with trade controls above the pop-up.
                    When disabled: Pop-ups display without blur, just the pop-up content (no mini chart or trade controls).
                  </div>
                </div>
                <label className="settings-toggle">
                  <input
                    type="checkbox"
                    checked={popupSettings.showMiniChartInFullscreen}
                    onChange={(e) => setPopupSettings(prev => ({ ...prev, showMiniChartInFullscreen: e.target.checked }))}
                  />
                  <span className={`settings-toggle-slider ${popupSettings.showMiniChartInFullscreen ? 'active' : ''}`}></span>
                </label>
              </div>
            </div>
          )}
        </div>

        {/* Trading Display Settings */}
        <div className="settings-category">
          <div 
            className="settings-category-header"
            onClick={() => setSelectedCategory(selectedCategory === 'tradingDisplay' ? null : 'tradingDisplay')}
          >
            <span className="settings-category-title">Trading Display</span>
            <i className={`fa-solid fa-chevron-${selectedCategory === 'tradingDisplay' ? 'down' : 'right'}`}></i>
          </div>
          {selectedCategory === 'tradingDisplay' && (
            <div className="settings-category-content">
              <p className="settings-description" style={{ marginBottom: '16px', fontSize: '12px', color: 'var(--text-color)' }}>
                Configure how Stop Loss (S/L) and Take Profit (T/P) values are displayed on trade cards and in the open trades section.
              </p>
              
              <div className="settings-item">
                <div className="settings-item-info">
                  <div className="settings-item-title">S/L & T/P Display Mode</div>
                  <div className="settings-item-description">
                    Choose whether to display Stop Loss and Take Profit as currency amounts ($) or as trade prices.
                    This affects how S/L and T/P are shown on trade cards and in the open trades section.
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <button
                    className={`mode-toggle-btn ${slTpDisplayMode === 'currency' ? 'active' : ''}`}
                    onClick={() => setSlTpDisplayMode('currency')}
                    style={{ minWidth: '100px' }}
                  >
                    Currency ($)
                  </button>
                  <button
                    className={`mode-toggle-btn ${slTpDisplayMode === 'price' ? 'active' : ''}`}
                    onClick={() => setSlTpDisplayMode('price')}
                    style={{ minWidth: '100px' }}
                  >
                    Price
                  </button>
                </div>
              </div>
              
              <div className="settings-selected-count" style={{ marginTop: '12px', background: '#dbeafe', color: '#1e40af', padding: '8px', borderRadius: '4px', fontSize: '12px' }}>
                {slTpDisplayMode === 'currency' 
                  ? 'S/L and T/P will be displayed as currency amounts (e.g., +$5.54, -$4.00)'
                  : 'S/L and T/P will be displayed as trade prices (e.g., 4338.16, 4328.16)'}
              </div>

            </div>
          )}
        </div>

        {/* Trading Configuration */}
        <div className="settings-category">
          <div 
            className="settings-category-header"
            onClick={() => setSelectedCategory(selectedCategory === 'trading' ? null : 'trading')}
          >
            <span className="settings-category-title">Trading Configuration</span>
            <i className={`fa-solid fa-chevron-${selectedCategory === 'trading' ? 'down' : 'right'}`}></i>
          </div>
          {selectedCategory === 'trading' && (
            <div className="settings-category-content">
              <ConfigPanels 
                accountId={accountId} 
                accountInfo={accountInfo}
                onAction={onRefresh}
              />
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function MT5SettingsSection() {
  const [defaultMt5Path, setDefaultMt5Path] = useState('')
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState({ type: '', text: '' })

  useEffect(() => {
    loadSettings()
  }, [])

  const loadSettings = async () => {
    setLoading(true)
    try {
      const { api } = await import('../api')
      const settings = await api.getUserSettings()
      setDefaultMt5Path(settings.default_mt5_path || '')
    } catch (error) {
      console.error('Error loading settings:', error)
      setMessage({ type: 'error', text: 'Failed to load settings' })
    } finally {
      setLoading(false)
    }
  }

  const saveSettings = async () => {
    setSaving(true)
    setMessage({ type: '', text: '' })
    try {
      const { api } = await import('../api')
      await api.saveUserSettings({ default_mt5_path: defaultMt5Path || null })
      setMessage({ type: 'success', text: 'Settings saved successfully!' })
      setTimeout(() => setMessage({ type: '', text: '' }), 3000)
    } catch (error) {
      console.error('Error saving settings:', error)
      setMessage({ type: 'error', text: 'Failed to save settings' })
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="settings-category-content">
      <p className="settings-description" style={{ marginBottom: '16px', fontSize: '12px', color: 'var(--text-color)' }}>
        Set your default MT5 installation path. This will be used automatically when connecting new MT5 accounts.
        You can still override it for individual accounts.
      </p>
      
      {loading ? (
        <div style={{ padding: '20px', textAlign: 'center' }}>Loading...</div>
      ) : (
        <>
          <div className="settings-item" style={{ marginBottom: '16px' }}>
            <div className="settings-item-info">
              <div className="settings-item-title">Default MT5 Installation Path</div>
              <div className="settings-item-description">
                Path to your MT5 terminal folder (e.g., C:\Program Files\MetaTrader 5 IC Markets Global)
              </div>
            </div>
            <input
              type="text"
              value={defaultMt5Path}
              onChange={(e) => setDefaultMt5Path(e.target.value)}
              placeholder="C:\\Program Files\\MetaTrader 5 IC Markets Global"
              className="settings-api-input"
              style={{
                padding: '8px 12px',
                border: '1px solid var(--border-color)',
                borderRadius: '4px',
                background: 'var(--input-bg)',
                color: 'var(--text-color)',
                fontSize: '12px',
                width: '100%',
                maxWidth: '500px',
                fontFamily: 'monospace'
              }}
            />
          </div>
          
          {message.text && (
            <div style={{
              marginTop: '8px',
              padding: '8px',
              borderRadius: '4px',
              background: message.type === 'success' ? '#d1fae5' : '#fee2e2',
              color: message.type === 'success' ? '#065f46' : '#991b1b',
              fontSize: '12px'
            }}>
              {message.text}
            </div>
          )}
          
          <button
            className="btn btn-primary"
            onClick={saveSettings}
            disabled={saving}
            style={{ marginTop: '12px' }}
          >
            {saving ? 'Saving...' : 'Save Settings'}
          </button>
        </>
      )}
    </div>
  )
}

export default Settings

