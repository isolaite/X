import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react'
import { api } from '../api'
import AlwaysLiveChart from './AlwaysLiveChart'

function Messages({ accountId, trades = [], accountInfo = null, symbol = 'XAUUSD', onCloseTrade, onRefresh, currentPrice }) {
  const [botMessages, setBotMessages] = useState([])
  const [userMessages, setUserMessages] = useState([])
  const [activeTab, setActiveTab] = useState(null) // null, 'bot', 'user', 'trades', or 'closedTrades'
  const [showActionsPopup, setShowActionsPopup] = useState(false)
  const actionsPopupRef = useRef(null)
  const [silentMode, setSilentMode] = useState(false)
  const [oppMode, setOppMode] = useState(false)
  const [useStepMode, setUseStepMode] = useState(false)
  const [autoHedgeMode, setAutoHedgeMode] = useState(false)
  const [hedgeMode, setHedgeMode] = useState(false)
  const [quickRecoveryMode, setQuickRecoveryMode] = useState(false)
  const [hedgedPauseMode, setHedgedPauseMode] = useState(false)
  const [ultimateHedgeMode, setUltimateHedgeMode] = useState(false)
  const [showMarketOrderModal, setShowMarketOrderModal] = useState(false)
  const [marketOrderType, setMarketOrderType] = useState(null) // 'buy' or 'sell'
  const [marketOrderSymbol, setMarketOrderSymbol] = useState(symbol || 'XAUUSD')
  const [marketOrderVolume, setMarketOrderVolume] = useState('0.01')
  const [marketOrderTp, setMarketOrderTp] = useState('')
  const [marketOrderSl, setMarketOrderSl] = useState('')
  const [marketOrderAlertPrice, setMarketOrderAlertPrice] = useState('')
  const [userQuotes, setUserQuotes] = useState([])
  const [showAlertModal, setShowAlertModal] = useState(false)
  const [alertSymbol, setAlertSymbol] = useState(symbol || 'XAUUSD')
  const [alertPrice, setAlertPrice] = useState('')
  const [showStopAlertModal, setShowStopAlertModal] = useState(false)
  const [stopAlertType, setStopAlertType] = useState('trade') // 'trade' or 'equity'
  const [stopAlertTradeSymbolFilter, setStopAlertTradeSymbolFilter] = useState('all')
  const [stopAlertSelectedTicket, setStopAlertSelectedTicket] = useState(null)
  const [stopAlertTradePrice, setStopAlertTradePrice] = useState('')
  const [stopAlertEquityTarget, setStopAlertEquityTarget] = useState('')
  const [stopAlertCloseAll, setStopAlertCloseAll] = useState(true)
  const [stopAlertStopBot, setStopAlertStopBot] = useState(true)
  const [alertCurrentPrice, setAlertCurrentPrice] = useState(null)
  const [showScheduledActionsModal, setShowScheduledActionsModal] = useState(false)
  const [scheduledActionsList, setScheduledActionsList] = useState([])
  const [editingScheduledActionId, setEditingScheduledActionId] = useState(null)
  const [editingScheduledActionField, setEditingScheduledActionField] = useState(null)
  const [editingScheduledActionValue, setEditingScheduledActionValue] = useState('')

  const [tradePrices, setTradePrices] = useState({ sellPrice: '0.00', buyPrice: '0.00' })
  const [footerVolume, setFooterVolume] = useState('0.01')
  const [isFooterVolumeEditing, setIsFooterVolumeEditing] = useState(false)
  const [scheduledCloses, setScheduledCloses] = useState(new Set()) // Track trades scheduled to close on resume
  const [scheduledActions, setScheduledActions] = useState(new Set()) // Track which actions are scheduled
  const [isTradingLive, setIsTradingLive] = useState(true) // Track if trading is live
  // Store user messages as objects with IDs and viewed status from database
  const [userMessagesData, setUserMessagesData] = useState([]) // Array of { id, text, type, timestamp, viewed_at }
  const [filteredUserMessages, setFilteredUserMessages] = useState([])
  const [timeFilter, setTimeFilter] = useState('24h') // '1h', '24h', '48h', '72h', 'custom', 'all'
  const [customStartDate, setCustomStartDate] = useState('')
  const [customEndDate, setCustomEndDate] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [tradesCloseWithTp, setTradesCloseWithTp] = useState(new Set()) // Track trades scheduled to close with TP (ticket IDs)
  
  // Cleared user messages tracking (message IDs that are hidden)
  const [clearedUserMessages, setClearedUserMessages] = useState(new Set())
  const [showAllUserMessages, setShowAllUserMessages] = useState(true) // false = show only non-cleared

  const filterUserMessages = () => {
    let filtered = [...userMessagesData];

    // Apply time filter
    const now = new Date();
    let startDate = null;

    switch (timeFilter) {
      case '1h':
        startDate = new Date(now.getTime() - 60 * 60 * 1000);
        break;
      case '24h':
        startDate = new Date(now.getTime() - 24 * 60 * 60 * 1000);
        break;
      case '48h':
        startDate = new Date(now.getTime() - 48 * 60 * 60 * 1000);
        break;
      case '72h':
        startDate = new Date(now.getTime() - 72 * 60 * 60 * 1000);
        break;
      case 'custom':
        if (customStartDate) {
          startDate = new Date(customStartDate);
        }
        break;
      case 'all':
      default:
        startDate = null;
    }

    if (startDate) {
      filtered = filtered.filter(message => {
        const messageDate = new Date(message.timestamp);
        return messageDate >= startDate;
      });
    }

    // Apply custom end date filter
    if (customEndDate && timeFilter === 'custom') {
      const endDate = new Date(customEndDate);
      filtered = filtered.filter(message => {
        const messageDate = new Date(message.timestamp);
        return messageDate <= endDate;
      });
    }

    // Apply search term filter
    if (searchTerm) {
      filtered = filtered.filter(message =>
        message.text.toLowerCase().includes(searchTerm.toLowerCase())
      );
    }

    setFilteredUserMessages(filtered);
  };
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
  
  // Listen for cache updates from Home.jsx
  useEffect(() => {
    const handleCacheUpdate = () => {
      if (window.__localSlTpCache) {
        setLocalSlTpCache({ ...window.__localSlTpCache })
      }
    }
    window.addEventListener('slTpCacheUpdated', handleCacheUpdate)
    return () => window.removeEventListener('slTpCacheUpdated', handleCacheUpdate)
  }, [])
  
  // Helper function to calculate price equivalent of $5
  const getPriceEquivalent = (trade, amount = 5) => {
    const volume = trade.volume || 0.01
    const contractSize = 100 // Standard contract size multiplier
    // priceDiff * volume * contractSize = amount
    // priceDiff = amount / (volume * contractSize)
    return amount / (volume * contractSize)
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
    return saved || 'entry'
  })

  // Configurable T/P calculation base (entry price vs current profit)
  const [tpCalculationBase, setTpCalculationBase] = useState(() => {
    const saved = localStorage.getItem('tpCalculationBase')
    return saved || 'entry'
  })
  
  // Listen for display mode changes from Settings
  useEffect(() => {
    const handleDisplayModeChange = (e) => {
      // When display mode changes, preserve the cache - don't clear it
      // The cache stores price values, and formatSlTp will convert them to the new display mode
      // CRITICAL: Do NOT clear or modify the cache when display mode changes
      // The cache should persist and formatSlTp will just convert the display format
      setSlTpDisplayMode(e.detail)
      // The cache is already storing price values, so formatSlTp will automatically
      // convert them to currency or price format based on the new display mode
    }
    const handleSlIncrementChange = (e) => setSlIncrement(Number(e.detail))
    const handleTpIncrementChange = (e) => setTpIncrement(Number(e.detail))
    const handleSlBaseChange = (e) => setSlCalculationBase(e.detail || 'entry')
    const handleTpBaseChange = (e) => setTpCalculationBase(e.detail || 'entry')
    const handleStorageChange = () => {
      setSlIncrement(parseFloat(localStorage.getItem('slIncrement') || '-5'))
      setTpIncrement(parseFloat(localStorage.getItem('tpIncrement') || '5'))
      setSlCalculationBase(localStorage.getItem('slCalculationBase') || 'entry')
      setTpCalculationBase(localStorage.getItem('tpCalculationBase') || 'entry')
    }
    window.addEventListener('slTpDisplayModeChanged', handleDisplayModeChange)
    window.addEventListener('slIncrementChanged', handleSlIncrementChange)
    window.addEventListener('tpIncrementChanged', handleTpIncrementChange)
    window.addEventListener('slCalculationBaseChanged', handleSlBaseChange)
    window.addEventListener('tpCalculationBaseChanged', handleTpBaseChange)
    window.addEventListener('storage', handleStorageChange)
    return () => {
      window.removeEventListener('slTpDisplayModeChanged', handleDisplayModeChange)
      window.removeEventListener('slIncrementChanged', handleSlIncrementChange)
      window.removeEventListener('tpIncrementChanged', handleTpIncrementChange)
      window.removeEventListener('slCalculationBaseChanged', handleSlBaseChange)
      window.removeEventListener('tpCalculationBaseChanged', handleTpBaseChange)
      window.removeEventListener('storage', handleStorageChange)
    }
  }, [])
  const [editingSlTp, setEditingSlTp] = useState({}) // { ticket: { field: 'sl' | 'tp', value: string } }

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
    // Only update if the trade has a value - don't overwrite cached values with undefined/null
    // This preserves values we just set until the backend confirms them
    // IMPORTANT: Keep all existing cached values, even for trades not in current trades array
    // Use functional update to avoid unnecessary re-renders
    // CRITICAL: Always preserve existing cache - never clear it, only update with new values from backend
    setLocalSlTpCache(prev => {
      let hasChanges = false
      // Deep copy to ensure we preserve all cached values, including nested objects
      const updated = {}
      // First, copy all existing cached values
      Object.keys(prev).forEach(ticket => {
        updated[ticket] = { ...prev[ticket] }
      })
      
      trades.forEach(trade => {
        const ticket = trade.ticket
        const prevTicket = prev[ticket] || {}
        
        // Ensure ticket entry exists in updated cache (already copied from prev above)
        if (!updated[ticket]) {
          updated[ticket] = {}
        }
        
        // Only update TP if trade has a TP value (including 0) - don't overwrite cache with undefined
        // If trade.tp is undefined/null, keep the cached value if it exists
        if (trade.tp !== undefined && trade.tp !== null) {
          // Backend has a TP value - update cache only if it's different
          if (updated[ticket].tp !== trade.tp) {
            hasChanges = true
            updated[ticket].tp = trade.tp
          }
        } else if (prevTicket.tp !== undefined && prevTicket.tp !== null) {
          // Trade doesn't have TP from backend, but we have a cached value - preserve it
          if (updated[ticket].tp !== prevTicket.tp) {
            hasChanges = true
            updated[ticket].tp = prevTicket.tp
          }
        }
        
        // Only update SL if trade has an SL value (including 0) - don't overwrite cache with undefined
        // If trade.sl is undefined/null, keep the cached value if it exists
        if (trade.sl !== undefined && trade.sl !== null) {
          // Backend has an SL value - update cache only if it's different
          if (updated[ticket].sl !== trade.sl) {
            hasChanges = true
            updated[ticket].sl = trade.sl
          }
        } else if (prevTicket.sl !== undefined && prevTicket.sl !== null) {
          // Trade doesn't have SL from backend, but we have a cached value - preserve it
          if (updated[ticket].sl !== prevTicket.sl) {
            hasChanges = true
            updated[ticket].sl = prevTicket.sl
          }
        }
      })
      
      // CRITICAL: Always preserve the cache - never return an empty object
      // The cache stores price values that must persist across display mode changes
      // Always return updated cache (even if no changes) to ensure all cached values are preserved
      // This is critical for display mode changes - we must preserve all cached price values
      // The cache stores price values (not formatted), so formatSlTp will convert them correctly
      return updated
    })
  }, [trades])
  
  // Check if trading is live and load scheduled actions
  useEffect(() => {
    if (!accountId) return

    const checkTradingLive = async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          const result = await api.isTradingLive(accountId)
          setIsTradingLive(result.is_live || false)

          // Load scheduled actions - API returns array of action objects
          const actionsResult = await api.getScheduledActions(accountId)
          if (actionsResult.actions && Array.isArray(actionsResult.actions)) {
            // Create a Set of action types for indicator tracking
            const actionTypes = actionsResult.actions.map(action => action.type || action.action_type)
            setScheduledActions(new Set(actionTypes))
          } else {
            setScheduledActions(new Set())
          }
        }
      } catch (error) {
        // If error, assume trading is live (safer default)
        setIsTradingLive(true)
      }
    }

    checkTradingLive()
    const interval = setInterval(checkTradingLive, 5000) // Check every 5 seconds
    return () => clearInterval(interval)
  }, [accountId])

  // Load user settings on mount
  useEffect(() => {
    if (!accountId) return

    const loadSettings = async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          const result = await api.getUserSettings(accountId)
          if (result.ok && result.settings) {
            // Load silent mode
            if (result.settings.silent_mode !== undefined) {
              setSilentMode(result.settings.silent_mode)
            }
            // Load opp mode
            if (result.settings.opp_mode !== undefined) {
              setOppMode(result.settings.opp_mode)
            }
            // Load use step mode
            if (result.settings.use_step_mode !== undefined) {
              setUseStepMode(result.settings.use_step_mode)
            }
            // Load auto hedge mode
            if (result.settings.auto_hedge_mode !== undefined) {
              setAutoHedgeMode(result.settings.auto_hedge_mode)
            }
            // Load hedge mode
            if (result.settings.hedge_mode !== undefined) {
              setHedgeMode(result.settings.hedge_mode)
            }
            // Load quick recovery mode
            if (result.settings.quick_recovery_mode !== undefined) {
              setQuickRecoveryMode(result.settings.quick_recovery_mode)
            }
            // Load hedged pause mode
            if (result.settings.hedged_pause_mode !== undefined) {
              setHedgedPauseMode(result.settings.hedged_pause_mode)
            }
            // Load ultimate hedge mode
            if (result.settings.ultimate_hedge_mode !== undefined) {
              setUltimateHedgeMode(result.settings.ultimate_hedge_mode)
            }
            console.log('Loaded user settings:', result.settings)
          }
        }
      } catch (error) {
        console.error('Failed to load user settings:', error)
      }
    }

    loadSettings()
  }, [accountId])

  // Save silent mode when it changes
  useEffect(() => {
    if (!accountId) return

    const saveSettings = async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          await api.saveUserSetting(accountId, 'silent_mode', silentMode)
          console.log('Saved silent_mode:', silentMode)
        }
      } catch (error) {
        console.error('Failed to save silent_mode:', error)
      }
    }

    // Don't save on initial mount, only on changes
    // Use a flag to track if this is the first render
    const timeoutId = setTimeout(saveSettings, 500) // Debounce to avoid too many saves
    return () => clearTimeout(timeoutId)
  }, [silentMode, accountId])

  // Save opp mode when it changes
  useEffect(() => {
    if (!accountId) return

    const saveSettings = async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          await api.saveUserSetting(accountId, 'opp_mode', oppMode)
          console.log('Saved opp_mode:', oppMode)
        }
      } catch (error) {
        console.error('Failed to save opp_mode:', error)
      }
    }

    // Don't save on initial mount, only on changes
    const timeoutId = setTimeout(saveSettings, 500) // Debounce to avoid too many saves
    return () => clearTimeout(timeoutId)
  }, [oppMode, accountId])

  // Save use step mode when it changes
  useEffect(() => {
    if (!accountId) return
    const timeoutId = setTimeout(async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          await api.saveUserSetting(accountId, 'use_step_mode', useStepMode)
          console.log('Saved use_step_mode:', useStepMode)
        }
      } catch (error) {
        console.error('Failed to save use_step_mode:', error)
      }
    }, 500)
    return () => clearTimeout(timeoutId)
  }, [useStepMode, accountId])

  // Save auto hedge mode when it changes
  useEffect(() => {
    if (!accountId) return
    const timeoutId = setTimeout(async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          await api.saveUserSetting(accountId, 'auto_hedge_mode', autoHedgeMode)
          console.log('Saved auto_hedge_mode:', autoHedgeMode)
        }
      } catch (error) {
        console.error('Failed to save auto_hedge_mode:', error)
      }
    }, 500)
    return () => clearTimeout(timeoutId)
  }, [autoHedgeMode, accountId])

  // Save hedge mode when it changes
  useEffect(() => {
    if (!accountId) return
    const timeoutId = setTimeout(async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          await api.saveUserSetting(accountId, 'hedge_mode', hedgeMode)
          console.log('Saved hedge_mode:', hedgeMode)
        }
      } catch (error) {
        console.error('Failed to save hedge_mode:', error)
      }
    }, 500)
    return () => clearTimeout(timeoutId)
  }, [hedgeMode, accountId])

  // Save quick recovery mode when it changes
  useEffect(() => {
    if (!accountId) return
    const timeoutId = setTimeout(async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          await api.saveUserSetting(accountId, 'quick_recovery_mode', quickRecoveryMode)
          console.log('Saved quick_recovery_mode:', quickRecoveryMode)
        }
      } catch (error) {
        console.error('Failed to save quick_recovery_mode:', error)
      }
    }, 500)
    return () => clearTimeout(timeoutId)
  }, [quickRecoveryMode, accountId])

  // Save hedged pause mode when it changes
  useEffect(() => {
    if (!accountId) return
    const timeoutId = setTimeout(async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          await api.saveUserSetting(accountId, 'hedged_pause_mode', hedgedPauseMode)
          console.log('Saved hedged_pause_mode:', hedgedPauseMode)
        }
      } catch (error) {
        console.error('Failed to save hedged_pause_mode:', error)
      }
    }, 500)
    return () => clearTimeout(timeoutId)
  }, [hedgedPauseMode, accountId])

  // Save ultimate hedge mode when it changes
  useEffect(() => {
    if (!accountId) return
    const timeoutId = setTimeout(async () => {
      try {
        if (api.isAuthenticated && api.isAuthenticated()) {
          await api.saveUserSetting(accountId, 'ultimate_hedge_mode', ultimateHedgeMode)
          console.log('Saved ultimate_hedge_mode:', ultimateHedgeMode)
        }
      } catch (error) {
        console.error('Failed to save ultimate_hedge_mode:', error)
      }
    }, 500)
    return () => clearTimeout(timeoutId)
  }, [ultimateHedgeMode, accountId])

  // Helper function to calculate S/L or T/P in currency or price format
  const formatSlTp = (trade, field, displayMode) => {
    const value = getSlTpValue(trade, field)
    // Only return null if value is truly undefined/null, not if it's 0 (0 is a valid price)
    if (value === undefined || value === null) return null
    
    if (displayMode === 'currency') {
      // Calculate currency difference
      const priceDiff = trade.direction === 'BUY' 
        ? (value - trade.price_open) 
        : (trade.price_open - value)
      const currencyValue = priceDiff * (trade.volume || 0.01) * 100 // Assuming 100 is the contract size multiplier
      return currencyValue >= 0 ? `+${currencyValue.toFixed(2)}` : currencyValue.toFixed(2)
    } else {
      // Show as price
      return value.toFixed(2)
    }
  }
  
  // Track ongoing edits to prevent duplicate calls (only for blur events, not right-clicks)
  const editingRef = useRef(new Set())
  
  // Helper function to handle S/L or T/P edit
  const handleSlTpEdit = async (trade, field, newValue, isTradingLive, skipDuplicateCheck = false) => {
    const ticket = trade.ticket
    const editKey = `${ticket}-${field}`
    
    // Prevent duplicate calls (but allow right-clicks to bypass this)
    if (!skipDuplicateCheck && editingRef.current.has(editKey)) {
      console.log(`handleSlTpEdit: Already processing ${editKey}, skipping duplicate call`)
      return
    }
    
    if (!skipDuplicateCheck) {
      editingRef.current.add(editKey)
    }
    
    try {
      const currentValue = getSlTpValue(trade, field) // Use cached value if available
      
      console.log(`handleSlTpEdit called: field=${field}, newValue=${newValue}, currentValue=${currentValue}, trade.price_open=${trade.price_open}`)
      
      // Parse the new value
      let newPrice = null
      if (newValue && newValue.trim() !== '') {
        const trimmedValue = newValue.trim()
        
        // Check if value starts with + or - (relative to entry price)
        if (trimmedValue.startsWith('+') || trimmedValue.startsWith('-')) {
          // Relative price difference
          const priceDiff = parseFloat(trimmedValue)
          if (!isNaN(priceDiff)) {
            newPrice = trade.price_open + priceDiff
            console.log(`Parsed relative value: priceDiff=${priceDiff}, newPrice=${newPrice}`)
          }
        } else {
          // Absolute price level
          const absolutePrice = parseFloat(trimmedValue)
          if (!isNaN(absolutePrice)) {
            newPrice = absolutePrice
            console.log(`Parsed absolute value: newPrice=${newPrice}`)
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
        editingRef.current.delete(editKey)
        return
      }
    
      // Always use modifyPosition - it works whether trading is live or not
      // The backend will handle scheduling if needed
      const sl = field === 'sl' ? newPrice : (getSlTpValue(trade, 'sl') || null)
      const tp = field === 'tp' ? newPrice : (getSlTpValue(trade, 'tp') || null)
      await api.modifyPosition(accountId, ticket, { sl, tp })
      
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
      // Don't exit edit mode on error so user can retry
    } finally {
      // Always remove from editing set (only if we added it)
      if (!skipDuplicateCheck) {
        editingRef.current.delete(editKey)
      }
    }
  }

  // Update trade prices from Home component
  useEffect(() => {
    const updatePrices = () => {
      if (window.getTradePagePrices) {
        const prices = window.getTradePagePrices()
        setTradePrices(prices)
      }
    }
    updatePrices()
    const interval = setInterval(updatePrices, 500) // Update every 500ms
    return () => clearInterval(interval)
  }, [])

  // Sync footer volume with Home component
  useEffect(() => {
    const updateFooterVolume = () => {
      if (window.getTradePageVolumeInput) {
        const vol = window.getTradePageVolumeInput()
        if (vol !== footerVolume) {
          setFooterVolume(vol)
        }
      }
      if (window.getTradePageIsVolumeEditing) {
        const editing = window.getTradePageIsVolumeEditing()
        if (editing !== isFooterVolumeEditing) {
          setIsFooterVolumeEditing(editing)
        }
      }
    }
    updateFooterVolume()
    const interval = setInterval(updateFooterVolume, 100) // Update frequently for real-time sync
    return () => clearInterval(interval)
  }, [footerVolume, isFooterVolumeEditing])

  const [isFullscreenChart, setIsFullscreenChart] = useState(false)
  const [popupSettings, setPopupSettings] = useState(() => {
    const saved = localStorage.getItem('popupSettings')
    return saved ? JSON.parse(saved) : {
      showMiniChartInFullscreen: true // Default: show mini chart with blur
    }
  })

  const [closedTrades, setClosedTrades] = useState([])
  const isClosedTradesClearedRef = useRef(false)
  
  // Newly closed trades tracking (tickets that were closed within last 5 minutes)
  const [newlyClosedTrades, setNewlyClosedTrades] = useState(new Set())
  
  // Cleared trades tracking (ticket IDs that are hidden)
  const [clearedOpenTrades, setClearedOpenTrades] = useState(new Set())
  const [clearedClosedTrades, setClearedClosedTrades] = useState(new Set())
  const [showAllTrades, setShowAllTrades] = useState({ open: true, closed: true }) // false = show only non-cleared
  
  // Date/time filters
  const [dateFilter, setDateFilter] = useState('all') // 'all', 'today', 'week', 'month', 'custom'
  const [customDateRange, setCustomDateRange] = useState({ start: null, end: null })
  const [tradeTimeFilter, setTradeTimeFilter] = useState('all') // 'all', 'morning', 'afternoon', 'evening', 'night'
  // Initialize miniChartPrice from currentPrice prop or trades, similar to Home.jsx
  const [miniChartPrice, setMiniChartPrice] = useState(() => {
    if (currentPrice) return currentPrice
    if (trades && trades.length > 0) {
      return trades[0].price_current || trades[0].price_open || null
    }
    return null
  })
  
  // Update miniChartPrice when currentPrice or trades change (as fallback if chart hasn't updated yet)
  useEffect(() => {
    if (currentPrice) {
      setMiniChartPrice(prev => prev || currentPrice) // Only update if null/undefined
    } else if (trades && trades.length > 0) {
      const tradePrice = trades[0].price_current || trades[0].price_open
      if (tradePrice) {
        setMiniChartPrice(prev => prev || tradePrice) // Only update if null/undefined
      }
    }
  }, [currentPrice, trades])
  const [miniVolume, setMiniVolume] = useState(0.01)
  const [miniVolumeInput, setMiniVolumeInput] = useState('0.01')
  const [isMiniVolumeEditing, setIsMiniVolumeEditing] = useState(false)
  
  const quickVolumeOptions = [0.01, 0.02, 0.05, 0.1, 0.2]
  
  const handleMiniVolumeUp = () => {
    const newVolume = miniVolume + 0.01
    setMiniVolume(newVolume)
    setMiniVolumeInput(newVolume.toFixed(2))
  }

  const handleMiniVolumeDown = () => {
    const newVolume = Math.max(0.01, miniVolume - 0.01)
    setMiniVolume(newVolume)
    setMiniVolumeInput(newVolume.toFixed(2))
  }

  const handleMiniVolumeFocus = () => {
    setIsMiniVolumeEditing(true)
    setMiniVolumeInput('')
  }

  const handleMiniVolumeChange = (e) => {
    setMiniVolumeInput(e.target.value)
  }

  const handleMiniVolumeBlur = (e) => {
    setIsMiniVolumeEditing(false)
    const inputValue = e.target.value.trim()
    
    if (inputValue === '') {
      setMiniVolumeInput(miniVolume.toFixed(2))
      return
    }
    
    const value = parseFloat(inputValue)
    if (isNaN(value) || value < 0.01) {
      setMiniVolumeInput(miniVolume.toFixed(2))
      if (isNaN(value) || value < 0.01) {
        setMiniVolume(0.01)
        setMiniVolumeInput('0.01')
      }
    } else {
      setMiniVolume(value)
      setMiniVolumeInput(value.toFixed(2))
    }
  }

  const handleMiniVolumeKeyDown = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      e.target.blur()
    }
  }

  const handleMiniQuickVolume = (increment) => {
    const newVolume = miniVolume + increment
    setMiniVolume(newVolume)
    setMiniVolumeInput(newVolume.toFixed(2))
    setIsMiniVolumeEditing(false)
  }
  
  // Calculate prices for mini chart trade controls - match Home.jsx logic exactly
  // Prefer trade prices if available, otherwise use miniChartPrice (from AlwaysLiveChart updates)
  const sellTrades = trades ? trades.filter(t => t.direction === 'SELL') : []
  const buyTrades = trades ? trades.filter(t => t.direction === 'BUY') : []
  
  // Match Home.jsx price calculation exactly - prefer trade prices, fallback to livePrice
  const miniLivePrice = miniChartPrice || currentPrice
  const miniSellPrice = sellTrades.length > 0 
    ? (sellTrades[0].price_current || sellTrades[0].price_open)?.toFixed(2) 
    : miniLivePrice?.toFixed(2) || '0.00'
  const miniBuyPrice = buyTrades.length > 0 
    ? (buyTrades[0].price_current || buyTrades[0].price_open)?.toFixed(2) 
    : miniLivePrice?.toFixed(2) || '0.00'
  
  // Check if account is actively connected (has broker data indicating connection)
  const isAccountConnected = useMemo(() => {
    return accountInfo && (
      accountInfo.balance !== undefined || 
      accountInfo.equity !== undefined || 
      accountInfo.trading_enabled !== undefined
    )
  }, [accountInfo])
  
  const loadBotMessages = async () => {
    if (!accountId) return
    // Check if authenticated before making API call
    if (!api.isAuthenticated || !api.isAuthenticated()) {
      return
    }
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
      // Only log error if it's not an authentication error
      if (!error.message?.includes('Not authenticated') && !error.message?.includes('Authentication failed')) {
      console.error('Failed to load bot messages:', error)
      }
      setBotMessages([])
    }
  }
  
  const loadUserMessages = async () => {
    if (!accountId) return
    // Check if authenticated before making API call
    if (!api.isAuthenticated || !api.isAuthenticated()) {
      return
    }
    try {
      const data = await api.getUserMessages(accountId, 100)
      // Store full message objects with IDs and viewed status
      const messagesData = (data?.messages || []).map(msg => ({
        id: msg.id,
        text: msg.text,
        type: msg.type || 'note',
        timestamp: msg.timestamp,
        viewed_at: msg.viewed_at
      }))
      setUserMessagesData(messagesData)
      
      // Also create formatted strings for display (backward compatibility)
      const messages = messagesData.map(msg => {
        const timestamp = msg.timestamp ? new Date(msg.timestamp).toLocaleString() : ''
        const type = msg.type || 'note'
        return `${timestamp} [${type.toUpperCase()}] ${msg.text}`
      })
      setUserMessages(messages)
    } catch (error) {
      // Only log error if it's not an authentication error
      if (!error.message?.includes('Not authenticated') && !error.message?.includes('Authentication failed')) {
      console.error('Failed to load user messages:', error)
      }
      setUserMessagesData([])
      setUserMessages([])
    }
  }
  
  const loadClosedTrades = useCallback(async (forceRefresh = false) => {
    // Only load closed trades if account is actively connected
    if (!accountId || !isAccountConnected) {
      console.log('Skipping loadClosedTrades:', { 
        accountId, 
        isAccountConnected
      })
      // Clear closed trades if account is not connected or switched
      if (!isAccountConnected) {
        setClosedTrades([])
      }
      return
    }
    // Check if authenticated before making API call
    if (!api.isAuthenticated || !api.isAuthenticated()) {
      return
    }
    try {
      // Only log if force refresh is requested (to reduce console noise from polling)
      if (forceRefresh) {
      console.log(`Loading closed trades for account ${accountId}, forceRefresh: ${forceRefresh}`)
      }
      const historyData = await api.getTradeHistory(accountId, 90, forceRefresh) // Last 90 days for closed trades
      const tradesList = historyData?.trades || []
      
      // Merge with existing closed trades (don't overwrite, preserve any that were added immediately)
      setClosedTrades(prev => {
        const existingTickets = new Set(prev.map(t => String(t.ticket)))
        const newTrades = tradesList.filter(t => !existingTickets.has(String(t.ticket)))
        
        // If no new trades and the list is the same length, check if anything actually changed
        if (newTrades.length === 0 && prev.length === tradesList.length) {
          // Check if all tickets match (no changes)
          const prevTickets = new Set(prev.map(t => String(t.ticket)))
          const newTickets = new Set(tradesList.map(t => String(t.ticket)))
          if (prevTickets.size === newTickets.size && 
              Array.from(prevTickets).every(t => newTickets.has(t))) {
            // No changes at all, return previous state to prevent re-render
            // This prevents the infinite loop when polling every 2 seconds
            return prev
          }
        }
        
        // Only proceed if there are new trades or the list changed
        // Combine and sort by close time (most recent first)
        const combined = [...prev, ...newTrades].sort((a, b) => {
        const timeA = a.close_time || a.closeTime || a.open_time || a.openTime || 0
        const timeB = b.close_time || b.closeTime || b.open_time || b.openTime || 0
        return new Date(timeB) - new Date(timeA) // Most recent first
      })
        
        // Only log if there were actual changes or if force refresh
        if (newTrades.length > 0 || forceRefresh) {
        console.log(`Merged ${newTrades.length} new trades with ${prev.length} existing, total: ${combined.length}`)
        }
        return combined
      })
    } catch (error) {
      // Only log error if it's not an authentication error
      if (!error.message?.includes('Not authenticated') && !error.message?.includes('Authentication failed')) {
      console.error('Failed to load closed trades:', error)
      }
      setClosedTrades([]) // Empty array on error - no mock data
    }
  }, [accountId, isAccountConnected])
  
  // Load cleared trades from database
  const loadClearedTrades = useCallback(async () => {
    if (!accountId) return
    try {
      const [openData, closedData] = await Promise.all([
        api.getClearedTrades(accountId, 'open').catch(() => ({ ticket_ids: [] })),
        api.getClearedTrades(accountId, 'closed').catch(() => ({ ticket_ids: [] }))
      ])
      setClearedOpenTrades(new Set(openData.ticket_ids || []))
      setClearedClosedTrades(new Set(closedData.ticket_ids || []))
    } catch (error) {
      console.error('Failed to load cleared trades:', error)
    }
  }, [accountId])

  // Save cleared trades to database
  const saveClearedTrades = useCallback(async (ticketIds, tradeType) => {
    if (!accountId) return
    try {
      await api.saveClearedTrades(accountId, Array.from(ticketIds), tradeType)
    } catch (error) {
      console.error('Failed to save cleared trades:', error)
    }
  }, [accountId])

  // Load cleared trades when account changes
  useEffect(() => {
    if (accountId) {
      loadClearedTrades()
    }
  }, [accountId, loadClearedTrades])

  // Load user quotes for symbol selector
  useEffect(() => {
    const loadUserQuotes = async () => {
      try {
        const quotes = await api.getUserQuotes()
        setUserQuotes(quotes || [])
      } catch (error) {
        console.error('Error loading user quotes:', error)
        setUserQuotes([])
      }
    }
    loadUserQuotes()
  }, [])

  // Load current price when alert modal opens or symbol changes
  useEffect(() => {
    if (showAlertModal && alertSymbol) {
      const loadCurrentPrice = async () => {
        try {
          const tick = await api.getPublicMarketTick(alertSymbol)
          const price = tick?.last || tick?.bid || tick?.ask || null
          setAlertCurrentPrice(price)
        } catch (error) {
          console.warn('Could not fetch current price:', error)
          setAlertCurrentPrice(null)
        }
      }
      loadCurrentPrice()
    } else if (!showAlertModal) {
      setAlertCurrentPrice(null)
    }
  }, [showAlertModal, alertSymbol])

  // Load scheduled actions when modal opens
  useEffect(() => {
    if (showScheduledActionsModal && accountId) {
      const loadScheduledActions = async () => {
        try {
          const response = await api.getScheduledActions(accountId)
          // API returns {ok: true, actions: [...]} where actions is an array
          const actionsArray = response?.actions || []

          // Ensure we have an array with proper structure
          const formattedActions = Array.isArray(actionsArray)
            ? actionsArray.map(action => ({
                id: action.id,
                type: action.type || action.action_type,
                action_type: action.type || action.action_type,
                params: action.params || {},
                timestamp: action.timestamp || null
              }))
            : []

          setScheduledActionsList(formattedActions)
        } catch (error) {
          console.error('Error loading scheduled actions:', error)
          setScheduledActionsList([])
        }
      }
      loadScheduledActions()
      // Refresh every 2 seconds while modal is open
      const interval = setInterval(loadScheduledActions, 2000)
      return () => clearInterval(interval)
    }
  }, [showScheduledActionsModal, accountId])

  // Handle editing scheduled action parameters
  const handleScheduledActionEdit = async (actionId, field, newValue) => {
    try {
      // Don't update if value is empty
      if (!newValue || newValue.trim() === '') {
        setEditingScheduledActionId(null)
        setEditingScheduledActionField(null)
        setEditingScheduledActionValue('')
        return
      }

      // Parse the value based on field type
      let parsedValue = null
      if (['volume', 'ticket', 'target_equity', 'price_threshold'].includes(field)) {
        // Numeric fields
        parsedValue = parseFloat(newValue)
        if (isNaN(parsedValue)) {
          if (window.addUserMessage) {
            await window.addUserMessage(`Invalid ${field} value: ${newValue}`, 'error')
          }
          setEditingScheduledActionId(null)
          setEditingScheduledActionField(null)
          setEditingScheduledActionValue('')
          return
        }
      } else {
        // Text fields
        parsedValue = newValue.trim()
        // Don't update if the value is empty after trim
        if (!parsedValue) {
          setEditingScheduledActionId(null)
          setEditingScheduledActionField(null)
          setEditingScheduledActionValue('')
          return
        }
      }

      // Update the action parameter
      const params = { [field]: parsedValue }
      await api.updateScheduledAction(accountId, actionId, params)

      // Update local state
      setScheduledActionsList(prev => prev.map(action => {
        if (action.id === actionId) {
          return {
            ...action,
            params: {
              ...action.params,
              [field]: parsedValue
            }
          }
        }
        return action
      }))

      // Clear editing state
      setEditingScheduledActionId(null)
      setEditingScheduledActionField(null)
      setEditingScheduledActionValue('')

      if (window.addUserMessage) {
        await window.addUserMessage(`Updated ${field} for scheduled action`, 'success')
      }
    } catch (error) {
      console.error('Error updating scheduled action:', error)
      if (window.addUserMessage) {
        await window.addUserMessage(`Error updating action: ${error.message || 'Unknown error'}`, 'error')
      }
      // Clear editing state on error
      setEditingScheduledActionId(null)
      setEditingScheduledActionField(null)
      setEditingScheduledActionValue('')
    }
  }

  // Load closed trades and messages when accountId changes or account connection status changes
  useEffect(() => {
    // Clear all data when account changes to ensure clean state for new account
    setBotMessages([])
    setUserMessages([])
    setUserMessagesData([])
    setClosedTrades([])

    if (accountId) {
      // Only load closed trades if account is actively connected
      if (isAccountConnected) {
        loadClosedTrades()
      } else {
        // Clear closed trades when account is not connected
        setClosedTrades([])
      }

      loadBotMessages()
      loadUserMessages()

      // Poll for new messages and closed trades (more frequently for closed trades to catch all updates)
      const messageInterval = setInterval(() => {
        loadBotMessages()
        loadUserMessages()
      }, 5000) // Messages every 5 seconds

      const closedTradesInterval = setInterval(() => {
        // Poll closed trades less frequently (every 10 seconds) to reduce backend load
        // The frontend will still catch immediate closures via the tradeClosed event
        if (isAccountConnected) {
          loadClosedTrades(false) // Don't force refresh on every poll to reduce load
        }
      }, 10000) // Closed trades every 10 seconds (reduced from 2 seconds to prevent loops)

      return () => {
        clearInterval(messageInterval)
        clearInterval(closedTradesInterval)
      }
    } else {
      // Clear closed trades when no account is selected
      setClosedTrades([])
    }
  }, [accountId, isAccountConnected, loadClosedTrades])
  
  // Listen for trade closed events to immediately add closed trades
  useEffect(() => {
    if (!accountId || !isAccountConnected) return
    
    const handleTradeClosed = async (event) => {
      console.log('Trade closed event received:', event.detail)
      
      // Check if this event is for our account
      const eventAccountId = event.detail?.accountId
      if (eventAccountId && eventAccountId !== accountId) {
        console.log(`Trade closed event for different account (${eventAccountId} vs ${accountId}), ignoring`)
        return
      }
      
      const closedTicket = event.detail?.ticket
      
      // Add to newly closed trades set (for highlighting)
      if (closedTicket) {
        setNewlyClosedTrades(prev => new Set(prev).add(closedTicket))
        
        // Remove from newly closed after 5 minutes
        setTimeout(() => {
          setNewlyClosedTrades(prev => {
            const newSet = new Set(prev)
            newSet.delete(closedTicket)
            return newSet
          })
        }, 5 * 60 * 1000) // 5 minutes
      }
      const closedTradeData = event.detail?.trade
      
      // If we have trade data from the event, immediately add it to closed trades
      if (closedTradeData) {
        console.log('Immediately adding closed trade from event:', closedTradeData)
        const now = new Date().toISOString()
        
        // Convert open trade format to closed trade format
        const closedTrade = {
          ticket: closedTradeData.ticket || closedTicket,
          symbol: closedTradeData.symbol || 'N/A',
          direction: closedTradeData.direction || (closedTradeData.type === 0 ? 'BUY' : 'SELL'),
          price_open: closedTradeData.price_open,
          price_close: closedTradeData.price_current || closedTradeData.price_open,
          volume: closedTradeData.volume || 0,
          profit: closedTradeData.profit || 0,
          swap: closedTradeData.swap || 0,
          open_time: closedTradeData.open_time || closedTradeData.openTime || now,
          close_time: now,
          closeTime: now,
          openTime: closedTradeData.open_time || closedTradeData.openTime || now,
        }
        
          // Add to closed trades immediately (prepend to top) and mark as newly closed
          setClosedTrades(prev => {
            // Check if this trade is already in the list (by ticket)
            const exists = prev.some(t => String(t.ticket) === String(closedTrade.ticket))
            if (exists) {
              console.log(`Trade ${closedTrade.ticket} already in closed trades, skipping duplicate`)
              return prev
            }
            
            // Mark as newly closed (for 5 minutes)
            const ticketId = closedTrade.ticket
            setNewlyClosedTrades(prev => new Set([...prev, ticketId]))
            setTimeout(() => {
              setNewlyClosedTrades(prev => {
                const newSet = new Set(prev)
                newSet.delete(ticketId)
                return newSet
              })
            }, 5 * 60 * 1000) // 5 minutes
            
            // Add new trade at the top (most recent first)
            return [closedTrade, ...prev].sort((a, b) => {
              const timeA = a.close_time || a.closeTime || ''
              const timeB = b.close_time || b.closeTime || ''
              return new Date(timeB) - new Date(timeA)
            })
          })
      } else if (closedTicket) {
        // If we only have ticket, try to find the trade in open trades and convert it
        const openTrade = trades.find(t => String(t.ticket) === String(closedTicket))
        if (openTrade) {
          console.log('Found closed trade in open trades, converting to closed:', openTrade)
          const now = new Date().toISOString()
          
          const closedTrade = {
            ticket: openTrade.ticket,
            symbol: openTrade.symbol || 'N/A',
            direction: openTrade.direction || (openTrade.type === 0 ? 'BUY' : 'SELL'),
            price_open: openTrade.price_open,
            price_close: openTrade.price_current || openTrade.price_open,
            volume: openTrade.volume || 0,
            profit: openTrade.profit || 0,
            swap: openTrade.swap || 0,
            open_time: openTrade.open_time || openTrade.openTime || now,
            close_time: now,
            closeTime: now,
            openTime: openTrade.open_time || openTrade.openTime || now,
            close_reason: "Manual Close",
            closed_by_bot: false,
          }
          
          setClosedTrades(prev => {
            const exists = prev.some(t => String(t.ticket) === String(closedTrade.ticket))
            if (exists) {
              console.log(`Trade ${closedTrade.ticket} already in closed trades, skipping duplicate`)
              return prev
            }
            
            // Mark as newly closed (for 5 minutes)
            const ticketId = closedTrade.ticket
            setNewlyClosedTrades(prev => new Set([...prev, ticketId]))
            setTimeout(() => {
              setNewlyClosedTrades(prev => {
                const newSet = new Set(prev)
                newSet.delete(ticketId)
                return newSet
              })
            }, 5 * 60 * 1000) // 5 minutes
            
            return [closedTrade, ...prev].sort((a, b) => {
              const timeA = a.close_time || a.closeTime || ''
              const timeB = b.close_time || b.closeTime || ''
              return new Date(timeB) - new Date(timeA)
            })
          })
        }
      }
      
      // Also fetch from API as backup/sync (with delays to allow MT5 to process and finalize)
      // MT5 may take a moment to finalize the closed position data, so we refresh multiple times
      const refreshDelays = [500, 1500, 3000, 5000] // 0.5s, 1.5s, 3s, 5s after close
      refreshDelays.forEach(delay => {
        setTimeout(async () => {
          console.log(`Syncing closed trades from API after trade close (${delay}ms delay)...`)
          await loadClosedTrades(true) // Force refresh to get latest MT5 data
        }, delay)
      })
    }
    
    console.log(`Messages component: Setting up tradeClosed listener for account ${accountId}`)
    window.addEventListener('tradeClosed', handleTradeClosed)
    return () => {
      console.log(`Messages component: Removing tradeClosed listener for account ${accountId}`)
      window.removeEventListener('tradeClosed', handleTradeClosed)
    }
  }, [accountId, isAccountConnected, loadClosedTrades]) // Removed 'trades' to prevent infinite loop

  // Filter trades by date/time (returns filtered list and whether trade matches)
  const tradeMatchesFilter = useCallback((trade, isClosed = false) => {
    // Get the trade date - handle various formats
    let tradeTimeValue = isClosed ? (trade.close_time || trade.closeTime) : (trade.open_time || trade.openTime)
    
    // If no date found, try alternative field names (including Unix timestamp)
    if (!tradeTimeValue) {
      // Check for Unix timestamp (seconds or milliseconds)
      if (trade.time) {
        // Convert Unix timestamp to ISO string
        const timestamp = typeof trade.time === 'number' ? trade.time : parseInt(trade.time)
        // Handle both seconds and milliseconds
        tradeTimeValue = timestamp > 1000000000000 
          ? new Date(timestamp).toISOString()  // Already in milliseconds
          : new Date(timestamp * 1000).toISOString()  // Convert from seconds
      } else {
        tradeTimeValue = trade.time_open || trade.timeOpen || trade.timestamp
      }
    }
    
    // If still no date and it's an open trade, use current date (assume it's today)
    // For closed trades without a date, we can't filter by date, so skip date filtering
    if (!tradeTimeValue) {
      if (isClosed) {
        // Closed trade without date - can't filter by date, but we can still apply time filter if needed
        // Skip date filtering for this trade
      } else {
        // Open trade without date - assume it's from today
        tradeTimeValue = new Date().toISOString()
      }
    }
    
    const tradeDate = new Date(tradeTimeValue)
    
    // Validate the date - if still invalid, skip date/time filtering for this trade (show it)
    if (isNaN(tradeDate.getTime())) {
      // If we can't parse the date, include the trade in results (don't filter it out)
      // This prevents valid trades from being hidden due to date parsing issues
      return true
    }
    
    // Helper function to normalize date to start of day in local timezone
    const getStartOfDay = (date) => {
      const d = new Date(date)
      d.setHours(0, 0, 0, 0)
      return d
    }
    
    // Helper function to normalize date to end of day in local timezone
    const getEndOfDay = (date) => {
      const d = new Date(date)
      d.setHours(23, 59, 59, 999)
      return d
    }
    
    // Apply date filter
    if (dateFilter !== 'all') {
      const now = new Date()
      const todayStart = getStartOfDay(now)
      const todayEnd = getEndOfDay(now)
      
      // Normalize trade date to start of day for comparison
      const tradeDateStart = getStartOfDay(tradeDate)
      
      let dateMatch = false
      if (dateFilter === 'today') {
        // Trade is today if it's on the same calendar day
        dateMatch = tradeDateStart.getTime() === todayStart.getTime()
      } else if (dateFilter === 'week') {
        const weekAgo = getStartOfDay(now)
        weekAgo.setDate(weekAgo.getDate() - 7)
        dateMatch = tradeDateStart >= weekAgo && tradeDateStart <= todayEnd
      } else if (dateFilter === 'month') {
        const monthAgo = getStartOfDay(now)
        monthAgo.setMonth(monthAgo.getMonth() - 1)
        dateMatch = tradeDateStart >= monthAgo && tradeDateStart <= todayEnd
      } else if (dateFilter === 'custom' && customDateRange.start && customDateRange.end) {
        const rangeStart = getStartOfDay(new Date(customDateRange.start))
        const rangeEnd = getEndOfDay(new Date(customDateRange.end))
        dateMatch = tradeDateStart >= rangeStart && tradeDateStart <= rangeEnd
      }
      
      if (!dateMatch) return false
    }
    
    // Apply time filter
    if (tradeTimeFilter !== 'all') {
      const hours = tradeDate.getHours()
      let timeMatch = false
      
      if (tradeTimeFilter === 'morning') timeMatch = hours >= 6 && hours < 12
      else if (tradeTimeFilter === 'afternoon') timeMatch = hours >= 12 && hours < 17
      else if (tradeTimeFilter === 'evening') timeMatch = hours >= 17 && hours < 21
      else if (tradeTimeFilter === 'night') timeMatch = hours >= 21 || hours < 6
      
      if (!timeMatch) return false
    }
    
    return true
  }, [dateFilter, tradeTimeFilter, customDateRange])
  
  // Get visible trades (filtered by cleared state and date/time) with newly closed trades separated
  const getVisibleTrades = useCallback((tradeList, clearedSet, tradeType) => {
    // Separate trades into filtered and non-filtered, but always include newly closed trades
    const allTrades = [...tradeList]
    
    // Filter out cleared trades if showAll is false
    let visibleTrades = allTrades
    if (!showAllTrades[tradeType]) {
      visibleTrades = allTrades.filter(trade => !clearedSet.has(Number(trade.ticket)))
    }
    
    // Separate newly closed trades (always show at top)
    const isClosed = tradeType === 'closed'
    const newlyClosed = visibleTrades.filter(t => newlyClosedTrades.has(Number(t.ticket)))
    const regularTrades = visibleTrades.filter(t => !newlyClosedTrades.has(Number(t.ticket)))
    
    // Filter regular trades by date/time
    const filteredRegular = regularTrades.filter(trade => tradeMatchesFilter(trade, isClosed))
    
    // For newly closed trades, separate into matching and non-matching filters
    const newlyClosedMatching = newlyClosed.filter(trade => tradeMatchesFilter(trade, isClosed))
    const newlyClosedNotMatching = newlyClosed.filter(trade => !tradeMatchesFilter(trade, isClosed))
    
    // Return object with sections
    return {
      newlyClosedMatching,
      newlyClosedNotMatching,
      filtered: filteredRegular,
      all: visibleTrades // Keep all trades for summary calculation
    }
  }, [newlyClosedTrades, showAllTrades, tradeMatchesFilter])
  
  // Use real trades from props - filter and sort
  const allOpenTrades = (trades || []).sort((a, b) => {
    const timeA = a.open_time || a.openTime || 0
    const timeB = b.open_time || b.openTime || 0
    return new Date(timeB) - new Date(timeA) // Most recent first
  })
  const openTradesData = getVisibleTrades(allOpenTrades, clearedOpenTrades, 'open')
  const displayOpenTrades = [...openTradesData.newlyClosedMatching, ...openTradesData.filtered]
  
  const allClosedTradesSorted = [...closedTrades].sort((a, b) => {
    const timeA = a.close_time || a.closeTime || a.open_time || a.openTime || 0
    const timeB = b.close_time || b.closeTime || b.open_time || b.openTime || 0
    return new Date(timeB) - new Date(timeA) // Most recent first
  })
  const closedTradesData = getVisibleTrades(allClosedTradesSorted, clearedClosedTrades, 'closed')
  const displayClosedTrades = [...closedTradesData.newlyClosedMatching, ...closedTradesData.filtered]
  
  // Calculate summary totals for ALL visible trades (not just filtered)
  const calculateSummary = (tradeData) => {
    const allVisible = tradeData.all || []
    const totals = {
      profit: 0,
      volume: 0,
      count: allVisible.length,
      wins: 0,
      losses: 0
    }
    
    allVisible.forEach(trade => {
      const profit = parseFloat(trade.profit || 0)
      totals.profit += profit
      totals.volume += parseFloat(trade.volume || 0)
      if (profit > 0) totals.wins++
      else if (profit < 0) totals.losses++
    })
    
    return totals
  }
  
  const openTradesSummary = calculateSummary(openTradesData)
  const closedTradesSummary = calculateSummary(closedTradesData)

  const clearTrades = async (tradeType) => {
    if (tradeType === 'closed') {
      // Get all currently visible closed trades (including newly closed) and mark them as cleared
      const visibleTickets = [...displayClosedTrades, ...closedTradesData.newlyClosedNotMatching].map(t => Number(t.ticket))
      const newCleared = new Set([...clearedClosedTrades, ...visibleTickets])
      setClearedClosedTrades(newCleared)
      await saveClearedTrades(newCleared, 'closed')
      setShowAllTrades(prev => ({ ...prev, closed: false }))
    } else if (tradeType === 'open') {
      // Get all currently visible open trades and mark them as cleared
      const visibleTickets = displayOpenTrades.map(t => Number(t.ticket))
      const newCleared = new Set([...clearedOpenTrades, ...visibleTickets])
      setClearedOpenTrades(newCleared)
      await saveClearedTrades(newCleared, 'open')
      setShowAllTrades(prev => ({ ...prev, open: false }))
    }
  }
  
  const showAllTradesAction = async (tradeType) => {
    if (tradeType === 'closed') {
      // Restore all cleared trades
      setClearedClosedTrades(new Set())
      await api.restoreClearedTrades(accountId, 'closed').catch(console.error)
      setShowAllTrades(prev => ({ ...prev, closed: true }))
    } else if (tradeType === 'open') {
      // Restore all cleared trades
      setClearedOpenTrades(new Set())
      await api.restoreClearedTrades(accountId, 'open').catch(console.error)
      setShowAllTrades(prev => ({ ...prev, open: true }))
    }
  }

  // Show only cleared trades that match the current filter
  const showFilteredClearedTrades = async (tradeType) => {
    if (tradeType === 'closed') {
      // Get all closed trades
      const allTrades = [...closedTrades]
      // Get all cleared trades
      const clearedTickets = clearedClosedTrades
      
      // Find cleared trades that match the current filter (if any filters are applied)
      const filteredClearedTrades = allTrades.filter(trade => {
        const isCleared = clearedTickets.has(Number(trade.ticket))
        const matchesFilter = (dateFilter !== 'all' || tradeTimeFilter !== 'all')
          ? tradeMatchesFilter(trade, true) // true = isClosed
          : true // If no date/time filters, consider all cleared trades as matching
        return isCleared
      })
      
      // Remove only the filtered cleared trades from the cleared set
      const filteredClearedTickets = new Set(filteredClearedTrades.map(t => Number(t.ticket)))
      const newCleared = new Set([...clearedTickets].filter(ticket => !filteredClearedTickets.has(ticket)))
      setClearedClosedTrades(newCleared)
      await saveClearedTrades(newCleared, 'closed')
      
      // If all cleared trades are now restored, set showAllTrades to true
      if (newCleared.size === 0) {
        setShowAllTrades(prev => ({ ...prev, closed: true }))
      }
    } else if (tradeType === 'open') {
      // Get all open trades
      const allTrades = [...(trades || [])]
      // Get all cleared trades
      const clearedTickets = clearedOpenTrades
      
      // Find cleared trades that match the current filter (if any filters are applied)
      const filteredClearedTrades = allTrades.filter(trade => {
        const isCleared = clearedTickets.has(Number(trade.ticket))
        const matchesFilter = (dateFilter !== 'all' || tradeTimeFilter !== 'all') 
          ? tradeMatchesFilter(trade, false) // false = isOpen
          : true // If no date/time filters, consider all cleared trades as matching
        return isCleared
      })
      
      // Remove only the filtered cleared trades from the cleared set
      const filteredClearedTickets = new Set(filteredClearedTrades.map(t => Number(ticket)))
      const newCleared = new Set([...clearedTickets].filter(ticket => !filteredClearedTickets.has(ticket)))
      setClearedOpenTrades(newCleared)
      await saveClearedTrades(newCleared, 'open')
      
      // If all cleared trades are now restored, set showAllTrades to true
      if (newCleared.size === 0) {
        setShowAllTrades(prev => ({ ...prev, open: true }))
      }
    }
  }

  const clearClosedTrades = () => {
    clearTrades('closed')
  }
  
  const clearOpenTrades = () => {
    clearTrades('open')
  }

  // Listen for popup settings changes
  useEffect(() => {
    const handleSettingsChange = (event) => {
      setPopupSettings(event.detail)
    }
    
    window.addEventListener('popupSettingsChanged', handleSettingsChange)
    
    // Also check localStorage periodically for changes from other tabs
    const interval = setInterval(() => {
      const saved = localStorage.getItem('popupSettings')
      if (saved) {
        try {
          const parsed = JSON.parse(saved)
          setPopupSettings(parsed)
        } catch (e) {
          console.error('Error parsing popup settings:', e)
        }
      }
    }, 1000)
    
    return () => {
      window.removeEventListener('popupSettingsChanged', handleSettingsChange)
      clearInterval(interval)
    }
  }, [])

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

  // Make header thin when pop-up is open
  useEffect(() => {
    const topbar = document.querySelector('.topbar')
    const headerWrapper = document.querySelector('.header-wrapper')
    
    if (activeTab) {
      if (topbar) {
        topbar.classList.add('thin-header')
      }
      if (headerWrapper) {
        headerWrapper.classList.add('thin-header-wrapper')
      }
    } else {
      if (topbar) {
        topbar.classList.remove('thin-header')
      }
      if (headerWrapper) {
        headerWrapper.classList.remove('thin-header-wrapper')
      }
    }
    
    return () => {
      if (topbar) {
        topbar.classList.remove('thin-header')
      }
      if (headerWrapper) {
        headerWrapper.classList.remove('thin-header-wrapper')
      }
    }
  }, [activeTab])

  // Effect to dynamically adjust backdrop position to start right at bottom of header + stats bar
  useEffect(() => {
    if (!activeTab) return

    const adjustBackdropPosition = () => {
      const backdrop = document.querySelector('.messages-popup-backdrop')
      const header = document.querySelector('.topbar.thin-header')
      const statsBar = document.querySelector('.stats-bar')
      
      if (backdrop) {
        let topOffset = 0
        
        // Get header bottom position
        if (header) {
          const headerRect = header.getBoundingClientRect()
          topOffset = headerRect.bottom
        }
        
        // Add stats bar height if present
        if (statsBar) {
          const statsBarRect = statsBar.getBoundingClientRect()
          // If stats bar is below header, add its height
          if (statsBarRect.top >= topOffset) {
            topOffset = statsBarRect.bottom
          }
        }
        
        backdrop.style.top = `${topOffset}px`
      }
    }

    // Adjust immediately and on resize
    adjustBackdropPosition()
    window.addEventListener('resize', adjustBackdropPosition)
    
    // Also adjust after a small delay to ensure DOM is updated
    const timeout = setTimeout(adjustBackdropPosition, 50)
    
    // Use MutationObserver to watch for DOM changes
    const observer = new MutationObserver(adjustBackdropPosition)
    observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'style'] })

    return () => {
      window.removeEventListener('resize', adjustBackdropPosition)
      clearTimeout(timeout)
      observer.disconnect()
    }
  }, [activeTab])

  // Effect to dynamically adjust mini chart container position to be below header
  useEffect(() => {
    if (!activeTab || !popupSettings.showMiniChartInFullscreen || isFullscreenChart) return

    const adjustMiniChartPosition = () => {
      const miniChartContainer = document.querySelector('.messages-popup-mini-chart-container')
      const header = document.querySelector('.topbar.thin-header')
      
      if (miniChartContainer && header) {
        const headerRect = header.getBoundingClientRect()
        // Position below header with a small gap (8px) to ensure it never overlaps
        miniChartContainer.style.top = `${headerRect.bottom + 8}px`
      }
    }

    // Adjust immediately and on resize
    adjustMiniChartPosition()
    window.addEventListener('resize', adjustMiniChartPosition)
    
    // Also adjust after a small delay to ensure DOM is updated
    const timeout = setTimeout(adjustMiniChartPosition, 50)
    
    // Use MutationObserver to watch for DOM changes
    const observer = new MutationObserver(adjustMiniChartPosition)
    observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'style'] })

    return () => {
      window.removeEventListener('resize', adjustMiniChartPosition)
      clearTimeout(timeout)
      observer.disconnect()
    }
  }, [activeTab, popupSettings.showMiniChartInFullscreen, isFullscreenChart])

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
    // Get all currently visible (after filtering) user messages and mark them as cleared
    const visibleFilteredMessages = getVisibleUserMessages()
    const visibleMessageIds = visibleFilteredMessages.map(msg => msg.id)
    const newCleared = new Set([...clearedUserMessages, ...visibleMessageIds])
    setClearedUserMessages(newCleared)
    setShowAllUserMessages(false)
    
    // Save to database
    if (accountId && visibleMessageIds.length > 0) {
      api.saveClearedUserMessages(accountId, Array.from(newCleared)).catch(error => {
        console.error('Failed to save cleared user messages:', error)
      })
    }
  }

  const showAllUserMessagesAction = async () => {
    // Restore all cleared user messages
    setClearedUserMessages(new Set())
    setShowAllUserMessages(true)
    if (accountId) {
      await api.restoreClearedUserMessages(accountId).catch(error => {
        console.error('Failed to restore cleared user messages:', error)
      })
    }
  }

  const showFilteredUserMessages = async () => {
    // Show only cleared user messages that match current filter
    const allMessages = userMessagesData
    const clearedTickets = clearedUserMessages
    
    // Find cleared messages that match the current filter
    const filteredClearedMessages = allMessages.filter(msg => {
      const isCleared = clearedTickets.has(msg.id)
      const matchesFilter = (dateFilter !== 'all' || timeFilter !== 'all') 
        ? tradeMatchesFilter(msg, false) // Use message timestamp for filtering
        : true // If no date/time filters, consider all cleared messages as matching
      return isCleared && matchesFilter
    })
    
    // Remove only the filtered cleared messages from the cleared set
    const filteredClearedIds = new Set(filteredClearedMessages.map(m => m.id))
    const newCleared = new Set([...clearedTickets].filter(id => !filteredClearedIds.has(id)))
    setClearedUserMessages(newCleared)
    await api.saveClearedUserMessages(accountId, Array.from(newCleared)).catch(error => {
      console.error('Failed to save cleared user messages:', error)
    })
    
    // If all cleared messages are now restored, set showAllUserMessages to true
    if (newCleared.size === 0) {
      setShowAllUserMessages(true)
    }
  }

  // Helper function to get visible user messages (filtered by cleared state AND date/time filters)
  const getVisibleUserMessages = useCallback(() => {
    // Start with all messages
    const allMessages = userMessagesData || []
    
    // Filter out cleared messages if showAll is false
    let visibleMessages = allMessages
    if (!showAllUserMessages) {
      visibleMessages = allMessages.filter(msg => !clearedUserMessages.has(msg.id))
    }
    
    // Apply date/time filters
    const filteredMessages = visibleMessages.filter(msg => {
      // For messages, use timestamp field
      let messageTimeValue = msg.timestamp
      
      if (!messageTimeValue) {
        // If no timestamp, can't filter by date - include it
        return true
      }
      
      const messageDate = new Date(messageTimeValue)
      
      // Validate the date
      if (isNaN(messageDate.getTime())) {
        // If we can't parse the date, include it
        return true
      }
      
      // Apply the same filter logic as trades
      return tradeMatchesFilter(msg, false)
    })
    
    return filteredMessages
  }, [userMessagesData, clearedUserMessages, showAllUserMessages, tradeMatchesFilter])
  
  // Helper function to get all user messages for the clear operation
  const getAllVisibleUserMessages = useCallback(() => {
    // Get messages that are currently visible (not cleared)
    const allMessages = userMessagesData || []
    let visibleMessages = allMessages
    if (!showAllUserMessages) {
      visibleMessages = allMessages.filter(msg => !clearedUserMessages.has(msg.id))
    }
    return visibleMessages
  }, [userMessagesData, clearedUserMessages, showAllUserMessages])

  // Helper function to handle action execution or scheduling
  const handleAction = async (actionType, executeFn, params = {}) => {
    if (!accountId) return
    
    // Check if action is already scheduled
    const isScheduled = scheduledActions.has(actionType)
    
    if (isScheduled) {
      // Cancel scheduled action
      try {
        await api.cancelScheduledAction(accountId, actionType)
        setScheduledActions(prev => {
          const newSet = new Set(prev)
          newSet.delete(actionType)
          return newSet
        })
        if (window.addUserMessage) {
          await window.addUserMessage(`Cancelled scheduled ${actionType.replace('_', ' ')}.`, 'note')
        }
      } catch (error) {
        console.error(`Error cancelling scheduled action ${actionType}:`, error)
      }
    } else if (!isTradingLive) {
      // Schedule action if trading is not live
      try {
        await api.scheduleAction(accountId, actionType, params)
        setScheduledActions(prev => new Set(prev).add(actionType))
        if (window.addUserMessage) {
          await window.addUserMessage(`${actionType.replace('_', ' ')} scheduled to execute when trading resumes.`, 'success')
        }
      } catch (error) {
        console.error(`Error scheduling action ${actionType}:`, error)
        if (window.addUserMessage) {
          await window.addUserMessage(`Error scheduling ${actionType.replace('_', ' ')}: ${error.message || 'Unknown error'}`, 'error')
        }
      }
    } else {
      // Execute immediately if trading is live
      try {
        await executeFn()
        if (onRefresh) onRefresh()
      } catch (error) {
        console.error(`Error executing action ${actionType}:`, error)
        if (window.addUserMessage) {
          await window.addUserMessage(`Error executing ${actionType.replace('_', ' ')}: ${error.message || 'Unknown error'}`, 'error')
        }
      }
    }
  }

  // Expose function to add user messages globally
  useEffect(() => {
    window.addUserMessage = async (text, type = 'note') => {
      // Add to local state immediately for instant feedback
      const timestamp = new Date().toLocaleString()
      const message = `${timestamp} [${type.toUpperCase()}] ${text}`
      setUserMessages(prev => [message, ...prev].slice(0, 100)) // Keep last 100 messages
      
      // Also save to backend if accountId is available
      if (accountId) {
        try {
          await api.addUserMessage(accountId, text, type)
        } catch (error) {
          console.error('Failed to save user message to backend:', error)
          // Message is still shown locally, so user sees it
        }
      }
      
      // Auto-scroll to show new message if user messages tab is open
      if (activeTab === 'user') {
        setTimeout(() => {
          const messagesContainer = document.querySelector('.messages-popup-content')
          if (messagesContainer) {
            messagesContainer.scrollTop = 0
          }
        }, 100)
      }
    }
    
    return () => {
      delete window.addUserMessage
    }
  }, [activeTab, accountId])

  const handleTabClick = (tab) => {
    if (activeTab === tab) {
      setActiveTab(null) // Close if clicking the same tab that's already open
      // When closing the user messages tab, mark all currently visible messages as viewed
      // This is handled by the useEffect that watches activeTab changes (below)
      setOpenedFromTradePage(false) // Reset when closing
    } else {
      setActiveTab(tab) // Switch to the selected tab (keep popup open)
      // Keep openedFromTradePage state when switching tabs
    }
  }

  // Track when popup closes to mark all visible user messages as viewed in database
  // Use a ref to track the previous activeTab value
  const prevActiveTabRef = useRef(activeTab)
  useEffect(() => {
    // Only mark messages as viewed when transitioning FROM 'user' tab TO null (popup closing)
    if (prevActiveTabRef.current === 'user' && activeTab === null) {
      // Popup was closed - mark all currently visible unviewed user messages as viewed in database
      const unviewedMessageIds = userMessagesData
        .filter(msg => !msg.viewed_at) // Only messages that haven't been viewed
        .map(msg => msg.id)
      
      if (unviewedMessageIds.length > 0 && accountId && api.isAuthenticated && api.isAuthenticated()) {
        // Mark as viewed in database
        api.markUserMessagesViewed(accountId, unviewedMessageIds).catch(error => {
          console.error('Failed to mark messages as viewed:', error)
        })
        
        // Update local state immediately for UI responsiveness
        setUserMessagesData(prev => prev.map(msg => 
          unviewedMessageIds.includes(msg.id) 
            ? { ...msg, viewed_at: new Date().toISOString() }
            : msg
        ))
      }
    }
    // Update the ref to track the current activeTab for next comparison
    prevActiveTabRef.current = activeTab
  }, [activeTab, userMessagesData, accountId])

  // Track if popup was opened from trade page (to hide backdrop and mini chart)
  const [openedFromTradePage, setOpenedFromTradePage] = useState(false)

  // Listen for external events to open Messages popup with specific tab
  useEffect(() => {
    const handleOpenMessages = (e) => {
      const tab = e.detail?.tab || 'trades'
      const fromTradePage = e.detail?.fromTradePage || false
      
      if (activeTab === tab) {
        setActiveTab(null) // Close if already open
        setOpenedFromTradePage(false)
      } else {
        setActiveTab(tab) // Open with specified tab
        setOpenedFromTradePage(fromTradePage) // Track if opened from trade page
      }
    }
    
    window.addEventListener('openMessages', handleOpenMessages)
    return () => window.removeEventListener('openMessages', handleOpenMessages)
  }, [activeTab])

  // Reset openedFromTradePage when popup closes
  useEffect(() => {
    if (!activeTab) {
      setOpenedFromTradePage(false)
    }
  }, [activeTab])

  // Synchronize state with Home.jsx via window events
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

  // Dispatch state changes to Home.jsx
  useEffect(() => {
    window.dispatchEvent(new CustomEvent('scheduledClosesChanged', { detail: Array.from(scheduledCloses) }))
  }, [scheduledCloses])

  useEffect(() => {
    window.dispatchEvent(new CustomEvent('tradesCloseWithTpChanged', { detail: Array.from(tradesCloseWithTp) }))
  }, [tradesCloseWithTp])

  useEffect(() => {
    window.dispatchEvent(new CustomEvent('editingSlTpChanged', { detail: editingSlTp }))
  }, [editingSlTp])

  // Close actions popup when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (showActionsPopup && actionsPopupRef.current && !actionsPopupRef.current.contains(e.target)) {
        setShowActionsPopup(false)
      }
    }
    if (showActionsPopup) {
      document.addEventListener('mousedown', handleClickOutside)
      return () => document.removeEventListener('mousedown', handleClickOutside)
    }
  }, [showActionsPopup])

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
        {/* Close Buttons - Centered with spacing */}
        <div className="footer-close-buttons">
          <button 
            className={`footer-action-btn btn-close-sells ${scheduledActions.has('close_sells') ? 'has-scheduled' : ''}`}
            onClick={async () => {
              await handleAction('close_sells', async () => {
                await api.closeSells(accountId)
              })
            }}
          >
            Close SELLS
            {scheduledActions.has('close_sells') && <span className="scheduled-action-indicator"></span>}
          </button>
          <button 
            className={`footer-action-btn btn-close-all ${scheduledActions.has('close_all') ? 'has-scheduled' : ''}`}
            onClick={async () => {
              await handleAction('close_all', async () => {
                await api.closeAll(accountId)
              })
            }}
          >
            Close ALL
            {scheduledActions.has('close_all') && <span className="scheduled-action-indicator"></span>}
          </button>
          <button 
            className={`footer-action-btn btn-close-buys ${scheduledActions.has('close_buys') ? 'has-scheduled' : ''}`}
            onClick={async () => {
              await handleAction('close_buys', async () => {
                await api.closeBuys(accountId)
              })
            }}
          >
            Close BUYS
            {scheduledActions.has('close_buys') && <span className="scheduled-action-indicator"></span>}
        </button>
        </div>
        {/* Volume Stepper - Spaced from close buttons */}
        <div className="footer-volume-stepper">
          <span className="footer-step-arrow" onClick={() => {
            if (window.handleTradePageVolumeDown) {
              window.handleTradePageVolumeDown()
            }
          }}>v</span>
          <input
            type="number"
            className="footer-step-val-input"
            value={footerVolume}
            onChange={(e) => {
              setFooterVolume(e.target.value)
              if (window.handleTradePageVolumeChange) {
                window.handleTradePageVolumeChange(e)
              }
            }}
            onFocus={(e) => {
              setIsFooterVolumeEditing(true)
              if (window.handleTradePageVolumeFocus) {
                window.handleTradePageVolumeFocus(e)
              }
            }}
            onBlur={(e) => {
              setIsFooterVolumeEditing(false)
              if (window.handleTradePageVolumeBlur) {
                window.handleTradePageVolumeBlur(e)
              }
            }}
            onKeyDown={(e) => {
              if (window.handleTradePageVolumeKeyDown) {
                window.handleTradePageVolumeKeyDown(e)
              }
            }}
            min="0.01"
            step="0.01"
          />
          <span className="footer-step-arrow" onClick={() => {
            if (window.handleTradePageVolumeUp) {
              window.handleTradePageVolumeUp()
            }
          }}>^</span>
        </div>
        {/* Trade Buttons - Spaced from volume */}
        <div className="messages-tabs-trade-buttons">
          <button
            className={`footer-trade-btn footer-sell-btn ${scheduledActions.has('sell') ? 'has-scheduled' : ''}`}
            onClick={async (e) => {
              e.stopPropagation()
              await handleAction('sell', async () => {
                // Get volume from footer volume selector, fallback to default 0.01
                const volume = parseFloat(footerVolume) || 0.01
                console.log('[DEBUG] Footer SELL button clicked with volume:', volume, 'footerVolume:', footerVolume)
                if (window.handleTradePageSell) {
                  await window.handleTradePageSell(volume)
                }
              }, { price: tradePrices.sellPrice })
            }}
            onContextMenu={async (e) => {
              e.preventDefault()
              e.stopPropagation()
              // Close previous buy trades and open new sell trade
              await handleAction('close_buys', async () => {
                await api.closeBuys(accountId)
              }, {})
              await handleAction('sell', async () => {
                // Get volume from footer volume selector, fallback to default 0.01
                const volume = parseFloat(footerVolume) || 0.01
                console.log('[DEBUG] Footer SELL (right-click) button clicked with volume:', volume, 'footerVolume:', footerVolume)
                if (window.handleTradePageSell) {
                  await window.handleTradePageSell(volume)
                }
              }, { price: tradePrices.sellPrice })
            }}
          >
            <span style={{fontSize: '0.7rem', opacity: 0.8}}>SELL</span>
            <span>{tradePrices.sellPrice}</span>
            {scheduledActions.has('sell') && <span className="scheduled-action-indicator"></span>}
          </button>
          <button
            className={`footer-trade-btn footer-buy-btn ${scheduledActions.has('buy') ? 'has-scheduled' : ''}`}
            onClick={async (e) => {
              e.stopPropagation()
              await handleAction('buy', async () => {
                // Get volume from footer volume selector, fallback to default 0.01
                const volume = parseFloat(footerVolume) || 0.01
                console.log('[DEBUG] Footer BUY button clicked with volume:', volume, 'footerVolume:', footerVolume)
                if (window.handleTradePageBuy) {
                  await window.handleTradePageBuy(volume)
                }
              }, { price: tradePrices.buyPrice })
            }}
            onContextMenu={async (e) => {
              e.preventDefault()
              e.stopPropagation()
              // Close previous sell trades and open new buy trade
              await handleAction('close_sells', async () => {
                await api.closeSells(accountId)
              }, {})
              await handleAction('buy', async () => {
                // Get volume from footer volume selector, fallback to default 0.01
                const volume = parseFloat(footerVolume) || 0.01
                console.log('[DEBUG] Footer BUY (right-click) button clicked with volume:', volume, 'footerVolume:', footerVolume)
                if (window.handleTradePageBuy) {
                  await window.handleTradePageBuy(volume)
                }
              }, { price: tradePrices.buyPrice })
            }}
          >
            <span style={{fontSize: '0.7rem', opacity: 0.8}}>BUY</span>
            <span>{tradePrices.buyPrice}</span>
            {scheduledActions.has('buy') && <span className="scheduled-action-indicator"></span>}
          </button>
        </div>
        {/* Actions Button - Far right with spacing */}
        <div className="messages-tabs-actions" style={{ position: 'relative', marginLeft: 'auto' }} ref={actionsPopupRef}>
          <button 
            className="message-tab actions-tab"
            onClick={(e) => {
              e.stopPropagation()
              setShowActionsPopup(!showActionsPopup)
            }}
          >
            Actions
          </button>
          {showActionsPopup && (
            <div className="actions-popup" onClick={(e) => e.stopPropagation()}>
              <div className="actions-popup-row">
                <button 
                  className={`action-popup-btn ${hedgeMode ? 'active' : ''}`}
                  onClick={async () => {
                    try {
                      // Implement hedge functionality
                      console.log('Hedge clicked')
                      setHedgeMode(!hedgeMode)
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Hedge error:', error)
                    }
                  }}
                >
                  Hedge
                  {hedgeMode && <span className="strategy-indicator"></span>}
                </button>
                <button className="action-popup-btn" onClick={async () => {
                  try {
                    await api.quickRecovery(accountId)
                    if (onRefresh) onRefresh()
                    setShowActionsPopup(false)
                  } catch (error) {
                    console.error('Quick recovery error:', error)
                  }
                }}>
                  Quick Recovery
                </button>
              </div>
              <div className="actions-popup-row">
                <button 
                  className={`action-popup-btn ${hedgedPauseMode ? 'active' : ''} ${scheduledActions.has('hedged_pause') ? 'has-scheduled' : ''}`}
                  onClick={async () => {
                    await handleAction('hedged_pause', async () => {
                      await api.hedgePause({ account_id: accountId })
                      // Implement mutual exclusivity for hedge strategies
                      if (!hedgedPauseMode) {
                        setHedgeMode(false)
                        setUltimateHedgeMode(false)
                      }
                      setHedgedPauseMode(!hedgedPauseMode)
                    })
                    setShowActionsPopup(false)
                  }}
                >
                  Hedged Pause
                  {(hedgedPauseMode || scheduledActions.has('hedged_pause')) && <span className="strategy-indicator"></span>}
                </button>
                <button 
                  className={`action-popup-btn ${ultimateHedgeMode ? 'active' : ''} ${scheduledActions.has('ultimate_hedge') ? 'has-scheduled' : ''}`}
                  onClick={async () => {
                    await handleAction('ultimate_hedge', async () => {
                      console.log('Ultimate Hedge clicked')
                      // Implement mutual exclusivity for hedge strategies
                      if (!ultimateHedgeMode) {
                        setHedgeMode(false)
                        setHedgedPauseMode(false)
                      }
                      setUltimateHedgeMode(!ultimateHedgeMode)
                    })
                    setShowActionsPopup(false)
                  }}
                >
                  Ultimate Hedge
                  {(ultimateHedgeMode || scheduledActions.has('ultimate_hedge')) && <span className="strategy-indicator"></span>}
                </button>
              </div>
              <div className="actions-popup-row">
                <button 
                  className={`action-popup-btn ${autoHedgeMode ? 'active' : ''}`}
                  onClick={async () => {
                    try {
                      console.log('Auto Hedge clicked')
                      setAutoHedgeMode(!autoHedgeMode)
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Auto hedge error:', error)
                    }
                  }}
                >
                  Auto Hedge
                  {autoHedgeMode && <span className="strategy-indicator"></span>}
                </button>
                <button 
                  className={`action-popup-btn ${useStepMode ? 'active' : ''}`}
                  onClick={async () => {
                    try {
                      // Use Step functionality - toggle state
                      console.log('Use Step clicked')
                      setUseStepMode(!useStepMode)
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Use Step error:', error)
                    }
                  }}
                >
                  Use Step
                  {useStepMode && <span className="strategy-indicator"></span>}
                </button>
              </div>
              <div className="actions-popup-row">
                <button 
                  className={`action-popup-btn ${silentMode ? 'active' : ''}`}
                  onClick={async () => {
                    try {
                      await api.silentToggle(accountId)
                      setSilentMode(!silentMode)
                      if (onRefresh) onRefresh()
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Silent toggle error:', error)
                    }
                  }}
                >
                  Silent
                  {silentMode && <span className="strategy-indicator"></span>}
                </button>
                <button 
                  className={`action-popup-btn ${oppMode ? 'active' : ''}`}
                  onClick={async () => {
                    try {
                      setOppMode(!oppMode)
                      // TODO: Implement opp mode functionality
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Opp toggle error:', error)
                    }
                  }}
                >
                  Opp
                  {oppMode && <span className="strategy-indicator"></span>}
                </button>
              </div>
              <div className="actions-popup-row">
                <button 
                  className={`action-popup-btn ${scheduledActions.has('alert') ? 'has-scheduled' : ''}`}
                  onClick={(e) => {
                    e.stopPropagation()
                    setShowAlertModal(true)
                    setShowActionsPopup(false)
                  }}
                >
                  Alert
                  {scheduledActions.has('alert') && <span className="scheduled-action-indicator"></span>}
                </button>
                <button 
                  className={`action-popup-btn ${scheduledActions.has('stop_alert') ? 'has-scheduled' : ''}`}
                  onClick={(e) => {
                    e.stopPropagation()
                    setShowStopAlertModal(true)
                    setShowActionsPopup(false)
                  }}
                >
                  Stop Alert
                  {scheduledActions.has('stop_alert') && <span className="scheduled-action-indicator"></span>}
                </button>
              </div>
              <div className="actions-popup-row">
                <button 
                  className="action-popup-btn"
                  onClick={async (e) => {
                    e.stopPropagation()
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
                        // Also set for any open trades that might not be in cache yet
                        if (displayOpenTrades && Array.isArray(displayOpenTrades)) {
                          displayOpenTrades.forEach(trade => {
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
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Remove all SL/TP error:', error)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Error removing TP/SL: ${error.message}`, 'error')
                      }
                    }
                  }}
                  style={{ gridColumn: 'span 2' }}
                >
                  Remove S/L T/P
                </button>
              </div>
              <div className="actions-popup-row">
                <button 
                  className="action-popup-btn"
                  onClick={async (e) => {
                    e.stopPropagation()
                    try {
                      const result = await api.closeProfitableAll(accountId)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Closed ${result.closed} profitable trade(s).`, 'success')
                      }
                      if (onRefresh) onRefresh()
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Close profitable all error:', error)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Error: ${error.message}`, 'error')
                      }
                    }
                  }}
                  style={{ backgroundColor: '#22c55e', borderColor: '#22c55e' }}
                >
                  Close Profitable All
                </button>
                <button 
                  className="action-popup-btn"
                  onClick={async (e) => {
                    e.stopPropagation()
                    try {
                      const result = await api.closeLosingAll(accountId)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Closed ${result.closed} losing trade(s).`, 'success')
                      }
                      if (onRefresh) onRefresh()
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Close losing all error:', error)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Error: ${error.message}`, 'error')
                      }
                    }
                  }}
                  style={{ backgroundColor: '#ef4444', borderColor: '#ef4444' }}
                >
                  Close Losing All
                </button>
              </div>
              <div className="actions-popup-row">
                <button 
                  className="action-popup-btn"
                  onClick={async (e) => {
                    e.stopPropagation()
                    try {
                      const result = await api.closeProfitableBuys(accountId)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Closed ${result.closed} profitable BUY(s).`, 'success')
                      }
                      if (onRefresh) onRefresh()
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Close profitable buys error:', error)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Error: ${error.message}`, 'error')
                      }
                    }
                  }}
                  style={{ backgroundColor: '#22c55e', borderColor: '#22c55e' }}
                >
                  Close Profitable Buys
                </button>
                <button 
                  className="action-popup-btn"
                  onClick={async (e) => {
                    e.stopPropagation()
                    try {
                      const result = await api.closeLosingBuys(accountId)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Closed ${result.closed} losing BUY(s).`, 'success')
                      }
                      if (onRefresh) onRefresh()
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Close losing buys error:', error)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Error: ${error.message}`, 'error')
                      }
                    }
                  }}
                  style={{ backgroundColor: '#ef4444', borderColor: '#ef4444' }}
                >
                  Close Losing Buys
                </button>
              </div>
              <div className="actions-popup-row">
                <button 
                  className="action-popup-btn"
                  onClick={async (e) => {
                    e.stopPropagation()
                    try {
                      const result = await api.closeProfitableSells(accountId)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Closed ${result.closed} profitable SELL(s).`, 'success')
                      }
                      if (onRefresh) onRefresh()
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Close profitable sells error:', error)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Error: ${error.message}`, 'error')
                      }
                    }
                  }}
                  style={{ backgroundColor: '#22c55e', borderColor: '#22c55e' }}
                >
                  Close Profitable Sells
                </button>
                <button 
                  className="action-popup-btn"
                  onClick={async (e) => {
                    e.stopPropagation()
                    try {
                      const result = await api.closeLosingLls(accountId)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Closed ${result.closed} losing SELL(s).`, 'success')
                      }
                      if (onRefresh) onRefresh()
                      setShowActionsPopup(false)
                    } catch (error) {
                      console.error('Close losing sells error:', error)
                      if (window.addUserMessage) {
                        await window.addUserMessage(`Error: ${error.message}`, 'error')
                      }
                    }
                  }}
                  style={{ backgroundColor: '#ef4444', borderColor: '#ef4444' }}
                >
                  Close Losing Sells
                </button>
              </div>
              <div className="actions-popup-row">
                <button 
                  className="action-popup-btn"
                  onClick={(e) => {
                    e.stopPropagation()
                    setShowScheduledActionsModal(true)
                    setShowActionsPopup(false)
                  }}
                  style={{ background: '#6366f1', color: 'white' }}
                >
                  Schedule
                </button>
                <button 
                  className="action-popup-btn"
                  onClick={(e) => {
                    e.stopPropagation()
                    setMarketOrderType('buy')
                    setShowMarketOrderModal(true)
                    setShowActionsPopup(false)
                  }}
                  style={{ background: '#10b981', color: 'white' }}
                >
                  Market Buy
                </button>
                <button 
                  className="action-popup-btn"
                  onClick={(e) => {
                    e.stopPropagation()
                    setMarketOrderType('sell')
                    setShowMarketOrderModal(true)
                    setShowActionsPopup(false)
                  }}
                  style={{ background: '#ef4444', color: 'white' }}
                >
                  Market Sell
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Market Order Modal */}
        {showMarketOrderModal && (
          <div 
            className="market-order-modal-overlay"
            onClick={(e) => {
              if (e.target === e.currentTarget) {
                setShowMarketOrderModal(false)
                setMarketOrderType(null)
              }
            }}
            style={{
              position: 'fixed',
              top: 0,
              left: 0,
              right: 0,
              bottom: 0,
              background: 'rgba(0, 0, 0, 0.7)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              zIndex: 10020,
              backdropFilter: 'blur(4px)'
            }}
          >
            <div 
              className="market-order-modal"
              onClick={(e) => e.stopPropagation()}
              style={{
                background: 'var(--card-bg)',
                border: '1px solid var(--border-color)',
                borderRadius: '8px',
                padding: '24px',
                minWidth: '400px',
                maxWidth: '500px',
                boxShadow: '0 4px 12px rgba(0, 0, 0, 0.3)',
                zIndex: 10021
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
                <h2 style={{ margin: 0, fontSize: '18px', fontWeight: '600', color: marketOrderType === 'buy' ? '#10b981' : '#ef4444' }}>
                  Market {marketOrderType === 'buy' ? 'Buy' : 'Sell'} Order
                </h2>
                <button
                  onClick={() => {
                    setShowMarketOrderModal(false)
                    setMarketOrderType(null)
                  }}
                  style={{
                    background: 'transparent',
                    border: 'none',
                    fontSize: '20px',
                    cursor: 'pointer',
                    color: 'var(--text-secondary)',
                    padding: '0',
                    width: '24px',
                    height: '24px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center'
                  }}
                >
                  ×
                </button>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                {/* Symbol Selector */}
                <div>
                  <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                    Trading Pair
                  </label>
                  <select
                    value={marketOrderSymbol}
                    onChange={(e) => setMarketOrderSymbol(e.target.value)}
                    style={{
                      width: '100%',
                      padding: '8px',
                      fontSize: '14px',
                      border: '1px solid var(--border-color)',
                      borderRadius: '4px',
                      background: 'var(--bg-color)',
                      color: 'var(--text-color)'
                    }}
                  >
                    {userQuotes.length > 0 ? (
                      userQuotes.map((quote) => (
                        <option key={quote.symbol || quote} value={quote.symbol || quote}>
                          {quote.symbol || quote}
                        </option>
                      ))
                    ) : (
                      <option value={symbol || 'XAUUSD'}>{symbol || 'XAUUSD'}</option>
                    )}
                  </select>
                </div>

                {/* Volume */}
                <div>
                  <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                    Volume
                  </label>
                  <input
                    type="number"
                    value={marketOrderVolume}
                    onChange={(e) => setMarketOrderVolume(e.target.value)}
                    min="0.01"
                    step="0.01"
                    style={{
                      width: '100%',
                      padding: '8px',
                      fontSize: '14px',
                      border: '1px solid var(--border-color)',
                      borderRadius: '4px',
                      background: 'var(--bg-color)',
                      color: 'var(--text-color)'
                    }}
                  />
                </div>

                {/* TP */}
                <div>
                  <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                    Take Profit (optional)
                  </label>
                  <input
                    type="text"
                    value={marketOrderTp}
                    onChange={(e) => setMarketOrderTp(e.target.value)}
                    placeholder="e.g., +10 or 4338.16"
                    style={{
                      width: '100%',
                      padding: '8px',
                      fontSize: '14px',
                      border: '1px solid var(--border-color)',
                      borderRadius: '4px',
                      background: 'var(--bg-color)',
                      color: 'var(--text-color)'
                    }}
                  />
                </div>

                {/* SL */}
                <div>
                  <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                    Stop Loss (optional)
                  </label>
                  <input
                    type="text"
                    value={marketOrderSl}
                    onChange={(e) => setMarketOrderSl(e.target.value)}
                    placeholder="e.g., -5 or 4328.16"
                    style={{
                      width: '100%',
                      padding: '8px',
                      fontSize: '14px',
                      border: '1px solid var(--border-color)',
                      borderRadius: '4px',
                      background: 'var(--bg-color)',
                      color: 'var(--text-color)'
                    }}
                  />
                </div>

                {/* Alert Price */}
                <div>
                  <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                    Alert Price (optional)
                  </label>
                  <input
                    type="number"
                    value={marketOrderAlertPrice}
                    onChange={(e) => setMarketOrderAlertPrice(e.target.value)}
                    placeholder="Price to trigger alert"
                    step="0.01"
                    style={{
                      width: '100%',
                      padding: '8px',
                      fontSize: '14px',
                      border: '1px solid var(--border-color)',
                      borderRadius: '4px',
                      background: 'var(--bg-color)',
                      color: 'var(--text-color)'
                    }}
                  />
                </div>

                {/* Submit Button */}
                <button
                  onClick={async () => {
                    try {
                      const volume = parseFloat(marketOrderVolume)
                      if (isNaN(volume) || volume <= 0) {
                        if (window.addUserMessage) {
                          window.addUserMessage('Please enter a valid volume', 'error')
                        }
                        return
                      }

                      // Check if trading is live
                      let tradingLive = true
                      try {
                        const liveStatus = await api.isTradingLive(accountId)
                        tradingLive = liveStatus?.live || false
                      } catch (error) {
                        console.warn('Could not check trading status, assuming live:', error)
                        tradingLive = true
                      }

                      // Get current price for relative TP/SL calculation
                      let currentPrice = null
                      try {
                        const tick = await api.getPublicMarketTick(marketOrderSymbol)
                        currentPrice = tick?.last || tick?.bid || tick?.ask || null
                      } catch (error) {
                        console.warn('Could not fetch current price, will use absolute TP/SL only:', error)
                      }

                      // If trading is not live, schedule the order instead of placing it immediately
                      if (!tradingLive) {
                        // Schedule the market order (don't store price - will use current market price on execution)
                        await api.scheduleAction(accountId, marketOrderType, {
                          volume: volume,
                          symbol: marketOrderSymbol,
                          // Store TP/SL params for later application after order executes
                          tp: marketOrderTp.trim() || null,
                          sl: marketOrderSl.trim() || null,
                          alert_price: marketOrderAlertPrice.trim() || null
                        })
                        
                        if (window.addUserMessage) {
                          window.addUserMessage(
                            `Market ${marketOrderType === 'buy' ? 'Buy' : 'Sell'} order scheduled for ${marketOrderSymbol} (will execute when trading goes live)`,
                            'success'
                          )
                        }
                        
                        // Close modal and reset form
                        setShowMarketOrderModal(false)
                        setMarketOrderType(null)
                        setMarketOrderVolume('0.01')
                        setMarketOrderTp('')
                        setMarketOrderSl('')
                        setMarketOrderAlertPrice('')
                        if (onRefresh) onRefresh()
                        return
                      }

                      // Place market order (trading is live)
                      let result
                      if (marketOrderType === 'buy') {
                        result = await api.manualBuy(accountId, volume, marketOrderSymbol)
                      } else {
                        result = await api.manualSell(accountId, volume, marketOrderSymbol)
                      }

                      // Get the ticket and execution price from the result
                      const ticket = result?.ticket || result?.order?.ticket
                      const executionPrice = result?.price || result?.order?.price || currentPrice
                      
                      if (!ticket) {
                        throw new Error('No ticket returned from order')
                      }

                      // Set TP/SL if provided
                      if (marketOrderTp.trim() || marketOrderSl.trim()) {
                        // Parse TP/SL values (handle relative values like +10 or -5)
                        let tpValue = null
                        let slValue = null

                        if (marketOrderTp.trim()) {
                          const tpStr = marketOrderTp.trim()
                          if (tpStr.startsWith('+') || tpStr.startsWith('-')) {
                            // Relative value - calculate from execution price
                            if (executionPrice) {
                              const relativeValue = parseFloat(tpStr)
                              if (marketOrderType === 'buy') {
                                tpValue = executionPrice + relativeValue
                              } else {
                                tpValue = executionPrice - relativeValue // For SELL, TP is lower
                              }
                            } else {
                              if (window.addUserMessage) {
                                window.addUserMessage('Could not calculate relative TP - current price unavailable. Please use absolute price.', 'warning')
                              }
                            }
                          } else {
                            tpValue = parseFloat(tpStr)
                          }
                        }

                        if (marketOrderSl.trim()) {
                          const slStr = marketOrderSl.trim()
                          if (slStr.startsWith('+') || slStr.startsWith('-')) {
                            // Relative value - calculate from execution price
                            if (executionPrice) {
                              const relativeValue = parseFloat(slStr)
                              if (marketOrderType === 'buy') {
                                slValue = executionPrice + relativeValue // For BUY, negative SL means lower price
                              } else {
                                slValue = executionPrice - relativeValue // For SELL, positive SL means higher price
                              }
                            } else {
                              if (window.addUserMessage) {
                                window.addUserMessage('Could not calculate relative SL - current price unavailable. Please use absolute price.', 'warning')
                              }
                            }
                          } else {
                            slValue = parseFloat(slStr)
                          }
                        }

                        // If we have absolute values, set TP/SL
                        if (tpValue !== null || slValue !== null) {
                          try {
                            await api.modifyPosition(accountId, ticket, { sl: slValue, tp: tpValue })
                          } catch (error) {
                            console.error('Error setting TP/SL:', error)
                            if (window.addUserMessage) {
                              window.addUserMessage(`Order placed but failed to set TP/SL: ${error.message}`, 'warning')
                            }
                          }
                        }
                      }

                      // Set alert if provided
                      if (marketOrderAlertPrice.trim()) {
                        const alertPrice = parseFloat(marketOrderAlertPrice)
                        if (!isNaN(alertPrice)) {
                          try {
                            await api.tradeAlert({
                              account_id: accountId,
                              symbol: marketOrderSymbol,
                              price: alertPrice,
                              ticket: ticket,
                              message: `Alert: ${marketOrderSymbol} reached ${alertPrice}`
                            })
                          } catch (error) {
                            console.error('Error setting alert:', error)
                            if (window.addUserMessage) {
                              window.addUserMessage(`Order placed but failed to set alert: ${error.message}`, 'warning')
                            }
                          }
                        }
                      }

                      // Success message
                      if (window.addUserMessage) {
                        window.addUserMessage(
                          `Market ${marketOrderType === 'buy' ? 'Buy' : 'Sell'} order placed successfully for ${marketOrderSymbol} (Ticket: ${ticket})`,
                          'success'
                        )
                      }

                      // Close modal and reset form
                      setShowMarketOrderModal(false)
                      setMarketOrderType(null)
                      setMarketOrderVolume('0.01')
                      setMarketOrderTp('')
                      setMarketOrderSl('')
                      setMarketOrderAlertPrice('')

                      // Refresh trades
                      if (onRefresh) {
                        setTimeout(() => onRefresh(), 500)
                      }
                    } catch (error) {
                      console.error('Error placing market order:', error)
                      if (window.addUserMessage) {
                        window.addUserMessage(`Error placing order: ${error.message || 'Unknown error'}`, 'error')
                      }
                    }
                  }}
                  style={{
                    width: '100%',
                    padding: '12px',
                    fontSize: '14px',
                    fontWeight: '600',
                    background: marketOrderType === 'buy' ? '#10b981' : '#ef4444',
                    color: 'white',
                    border: 'none',
                    borderRadius: '6px',
                    cursor: 'pointer',
                    marginTop: '8px'
                  }}
                >
                  Place {marketOrderType === 'buy' ? 'Buy' : 'Sell'} Order
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Popup modal for messages */}
      {activeTab && (
        <>
          {/* Conditionally show backdrop and mini chart based on settings */}
          {/* Show mini chart only when setting is enabled AND not in fullscreen chart mode AND not opened from trade page */}
          {popupSettings.showMiniChartInFullscreen && !isFullscreenChart && !openedFromTradePage && (
            <>
              {/* Dimmed backdrop - covers everything except header */}
              <div 
                className={`messages-popup-backdrop ${openedFromTradePage ? 'allow-trade-page-interaction' : ''}`} 
                onClick={(e) => {
                  // Don't close if clicking on an input field or button
                  const target = e.target
                  if (target.tagName === 'INPUT' || target.tagName === 'BUTTON' || target.closest('input') || target.closest('button')) {
                    e.stopPropagation()
                    return
                  }
                  setActiveTab(null)
                }}
                onMouseDown={(e) => {
                  // Don't capture mousedown on input fields or buttons
                  const target = e.target
                  if (target.tagName === 'INPUT' || target.tagName === 'BUTTON' || target.closest('input') || target.closest('button')) {
                    e.stopPropagation()
                    return
                  }
                }}
              ></div>
              
              {/* Mini Chart and Trade Controls */}
              <div className="messages-popup-mini-chart-container">
                <div className="messages-popup-mini-chart-wrapper" onClick={(e) => e.stopPropagation()}>
                  {/* Stats Bar - Attached to top of mini chart container */}
                  <div className="messages-popup-mini-chart-stats-bar">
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
                        return (calculatedEquity || accountInfo?.equity || 0).toFixed(2)
                      })()}</span>
                    </div>
                    <div className="market-status">
                      <span>BULLISH</span>
                    </div>
                    <div 
                      className="trade-symbol-selector-container"
                      style={{ position: 'relative', marginLeft: '8px' }}
                    >
                      <button 
                        className="btn btn-secondary trade-symbol-btn"
                        style={{ padding: '4px 12px', fontSize: '11px' }}
                      >
                        {symbol || 'XAUUSD'} <i className="fa-solid fa-chevron-down" style={{ fontSize: '8px', marginLeft: '4px' }}></i>
                      </button>
                    </div>
                    <button 
                      className="btn btn-primary"
                      onClick={(e) => {
                        e.stopPropagation()
                        setActiveTab('trades')
                      }}
                      style={{ padding: '4px 12px', fontSize: '11px', marginLeft: 'auto' }}
                    >
                      Open Trades
                    </button>
                  </div>
                  
                  {/* Chart Container - fills the width */}
                  <div className="messages-popup-mini-chart-content">
              {/* Mini Chart */}
              <div className="messages-popup-mini-chart">
                <AlwaysLiveChart
                  connectedAccountId={accountId}
                  symbol={symbol}
                  currentPrice={miniChartPrice || currentPrice}
                  onPriceUpdate={(price) => {
                    if (price && !isNaN(price)) {
                      setMiniChartPrice(price)
                    }
                  }}
                  fullscreen={false}
                  theme="dark"
                  showControls={false}
                />
              </div>
                  </div>
                </div>
              </div>
            </>
          )}

          {/* Main Popup */}
          <div 
            className={`messages-popup-overlay ${(!popupSettings.showMiniChartInFullscreen || isFullscreenChart || openedFromTradePage) ? 'no-blur' : ''} ${openedFromTradePage ? 'allow-trade-page-interaction' : ''}`}
            onClick={(e) => {
              // Don't close if clicking on an input field or button
              const target = e.target
              if (target.tagName === 'INPUT' || target.tagName === 'BUTTON' || target.closest('input') || target.closest('button')) {
                      e.stopPropagation()
                return
              }
              // Only close if clicking directly on overlay, not on popup content
              if (e.target === e.currentTarget) {
                setActiveTab(null)
              }
            }}
            onMouseDown={(e) => {
              // Don't capture mousedown on input fields or buttons
              const target = e.target
              if (target.tagName === 'INPUT' || target.tagName === 'BUTTON' || target.closest('input') || target.closest('button')) {
                      e.stopPropagation()
                return
              }
            }}
          >
          <div className="messages-popup" onClick={(e) => e.stopPropagation()} onMouseDown={(e) => e.stopPropagation()} style={{ maxHeight: activeTab === 'closedTrades' ? '38vh' : '45vh', position: 'relative', zIndex: 10010 }}>
            <div className="messages-popup-header">
              <div className="messages-popup-title">
                {activeTab === 'bot' ? 'Bot Messages' : activeTab === 'user' ? 'User Messages' : activeTab === 'trades' ? 'Open Trades' : 'Closed Trades'}
              </div>
              <div className="messages-popup-actions" style={{ display: 'flex', gap: '4px', alignItems: 'center' }}>
                {/* Date Filter Dropdown - Show for all tabs */}
                <div style={{ position: 'relative', display: 'inline-block' }}>
                  <select
                    value={dateFilter}
                    onChange={(e) => setDateFilter(e.target.value)}
                    style={{ fontSize: '11px', padding: '4px 8px', marginRight: '4px' }}
                    onClick={(e) => e.stopPropagation()}
                  >
                    <option value="all">All Dates</option>
                    <option value="today">Today</option>
                    <option value="week">Last 7 Days</option>
                    <option value="month">Last 30 Days</option>
                    <option value="custom">Custom Range</option>
                  </select>
                  {dateFilter === 'custom' && (
                    <div style={{ position: 'absolute', top: '100%', left: 0, background: 'var(--bg-color)', padding: '8px', border: '1px solid var(--border-color)', zIndex: 1000, marginTop: '4px' }}>
                      <input
                        type="date"
                        value={customDateRange.start || ''}
                        onChange={(e) => setCustomDateRange({ ...customDateRange, start: e.target.value })}
                        style={{ fontSize: '11px', marginRight: '4px' }}
                        onClick={(e) => e.stopPropagation()}
                      />
                      <input
                        type="date"
                        value={customDateRange.end || ''}
                        onChange={(e) => setCustomDateRange({ ...customDateRange, end: e.target.value })}
                        style={{ fontSize: '11px' }}
                        onClick={(e) => e.stopPropagation()}
                      />
                    </div>
                  )}
                </div>
                
                {/* Time Filter Dropdown - Show for all tabs */}
                <select
                  value={tradeTimeFilter}
                  onChange={(e) => setTradeTimeFilter(e.target.value)}
                  style={{ fontSize: '11px', padding: '4px 8px', marginRight: '4px' }}
                  onClick={(e) => e.stopPropagation()}
                >
                  <option value="all">All Times</option>
                  <option value="morning">Morning (6am-12pm)</option>
                  <option value="afternoon">Afternoon (12pm-5pm)</option>
                  <option value="evening">Evening (5pm-9pm)</option>
                  <option value="night">Night (9pm-6am)</option>
                </select>
                
                {/* Show Button - for trades tabs */}
                {(activeTab === 'trades' || activeTab === 'closedTrades') && !showAllTrades[activeTab === 'trades' ? 'open' : 'closed'] && (
                  <button 
                    className="btn btn-secondary" 
                    onClick={(e) => {
                      e.stopPropagation()
                      showFilteredClearedTrades(activeTab === 'trades' ? 'open' : 'closed')
                    }}
                    style={{ fontSize: '11px', padding: '4px 8px', marginRight: '4px' }}
                    title="Show cleared trades matching current filter"
                  >
                    Show
                  </button>
                )}

                {/* Show Button - for user/bot message tabs */}
                {(activeTab === 'user' || activeTab === 'bot') && !showAllUserMessages && (
                  <button 
                    className="btn btn-secondary" 
                    onClick={(e) => {
                      e.stopPropagation()
                      showFilteredUserMessages()
                    }}
                    style={{ fontSize: '11px', padding: '4px 8px', marginRight: '4px' }}
                    title="Show cleared messages matching current filter"
                  >
                    Show
                  </button>
                )}
                
                {/* Show All Button - only visible for closed trades */}
                {activeTab === 'closedTrades' && (
                  <button 
                    className="btn btn-secondary" 
                    onClick={(e) => {
                      e.stopPropagation()
                      showAllTradesAction('closed')
                    }}
                    style={{ fontSize: '11px', padding: '4px 8px', marginRight: '4px' }}
                    title="Show all closed trades (restore cleared trades)"
                  >
                    Show All
                  </button>
                )}
                
                {/* Clear Button - for trades */}
                {((activeTab === 'trades' && displayOpenTrades.length > 0) || (activeTab === 'closedTrades' && displayClosedTrades.length > 0)) && (
                  <button 
                    className="btn btn-secondary" 
                    onClick={(e) => {
                      e.stopPropagation()
                      if (activeTab === 'trades') clearOpenTrades()
                      else clearClosedTrades()
                    }}
                    style={{ fontSize: '11px', padding: '4px 8px', marginRight: '4px' }}
                    title={`Clear ${activeTab === 'trades' ? 'open' : 'closed'} trades`}
                  >
                    Clear
                  </button>
                )}

                {/* Clear Button - for messages */}
                {(activeTab === 'user' || activeTab === 'bot') && ((activeTab === 'bot' && botMessages.length > 0) || (activeTab === 'user' && userMessages.length > 0)) && (
                  <button 
                    className="btn btn-secondary" 
                    onClick={activeTab === 'bot' ? clearBotMessages : clearUserMessages}
                    style={{ fontSize: '11px', padding: '4px 8px', marginRight: '4px' }}
                    title={`Clear ${activeTab === 'bot' ? 'bot' : 'user'} messages`}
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
            
            {/* Summary Totals Bar */}
            {(activeTab === 'trades' || activeTab === 'closedTrades') && (
              <div style={{ 
                background: 'var(--bg-secondary)', 
                padding: '8px 12px', 
                borderBottom: '1px solid var(--border-color)',
                display: 'flex',
                gap: '16px',
                alignItems: 'center',
                fontSize: '12px',
                flexWrap: 'wrap'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <span style={{ fontWeight: '600', color: 'var(--text-secondary)' }}>Profit:</span>
                  <span style={{ 
                    fontWeight: '600', 
                    color: (activeTab === 'trades' ? openTradesSummary : closedTradesSummary).profit >= 0 ? '#10b981' : '#ef4444' 
                  }}>
                    ${((activeTab === 'trades' ? openTradesSummary : closedTradesSummary).profit).toFixed(2)}
                  </span>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <span style={{ fontWeight: '600', color: 'var(--text-secondary)' }}>Volume:</span>
                  <span style={{ color: 'var(--text-color)' }}>
                    {(activeTab === 'trades' ? openTradesSummary : closedTradesSummary).volume.toFixed(2)}
                  </span>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <span style={{ fontWeight: '600', color: 'var(--text-secondary)' }}>Count:</span>
                  <span style={{ color: 'var(--text-color)' }}>
                    {(activeTab === 'trades' ? openTradesSummary : closedTradesSummary).count}
                  </span>
                </div>
                {activeTab === 'closedTrades' && (
                  <>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                      <span style={{ fontWeight: '600', color: 'var(--text-secondary)' }}>Wins:</span>
                      <span style={{ color: '#10b981' }}>{closedTradesSummary.wins}</span>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                      <span style={{ fontWeight: '600', color: 'var(--text-secondary)' }}>Losses:</span>
                      <span style={{ color: '#ef4444' }}>{closedTradesSummary.losses}</span>
                    </div>
                  </>
                )}
                {activeTab === 'trades' && (
                  <>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px', marginLeft: 'auto' }}>
                      <span style={{ fontWeight: '600', color: 'var(--text-secondary)' }}>Balance:</span>
                      <span style={{ color: 'var(--text-color)' }}>
                        $ {accountInfo?.balance?.toFixed(2) || '0.00'}
                      </span>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                      <span style={{ fontWeight: '600', color: 'var(--text-secondary)' }}>Equity:</span>
                      <span style={{ 
                        color: '#059669',
                        fontWeight: '600'
                      }}>
                        $ {(() => {
                          // Calculate equity dynamically: balance + sum of all open trades' floating profit/loss
                          const balance = accountInfo?.balance || 0
                          const floatingProfit = trades.reduce((sum, trade) => {
                            return sum + (parseFloat(trade.profit) || 0)
                          }, 0)
                          const calculatedEquity = balance + floatingProfit
                          
                          // Use calculated equity to ensure real-time updates with open trades
                          // Fallback to accountInfo.equity if balance is not available
                          return (calculatedEquity || accountInfo?.equity || 0).toFixed(2)
                        })()}
                      </span>
                    </div>
                  </>
                )}
              </div>
            )}
            <div className="messages-popup-content" key={activeTab} onClick={(e) => e.stopPropagation()} onMouseDown={(e) => e.stopPropagation()}>
              {activeTab === 'trades' ? (
                displayOpenTrades.length === 0 ? (
                  <div style={{ color: 'var(--text-secondary)', fontSize: '12px', padding: '8px' }}>No open trades</div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', maxHeight: '50vh', overflowY: 'auto' }} onClick={(e) => e.stopPropagation()} onMouseDown={(e) => e.stopPropagation()}>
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
                          minHeight: '32px',
                          position: 'relative',
                          zIndex: 10010
                        }}
                        onContextMenu={(e) => {
                          // Prevent context menu on parent div from interfering with button right-clicks
                          e.stopPropagation()
                        }}
                        onClick={(e) => {
                          // Prevent clicks on trade row from bubbling to overlay
                          e.stopPropagation()
                        }}
                        onMouseDown={(e) => {
                          // Prevent mouse down from bubbling to overlay
                          e.stopPropagation()
                        }}
                      >
                        <div style={{ flex: 1, display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'nowrap' }}>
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
                            <span style={{ fontSize: '10px', color: 'var(--text-secondary)', fontStyle: 'italic', maxWidth: '150px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                              {trade.description}
                            </span>
                          )}
                          <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '60px' }}>
                            O: {trade.price_open?.toFixed(2) || 'N/A'}
                          </span>
                          <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '60px' }}>
                            C: {trade.price_current?.toFixed(2) || 'N/A'}
                          </span>
                          <span style={{ fontSize: '10px', color: 'var(--text-secondary)', minWidth: '40px' }}>
                            V: {trade.volume || 'N/A'}
                          </span>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '2px', fontSize: '10px', position: 'relative', zIndex: 10010 }} onClick={(e) => e.stopPropagation()} onMouseDown={(e) => e.stopPropagation()}>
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
                                  // Add a small delay to prevent immediate blur when input is first created
                                  setTimeout(() => {
                                    // Check if input still exists and is not focused
                                    if (!e.target || document.activeElement !== e.target) {
                                      const value = e.target.value.trim()
                                      if (value === '') {
                                        // If empty, exit edit mode without changing
                                        setEditingSlTp(prev => {
                                          const newState = { ...prev }
                                          delete newState[trade.ticket]
                                          return newState
                                        })
                                      } else {
                                        handleSlTpEdit(trade, 'tp', value, isTradingLive)
                                      }
                                    }
                                  }, 100)
                                }}
                                onClick={(e) => {
                                  e.stopPropagation()
                                  e.preventDefault()
                                }}
                                onMouseDown={(e) => {
                                  e.stopPropagation()
                                  e.preventDefault()
                                }}
                                onFocus={(e) => {
                                  e.stopPropagation()
                                }}
                                onKeyDown={(e) => {
                                  e.stopPropagation()
                                  if (e.key === 'Enter') {
                                    e.preventDefault()
                                    e.target.blur() // Trigger blur which will validate and save
                                  } else if (e.key === 'Escape') {
                                    setEditingSlTp(prev => {
                                      const newState = { ...prev }
                                      delete newState[trade.ticket]
                                      return newState
                                    })
                                    e.target.blur()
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
                                  e.stopPropagation() // Prevent event from bubbling to parent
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
                                    const amount = tpIncrement
                                    let baseProfit = 0
                                    if (tpCalculationBase === 'profit') {
                                      baseProfit = parseFloat(trade.profit) || 0
                                    }
                                    newTp = profitToPrice(trade, baseProfit + amount)
                                  } else {
                                    // Price mode: keep previous behavior (price-equivalent increment)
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
                                        newTp = trade.price_open + priceIncrement
                                      } else {
                                        newTp = trade.price_open - priceIncrement // For SELL, TP is lower price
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
                                  await handleSlTpEdit(trade, 'tp', newTp.toFixed(2), isTradingLive, true)
                                  return false
                                }}
                              >
                                {getSlTpValue(trade, 'tp') ? formatSlTp(trade, 'tp', slTpDisplayMode) : 'Set TP'}
                              </button>
                            )}
                          </div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '2px', fontSize: '10px', position: 'relative', zIndex: 10010 }} onClick={(e) => e.stopPropagation()} onMouseDown={(e) => e.stopPropagation()}>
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
                                  // Add a delay to prevent immediate blur when input is first created
                                  // This is especially important when popup is open
                                  const inputElement = e.target
                                  setTimeout(() => {
                                    // Check if input still exists and is not focused
                                    // Also check if we're clicking on another input/button (which is valid)
                                    const activeElement = document.activeElement
                                    const isClickingOnInteractive = activeElement && (
                                      activeElement.tagName === 'INPUT' || 
                                      activeElement.tagName === 'BUTTON' ||
                                      activeElement.closest('input') ||
                                      activeElement.closest('button')
                                    )
                                    
                                    if (!inputElement || (document.activeElement !== inputElement && !isClickingOnInteractive)) {
                                      const value = inputElement.value.trim()
                                      if (value === '') {
                                        // If empty, exit edit mode without changing
                                        setEditingSlTp(prev => {
                                          const newState = { ...prev }
                                          delete newState[trade.ticket]
                                          return newState
                                        })
                                      } else {
                                        handleSlTpEdit(trade, 'sl', value, isTradingLive)
                                      }
                                    }
                                  }, 150)
                                }}
                                onClick={(e) => {
                                  e.stopPropagation()
                                  e.preventDefault()
                                }}
                                onMouseDown={(e) => {
                                  e.stopPropagation()
                                  e.preventDefault()
                                }}
                                onFocus={(e) => {
                                  e.stopPropagation()
                                }}
                                onKeyDown={(e) => {
                                  e.stopPropagation()
                                  if (e.key === 'Enter') {
                                    e.preventDefault()
                                    e.target.blur() // Trigger blur which will validate and save
                                  } else if (e.key === 'Escape') {
                                    setEditingSlTp(prev => {
                                      const newState = { ...prev }
                                      delete newState[trade.ticket]
                                      return newState
                                    })
                                    e.target.blur()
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
                                  e.stopPropagation() // Prevent event from bubbling to parent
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
                                    const amount = slIncrement
                                    let baseProfit = 0
                                    if (slCalculationBase === 'profit') {
                                      baseProfit = parseFloat(trade.profit) || 0
                                    }
                                    newSl = profitToPrice(trade, baseProfit + amount)
                                  } else {
                                    const priceDecrement = getPriceEquivalent(trade, slIncrement)
                                    // If SL is not set, start at entry/profit - increment, otherwise subtract increment from current
                                    const currentSl = getSlTpValue(trade, 'sl')
                                    if (currentSl) {
                                      // SL is already set, subtract $5 from it
                                      if (trade.direction === 'BUY') {
                                        newSl = currentSl - priceDecrement // For BUY, SL is lower price
                                      } else {
                                        newSl = currentSl + priceDecrement // For SELL, SL is higher price
                                      }
                                    } else {
                                      // SL is not set, start at entry price - $5
                                      if (trade.direction === 'BUY') {
                                        newSl = trade.price_open - priceDecrement // For BUY, SL is lower price
                                      } else {
                                        newSl = trade.price_open + priceDecrement // For SELL, SL is higher price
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
                                  await handleSlTpEdit(trade, 'sl', newSl.toFixed(2), isTradingLive, true)
                                  return false
                                }}
                              >
                                {getSlTpValue(trade, 'sl') ? formatSlTp(trade, 'sl', slTpDisplayMode) : 'Set SL'}
                              </button>
                            )}
                          </div>
                          <span style={{ 
                            color: (trade.profit || 0) >= 0 ? '#10b981' : '#ef4444',
                            fontSize: '11px',
                            fontWeight: '600',
                            minWidth: '60px'
                          }}>
                            ${(trade.profit || 0).toFixed(2)}
                          </span>
                        </div>
                        {onCloseTrade && (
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
                                  
                                  // Remove from scheduled closes if it was scheduled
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
                                
                                // Immediately add to closed trades and mark as newly closed
                                const closedTicket = trade.ticket
                                setNewlyClosedTrades(prev => new Set([...prev, closedTicket]))
                                
                                // Remove from newly closed after 5 minutes
                                setTimeout(() => {
                                  setNewlyClosedTrades(prev => {
                                    const newSet = new Set(prev)
                                    newSet.delete(closedTicket)
                                    return newSet
                                  })
                                }, 5 * 60 * 1000) // 5 minutes
                                
                                console.log(`Trade ${closedTicket} closed, adding to closed trades immediately`)
                                window.dispatchEvent(new CustomEvent('tradeClosed', { 
                                  detail: { 
                                    ticket: closedTicket, 
                                    accountId,
                                      trade: trade
                                  } 
                                }))
                                
                                if (onRefresh) onRefresh()
                              } catch (error) {
                                console.error('Error closing trade:', error)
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
                                    // Set TP to increment and schedule close with TP
                                    try {
                                      // First increment the TP by configured amount
                                      const priceIncrement = getPriceEquivalent(trade, tpIncrement)
                                      const currentTp = getSlTpValue(trade, 'tp') || trade.price_open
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
                              color: tradesCloseWithTp.has(trade.ticket) ? '#10b981' : (!isTradingLive && scheduledCloses.has(trade.ticket) ? '#10b981' : undefined),
                              marginLeft: '8px'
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
                        )}
                      </div>
                    ))}
                  </div>
                )
              ) : activeTab === 'closedTrades' ? (
                (displayClosedTrades.length === 0 && closedTradesData.newlyClosedNotMatching.length === 0) ? (
                  <div style={{ color: 'var(--text-secondary)', fontSize: '12px', padding: '8px' }}>No closed trades</div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', maxHeight: '28vh', overflowY: 'auto' }}>
                    {/* Newly closed trades that don't match current filter (shown at top, separated) */}
                    {closedTradesData.newlyClosedNotMatching.length > 0 && (
                      <>
                        <div style={{ 
                          padding: '8px', 
                          background: 'var(--bg-secondary)', 
                          borderLeft: '3px solid #10b981',
                          marginBottom: '4px',
                          fontSize: '11px',
                          fontWeight: '600',
                          color: 'var(--text-color)'
                        }}>
                          Newly Closed (Outside Selected Filter)
                        </div>
                        {closedTradesData.newlyClosedNotMatching.map((trade) => (
                          <div 
                            key={trade.ticket} 
                            style={{ 
                              padding: '4px 8px', 
                              background: 'var(--bg-secondary)', 
                              borderRadius: '4px',
                              border: '1px solid var(--border-color)',
                              borderLeft: '3px solid #10b981',
                              minHeight: '32px',
                              opacity: 0.8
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
                                V: {(trade.volume || 0).toFixed(2)}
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
                              {trade.close_reason && (
                                <span style={{ 
                                  fontSize: '10px', 
                                  color: trade.closed_by_bot ? '#3b82f6' : '#6b7280',
                                  fontWeight: trade.closed_by_bot ? '600' : '400',
                                  padding: '2px 6px',
                                  borderRadius: '3px',
                                  background: trade.closed_by_bot ? 'rgba(59, 130, 246, 0.1)' : 'rgba(107, 114, 128, 0.1)',
                                  whiteSpace: 'nowrap',
                                  minWidth: '100px',
                                  textAlign: 'center'
                                }}>
                                  {trade.close_reason}
                                </span>
                              )}
                            </div>
                          </div>
                        ))}
                        <div style={{ 
                          padding: '4px', 
                          borderBottom: '2px solid var(--border-color)',
                          margin: '4px 0'
                        }}></div>
                      </>
                    )}
                    
                    {/* Regular filtered trades - limit to 15 most recent to match open trades pop-up size */}
                    {displayClosedTrades.slice(0, 15).map((trade) => (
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
                            V: {(trade.volume || 0).toFixed(2)}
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
                          {trade.close_reason && (
                            <span style={{ 
                              fontSize: '10px', 
                              color: trade.closed_by_bot ? '#3b82f6' : '#6b7280',
                              fontWeight: trade.closed_by_bot ? '600' : '400',
                              padding: '2px 6px',
                              borderRadius: '3px',
                              background: trade.closed_by_bot ? 'rgba(59, 130, 246, 0.1)' : 'rgba(107, 114, 128, 0.1)',
                              whiteSpace: 'nowrap',
                              minWidth: '100px',
                              textAlign: 'center'
                            }}>
                              {trade.close_reason}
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
                (activeTab === 'bot' ? botMessages : userMessages).map((msg, idx) => {
                  // Check if message is new (not viewed) by finding corresponding message data
                  const messageData = activeTab === 'user' && idx < userMessagesData.length
                    ? userMessagesData[idx]
                    : null
                  const isNewMessage = activeTab === 'user' && messageData && !messageData.viewed_at
                  return (
                    <div 
                      key={idx} 
                      className="message-item"
                      style={{
                        backgroundColor: isNewMessage ? 'rgba(59, 130, 246, 0.15)' : 'transparent',
                        transition: 'background-color 0.3s ease'
                      }}
                    >
                      {msg}
                    </div>
                  )
                })
              )}
            </div>
          </div>
        </div>
        </>
      )}

      {/* Alert Modal */}
      {showAlertModal && (
        <div 
          className="alert-modal-overlay"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              setShowAlertModal(false)
            }
          }}
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(0, 0, 0, 0.7)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 10020,
            backdropFilter: 'blur(4px)'
          }}
        >
          <div 
            className="alert-modal"
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'var(--card-bg)',
              border: '1px solid var(--border-color)',
              borderRadius: '8px',
              padding: '24px',
              minWidth: '400px',
              maxWidth: '500px',
              boxShadow: '0 4px 12px rgba(0, 0, 0, 0.3)',
              zIndex: 10021
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
              <h2 style={{ margin: 0, fontSize: '18px', fontWeight: '600', color: 'var(--text-color)' }}>
                Set Price Alert
              </h2>
              <button
                onClick={() => setShowAlertModal(false)}
                style={{
                  background: 'transparent',
                  border: 'none',
                  fontSize: '20px',
                  cursor: 'pointer',
                  color: 'var(--text-secondary)',
                  padding: '0',
                  width: '24px',
                  height: '24px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center'
                }}
              >
                ×
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              {/* Symbol Selector */}
              <div>
                <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                  Trading Pair
                </label>
                <select
                  value={alertSymbol}
                  onChange={async (e) => {
                    setAlertSymbol(e.target.value)
                    // Fetch current price for the selected symbol
                    try {
                      const tick = await api.getPublicMarketTick(e.target.value)
                      const price = tick?.last || tick?.bid || tick?.ask || null
                      setAlertCurrentPrice(price)
                    } catch (error) {
                      console.warn('Could not fetch current price:', error)
                      setAlertCurrentPrice(null)
                    }
                  }}
                  style={{
                    width: '100%',
                    padding: '8px',
                    fontSize: '14px',
                    border: '1px solid var(--border-color)',
                    borderRadius: '4px',
                    background: 'var(--bg-color)',
                    color: 'var(--text-color)'
                  }}
                >
                  {userQuotes.length > 0 ? (
                    userQuotes.map((quote) => (
                      <option key={quote.symbol || quote} value={quote.symbol || quote}>
                        {quote.symbol || quote}
                      </option>
                    ))
                  ) : (
                    <option value={symbol || 'XAUUSD'}>{symbol || 'XAUUSD'}</option>
                  )}
                </select>
            </div>

              {/* Current Price Display */}
              {alertCurrentPrice && (
                <div style={{
                  padding: '8px',
                  background: 'var(--bg-color)',
                  border: '1px solid var(--border-color)',
                  borderRadius: '4px',
                  fontSize: '14px'
                }}>
                  <span style={{ color: 'var(--text-secondary)', fontSize: '12px' }}>Current Price: </span>
                  <span style={{ color: 'var(--text-color)', fontWeight: '600' }}>{alertCurrentPrice.toFixed(5)}</span>
          </div>
              )}

              {/* Alert Price */}
              <div>
                <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                  Alert Price (absolute price or relative currency with + or -)
                </label>
                <input
                  type="text"
                  value={alertPrice}
                  onChange={(e) => setAlertPrice(e.target.value)}
                  placeholder={alertCurrentPrice ? `e.g., ${(alertCurrentPrice + 10).toFixed(5)} or +10` : "e.g., 4338.16 or +10"}
                  style={{
                    width: '100%',
                    padding: '8px',
                    fontSize: '14px',
                    border: '1px solid var(--border-color)',
                    borderRadius: '4px',
                    background: 'var(--bg-color)',
                    color: 'var(--text-color)'
                  }}
                />
              </div>

              {/* Submit Button */}
              <button
                onClick={async () => {
                  try {
                    let price = null
                    const priceStr = alertPrice.trim()
                    
                    if (!priceStr) {
                      if (window.addUserMessage) {
                        window.addUserMessage('Please enter an alert price', 'error')
                      }
                      return
                    }

                    // Check if it's a relative value (starts with + or -)
                    if (priceStr.startsWith('+') || priceStr.startsWith('-')) {
                      if (!alertCurrentPrice) {
                        if (window.addUserMessage) {
                          window.addUserMessage('Current price not available. Please enter an absolute price.', 'error')
                        }
                        return
                      }
                      const relativeValue = parseFloat(priceStr)
                      if (isNaN(relativeValue)) {
                        if (window.addUserMessage) {
                          window.addUserMessage('Please enter a valid relative price (e.g., +10 or -5)', 'error')
                        }
                        return
                      }
                      price = alertCurrentPrice + relativeValue
                    } else {
                      price = parseFloat(priceStr)
                      if (isNaN(price) || price <= 0) {
                        if (window.addUserMessage) {
                          window.addUserMessage('Please enter a valid alert price', 'error')
                        }
                        return
                      }
                    }

                    await api.tradeAlert({
                      account_id: accountId,
                      symbol: alertSymbol,
                      price: price,
                      message: `Alert: ${alertSymbol} reached ${price.toFixed(5)}`
                    })

                    if (window.addUserMessage) {
                      window.addUserMessage(`Price alert set for ${alertSymbol} at ${price.toFixed(5)}`, 'success')
                    }

                    setShowAlertModal(false)
                    setAlertPrice('')
                    setAlertCurrentPrice(null)
                  } catch (error) {
                    console.error('Error setting alert:', error)
                    if (window.addUserMessage) {
                      window.addUserMessage(`Error setting alert: ${error.message || 'Unknown error'}`, 'error')
                    }
                  }
                }}
                style={{
                  width: '100%',
                  padding: '12px',
                  fontSize: '14px',
                  fontWeight: '600',
                  background: '#3b82f6',
                  color: 'white',
                  border: 'none',
                  borderRadius: '6px',
                  cursor: 'pointer',
                  marginTop: '8px'
                }}
              >
                Set Alert
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Stop Alert Modal */}
      {showStopAlertModal && (
        <div 
          className="stop-alert-modal-overlay"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              setShowStopAlertModal(false)
            }
          }}
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(0, 0, 0, 0.7)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 10020,
            backdropFilter: 'blur(4px)'
          }}
        >
          <div 
            className="stop-alert-modal"
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'var(--card-bg)',
              border: '1px solid var(--border-color)',
              borderRadius: '8px',
              padding: '24px',
              minWidth: '500px',
              maxWidth: '700px',
              maxHeight: '80vh',
              overflowY: 'auto',
              boxShadow: '0 4px 12px rgba(0, 0, 0, 0.3)',
              zIndex: 10021
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
              <h2 style={{ margin: 0, fontSize: '18px', fontWeight: '600', color: 'var(--text-color)' }}>
                Set Stop Alert
              </h2>
              <button
                onClick={() => setShowStopAlertModal(false)}
                style={{
                  background: 'transparent',
                  border: 'none',
                  fontSize: '20px',
                  cursor: 'pointer',
                  color: 'var(--text-secondary)',
                  padding: '0',
                  width: '24px',
                  height: '24px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center'
                }}
              >
                ×
              </button>
            </div>

            {/* Tab Selector */}
            <div style={{ display: 'flex', gap: '8px', marginBottom: '20px', borderBottom: '1px solid var(--border-color)' }}>
              <button
                onClick={() => setStopAlertType('trade')}
                style={{
                  padding: '8px 16px',
                  background: stopAlertType === 'trade' ? 'var(--primary-color)' : 'transparent',
                  color: stopAlertType === 'trade' ? 'white' : 'var(--text-color)',
                  border: 'none',
                  borderBottom: stopAlertType === 'trade' ? '2px solid var(--primary-color)' : '2px solid transparent',
                  cursor: 'pointer',
                  fontSize: '14px',
                  fontWeight: '500'
                }}
              >
                Trade Price Alert
              </button>
              <button
                onClick={() => setStopAlertType('equity')}
                style={{
                  padding: '8px 16px',
                  background: stopAlertType === 'equity' ? 'var(--primary-color)' : 'transparent',
                  color: stopAlertType === 'equity' ? 'white' : 'var(--text-color)',
                  border: 'none',
                  borderBottom: stopAlertType === 'equity' ? '2px solid var(--primary-color)' : '2px solid transparent',
                  cursor: 'pointer',
                  fontSize: '14px',
                  fontWeight: '500'
                }}
              >
                Equity Alert
              </button>
            </div>

            {/* Trade Price Alert Tab */}
            {stopAlertType === 'trade' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                {/* Symbol Filter */}
                <div>
                  <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                    Filter by Trading Pair
                  </label>
                  <select
                    value={stopAlertTradeSymbolFilter}
                    onChange={(e) => {
                      setStopAlertTradeSymbolFilter(e.target.value)
                      setStopAlertSelectedTicket(null)
                    }}
                    style={{
                      width: '100%',
                      padding: '8px',
                      fontSize: '14px',
                      border: '1px solid var(--border-color)',
                      borderRadius: '4px',
                      background: 'var(--bg-color)',
                      color: 'var(--text-color)'
                    }}
                  >
                    <option value="all">All Trading Pairs</option>
                    {Array.from(new Set((trades || []).map(t => t.symbol))).map(sym => (
                      <option key={sym} value={sym}>{sym}</option>
                    ))}
                  </select>
                </div>

                {/* Open Trades List */}
                <div>
                  <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                    Select Trade
                  </label>
                  <div style={{
                    maxHeight: '200px',
                    overflowY: 'auto',
                    border: '1px solid var(--border-color)',
                    borderRadius: '4px',
                    background: 'var(--bg-color)'
                  }}>
                    {(() => {
                      const filteredTrades = (trades || []).filter(t => 
                        stopAlertTradeSymbolFilter === 'all' || t.symbol === stopAlertTradeSymbolFilter
                      )
                      if (filteredTrades.length === 0) {
                        return (
                          <div style={{ padding: '16px', textAlign: 'center', color: 'var(--text-secondary)' }}>
                            No open trades found
                          </div>
                        )
                      }
                      return filteredTrades.map(trade => (
                        <div
                          key={trade.ticket}
                          onClick={() => setStopAlertSelectedTicket(trade.ticket)}
                          style={{
                            padding: '12px',
                            borderBottom: '1px solid var(--border-color)',
                            cursor: 'pointer',
                            background: stopAlertSelectedTicket === trade.ticket ? 'var(--primary-color)' : 'transparent',
                            color: stopAlertSelectedTicket === trade.ticket ? 'white' : 'var(--text-color)'
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <div>
                              <div style={{ fontWeight: '600' }}>{trade.symbol} {trade.direction}</div>
                              <div style={{ fontSize: '12px', opacity: 0.8 }}>Ticket: {trade.ticket} | Volume: {trade.volume} | Price: {trade.price_current?.toFixed(5) || trade.price_open?.toFixed(5)}</div>
                            </div>
                            {stopAlertSelectedTicket === trade.ticket && (
                              <i className="fa-solid fa-check" style={{ marginLeft: '8px' }}></i>
                            )}
                          </div>
                        </div>
                      ))
                    })()}
                  </div>
                </div>

                {/* Alert Price */}
                <div>
                  <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                    Alert Price
                  </label>
                  <input
                    type="number"
                    value={stopAlertTradePrice}
                    onChange={(e) => setStopAlertTradePrice(e.target.value)}
                    placeholder="Price to trigger alert"
                    step="0.01"
                    style={{
                      width: '100%',
                      padding: '8px',
                      fontSize: '14px',
                      border: '1px solid var(--border-color)',
                      borderRadius: '4px',
                      background: 'var(--bg-color)',
                      color: 'var(--text-color)'
                    }}
                  />
                </div>

                {/* Submit Button */}
                <button
                  onClick={async () => {
                    try {
                      if (!stopAlertSelectedTicket) {
                        if (window.addUserMessage) {
                          window.addUserMessage('Please select a trade', 'error')
                        }
                        return
                      }
                      const price = parseFloat(stopAlertTradePrice)
                      if (isNaN(price) || price <= 0) {
                        if (window.addUserMessage) {
                          window.addUserMessage('Please enter a valid alert price', 'error')
                        }
                        return
                      }

                      const selectedTrade = (trades || []).find(t => t.ticket === stopAlertSelectedTicket)
                      if (!selectedTrade) {
                        throw new Error('Selected trade not found')
                      }

                      await api.tradeAlert({
                        account_id: accountId,
                        symbol: selectedTrade.symbol,
                        price: price,
                        ticket: stopAlertSelectedTicket,
                        message: `Stop Alert: Trade ${stopAlertSelectedTicket} (${selectedTrade.symbol}) reached ${price}`
                      })

                      if (window.addUserMessage) {
                        window.addUserMessage(`Stop alert set for trade ${stopAlertSelectedTicket} at ${price}`, 'success')
                      }

                      setShowStopAlertModal(false)
                      setStopAlertSelectedTicket(null)
                      setStopAlertTradePrice('')
                      setStopAlertTradeSymbolFilter('all')
                    } catch (error) {
                      console.error('Error setting stop alert:', error)
                      if (window.addUserMessage) {
                        window.addUserMessage(`Error setting stop alert: ${error.message || 'Unknown error'}`, 'error')
                      }
                    }
                  }}
                  style={{
                    width: '100%',
                    padding: '12px',
                    fontSize: '14px',
                    fontWeight: '600',
                    background: '#ef4444',
                    color: 'white',
                    border: 'none',
                    borderRadius: '6px',
                    cursor: 'pointer',
                    marginTop: '8px'
                  }}
                >
                  Set Trade Stop Alert
                </button>
              </div>
            )}

            {/* Equity Alert Tab */}
            {stopAlertType === 'equity' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                {/* Current Equity Display */}
                <div style={{
                  padding: '12px',
                  background: 'var(--bg-color)',
                  border: '1px solid var(--border-color)',
                  borderRadius: '4px'
                }}>
                  <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '4px' }}>Current Equity</div>
                  <div style={{ fontSize: '18px', fontWeight: '600', color: 'var(--text-color)' }}>
                    ${accountInfo?.equity?.toFixed(2) || '0.00'}
                  </div>
                </div>

                {/* Target Equity */}
                <div>
                  <label style={{ display: 'block', marginBottom: '6px', fontSize: '12px', fontWeight: '500', color: 'var(--text-color)' }}>
                    Target Equity
                  </label>
                  <input
                    type="number"
                    value={stopAlertEquityTarget}
                    onChange={(e) => setStopAlertEquityTarget(e.target.value)}
                    placeholder="Equity level to trigger alert"
                    step="0.01"
                    style={{
                      width: '100%',
                      padding: '8px',
                      fontSize: '14px',
                      border: '1px solid var(--border-color)',
                      borderRadius: '4px',
                      background: 'var(--bg-color)',
                      color: 'var(--text-color)'
                    }}
                  />
                </div>

                {/* Options */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={stopAlertCloseAll}
                      onChange={(e) => setStopAlertCloseAll(e.target.checked)}
                      style={{ cursor: 'pointer' }}
                    />
                    <span style={{ fontSize: '14px', color: 'var(--text-color)' }}>
                      Close all positions when alert triggers
                    </span>
                  </label>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={stopAlertStopBot}
                      onChange={(e) => setStopAlertStopBot(e.target.checked)}
                      style={{ cursor: 'pointer' }}
                    />
                    <span style={{ fontSize: '14px', color: 'var(--text-color)' }}>
                      Stop bot/trading when alert triggers
                    </span>
                  </label>
                </div>

                {/* Submit Button */}
                <button
                  onClick={async () => {
                    try {
                      const targetEquity = parseFloat(stopAlertEquityTarget)
                      if (isNaN(targetEquity) || targetEquity <= 0) {
                        if (window.addUserMessage) {
                          window.addUserMessage('Please enter a valid target equity', 'error')
                        }
                        return
                      }

                      await api.equityAlert({
                        account_id: accountId,
                        target_equity: targetEquity,
                        close_all: stopAlertCloseAll,
                        stop_bot: stopAlertStopBot,
                        message: `Equity Alert: Account equity reached ${targetEquity}. ${stopAlertCloseAll ? 'Closing all positions.' : ''} ${stopAlertStopBot ? 'Stopping bot.' : ''}`
                      })

                      if (window.addUserMessage) {
                        window.addUserMessage(
                          `Equity stop alert set at ${targetEquity}. ${stopAlertCloseAll ? 'Will close all positions. ' : ''}${stopAlertStopBot ? 'Will stop bot.' : ''}`,
                          'success'
                        )
                      }

                      setShowStopAlertModal(false)
                      setStopAlertEquityTarget('')
                      setStopAlertCloseAll(true)
                      setStopAlertStopBot(true)
                    } catch (error) {
                      console.error('Error setting equity alert:', error)
                      if (window.addUserMessage) {
                        window.addUserMessage(`Error setting equity alert: ${error.message || 'Unknown error'}`, 'error')
                      }
                    }
                  }}
                  style={{
                    width: '100%',
                    padding: '12px',
                    fontSize: '14px',
                    fontWeight: '600',
                    background: '#ef4444',
                    color: 'white',
                    border: 'none',
                    borderRadius: '6px',
                    cursor: 'pointer',
                    marginTop: '8px'
                  }}
                >
                  Set Equity Stop Alert
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Scheduled Actions Modal */}
      {showScheduledActionsModal && (
        <div 
          className="scheduled-actions-modal-overlay"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              setShowScheduledActionsModal(false)
            }
          }}
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(0, 0, 0, 0.7)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 10020,
            backdropFilter: 'blur(4px)'
          }}
        >
          <div 
            className="scheduled-actions-modal"
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'var(--card-bg)',
              border: '1px solid var(--border-color)',
              borderRadius: '8px',
              padding: '24px',
              minWidth: '500px',
              maxWidth: '700px',
              maxHeight: '80vh',
              overflowY: 'auto',
              boxShadow: '0 4px 12px rgba(0, 0, 0, 0.3)',
              zIndex: 10021
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
              <h2 style={{ margin: 0, fontSize: '18px', fontWeight: '600', color: 'var(--text-color)' }}>
                Scheduled Actions
              </h2>
              <button
                onClick={() => setShowScheduledActionsModal(false)}
                style={{
                  background: 'transparent',
                  border: 'none',
                  fontSize: '20px',
                  cursor: 'pointer',
                  color: 'var(--text-secondary)',
                  padding: '0',
                  width: '24px',
                  height: '24px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center'
                }}
              >
                ×
              </button>
            </div>

            {!Array.isArray(scheduledActionsList) || scheduledActionsList.length === 0 ? (
              <div style={{ padding: '40px', textAlign: 'center', color: 'var(--text-secondary)' }}>
                No scheduled actions
              </div>
            ) : (
              <>
                <div style={{ marginBottom: '16px' }}>
                  <button
                    onClick={async () => {
                      try {
                        // Cancel all scheduled actions
                        for (const action of scheduledActionsList) {
                          try {
                            await api.cancelScheduledAction(accountId, action.id)
                          } catch (error) {
                            console.error(`Error canceling action ${action.id}:`, error)
                          }
                        }
                        if (window.addUserMessage) {
                          window.addUserMessage('All scheduled actions canceled', 'success')
                        }
                        setScheduledActionsList([])
                        setScheduledActions(new Set()) // Clear the indicator tracking
                        if (onRefresh) onRefresh()
                      } catch (error) {
                        console.error('Error canceling all actions:', error)
                        if (window.addUserMessage) {
                          window.addUserMessage(`Error canceling actions: ${error.message || 'Unknown error'}`, 'error')
                        }
                      }
                    }}
                    style={{
                      width: '100%',
                      padding: '10px',
                      fontSize: '14px',
                      fontWeight: '600',
                      background: '#ef4444',
                      color: 'white',
                      border: 'none',
                      borderRadius: '6px',
                      cursor: 'pointer',
                      marginBottom: '16px'
                    }}
                  >
                    Cancel All Scheduled Actions
                  </button>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                  {Array.isArray(scheduledActionsList) && scheduledActionsList.length > 0 && scheduledActionsList.map((action, index) => {
                    const actionType = action.type || action.action_type || 'unknown'
                    const isBuyOrSell = actionType === 'buy' || actionType === 'sell'
                    const isCloseAction = actionType === 'close_buys' || actionType === 'close_sells' || actionType === 'close_all' || actionType === 'close_trade'

                    return (
                      <div
                        key={action.id || index}
                        style={{
                          padding: '12px',
                          background: 'var(--bg-color)',
                          border: '1px solid var(--border-color)',
                          borderRadius: '6px',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          gap: '12px'
                        }}
                      >
                        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '6px' }}>
                          {/* Action Type */}
                          <div style={{
                            fontWeight: '600',
                            color: isBuyOrSell
                              ? (actionType === 'buy' ? '#10b981' : '#ef4444')
                              : 'var(--text-color)',
                            fontSize: '13px',
                            textTransform: 'uppercase'
                          }}>
                            {actionType.replace(/_/g, ' ')}
                          </div>

                          {/* Parameters Display */}
                          {action.params && Object.keys(action.params).length > 0 && (
                            <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'center' }}>
                              {Object.entries(action.params).map(([key, value]) => {
                                // Don't show price for buy/sell market orders
                                if (isBuyOrSell && key === 'price') {
                                  return null
                                }

                                const isEditing = editingScheduledActionId === action.id && editingScheduledActionField === key
                                const displayValue = typeof value === 'object' ? JSON.stringify(value) : String(value)

                                // Determine if this field should be editable
                                const isEditableField = ['volume', 'sl', 'tp', 'ticket', 'target_equity', 'price_threshold'].includes(key)

                                return (
                                  <div
                                    key={key}
                                    style={{
                                      display: 'flex',
                                      alignItems: 'center',
                                      gap: '4px',
                                      fontSize: '11px',
                                      cursor: isEditableField ? 'pointer' : 'default',
                                      padding: '4px 8px',
                                      background: 'var(--bg-secondary)',
                                      borderRadius: '4px',
                                      border: isEditing ? '1px solid var(--primary-color)' : '1px solid transparent'
                                    }}
                                    onClick={() => {
                                      if (isEditableField) {
                                        setEditingScheduledActionId(action.id)
                                        setEditingScheduledActionField(key)
                                        setEditingScheduledActionValue(displayValue)
                                      }
                                    }}
                                  >
                                    <span style={{ color: 'var(--text-secondary)', fontWeight: '500' }}>
                                      {key.toUpperCase()}:
                                    </span>
                                    {isEditing ? (
                                      <input
                                        type={['sl', 'tp', 'volume', 'price', 'target_equity', 'price_threshold', 'ticket'].includes(key) ? 'number' : 'text'}
                                        step={key === 'volume' ? '0.01' : key === 'ticket' ? '1' : 'any'}
                                        value={editingScheduledActionValue}
                                        onChange={(e) => setEditingScheduledActionValue(e.target.value)}
                                        onBlur={() => handleScheduledActionEdit(action.id, key, editingScheduledActionValue)}
                                        onKeyDown={(e) => {
                                          if (e.key === 'Enter') {
                                            e.target.blur()
                                          } else if (e.key === 'Escape') {
                                            setEditingScheduledActionId(null)
                                            setEditingScheduledActionField(null)
                                            setEditingScheduledActionValue('')
                                          }
                                        }}
                                        autoFocus
                                        onClick={(e) => e.stopPropagation()}
                                        style={{
                                          width: '70px',
                                          padding: '2px 4px',
                                          borderRadius: '3px',
                                          border: '1px solid var(--primary-color)',
                                          background: 'var(--card-bg)',
                                          color: 'var(--text-color)',
                                          fontSize: '11px',
                                          outline: 'none'
                                        }}
                                      />
                                    ) : (
                                      <span style={{
                                        color: 'var(--text-color)',
                                        fontWeight: '600',
                                        minWidth: '40px'
                                      }}>
                                        {displayValue}
                                      </span>
                                    )}
                                  </div>
                                )
                              })}
                            </div>
                          )}
                        </div>

                        {/* Cancel Button */}
                        <button
                          onClick={async () => {
                            try {
                              await api.cancelScheduledAction(accountId, action.id)
                              if (window.addUserMessage) {
                                window.addUserMessage(`Canceled scheduled ${actionType.replace(/_/g, ' ')}`, 'success')
                              }
                              // Remove from list and update indicator tracking
                              setScheduledActionsList(prev => prev.filter((item) => item.id !== action.id))
                              setScheduledActions(prev => {
                                const newSet = new Set(prev)
                                newSet.delete(actionType)
                                return newSet
                              })
                              if (onRefresh) onRefresh()
                            } catch (error) {
                              console.error('Error canceling action:', error)
                              if (window.addUserMessage) {
                                window.addUserMessage(`Error canceling action: ${error.message || 'Unknown error'}`, 'error')
                              }
                            }
                          }}
                          style={{
                            background: 'transparent',
                            border: 'none',
                            fontSize: '20px',
                            cursor: 'pointer',
                            color: '#ef4444',
                            padding: '4px',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            width: '28px',
                            height: '28px',
                            borderRadius: '4px',
                            transition: 'background 0.2s'
                          }}
                          onMouseEnter={(e) => e.currentTarget.style.background = 'rgba(239, 68, 68, 0.1)'}
                          onMouseLeave={(e) => e.currentTarget.style.background = 'transparent'}
                          title="Cancel this action"
                        >
                          ×
                        </button>
                      </div>
                    )
                  })}
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Legacy messages div for compatibility (hidden) */}
      <div className="messages" style={{ display: 'none' }}></div>
    </>
  )
}

export default Messages
