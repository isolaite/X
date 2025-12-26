import React, { useState, useEffect, useRef, useCallback } from 'react'
import Chart from './Chart'
import OrderFlowChart from './OrderFlowChart'
import HorizontalDOM from './HorizontalDOM'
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
  
  // Trade page chart view mode
  const [tradePageViewMode, setTradePageViewMode] = useState(() => {
    const saved = localStorage.getItem('tradePageViewMode')
    return saved || 'candlestick'
  })
  
  // S/L and T/P display mode: 'currency' or 'price'
  const [slTpDisplayMode, setSlTpDisplayMode] = useState(() => {
    const saved = localStorage.getItem('slTpDisplayMode')
    return saved || 'currency'
  })

  // Configurable S/L Quick-increment amount
  const [slIncrement, setSlIncrement] = useState(() => {
    const saved = localStorage.getItem('slIncrement')
    return saved !== null ? parseFloat(saved) : -5
  })

  // Configurable T/P Quick-increment amount
  const [tpIncrement, setTpIncrement] = useState(() => {
    const saved = localStorage.getItem('tpIncrement')
    return saved !== null ? parseFloat(saved) : 5
  })

  // Configurable S/L calculation base (entry price vs current profit)
  const [slCalculationBase, setSlCalculationBase] = useState(() => {
    const saved = localStorage.getItem('slCalculationBase')
    return saved || 'entry' // 'entry' or 'profit'
  })

  // Configurable T/P calculation base (entry price vs current profit)
  const [tpCalculationBase, setTpCalculationBase] = useState(() => {
    const saved = localStorage.getItem('tpCalculationBase')
    return saved || 'entry' // 'entry' or 'profit'
  })

  useEffect(() => {
    const onSlIncrementChanged = (e) => setSlIncrement(Number(e.detail))
    const onTpIncrementChanged = (e) => setTpIncrement(Number(e.detail))
    const onSlBaseChanged = (e) => setSlCalculationBase(e.detail || 'entry')
    const onTpBaseChanged = (e) => setTpCalculationBase(e.detail || 'entry')
    const onStorage = () => {
      setSlIncrement(parseFloat(localStorage.getItem('slIncrement') || '-5'))
      setTpIncrement(parseFloat(localStorage.getItem('tpIncrement') || '5'))
      setSlCalculationBase(localStorage.getItem('slCalculationBase') || 'entry')
      setTpCalculationBase(localStorage.getItem('tpCalculationBase') || 'entry')
    }
    window.addEventListener('slIncrementChanged', onSlIncrementChanged)
    window.addEventListener('tpIncrementChanged', onTpIncrementChanged)
    window.addEventListener('slCalculationBaseChanged', onSlBaseChanged)
    window.addEventListener('tpCalculationBaseChanged', onTpBaseChanged)
    window.addEventListener('storage', onStorage)
    return () => {
      window.removeEventListener('slIncrementChanged', onSlIncrementChanged)
      window.removeEventListener('tpIncrementChanged', onTpIncrementChanged)
      window.removeEventListener('slCalculationBaseChanged', onSlBaseChanged)
      window.removeEventListener('tpCalculationBaseChanged', onTpBaseChanged)
      window.removeEventListener('storage', onStorage)
    }
  }, [])
  
  // Track previous trading live status to detect changes
  // Initialize as false so first check can detect if trading is live
  const [prevTradingLive, setPrevTradingLive] = useState(false)
  
  // Listen for display mode changes from Settings
  useEffect(() => {
    const handleDisplayModeChange = (e) => {
      // When display mode changes, preserve the cache - don't clear it
      // The cache stores price values (not formatted), and formatSlTp will convert them to the new display mode
      // CRITICAL: Do NOT clear localSlTpCache - it contains the actual price values that need to persist
      setSlTpDisplayMode(e.detail)
      // The cache already has price values, so formatSlTp will just format them differently
      // No need to force refresh - the component will re-render with new display mode
    }
    window.addEventListener('slTpDisplayModeChanged', handleDisplayModeChange)
    return () => window.removeEventListener('slTpDisplayModeChanged', handleDisplayModeChange)
  }, [])
  
  // Track which S/L and T/P fields are being edited
  const [editingSlTp, setEditingSlTp] = useState({}) // { ticket: { field: 'sl' | 'tp', value: string } }
  const [isTradingLive, setIsTradingLive] = useState(true) // Track if trading is live
  const [tradesCloseWithTp, setTradesCloseWithTp] = useState(new Set()) // Track trades scheduled to close with TP (ticket IDs)
  // Cache of TP/SL values we've set locally (to keep them visible until refresh updates the trade object)
  // Use global window object to share cache between Home.jsx and Messages.jsx
  const [localSlTpCache, setLocalSlTpCache] = useState(() => {
    // Initialize from global cache if it exists, otherwise start empty
    return window.__localSlTpCache || {}
  })
  
  // Sync local state with global cache
  useEffect(() => {
    window.__localSlTpCache = localSlTpCache
  }, [localSlTpCache])
  
  // Listen for cache updates from Messages.jsx
  useEffect(() => {
    const handleCacheUpdate = () => {
      if (window.__localSlTpCache) {
        setLocalSlTpCache({ ...window.__localSlTpCache })
      }
    }
    window.addEventListener('slTpCacheUpdated', handleCacheUpdate)
    return () => window.removeEventListener('slTpCacheUpdated', handleCacheUpdate)
  }, [])
  
  // Sync cache with MT5 trade data - remove stale cached TP/SL values
  useEffect(() => {
    if (!trades || trades.length === 0) return
    
    setLocalSlTpCache(prev => {
      const updated = { ...prev }
      let hasChanges = false
      
      // For each cached ticket, check if MT5 trade has matching TP/SL
      Object.keys(updated).forEach(ticketStr => {
        const ticket = Number(ticketStr)
        const trade = trades.find(t => t.ticket === ticket)
        
        if (trade) {
          // Trade exists in MT5, sync cache with MT5 values
          const cachedTp = updated[ticketStr]?.tp
          const cachedSl = updated[ticketStr]?.sl
          const mt5Tp = trade.tp
          const mt5Sl = trade.sl
          
          // If cache has TP but MT5 doesn't, remove from cache
          if (cachedTp !== null && cachedTp !== undefined && (!mt5Tp || mt5Tp === 0)) {
            if (!updated[ticketStr]) updated[ticketStr] = {}
            updated[ticketStr].tp = null
            hasChanges = true
          }
          
          // If cache has SL but MT5 doesn't, remove from cache
          if (cachedSl !== null && cachedSl !== undefined && (!mt5Sl || mt5Sl === 0)) {
            if (!updated[ticketStr]) updated[ticketStr] = {}
            updated[ticketStr].sl = null
            hasChanges = true
          }
        } else {
          // Trade doesn't exist in MT5 anymore, remove from cache
          delete updated[ticketStr]
          hasChanges = true
        }
      })
      
      if (hasChanges) {
        window.__localSlTpCache = updated
        window.dispatchEvent(new CustomEvent('slTpCacheUpdated'))
        return updated
      }
      
      return prev
    })
  }, [trades])
  
  // Helper function to calculate price equivalent of $5
  const getPriceEquivalent = (trade, amount = 5) => {
    const volume = trade.volume || 0.01
    const contractSize = 100 // Standard contract size multiplier
    // priceDiff * volume * contractSize = amount
    // priceDiff = amount / (volume * contractSize)
    return amount / (volume * contractSize)
  }

  // Helper: convert a desired profit (in account currency) to a price level for the trade
  const profitToPrice = (trade, desiredProfitCurrency) => {
    const volume = trade.volume || 0.01
    const contractSize = 100
    const priceDiff = desiredProfitCurrency / (volume * contractSize)
    return trade.direction === 'BUY' ? (trade.price_open + priceDiff) : (trade.price_open - priceDiff)
  }
  
  // Helper function to get TP/SL value (check local cache first, then trade object)
  const getSlTpValue = (trade, field) => {
    const ticket = trade.ticket
    // CRITICAL: Always check local cache FIRST - cached values take absolute precedence
    // The cache stores price values that persist across display mode changes
    // Use !== undefined check to allow 0 as a valid value
    if (localSlTpCache[ticket] && localSlTpCache[ticket][field] !== undefined && localSlTpCache[ticket][field] !== null) {
      return localSlTpCache[ticket][field]
    }
    // Fall back to trade object (but only if it's not undefined/null, to preserve cache)
    if (trade[field] !== undefined && trade[field] !== null) {
      return trade[field]
    }
    // If trade doesn't have value and cache doesn't have value, return undefined
    return undefined
  }
  
  // Check if trading is live
  useEffect(() => {
    if (!accountId) return
    
    const checkTradingLive = async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          const result = await api.isTradingLive(accountId)
          setIsTradingLive(result.is_live || false)
        }
      } catch (error) {
        setIsTradingLive(true) // Default to live if error
      }
    }
    
    checkTradingLive()
    const interval = setInterval(checkTradingLive, 5000) // Check every 5 seconds
    return () => clearInterval(interval)
  }, [accountId])
  
  // Helper function to calculate S/L or T/P in currency or price format
  const formatSlTp = (trade, field, displayMode) => {
    const value = getSlTpValue(trade, field)
    // Only return null if value is truly undefined/null, not if it's 0 (0 is a valid price)
    if (value === undefined || value === null) return null
    
    // Ensure value is a number
    const numValue = typeof value === 'string' ? parseFloat(value) : value
    
    if (displayMode === 'currency') {
      // Calculate currency difference
      const priceDiff = trade.direction === 'BUY' 
        ? (numValue - trade.price_open) 
        : (trade.price_open - numValue)
      const currencyValue = priceDiff * (trade.volume || 0.01) * 100 // Assuming 100 is the contract size multiplier
      return currencyValue >= 0 ? `+${currencyValue.toFixed(2)}` : currencyValue.toFixed(2)
    } else {
      // Show as price
      return numValue.toFixed(2)
    }
  }
  
  // Helper function to handle S/L or T/P edit
  const handleSlTpEdit = async (trade, field, newValue, isTradingLive, skipDuplicateCheck = false, isAbsolutePrice = false) => {
    const ticket = trade.ticket
    const currentValue = getSlTpValue(trade, field)
    
    console.log(`[DEBUG] handleSlTpEdit called:`)
    console.log(`  - Trade: ${trade.direction} ticket=${ticket}, price_open=${trade.price_open}, volume=${trade.volume}`)
    console.log(`  - Field: ${field}, newValue="${newValue}", currentValue=${currentValue}`)
    console.log(`  - displayMode=${slTpDisplayMode}, isAbsolutePrice=${isAbsolutePrice}`)
    
    // Parse the new value based on display mode
    let newPrice = null
    if (newValue && newValue.trim() !== '') {
      const trimmedValue = newValue.trim()
      
      // Check if user entered '0' to remove TP/SL
      if (trimmedValue === '0') {
        newPrice = 0 // Will be sent as null to backend to remove TP/SL
        console.log(`User entered 0 to remove ${field}`)
      } else if (isAbsolutePrice) {
        // Value is already a calculated absolute price (from right-click), use as-is
        newPrice = parseFloat(trimmedValue)
        console.log(`Absolute price mode: newPrice=${newPrice}`)
      } else if (slTpDisplayMode === 'currency') {
        // In currency mode: interpret as profit/loss amount
        // 5 or +5 means +$5 profit, -5 means -$5 (loss)
        const currencyValue = parseFloat(trimmedValue)
        if (!isNaN(currencyValue)) {
          // Convert currency to price
          const contractSize = 100
          const priceDiff = currencyValue / ((trade.volume || 0.01) * contractSize)
          
          // Determine base price for calculation based on field (SL or TP)
          const calculationBase = field === 'tp' ? tpCalculationBase : slCalculationBase
          let basePrice = trade.price_open
          if (calculationBase === 'profit') {
            // Calculate price that represents current profit point
            const currentProfit = parseFloat(trade.profit) || 0
            basePrice = profitToPrice(trade, currentProfit)
          }
          
          // TP and SL have opposite directions
          if (field === 'tp') {
            // Take Profit: profit is in the direction of the trade
            if (trade.direction === 'BUY') {
              newPrice = basePrice + priceDiff  // BUY TP is above base
            } else {
              newPrice = basePrice - priceDiff  // SELL TP is below base
            }
          } else {
            // Stop Loss: loss is opposite to the direction of the trade
            if (trade.direction === 'BUY') {
              newPrice = basePrice - priceDiff  // BUY SL is below base
            } else {
              newPrice = basePrice + priceDiff  // SELL SL is above base
            }
          }
          console.log(`[DEBUG] Currency mode calculation:`)
          console.log(`  - currencyValue=${currencyValue}`)
          console.log(`  - calculationBase=${slTpCalculationBase}`)
          console.log(`  - basePrice=${basePrice}`)
          console.log(`  - contractSize=100, volume=${trade.volume}`)
          console.log(`  - priceDiff=${priceDiff}`)
          console.log(`  - price_open=${trade.price_open}`)
          console.log(`  - Calculated newPrice=${newPrice}`)
        }
      } else {
        // In price mode: interpret as absolute price level
        const absolutePrice = parseFloat(trimmedValue)
        if (!isNaN(absolutePrice)) {
          newPrice = absolutePrice
          console.log(`Price mode: absolutePrice=${absolutePrice}`)
        }
      }
    }
    
    // If no valid price was parsed, exit
    if (newPrice === null) {
      console.log('No valid price parsed, exiting')
      setEditingSlTp(prev => {
        const newState = { ...prev }
        delete newState[ticket]
        return newState
      })
      return
    }
    
    // If value didn't change, just exit edit mode
    if (newPrice === currentValue) {
      setEditingSlTp(prev => {
        const newState = { ...prev }
        delete newState[ticket]
        return newState
      })
      return
    }
    
    try {
      // Always use modifyPosition - it works whether trading is live or not
      // The backend will handle scheduling if needed
      // Send 0 to backend to remove TP/SL (backend converts 0 to omit from MT5 request)
      const slValue = field === 'sl' ? newPrice : (getSlTpValue(trade, 'sl') || null)
      const tpValue = field === 'tp' ? newPrice : (getSlTpValue(trade, 'tp') || null)
      await api.modifyPosition(accountId, ticket, { sl: slValue, tp: tpValue })
      
      // Update local cache immediately
      setLocalSlTpCache(prev => {
        const updated = { ...prev }
        
        if (newPrice === 0) {
          // Remove the field from cache when set to 0
          if (updated[ticket]) {
            delete updated[ticket][field]
            // If no fields left for this ticket, remove the ticket entry
            if (Object.keys(updated[ticket]).length === 0) {
              delete updated[ticket]
            }
          }
        } else {
          // Set the new value
          updated[ticket] = {
            ...updated[ticket],
            [field]: newPrice
          }
        }
        
        // Update global cache and notify other components
        window.__localSlTpCache = updated
        window.dispatchEvent(new CustomEvent('slTpCacheUpdated'))
        return updated
      })
      
      if (window.addUserMessage) {
        const statusMsg = !isTradingLive ? ' (scheduled for when trading resumes)' : ''
        await window.addUserMessage(`${field.toUpperCase()} updated for trade #${ticket}${statusMsg}.`, 'success')
      }
      
      // Delay refresh slightly to allow backend to process, then refresh
      // This ensures the cache value persists even if refresh returns stale data
      setTimeout(() => {
        if (onRefresh) onRefresh()
      }, 500)
      
      // Exit edit mode
      setEditingSlTp(prev => {
        const newState = { ...prev }
        delete newState[ticket]
        return newState
      })
    } catch (error) {
      console.error(`Error modifying ${field}:`, error)
      
      // Check if error is due to market being closed
      let errorMessage = error.message || ''
      let errorDetail = ''
      
      // Try to parse JSON error response - handle both string and object formats
      try {
        // First, try to parse the entire message as JSON
        if (errorMessage && (errorMessage.startsWith('{') || errorMessage.includes('{'))) {
          const jsonMatch = errorMessage.match(/\{.*\}/)
          if (jsonMatch) {
            try {
              const errorObj = JSON.parse(jsonMatch[0])
              errorDetail = errorObj.detail || errorMessage
              errorMessage = errorDetail
            } catch (parseError) {
              console.log('Failed to parse JSON from error message:', parseError)
            }
          }
        }
        // Also check if error object itself has detail
        if (error.detail) {
          errorDetail = error.detail
          errorMessage = errorDetail
        }
      } catch (e) {
        // Not JSON, use message as is
        console.log('Error parsing JSON:', e)
      }
      
      // Check for market closed indicators (case-insensitive)
      // Check both the original error message and the parsed detail
      const errorText = (errorDetail || errorMessage || String(error) || '').toLowerCase()
      const originalMessage = String(errorMessage || error || '')
      const fullErrorString = String(error)
      
      // Check multiple sources for market closed indicators
      const isMarketClosed = errorText.includes('market closed') || 
                            errorText.includes('10018') ||
                            originalMessage.includes('Market closed') ||
                            originalMessage.includes('10018') ||
                            originalMessage.includes('market closed') ||
                            fullErrorString.toLowerCase().includes('market closed') ||
                            fullErrorString.includes('10018')
      
      console.log(`[DEBUG] Market closed check: isMarketClosed=${isMarketClosed}, isTradingLive=${isTradingLive}`)
      console.log(`[DEBUG]   errorMessage="${errorMessage}"`)
      console.log(`[DEBUG]   errorDetail="${errorDetail}"`)
      console.log(`[DEBUG]   errorText="${errorText}"`)
      console.log(`[DEBUG]   fullErrorString="${fullErrorString}"`)
      
      // If market is closed, schedule the modification (regardless of isTradingLive)
      // The market being closed means we can't modify immediately, so always schedule
      if (isMarketClosed) {
        console.log(`[DEBUG] Market is closed, scheduling ${field} modification for trade #${ticket}`)
        try {
          const sl = field === 'sl' ? newPrice : (getSlTpValue(trade, 'sl') || null)
          const tp = field === 'tp' ? newPrice : (getSlTpValue(trade, 'tp') || null)
          
          // Schedule the modification
          await api.scheduleAction(accountId, 'modify_sl_tp', {
            ticket: ticket,
            sl: sl,
            tp: tp
          })
          
          // Update local cache immediately so the value stays visible
          setLocalSlTpCache(prev => {
            const updated = {
              ...prev,
              [ticket]: {
                ...prev[ticket],
                [field]: newPrice
              }
            }
            // Update global cache and notify other components
            window.__localSlTpCache = updated
            window.dispatchEvent(new CustomEvent('slTpCacheUpdated'))
            return updated
          })
          
          if (window.addUserMessage) {
            await window.addUserMessage(`${field.toUpperCase()} scheduled for trade #${ticket} (will be set when market opens).`, 'success')
          }
          
          // Delay refresh slightly to allow backend to process
          setTimeout(() => {
            if (onRefresh) onRefresh()
          }, 500)
          
          // Exit edit mode
          setEditingSlTp(prev => {
            const newState = { ...prev }
            delete newState[ticket]
            return newState
          })
          return // Successfully scheduled, exit early
        } catch (scheduleError) {
          console.error(`Error scheduling ${field} modification:`, scheduleError)
          if (window.addUserMessage) {
            await window.addUserMessage(`Error scheduling ${field.toUpperCase()} for trade #${ticket}: ${scheduleError.message || 'Unknown error'}`, 'error')
          }
        }
      }
      
      // If we get here, either market is not closed or scheduling failed
      if (window.addUserMessage) {
        await window.addUserMessage(`Error updating ${field.toUpperCase()} for trade #${ticket}: ${error.message || 'Unknown error'}`, 'error')
      }
      // Exit edit mode even on error
      setEditingSlTp(prev => {
        const newState = { ...prev }
        delete newState[ticket]
        return newState
      })
    }
  }
  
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
  const [scheduledCloses, setScheduledCloses] = useState(new Set()) // Track trades scheduled to close on resume

  // Expose volume state globally for Messages component
  useEffect(() => {
    window.updateTradePageVolume = (newVolume) => {
      setVolume(newVolume)
      setVolumeInput(newVolume.toFixed(2))
    }
    window.getTradePageVolume = () => volume
    window.getTradePageVolumeInput = () => isVolumeEditing ? volumeInput : volume.toFixed(2)
    window.getTradePageIsVolumeEditing = () => isVolumeEditing
    return () => {
      delete window.updateTradePageVolume
      delete window.getTradePageVolume
      delete window.getTradePageVolumeInput
      delete window.getTradePageIsVolumeEditing
    }
  }, [volume, volumeInput, isVolumeEditing])

  const [useStop, setUseStop] = useState(false)
  const [livePrice, setLivePrice] = useState(currentPrice || 4299.50)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [showIndicatorsModal, setShowIndicatorsModal] = useState(false)
  const [showSymbolSelector, setShowSymbolSelector] = useState(false)
  const [showLockedChartSelector, setShowLockedChartSelector] = useState(false)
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

  const handleBuy = useCallback(async (providedVolume) => {
    console.log('[DEBUG] handleBuy called - START')
    console.log('[DEBUG] handleBuy - Current dependencies:', {
      accountId,
      volume,
      tradePageSymbol,
      onRefresh: !!onRefresh,
      providedVolume
    })
    console.log('[DEBUG] handleBuy - API object:', {
      hasManualBuy: typeof api.manualBuy === 'function',
      apiKeys: Object.keys(api)
    })
    
    try {
      // Use provided volume or fall back to state volume
      const tradeVolume = providedVolume !== undefined ? providedVolume : volume
      console.log('[DEBUG] handleBuy - Processing trade:', { 
        providedVolume, 
        volume, 
        tradeVolume,
        accountId,
        tradePageSymbol 
      })
      
      console.log('[DEBUG] handleBuy - Calling api.manualBuy...')
      const result = await api.manualBuy(accountId, tradeVolume, tradePageSymbol)
      console.log('[DEBUG] handleBuy - API call successful:', result)
      
      if (onRefresh) {
        console.log('[DEBUG] handleBuy - Calling onRefresh...')
        onRefresh()
      } else {
        console.log('[DEBUG] handleBuy - No onRefresh function provided')
      }
      
      console.log('[DEBUG] handleBuy - COMPLETED successfully')
    } catch (error) {
      console.error('[DEBUG] handleBuy - ERROR:', {
        message: error.message,
        stack: error.stack,
        name: error.name,
        accountId,
        volume,
        tradePageSymbol,
        providedVolume
      })
      throw error // Re-throw to see the full error
    }
  }, [accountId, volume, tradePageSymbol, onRefresh])

  const handleSell = useCallback(async (providedVolume) => {
    console.log('[DEBUG] handleSell called - START')
    console.log('[DEBUG] handleSell - Current dependencies:', {
      accountId,
      volume,
      tradePageSymbol,
      onRefresh: !!onRefresh,
      providedVolume
    })
    console.log('[DEBUG] handleSell - API object:', {
      hasManualSell: typeof api.manualSell === 'function',
      apiKeys: Object.keys(api)
    })
    
    try {
      // Use provided volume or fall back to state volume
      const tradeVolume = providedVolume !== undefined ? providedVolume : volume
      console.log('[DEBUG] handleSell - Processing trade:', { 
        providedVolume, 
        volume, 
        tradeVolume,
        accountId,
        tradePageSymbol 
      })
      
      console.log('[DEBUG] handleSell - Calling api.manualSell...')
      const result = await api.manualSell(accountId, tradeVolume, tradePageSymbol)
      console.log('[DEBUG] handleSell - API call successful:', result)
      
      if (onRefresh) {
        console.log('[DEBUG] handleSell - Calling onRefresh...')
        onRefresh()
      } else {
        console.log('[DEBUG] handleSell - No onRefresh function provided')
      }
      
      console.log('[DEBUG] handleSell - COMPLETED successfully')
    } catch (error) {
      console.error('[DEBUG] handleSell - ERROR:', {
        message: error.message,
        stack: error.stack,
        name: error.name,
        accountId,
        volume,
        tradePageSymbol,
        providedVolume
      })
      throw error // Re-throw to see the full error
    }
  }, [accountId, volume, tradePageSymbol, onRefresh])

  const handleCloseBuys = async () => {
    try {
      await api.closeBuys(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Close buys error:', error)
    }
  }

  const handleCloseProfitableBuys = async () => {
    try {
      const result = await api.closeProfitableBuys(accountId)
      if (window.addUserMessage) {
        await window.addUserMessage(`Closed ${result.closed} profitable BUY position(s).`, 'success')
      }
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Close profitable buys error:', error)
      if (window.addUserMessage) {
        await window.addUserMessage(`Error closing profitable BUYs: ${error.message}`, 'error')
      }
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

  const handleCloseProfitableSells = async () => {
    try {
      const result = await api.closeProfitableSells(accountId)
      if (window.addUserMessage) {
        await window.addUserMessage(`Closed ${result.closed} profitable SELL position(s).`, 'success')
      }
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Close profitable sells error:', error)
      if (window.addUserMessage) {
        await window.addUserMessage(`Error closing profitable SELLs: ${error.message}`, 'error')
      }
    }
  }

  const handleRemoveAllSlTp = async () => {
    try {
      const result = await api.removeAllSlTp(accountId)
      
      // Set all TP/SL to null in cache so they show as removed
      // Don't clear cache entirely - set to null so cache takes precedence over trade object
      setLocalSlTpCache(prev => {
        const updated = {}
        // For all existing tickets in cache, set tp and sl to null
        Object.keys(prev).forEach(ticket => {
          updated[ticket] = { tp: null, sl: null }
        })
        // Also set for any trades that might not be in cache yet
        if (trades && Array.isArray(trades)) {
          trades.forEach(trade => {
            updated[trade.ticket] = { tp: null, sl: null }
          })
        }
        window.__localSlTpCache = updated
        window.dispatchEvent(new CustomEvent('slTpCacheUpdated'))
        return updated
      })
      
      if (window.addUserMessage) {
        await window.addUserMessage(`Removed TP/SL from ${result.modified} position(s).`, 'success')
      }
      
      // Delay refresh to allow MT5 to update positions
      if (onRefresh) {
        setTimeout(() => {
          onRefresh()
        }, 2000)
      }
    } catch (error) {
      console.error('Remove all SL/TP error:', error)
      if (window.addUserMessage) {
        await window.addUserMessage(`Error removing TP/SL: ${error.message}`, 'error')
      }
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

  // Auto-execute scheduled actions when trading goes live
  useEffect(() => {
    const checkAndExecuteScheduledActions = async () => {
      if (!accountId) return
      
      try {
        // Check if trading is live
        const liveStatus = await api.isTradingLive(accountId)
        const isLive = liveStatus?.live || false
        
        // Detect transition from not live to live
        if (prevTradingLive === false && isLive === true) {
          console.log('Trading just went live - executing scheduled actions')
          
          // Execute all scheduled actions
          const result = await api.executeScheduledActions(accountId)
          
          if (result.executed > 0) {
            console.log(`Executed ${result.executed} scheduled actions`)
            if (onRefresh) onRefresh()
          }
        }
        
        // Update previous status
        setPrevTradingLive(isLive)
      } catch (error) {
        console.error('Error checking/executing scheduled actions:', error)
      }
    }
    
    // Check every 5 seconds
    const interval = setInterval(checkAndExecuteScheduledActions, 5000)
    
    // Initial check
    checkAndExecuteScheduledActions()
    
    return () => clearInterval(interval)
  }, [accountId, prevTradingLive, onRefresh])

  // Initialize scheduled closes from trades data (if backend provides close_on_resume flag)
  // Merge with existing state instead of replacing to preserve user actions
  useEffect(() => {
    setScheduledCloses(prev => {
      const newSet = new Set(prev) // Start with existing scheduled closes
      trades.forEach(trade => {
        if (trade.close_on_resume || trade.scheduled_close) {
          newSet.add(trade.ticket) // Add any from backend
        }
      })
      return newSet
    })
    
    // Update local cache with TP/SL values from trades (merge, don't replace, to preserve locally set values)
    // CRITICAL: Always preserve existing cache values - only update if backend provides a new value
    // This ensures values persist across display mode changes, page refreshes, and component re-renders
    // The cache stores price values (not formatted), so formatSlTp will convert them correctly
    setLocalSlTpCache(prev => {
      let hasChanges = false
      const updated = { ...prev } // Start with ALL existing cached values (preserve everything)
      
      trades.forEach(trade => {
        const ticket = trade.ticket
        const prevTicket = prev[ticket] || {}
        
        // Initialize ticket entry if it doesn't exist
        if (!updated[ticket]) {
          updated[ticket] = {}
        }
        
        // Only update TP if trade has a TP value (including 0) AND it's different from cached value
        // If trade.tp is undefined/null, explicitly preserve the cached value
        if (trade.tp !== undefined && trade.tp !== null) {
          // Backend provided a value - update cache only if different
          if (prevTicket.tp !== trade.tp) {
            hasChanges = true
            updated[ticket].tp = trade.tp
          }
        } else {
          // Backend didn't provide a value - explicitly preserve cached value
          if (prevTicket.tp !== undefined && prevTicket.tp !== null) {
            updated[ticket].tp = prevTicket.tp
          }
        }
        // Only update SL if trade has an SL value (including 0) - don't overwrite cache with undefined
        // If trade.sl is undefined/null, keep the cached value if it exists
        if (trade.sl !== undefined && trade.sl !== null) {
          if (prevTicket.sl !== trade.sl) {
            hasChanges = true
            updated[ticket] = {
              ...updated[ticket],
              sl: trade.sl
            }
          }
        } else if (prevTicket.sl !== undefined && prevTicket.sl !== null) {
          // Keep existing cached SL value if trade doesn't have one yet
          if (!updated[ticket]) {
            updated[ticket] = {}
          }
          if (updated[ticket].sl !== prevTicket.sl) {
            hasChanges = true
            updated[ticket] = {
              ...updated[ticket],
              sl: prevTicket.sl
            }
          }
        }
      })
      
      // Only return new object if there were actual changes to prevent unnecessary re-renders
      return hasChanges ? updated : prev
    })
  }, [trades])

  // Synchronize state with Messages.jsx via window events
  useEffect(() => {
    const handleScheduledClosesChange = (e) => {
      const newSet = new Set(e.detail || [])
      // Only update if different to prevent loops
      setScheduledCloses(prev => {
        if (prev.size !== newSet.size || Array.from(prev).some(t => !newSet.has(t))) {
          return newSet
        }
        return prev
      })
    }
    
    const handleTradesCloseWithTpChange = (e) => {
      const newSet = new Set(e.detail || [])
      // Only update if different to prevent loops
      setTradesCloseWithTp(prev => {
        if (prev.size !== newSet.size || Array.from(prev).some(t => !newSet.has(t))) {
          return newSet
        }
        return prev
      })
    }
    
    const handleEditingSlTpChange = (e) => {
      const newState = e.detail || {}
      // Only update if different to prevent loops
      setEditingSlTp(prev => {
        const prevKeys = Object.keys(prev).sort().join(',')
        const newKeys = Object.keys(newState).sort().join(',')
        if (prevKeys !== newKeys || JSON.stringify(prev) !== JSON.stringify(newState)) {
          return newState
        }
        return prev
      })
    }
    
    window.addEventListener('scheduledClosesChanged', handleScheduledClosesChange)
    window.addEventListener('tradesCloseWithTpChanged', handleTradesCloseWithTpChange)
    window.addEventListener('editingSlTpChanged', handleEditingSlTpChange)
    
    return () => {
      window.removeEventListener('scheduledClosesChanged', handleScheduledClosesChange)
      window.removeEventListener('tradesCloseWithTpChanged', handleTradesCloseWithTpChange)
      window.removeEventListener('editingSlTpChanged', handleEditingSlTpChange)
    }
  }, [])

  // Dispatch state changes to Messages.jsx
  useEffect(() => {
    window.dispatchEvent(new CustomEvent('scheduledClosesChanged', { detail: Array.from(scheduledCloses) }))
  }, [scheduledCloses])

  useEffect(() => {
    window.dispatchEvent(new CustomEvent('tradesCloseWithTpChanged', { detail: Array.from(tradesCloseWithTp) }))
  }, [tradesCloseWithTp])

  useEffect(() => {
    window.dispatchEvent(new CustomEvent('editingSlTpChanged', { detail: editingSlTp }))
  }, [editingSlTp])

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

  // Expose volume handlers globally for Messages component (after handlers are defined)
  useEffect(() => {
    window.handleTradePageVolumeUp = handleVolumeUp
    window.handleTradePageVolumeDown = handleVolumeDown
    window.handleTradePageVolumeChange = handleVolumeChange
    window.handleTradePageVolumeFocus = handleVolumeFocus
    window.handleTradePageVolumeBlur = handleVolumeBlur
    window.handleTradePageVolumeKeyDown = handleVolumeKeyDown
    return () => {
      delete window.handleTradePageVolumeUp
      delete window.handleTradePageVolumeDown
      delete window.handleTradePageVolumeChange
      delete window.handleTradePageVolumeFocus
      delete window.handleTradePageVolumeBlur
      delete window.handleTradePageVolumeKeyDown
    }
  }, [handleVolumeUp, handleVolumeDown, handleVolumeChange, handleVolumeFocus, handleVolumeBlur, handleVolumeKeyDown])

  const quickVolumeOptions = [0.01, 0.02, 0.05, 0.1, 0.2]
  
  const handleQuickVolume = (increment) => {
    const newVolume = volume + increment
    setVolume(newVolume)
    setVolumeInput(newVolume.toFixed(2))
    setIsVolumeEditing(false)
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

  // Handle price updates from chart
  const handlePriceUpdate = useCallback((price) => {
    setLivePrice(price)
  }, [])

  // Calculate prices for display
  const sellPrice = sellTrades.length > 0 
    ? (sellTrades[0].price_current || sellTrades[0].price_open)?.toFixed(2) 
    : livePrice?.toFixed(2) || '0.00'
  const buyPrice = buyTrades.length > 0 
    ? (buyTrades[0].price_current || buyTrades[0].price_open)?.toFixed(2) 
    : livePrice?.toFixed(2) || '0.00'

  // Calculate total volume and profit/loss from all open trades
  const totalVolume = trades.reduce((sum, trade) => sum + (trade.volume || 0), 0)
  const totalProfit = trades.reduce((sum, trade) => sum + (trade.profit || 0), 0)

  // Expose trade handlers and prices separately to avoid dependency issues
  useEffect(() => {
    window.handleTradePageBuy = handleBuy
    window.handleTradePageSell = handleSell
    window.getTradePagePrices = () => ({ sellPrice, buyPrice })
    return () => {
      delete window.handleTradePageBuy
      delete window.handleTradePageSell
      delete window.getTradePagePrices
    }
  }, [sellPrice, buyPrice, handleBuy, handleSell])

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

  // Toggle Order Flow view
  const toggleOrderFlow = () => {
    const newMode = tradePageViewMode === 'candlestick' ? 'orderflow' : 'candlestick'
    setTradePageViewMode(newMode)
    localStorage.setItem('tradePageViewMode', newMode)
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
          onClick={() => {
            // Open Messages popup with trades tab, flag that it's from trade page
            window.dispatchEvent(new CustomEvent('openMessages', { detail: { tab: 'trades', fromTradePage: true } }))
          }}
          style={{ marginLeft: 'auto' }}
        >
          Open Trades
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
          } : {
            display: 'flex',
            flexDirection: 'column'
          }}
        >
          <div style={{ flex: 1, position: 'relative', minHeight: 0, maxHeight: 'calc(100% - 60px)' }}>
            {tradePageViewMode === 'orderflow' ? (
              <OrderFlowChart
                accountId={accountId}
                symbol={tradePageSymbol}
                theme={tradePageChartTheme}
              />
            ) : (
              <AlwaysLiveChart
                connectedAccountId={accountId}
                symbol={tradePageSymbol}
                currentPrice={livePrice}
                onPriceUpdate={handlePriceUpdate}
                showControls={false}
                theme={tradePageChartTheme}
                onThemeChange={(newTheme) => {
                  setTradePageChartTheme(newTheme)
                  localStorage.setItem('tradePageChartTheme', newTheme)
                }}
              />
            )}
            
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

          {/* Horizontal DOM Widget - Below Chart */}
          {!isFullscreen && (
            <div style={{ 
              padding: '8px 0',
              background: tradePageChartTheme === 'dark' ? '#0a0a0a' : '#ffffff',
              display: 'flex',
              justifyContent: 'center',
              alignItems: 'center',
              borderTop: `1px solid ${tradePageChartTheme === 'dark' ? '#1f2937' : '#e5e7eb'}`,
              flexShrink: 0
            }}>
              <HorizontalDOM
                accountId={accountId}
                symbol={tradePageSymbol}
                theme={tradePageChartTheme}
                compact={false}
              />
            </div>
          )}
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
                    <span className="trade-volume" style={{ fontSize: '10px', color: '#6b7280', marginLeft: '8px' }}>
                      Vol: {(trade.volume || 0).toFixed(2)}
                    </span>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '10px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '2px', position: 'relative', zIndex: 10010 }}>
                      <span style={{ color: '#6b7280' }}>TP:</span>
                      {editingSlTp[trade.ticket]?.field === 'tp' ? (
                        <input
                          type="text"
                          className="trade-sl-tp-input"
                          value={editingSlTp[trade.ticket].value}
                          onChange={(e) => {
                            e.stopPropagation()
                            setEditingSlTp(prev => ({
                              ...prev,
                              [trade.ticket]: { field: 'tp', value: e.target.value }
                            }))
                          }}
                          onBlur={(e) => {
                            e.stopPropagation()
                            const value = e.target.value.trim()
                            if (value === '') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            } else {
                              handleSlTpEdit(trade, 'tp', value, isTradingLive)
                            }
                          }}
                          onClick={(e) => {
                            e.stopPropagation()
                          }}
                          onMouseDown={(e) => {
                            e.stopPropagation()
                          }}
                          onFocus={(e) => {
                            e.stopPropagation()
                            // Move cursor to end to prevent auto-selection
                            const input = e.target
                            const length = input.value.length
                            input.setSelectionRange(length, length)
                          }}
                          onKeyDown={(e) => {
                            e.stopPropagation()
                            if (e.key === 'Enter') {
                              e.preventDefault()
                              const value = e.target.value.trim()
                              if (value !== '') {
                                handleSlTpEdit(trade, 'tp', value, isTradingLive)
                              } else {
                                setEditingSlTp(prev => {
                                  const newState = { ...prev }
                                  delete newState[trade.ticket]
                                  return newState
                                })
                              }
                            } else if (e.key === 'Escape') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            }
                          }}
                          autoFocus
                          style={{ width: '60px', padding: '2px 4px', fontSize: '10px', position: 'relative', zIndex: 10010 }}
                        />
                      ) : (
                        <button
                          type="button"
                          style={{ 
                            color: getSlTpValue(trade, 'tp') ? '#3b82f6' : '#9ca3af', 
                            cursor: 'pointer', 
                            minWidth: '60px', 
                            textAlign: 'left',
                            background: 'transparent',
                            border: 'none',
                            padding: 0,
                            font: 'inherit',
                            position: 'relative',
                            zIndex: 10010,
                            pointerEvents: 'auto'
                          }}
                          onMouseDown={(e) => {
                            // Only prevent right-click from triggering onClick, but allow onContextMenu
                            if (e.button === 2 || e.which === 3) {
                              // Don't prevent default - we want the context menu to fire
                              e.stopPropagation()
                            }
                          }}
                          onClick={(e) => {
                            e.stopPropagation()
                            // Only handle left-click
                            if (e.button === 2 || e.which === 3) return
                            setEditingSlTp(prev => ({
                              ...prev,
                              [trade.ticket]: { field: 'tp', value: '' }
                            }))
                          }}
                          onContextMenu={async (e) => {
                            e.preventDefault()
                            e.stopPropagation()
                            // Increment TP by configured amount based on selected base
                            let newTp
                            if (slTpDisplayMode === 'currency') {
                              // Calculate based on selected base (entry or profit)
                              let baseProfit = 0
                              if (tpCalculationBase === 'profit') {
                                baseProfit = parseFloat(trade.profit) || 0
                              }
                              newTp = profitToPrice(trade, baseProfit + tpIncrement)
                            } else {
                              const priceIncrement = getPriceEquivalent(trade, tpIncrement)
                              // If TP is not set, start at entry/profit + increment, otherwise add increment to current
                              const currentTp = getSlTpValue(trade, 'tp')
                              if (currentTp) {
                                // TP is already set, add increment to it
                                if (trade.direction === 'BUY') {
                                  newTp = currentTp + priceIncrement
                                } else {
                                  newTp = currentTp - priceIncrement // For SELL, TP is lower price
                                }
                              } else {
                                // TP is not set, start at entry/profit + increment
                                let basePrice = trade.price_open
                                if (tpCalculationBase === 'profit') {
                                  const currentProfit = parseFloat(trade.profit) || 0
                                  basePrice = profitToPrice(trade, currentProfit)
                                }
                                if (trade.direction === 'BUY') {
                                  newTp = basePrice + priceIncrement
                                } else {
                                  newTp = basePrice - priceIncrement // For SELL, TP is lower price
                                }
                              }
                            }
                            const newTpValue = parseFloat(newTp.toFixed(2))

                            // Update cache immediately so value is visible right away
                            setLocalSlTpCache(prev => {
                              const updated = {
                                ...prev,
                                [trade.ticket]: {
                                  ...prev[trade.ticket],
                                  tp: newTpValue
                                }
                              }
                              // Update global cache and notify other components
                              window.__localSlTpCache = updated
                              window.dispatchEvent(new CustomEvent('slTpCacheUpdated'))
                              return updated
                            })

                            // Skip duplicate check for right-clicks so user can keep clicking
                            await handleSlTpEdit(trade, 'tp', newTp.toFixed(2), isTradingLive, true, true)
                            return false
                          }}
                        >
                          {getSlTpValue(trade, 'tp') ? formatSlTp(trade, 'tp', slTpDisplayMode) : 'Set TP'}
                        </button>
                      )}
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '2px', position: 'relative', zIndex: 10010 }}>
                      <span style={{ color: '#6b7280' }}>SL:</span>
                      {editingSlTp[trade.ticket]?.field === 'sl' ? (
                        <input
                          type="text"
                          className="trade-sl-tp-input"
                          value={editingSlTp[trade.ticket].value}
                          onChange={(e) => {
                            e.stopPropagation()
                            setEditingSlTp(prev => ({
                              ...prev,
                              [trade.ticket]: { field: 'sl', value: e.target.value }
                            }))
                          }}
                          onBlur={(e) => {
                            e.stopPropagation()
                            const value = e.target.value.trim()
                            if (value === '') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            } else {
                              handleSlTpEdit(trade, 'sl', value, isTradingLive)
                            }
                          }}
                          onClick={(e) => {
                            e.stopPropagation()
                          }}
                          onMouseDown={(e) => {
                            e.stopPropagation()
                          }}
                          onFocus={(e) => {
                            e.stopPropagation()
                            // Move cursor to end to prevent auto-selection
                            const input = e.target
                            const length = input.value.length
                            input.setSelectionRange(length, length)
                          }}
                          onKeyDown={(e) => {
                            e.stopPropagation()
                            if (e.key === 'Enter') {
                              e.preventDefault()
                              const value = e.target.value.trim()
                              if (value !== '') {
                                handleSlTpEdit(trade, 'sl', value, isTradingLive)
                              } else {
                                setEditingSlTp(prev => {
                                  const newState = { ...prev }
                                  delete newState[trade.ticket]
                                  return newState
                                })
                              }
                            } else if (e.key === 'Escape') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            }
                          }}
                          autoFocus
                          ref={(input) => {
                            // Ensure input gets focus even when popup is open
                            if (input) {
                              // Use requestAnimationFrame to ensure DOM is ready
                              requestAnimationFrame(() => {
                                setTimeout(() => {
                                  input.focus()
                                  input.select()
                                }, 50)
                              })
                            }
                          }}
                          style={{ width: '60px', padding: '2px 4px', fontSize: '10px', position: 'relative', zIndex: 10010 }}
                        />
                      ) : (
                        <button
                          type="button"
                          style={{ 
                            color: getSlTpValue(trade, 'sl') ? '#ef4444' : '#9ca3af', 
                            cursor: 'pointer', 
                            minWidth: '60px', 
                            textAlign: 'left',
                            background: 'transparent',
                            border: 'none',
                            padding: 0,
                            font: 'inherit',
                            position: 'relative',
                            zIndex: 10010,
                            pointerEvents: 'auto'
                          }}
                          onMouseDown={(e) => {
                            // Only prevent right-click from triggering onClick, but allow onContextMenu
                            if (e.button === 2 || e.which === 3) {
                              // Don't prevent default - we want the context menu to fire
                              e.stopPropagation()
                            }
                          }}
                          onClick={(e) => {
                            e.stopPropagation()
                            // Only handle left-click
                            if (e.button === 2 || e.which === 3) return
                            setEditingSlTp(prev => ({
                              ...prev,
                              [trade.ticket]: { field: 'sl', value: '' }
                            }))
                          }}
                          onContextMenu={async (e) => {
                            e.preventDefault()
                            e.stopPropagation()
                            // Decrement SL by configured amount based on selected base (make it more negative)
                            let newSl
                            if (slTpDisplayMode === 'currency') {
                              const amount = -slIncrement
                              let baseProfit = 0
                              if (slCalculationBase === 'profit') {
                                baseProfit = parseFloat(trade.profit) || 0
                              }
                              const desiredProfitCurrency = baseProfit + amount
                              newSl = profitToPrice(trade, desiredProfitCurrency)
                            } else {
                              // Price mode: keep previous behavior (price-equivalent decrement)
                              const priceDecrement = getPriceEquivalent(trade, slIncrement)
                              const currentSl = getSlTpValue(trade, 'sl')
                              if (currentSl) {
                                if (trade.direction === 'BUY') {
                                  newSl = currentSl - priceDecrement
                                } else {
                                  newSl = currentSl + priceDecrement
                                }
                              } else {
                                let basePrice = trade.price_open
                                if (slCalculationBase === 'profit') {
                                  const currentProfit = parseFloat(trade.profit) || 0
                                  basePrice = profitToPrice(trade, currentProfit)
                                }
                                if (trade.direction === 'BUY') {
                                  newSl = basePrice - priceDecrement
                                } else {
                                  newSl = basePrice + priceDecrement
                                }
                              }
                            }
                            const newSlValue = parseFloat(newSl.toFixed(2))
                            
                            // Update cache immediately so value is visible right away
                            setLocalSlTpCache(prev => {
                              const updated = {
                                ...prev,
                                [trade.ticket]: {
                                  ...prev[trade.ticket],
                                  sl: newSlValue
                                }
                              }
                              // Update global cache and notify other components
                              window.__localSlTpCache = updated
                              window.dispatchEvent(new CustomEvent('slTpCacheUpdated'))
                              return updated
                            })

                            // Skip duplicate check for right-clicks so user can keep clicking
                            await handleSlTpEdit(trade, 'sl', newSl.toFixed(2), isTradingLive, true, true)
                            return false
                          }}
                        >
                          {getSlTpValue(trade, 'sl') ? formatSlTp(trade, 'sl', slTpDisplayMode) : 'Set SL'}
                        </button>
                      )}
                    </div>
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
                      const isScheduled = scheduledCloses.has(ticket)
                      const isCloseWithTp = tradesCloseWithTp.has(ticket)
                      
                      // If this is a close-with-TP trade, cancel it first
                      if (isCloseWithTp) {
                        setTradesCloseWithTp(prev => {
                          const newSet = new Set(prev)
                          newSet.delete(ticket)
                          return newSet
                        })
                        if (isScheduled) {
                          await api.cancelScheduleCloseOnResume(accountId, ticket)
                          setScheduledCloses(prev => {
                            const newSet = new Set(prev)
                            newSet.delete(ticket)
                            return newSet
                          })
                        }
                        if (window.addUserMessage) {
                          await window.addUserMessage(`Cancelled close with TP for trade #${ticket}.`, 'note')
                        }
                        if (onRefresh) onRefresh()
                        return
                      }
                      
                      // If trading is not live, toggle scheduled close
                      if (!isTradingLive) {
                        try {
                          if (isScheduled) {
                            await api.cancelScheduleCloseOnResume(accountId, ticket)
                            setScheduledCloses(prev => {
                              const newSet = new Set(prev)
                              newSet.delete(ticket)
                              return newSet
                            })
                            if (window.addUserMessage) {
                              await window.addUserMessage(`Cancelled scheduled close for trade #${ticket}. Trade will remain open when trading resumes.`, 'note')
                            }
                          } else {
                            await api.scheduleCloseOnResume(accountId, ticket)
                            setScheduledCloses(prev => new Set(prev).add(ticket))
                            if (window.addUserMessage) {
                              await window.addUserMessage(`Trade #${ticket} scheduled to close when trading resumes (after broker stop/weekend).`, 'success')
                            }
                          }
                          setTimeout(() => {
                            if (onRefresh) onRefresh()
                          }, 500)
                        } catch (error) {
                          console.error('Error scheduling close on resume:', error)
                          if (window.addUserMessage) {
                            window.addUserMessage(`Error: Failed to ${isScheduled ? 'cancel' : 'schedule'} close on resume for trade #${ticket}. ${error.message || 'Unknown error'}`)
                          }
                        }
                      } else {
                        // Trading is live, close immediately
                        try {
                          await api.closePosition(accountId, ticket)
                          setScheduledCloses(prev => {
                            const newSet = new Set(prev)
                            newSet.delete(ticket)
                            return newSet
                          })
                          setTradesCloseWithTp(prev => {
                            const newSet = new Set(prev)
                            newSet.delete(ticket)
                            return newSet
                          })
                          if (onRefresh) onRefresh()
                          console.log(`Dispatching tradeClosed event for ticket ${ticket}, accountId ${accountId}`)
                          window.dispatchEvent(new CustomEvent('tradeClosed', { 
                            detail: { ticket, accountId, trade }
                          }))
                        } catch (error) {
                          console.error('Error closing trade:', error)
                          if (onRefresh) onRefresh()
                        }
                      }
                    }}
                    onContextMenu={async (e) => {
                      e.preventDefault()
                      e.stopPropagation()
                      
                      const ticket = trade.ticket
                      const isCloseWithTp = tradesCloseWithTp.has(ticket)
                      
                      if (isCloseWithTp) {
                        // Cancel close with TP
                        setTradesCloseWithTp(prev => {
                          const newSet = new Set(prev)
                          newSet.delete(ticket)
                          return newSet
                        })
                        if (scheduledCloses.has(ticket)) {
                          await api.cancelScheduleCloseOnResume(accountId, ticket)
                          setScheduledCloses(prev => {
                            const newSet = new Set(prev)
                            newSet.delete(ticket)
                            return newSet
                          })
                        }
                        if (window.addUserMessage) {
                          await window.addUserMessage(`Cancelled close with TP for trade #${ticket}.`, 'note')
                        }
                      } else {
                        // Set TP to +$5 increment and schedule close with TP
                        try {
                          // First increment the TP by $5
                          const priceIncrement = getPriceEquivalent(trade, tpIncrement)
                          const currentTp = trade.tp || trade.price_open
                          let newTp
                          if (trade.direction === 'BUY') {
                            newTp = currentTp + priceIncrement
                          } else {
                            newTp = currentTp - priceIncrement
                          }
                          await handleSlTpEdit(trade, 'tp', newTp.toFixed(2), isTradingLive)
                          
                          // Then schedule close (if not live) or the TP will handle the close
                          if (!isTradingLive) {
                            await api.scheduleCloseOnResume(accountId, ticket)
                            setScheduledCloses(prev => new Set(prev).add(ticket))
                          }
                          
                          // Mark as close with TP
                          setTradesCloseWithTp(prev => new Set(prev).add(ticket))
                          
                          if (window.addUserMessage) {
                            await window.addUserMessage(`Trade #${ticket} set to close with TP (+$5)${!isTradingLive ? ' when trading resumes' : ''}.`, 'success')
                          }
                        } catch (error) {
                          console.error('Error setting close with TP:', error)
                          if (window.addUserMessage) {
                            window.addUserMessage(`Error: Failed to set close with TP for trade #${ticket}. ${error.message || 'Unknown error'}`)
                          }
                        }
                      }
                      
                      if (onRefresh) onRefresh()
                    }}
                    title={tradesCloseWithTp.has(trade.ticket) ? "Cancel close with TP (right-click)" : !isTradingLive && scheduledCloses.has(trade.ticket) ? "Cancel scheduled close on resume" : !isTradingLive ? "Schedule close when trading resumes (right-click to close with TP)" : "Close Position (right-click to close with TP)"}
                    style={{
                      color: tradesCloseWithTp.has(trade.ticket) ? '#10b981' : (!isTradingLive && scheduledCloses.has(trade.ticket) ? '#10b981' : undefined)
                    }}
                  >
                    {tradesCloseWithTp.has(trade.ticket) ? (
                      <i className="fa-solid fa-plus"></i>
                    ) : !isTradingLive && scheduledCloses.has(trade.ticket) ? (
                      <i className="fa-solid fa-minus"></i>
                    ) : (
                      <i className="fa-solid fa-times"></i>
                    )}
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Price Box - Current Live Price with Volume and Profit */}
          <div className="price-box-container">
            <div className="price-stats">
              <span className="price-stat-label">Volume:</span>
              <span className="price-stat-value">{totalVolume.toFixed(2)}</span>
            </div>
            <div className="price-box">{livePrice.toFixed(2)}</div>
            <div className="price-stats">
              <span className="price-stat-label">Profit:</span>
              <span className={`price-stat-value ${totalProfit >= 0 ? 'profit-positive' : 'profit-negative'}`}>
                {totalProfit >= 0 ? '+' : ''}{totalProfit.toFixed(2)}
              </span>
            </div>
          </div>

          {/* SELL Trades - Below Price Box */}
          {sellTrades.length === 0 ? (
            <div className="no-trades-msg">No SELL trades</div>
          ) : (
            <div className="card-stack sell-trades-stack" style={{ maxHeight: '200px', overflowY: 'auto' }}>
              {sellTrades.map((trade) => (
                <div 
                  key={trade.ticket} 
                  className="trade-card"
                  onClick={(e) => {
                    // Prevent clicks on trade card from bubbling to overlay
                    e.stopPropagation()
                  }}
                  onMouseDown={(e) => {
                    // Prevent mouse down from bubbling to overlay
                    e.stopPropagation()
                  }}
                  style={{ position: 'relative', zIndex: 10010 }}
                >
                  <div className="trade-left">
                    <span className="trade-type">SELL</span>
                    <span className="trade-value">{trade.price_current?.toFixed(2) || trade.price_open?.toFixed(2) || '--'}</span>
                    <span className="trade-volume" style={{ fontSize: '10px', color: '#6b7280', marginLeft: '8px' }}>
                      Vol: {(trade.volume || 0).toFixed(2)}
                    </span>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '10px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '2px', position: 'relative', zIndex: 10010 }}>
                      <span style={{ color: '#6b7280' }}>TP:</span>
                      {editingSlTp[trade.ticket]?.field === 'tp' ? (
                        <input
                          type="text"
                          className="trade-sl-tp-input"
                          value={editingSlTp[trade.ticket].value}
                          onChange={(e) => {
                            e.stopPropagation()
                            setEditingSlTp(prev => ({
                              ...prev,
                              [trade.ticket]: { field: 'tp', value: e.target.value }
                            }))
                          }}
                          onBlur={(e) => {
                            e.stopPropagation()
                            const value = e.target.value.trim()
                            if (value === '') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            } else {
                              handleSlTpEdit(trade, 'tp', value, isTradingLive)
                            }
                          }}
                          onClick={(e) => {
                            e.stopPropagation()
                          }}
                          onMouseDown={(e) => {
                            e.stopPropagation()
                          }}
                          onFocus={(e) => {
                            e.stopPropagation()
                            // Move cursor to end to prevent auto-selection
                            const input = e.target
                            const length = input.value.length
                            input.setSelectionRange(length, length)
                          }}
                          onKeyDown={(e) => {
                            e.stopPropagation()
                            if (e.key === 'Enter') {
                              e.preventDefault()
                              const value = e.target.value.trim()
                              if (value !== '') {
                                handleSlTpEdit(trade, 'tp', value, isTradingLive)
                              } else {
                                setEditingSlTp(prev => {
                                  const newState = { ...prev }
                                  delete newState[trade.ticket]
                                  return newState
                                })
                              }
                            } else if (e.key === 'Escape') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            }
                          }}
                          autoFocus
                          style={{ width: '60px', padding: '2px 4px', fontSize: '10px', position: 'relative', zIndex: 10010 }}
                        />
                      ) : (
                        <button
                          type="button"
                          style={{ 
                            color: getSlTpValue(trade, 'tp') ? '#3b82f6' : '#9ca3af', 
                            cursor: 'pointer', 
                            minWidth: '60px', 
                            textAlign: 'left',
                            background: 'transparent',
                            border: 'none',
                            padding: 0,
                            font: 'inherit',
                            position: 'relative',
                            zIndex: 10010,
                            pointerEvents: 'auto'
                          }}
                          onMouseDown={(e) => {
                            // Only prevent right-click from triggering onClick, but allow onContextMenu
                            if (e.button === 2 || e.which === 3) {
                              // Don't prevent default - we want the context menu to fire
                              e.stopPropagation()
                            }
                          }}
                          onClick={(e) => {
                            e.stopPropagation()
                            // Only handle left-click
                            if (e.button === 2 || e.which === 3) return
                            setEditingSlTp(prev => ({
                              ...prev,
                              [trade.ticket]: { field: 'tp', value: '' }
                            }))
                          }}
                          onContextMenu={async (e) => {
                            e.preventDefault()
                            e.stopPropagation()
                            // Increment TP by configured amount based on selected base
                            let newTp
                            if (slTpDisplayMode === 'currency') {
                              // Calculate based on selected base (entry or profit)
                              let baseProfit = 0
                              if (tpCalculationBase === 'profit') {
                                baseProfit = parseFloat(trade.profit) || 0
                              }
                              newTp = profitToPrice(trade, baseProfit + tpIncrement)
                            } else {
                              const priceIncrement = getPriceEquivalent(trade, tpIncrement)
                              // If TP is not set, start at entry/profit + increment, otherwise add increment to current
                              const currentTp = getSlTpValue(trade, 'tp')
                              if (currentTp) {
                                // TP is already set, add increment to it
                                if (trade.direction === 'BUY') {
                                  newTp = currentTp + priceIncrement
                                } else {
                                  newTp = currentTp - priceIncrement // For SELL, TP is lower price
                                }
                              } else {
                                // TP is not set, start at entry/profit + increment
                                let basePrice = trade.price_open
                                if (tpCalculationBase === 'profit') {
                                  const currentProfit = parseFloat(trade.profit) || 0
                                  basePrice = profitToPrice(trade, currentProfit)
                                }
                                if (trade.direction === 'BUY') {
                                  newTp = basePrice + priceIncrement
                                } else {
                                  newTp = basePrice - priceIncrement // For SELL, TP is lower price
                                }
                              }
                            }
                            const newTpValue = parseFloat(newTp.toFixed(2))

                            // Update cache immediately so value is visible right away
                            setLocalSlTpCache(prev => {
                              const updated = {
                                ...prev,
                                [trade.ticket]: {
                                  ...prev[trade.ticket],
                                  tp: newTpValue
                                }
                              }
                              // Update global cache and notify other components
                              window.__localSlTpCache = updated
                              window.dispatchEvent(new CustomEvent('slTpCacheUpdated'))
                              return updated
                            })

                            // Skip duplicate check for right-clicks so user can keep clicking
                            await handleSlTpEdit(trade, 'tp', newTp.toFixed(2), isTradingLive, true, true)
                            return false
                          }}
                        >
                          {getSlTpValue(trade, 'tp') ? formatSlTp(trade, 'tp', slTpDisplayMode) : 'Set TP'}
                        </button>
                      )}
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '2px', position: 'relative', zIndex: 10010 }}>
                      <span style={{ color: '#6b7280' }}>SL:</span>
                      {editingSlTp[trade.ticket]?.field === 'sl' ? (
                        <input
                          type="text"
                          className="trade-sl-tp-input"
                          value={editingSlTp[trade.ticket].value}
                          onChange={(e) => {
                            e.stopPropagation()
                            setEditingSlTp(prev => ({
                              ...prev,
                              [trade.ticket]: { field: 'sl', value: e.target.value }
                            }))
                          }}
                          onBlur={(e) => {
                            e.stopPropagation()
                            const value = e.target.value.trim()
                            if (value === '') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            } else {
                              handleSlTpEdit(trade, 'sl', value, isTradingLive)
                            }
                          }}
                          onClick={(e) => {
                            e.stopPropagation()
                          }}
                          onMouseDown={(e) => {
                            e.stopPropagation()
                          }}
                          onFocus={(e) => {
                            e.stopPropagation()
                            // Move cursor to end to prevent auto-selection
                            const input = e.target
                            const length = input.value.length
                            input.setSelectionRange(length, length)
                          }}
                          onKeyDown={(e) => {
                            e.stopPropagation()
                            if (e.key === 'Enter') {
                              e.preventDefault()
                              const value = e.target.value.trim()
                              if (value !== '') {
                                handleSlTpEdit(trade, 'sl', value, isTradingLive)
                              } else {
                                setEditingSlTp(prev => {
                                  const newState = { ...prev }
                                  delete newState[trade.ticket]
                                  return newState
                                })
                              }
                            } else if (e.key === 'Escape') {
                              setEditingSlTp(prev => {
                                const newState = { ...prev }
                                delete newState[trade.ticket]
                                return newState
                              })
                            }
                          }}
                          autoFocus
                          ref={(input) => {
                            // Ensure input gets focus even when popup is open
                            if (input) {
                              // Use requestAnimationFrame to ensure DOM is ready
                              requestAnimationFrame(() => {
                                setTimeout(() => {
                                  input.focus()
                                  input.select()
                                }, 50)
                              })
                            }
                          }}
                          style={{ width: '60px', padding: '2px 4px', fontSize: '10px', position: 'relative', zIndex: 10010 }}
                        />
                      ) : (
                        <button
                          type="button"
                          style={{ 
                            color: getSlTpValue(trade, 'sl') ? '#ef4444' : '#9ca3af', 
                            cursor: 'pointer', 
                            minWidth: '60px', 
                            textAlign: 'left',
                            background: 'transparent',
                            border: 'none',
                            padding: 0,
                            font: 'inherit',
                            position: 'relative',
                            zIndex: 10010,
                            pointerEvents: 'auto'
                          }}
                          onMouseDown={(e) => {
                            // Only prevent right-click from triggering onClick, but allow onContextMenu
                            if (e.button === 2 || e.which === 3) {
                              // Don't prevent default - we want the context menu to fire
                              e.stopPropagation()
                            }
                          }}
                          onClick={(e) => {
                            e.stopPropagation()
                            // Only handle left-click
                            if (e.button === 2 || e.which === 3) return
                            setEditingSlTp(prev => ({
                              ...prev,
                              [trade.ticket]: { field: 'sl', value: '' }
                            }))
                          }}
                          onContextMenu={async (e) => {
                            e.preventDefault()
                            e.stopPropagation()
                            // Decrement SL by configured amount based on selected base
                            let newSl
                            if (slTpDisplayMode === 'currency') {
                              // Calculate based on selected base (entry or profit)
                              let baseProfit = 0
                              if (slCalculationBase === 'profit') {
                                baseProfit = parseFloat(trade.profit) || 0
                              }
                              const amount = -slIncrement
                              const desiredProfitCurrency = baseProfit + amount
                              const contractSize = 100
                              const priceDiff = desiredProfitCurrency / ((trade.volume || 0.01) * contractSize)
                              if (trade.direction === 'BUY') {
                                newSl = trade.price_open + priceDiff
                              } else {
                                newSl = trade.price_open - priceDiff
                              }
                            } else {
                              // Price mode: keep previous behavior (price-equivalent decrement)
                              const priceDecrement = getPriceEquivalent(trade, slIncrement)
                              const currentSl = getSlTpValue(trade, 'sl')
                              if (currentSl) {
                                if (trade.direction === 'BUY') {
                                  newSl = currentSl - priceDecrement
                                } else {
                                  newSl = currentSl + priceDecrement
                                }
                              } else {
                                // SL is not set, start at entry/profit - decrement
                                let basePrice = trade.price_open
                                if (slCalculationBase === 'profit') {
                                  const currentProfit = parseFloat(trade.profit) || 0
                                  basePrice = profitToPrice(trade, currentProfit)
                                }
                                if (trade.direction === 'BUY') {
                                  newSl = basePrice - priceDecrement
                                } else {
                                  newSl = basePrice + priceDecrement
                                }
                              }
                            }
                            const newSlValue = parseFloat(newSl.toFixed(2))
                            
                            // Update cache immediately so value is visible right away
                            setLocalSlTpCache(prev => ({
                              ...prev,
                              [trade.ticket]: {
                                ...prev[trade.ticket],
                                sl: newSlValue
                              }
                            }))
                            
                            // Skip duplicate check for right-clicks so user can keep clicking
                            await handleSlTpEdit(trade, 'sl', newSl.toFixed(2), isTradingLive, true, true)
                            return false
                          }}
                        >
                          {getSlTpValue(trade, 'sl') ? formatSlTp(trade, 'sl', slTpDisplayMode) : 'Set SL'}
                        </button>
                      )}
                    </div>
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
                      const isScheduled = scheduledCloses.has(ticket)
                      const isCloseWithTp = tradesCloseWithTp.has(ticket)
                      
                      // If this is a close-with-TP trade, cancel it first
                      if (isCloseWithTp) {
                        setTradesCloseWithTp(prev => {
                          const newSet = new Set(prev)
                          newSet.delete(ticket)
                          return newSet
                        })
                        if (isScheduled) {
                          await api.cancelScheduleCloseOnResume(accountId, ticket)
                          setScheduledCloses(prev => {
                            const newSet = new Set(prev)
                            newSet.delete(ticket)
                            return newSet
                          })
                        }
                        if (window.addUserMessage) {
                          await window.addUserMessage(`Cancelled close with TP for trade #${ticket}.`, 'note')
                        }
                        if (onRefresh) onRefresh()
                        return
                      }
                      
                      // If trading is not live, toggle scheduled close
                      if (!isTradingLive) {
                        try {
                          if (isScheduled) {
                            await api.cancelScheduleCloseOnResume(accountId, ticket)
                            setScheduledCloses(prev => {
                              const newSet = new Set(prev)
                              newSet.delete(ticket)
                              return newSet
                            })
                            if (window.addUserMessage) {
                              await window.addUserMessage(`Cancelled scheduled close for trade #${ticket}. Trade will remain open when trading resumes.`, 'note')
                            }
                          } else {
                            await api.scheduleCloseOnResume(accountId, ticket)
                            setScheduledCloses(prev => new Set(prev).add(ticket))
                            if (window.addUserMessage) {
                              await window.addUserMessage(`Trade #${ticket} scheduled to close when trading resumes (after broker stop/weekend).`, 'success')
                            }
                          }
                          setTimeout(() => {
                            if (onRefresh) onRefresh()
                          }, 500)
                        } catch (error) {
                          console.error('Error scheduling close on resume:', error)
                          if (window.addUserMessage) {
                            window.addUserMessage(`Error: Failed to ${isScheduled ? 'cancel' : 'schedule'} close on resume for trade #${ticket}. ${error.message || 'Unknown error'}`)
                          }
                        }
                      } else {
                        // Trading is live, close immediately
                        try {
                          await api.closePosition(accountId, ticket)
                          setScheduledCloses(prev => {
                            const newSet = new Set(prev)
                            newSet.delete(ticket)
                            return newSet
                          })
                          setTradesCloseWithTp(prev => {
                            const newSet = new Set(prev)
                            newSet.delete(ticket)
                            return newSet
                          })
                          if (onRefresh) onRefresh()
                          console.log(`Dispatching tradeClosed event for ticket ${ticket}, accountId ${accountId}`)
                          window.dispatchEvent(new CustomEvent('tradeClosed', { 
                            detail: { ticket, accountId, trade }
                          }))
                        } catch (error) {
                          console.error('Error closing trade:', error)
                          if (onRefresh) onRefresh()
                        }
                      }
                    }}
                    onContextMenu={async (e) => {
                      e.preventDefault()
                      e.stopPropagation()
                      
                      const ticket = trade.ticket
                      const isCloseWithTp = tradesCloseWithTp.has(ticket)
                      
                      if (isCloseWithTp) {
                        // Cancel close with TP
                        setTradesCloseWithTp(prev => {
                          const newSet = new Set(prev)
                          newSet.delete(ticket)
                          return newSet
                        })
                        if (scheduledCloses.has(ticket)) {
                          await api.cancelScheduleCloseOnResume(accountId, ticket)
                          setScheduledCloses(prev => {
                            const newSet = new Set(prev)
                            newSet.delete(ticket)
                            return newSet
                          })
                        }
                        if (window.addUserMessage) {
                          await window.addUserMessage(`Cancelled close with TP for trade #${ticket}.`, 'note')
                        }
                      } else {
                        // Set TP to +$5 increment and schedule close with TP
                        try {
                          // First increment the TP by $5
                          const priceIncrement = getPriceEquivalent(trade, tpIncrement)
                          const currentTp = trade.tp || trade.price_open
                          let newTp
                          if (trade.direction === 'BUY') {
                            newTp = currentTp + priceIncrement
                          } else {
                            newTp = currentTp - priceIncrement
                          }
                          await handleSlTpEdit(trade, 'tp', newTp.toFixed(2), isTradingLive)
                          
                          // Then schedule close (if not live) or the TP will handle the close
                          if (!isTradingLive) {
                            await api.scheduleCloseOnResume(accountId, ticket)
                            setScheduledCloses(prev => new Set(prev).add(ticket))
                          }
                          
                          // Mark as close with TP
                          setTradesCloseWithTp(prev => new Set(prev).add(ticket))
                          
                          if (window.addUserMessage) {
                            await window.addUserMessage(`Trade #${ticket} set to close with TP (+$5)${!isTradingLive ? ' when trading resumes' : ''}.`, 'success')
                          }
                        } catch (error) {
                          console.error('Error setting close with TP:', error)
                          if (window.addUserMessage) {
                            window.addUserMessage(`Error: Failed to set close with TP for trade #${ticket}. ${error.message || 'Unknown error'}`)
                          }
                        }
                      }
                      
                      if (onRefresh) onRefresh()
                    }}
                    title={tradesCloseWithTp.has(trade.ticket) ? "Cancel close with TP (right-click)" : !isTradingLive && scheduledCloses.has(trade.ticket) ? "Cancel scheduled close on resume" : !isTradingLive ? "Schedule close when trading resumes (right-click to close with TP)" : "Close Position (right-click to close with TP)"}
                    style={{
                      color: tradesCloseWithTp.has(trade.ticket) ? '#10b981' : (!isTradingLive && scheduledCloses.has(trade.ticket) ? '#10b981' : undefined)
                    }}
                  >
                    {tradesCloseWithTp.has(trade.ticket) ? (
                      <i className="fa-solid fa-plus"></i>
                    ) : !isTradingLive && scheduledCloses.has(trade.ticket) ? (
                      <i className="fa-solid fa-minus"></i>
                    ) : (
                      <i className="fa-solid fa-times"></i>
                    )}
                  </button>
                </div>
              ))}
            </div>
          )}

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
            onClick={toggleIndicators}
          >
            <i className="fa-solid fa-chart-line"></i>
            <span>Manage Indicators</span>
          </div>
          <div 
            className="chart-context-menu-item"
            onClick={toggleOrderFlow}
          >
            <i className="fa-solid fa-chart-bar"></i>
            <span>{tradePageViewMode === 'candlestick' ? 'Order Flow' : 'Candlestick'}</span>
          </div>
          <div 
            className="chart-context-menu-item"
            onClick={() => {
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

    </div>
  )
}

export default Home
