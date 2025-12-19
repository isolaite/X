import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react'
import { api } from '../api'
import AlwaysLiveChart from './AlwaysLiveChart'

function Messages({ accountId, trades = [], accountInfo = null, symbol = 'XAUUSD', onCloseTrade, onRefresh, currentPrice }) {
  const [botMessages, setBotMessages] = useState([])
  const [userMessages, setUserMessages] = useState([])
  const [activeTab, setActiveTab] = useState(null) // null, 'bot', 'user', 'trades', or 'closedTrades'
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
  const [timeFilter, setTimeFilter] = useState('all') // 'all', 'morning', 'afternoon', 'evening', 'night'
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
    try {
      console.log(`Loading closed trades for account ${accountId}, forceRefresh: ${forceRefresh}`)
      const historyData = await api.getTradeHistory(accountId, 90, forceRefresh) // Last 90 days for closed trades
      const tradesList = historyData?.trades || []
      console.log(`Received ${tradesList.length} closed trades from API`)
      
      // Merge with existing closed trades (don't overwrite, preserve any that were added immediately)
      setClosedTrades(prev => {
        const existingTickets = new Set(prev.map(t => String(t.ticket)))
        const newTrades = tradesList.filter(t => !existingTickets.has(String(t.ticket)))
        
        // Combine and sort by close time (most recent first)
        const combined = [...prev, ...newTrades].sort((a, b) => {
        const timeA = a.close_time || a.closeTime || a.open_time || a.openTime || 0
        const timeB = b.close_time || b.closeTime || b.open_time || b.openTime || 0
        return new Date(timeB) - new Date(timeA) // Most recent first
      })
        
        console.log(`Merged ${newTrades.length} new trades with ${prev.length} existing, total: ${combined.length}`)
        return combined
      })
    } catch (error) {
      console.error('Failed to load closed trades:', error)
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
  
  // Load closed trades and messages when accountId changes or account connection status changes
  useEffect(() => {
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
        // Poll closed trades more frequently (every 2 seconds) to catch all recent closures
        if (isAccountConnected) {
          loadClosedTrades(false) // Don't force refresh on every poll to reduce load
        }
      }, 2000) // Closed trades every 2 seconds
      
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
  }, [accountId, isAccountConnected, loadClosedTrades, trades])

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
    if (timeFilter !== 'all') {
      const hours = tradeDate.getHours()
      let timeMatch = false
      
      if (timeFilter === 'morning') timeMatch = hours >= 6 && hours < 12
      else if (timeFilter === 'afternoon') timeMatch = hours >= 12 && hours < 17
      else if (timeFilter === 'evening') timeMatch = hours >= 17 && hours < 21
      else if (timeFilter === 'night') timeMatch = hours >= 21 || hours < 6
      
      if (!timeMatch) return false
    }
    
    return true
  }, [dateFilter, timeFilter, customDateRange])
  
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
        <>
          {/* Conditionally show backdrop and mini chart based on settings */}
          {/* Show mini chart only when setting is enabled AND not in fullscreen chart mode */}
          {popupSettings.showMiniChartInFullscreen && !isFullscreenChart && (
            <>
              {/* Dimmed backdrop - covers everything except header */}
              <div className="messages-popup-backdrop" onClick={() => setActiveTab(null)}></div>
              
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
                  
                  {/* Chart and Controls Container - with top padding to avoid cutoff */}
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
              
              {/* Mini Trade Controls - Match exact styling from Home.jsx trade controls */}
              <div className="trade-view-sidebar">
                {/* Action Buttons Row */}
                <div className="actions-row">
                  <button 
                    className="action-btn btn-close-sells" 
                    onClick={async (e) => {
                      e.stopPropagation()
                      if (accountId) {
                        await api.closeSells(accountId)
                        if (onRefresh) onRefresh()
                      }
                    }}
                  >
                    Close Sells
                  </button>
                  <div className="action-center-column">
                    <button className="action-btn btn-use-step">
                      Use Step
                    </button>
                    <button 
                      className="action-btn btn-close-all"
                      onClick={async (e) => {
                        e.stopPropagation()
                        if (accountId) {
                          await api.closeAll(accountId)
                          if (onRefresh) onRefresh()
                        }
                      }}
                    >
                      Close ALL
                    </button>
                  </div>
                  <button 
                    className="action-btn btn-close-buys"
                    onClick={async (e) => {
                      e.stopPropagation()
                      if (accountId) {
                        await api.closeBuys(accountId)
                        if (onRefresh) onRefresh()
                      }
                    }}
                  >
                    Close Buys
                  </button>
                </div>

                {/* Trading Bar */}
                <div className="trading-bar">
                  <div className="trade-side trade-sell" onClick={async (e) => {
                    e.stopPropagation()
                    if (!accountId) return
                    try {
                      await api.sell(accountId)
                      if (onRefresh) onRefresh()
                    } catch (error) {
                      console.error('Sell error:', error)
                    }
                  }}>
                    <span style={{fontSize: '0.7rem', opacity: 0.8}}>SELL</span>
                    <span>{miniSellPrice}</span>
                  </div>
                  <div className="stepper-center">
                    <span className="step-arrow" onClick={handleMiniVolumeUp}>^</span>
                    <input
                      type="number"
                      className="step-val-input"
                      value={isMiniVolumeEditing ? miniVolumeInput : miniVolume.toFixed(2)}
                      onChange={handleMiniVolumeChange}
                      onFocus={handleMiniVolumeFocus}
                      onBlur={handleMiniVolumeBlur}
                      onKeyDown={handleMiniVolumeKeyDown}
                      onClick={(e) => e.stopPropagation()}
                      min="0.01"
                      step="0.01"
                    />
                    <span className="step-arrow" onClick={handleMiniVolumeDown}>v</span>
                  </div>
                  <div className="trade-side trade-buy" onClick={async (e) => {
                    e.stopPropagation()
                    if (!accountId) return
                    try {
                      await api.buy(accountId)
                      if (onRefresh) onRefresh()
                    } catch (error) {
                      console.error('Buy error:', error)
                    }
                  }}>
                    <span style={{fontSize: '0.7rem', opacity: 0.8}}>BUY</span>
                    <span>{miniBuyPrice}</span>
                  </div>
                </div>
                
                {/* Volume Quick Select */}
                <div className="volume-quick-select">
                  {quickVolumeOptions.map((val) => (
                    <button
                      key={val}
                      className="volume-quick-btn"
                      onClick={(e) => {
                        e.stopPropagation()
                        handleMiniQuickVolume(val)
                      }}
                    >
                      +{val}
                    </button>
                  ))}
                </div>
              </div>
                  </div>
                </div>
              </div>
            </>
          )}

          {/* Main Popup */}
          <div 
            className={`messages-popup-overlay ${(!popupSettings.showMiniChartInFullscreen || isFullscreenChart) ? 'no-blur' : ''}`}
            onClick={() => setActiveTab(null)}
          >
          <div className="messages-popup" onClick={(e) => e.stopPropagation()} style={{ maxHeight: activeTab === 'closedTrades' ? '38vh' : '45vh' }}>
            <div className="messages-popup-header">
              <div className="messages-popup-title">
                {activeTab === 'bot' ? 'Bot Messages' : activeTab === 'user' ? 'User Messages' : activeTab === 'trades' ? 'Open Trades' : 'Closed Trades'}
              </div>
              <div className="messages-popup-actions" style={{ display: 'flex', gap: '4px', alignItems: 'center' }}>
                {(activeTab === 'trades' || activeTab === 'closedTrades') && (
                  <>
                    {/* Date Filter Dropdown */}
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
                    
                    {/* Time Filter Dropdown */}
                    <select
                      value={timeFilter}
                      onChange={(e) => setTimeFilter(e.target.value)}
                      style={{ fontSize: '11px', padding: '4px 8px', marginRight: '4px' }}
                      onClick={(e) => e.stopPropagation()}
                    >
                      <option value="all">All Times</option>
                      <option value="morning">Morning (6am-12pm)</option>
                      <option value="afternoon">Afternoon (12pm-5pm)</option>
                      <option value="evening">Evening (5pm-9pm)</option>
                      <option value="night">Night (9pm-6am)</option>
                    </select>
                    
                    {/* Show Button */}
                    {!showAllTrades[activeTab === 'trades' ? 'open' : 'closed'] && (
                  <button 
                    className="btn btn-secondary" 
                    onClick={(e) => {
                      e.stopPropagation()
                          showAllTradesAction(activeTab === 'trades' ? 'open' : 'closed')
                        }}
                        style={{ fontSize: '11px', padding: '4px 8px', marginRight: '4px' }}
                        title="Show all trades"
                      >
                        Show
                      </button>
                    )}
                    
                    {/* Clear Button */}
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
                  </>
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
            <div className="messages-popup-content" key={activeTab}>
              {activeTab === 'trades' ? (
                displayOpenTrades.length === 0 ? (
                  <div style={{ color: 'var(--text-secondary)', fontSize: '12px', padding: '8px' }}>No open trades</div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', maxHeight: '50vh', overflowY: 'auto' }}>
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
                                // Close individual trade by ticket, not all trades
                                await api.closePosition(accountId, trade.ticket)
                                
                                // Immediately add to closed trades and mark as newly closed
                                const closedTicket = trade.ticket
                                const now = Date.now()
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
                                    trade: trade // Pass full trade object for immediate display
                                  } 
                                }))
                                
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
                (activeTab === 'bot' ? botMessages : userMessages).map((msg, idx) => (
                  <div key={idx} className="message-item">{msg}</div>
                ))
              )}
            </div>
          </div>
        </div>
        </>
      )}

      {/* Legacy messages div for compatibility (hidden) */}
      <div className="messages" style={{ display: 'none' }}></div>
    </>
  )
}

export default Messages
